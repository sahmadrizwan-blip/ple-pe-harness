#!/usr/bin/env python3
"""Local resilient OpenAI-compatible retry, key-rotation & SSE streaming proxy for serve.py.

Supports:
  - openrouter     : 7-key rotation on particle-ai/particle-1:free -> openrouter/free fallback
  - nvidia_nim     : dual-key rotation on nvidia/nemotron-3.5-super-vl-120b-a12b -> nano-omni fallback
  - docker_ai      : forwards directly to Docker Sandboxes built-in AI inference gateway (glm-5.3-flash)
  - gemini_direct  : single dedicated Google AIza key (gemini-3.5-flash-lite)
  - Never prints or logs raw API keys (6-char SHA-256 fingerprint only).
"""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any


def _fp(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()[:6]


def _load_keys(provider: str) -> list[str]:
    if provider == "docker_ai":
        return ["docker-sbx-gateway"]
    env_names = {
        "openrouter": ("OPENROUTER_API_KEYS", "OPENROUTER_API_KEY"),
        "nvidia_nim": ("NVIDIA_API_KEYS", "NVIDIA_API_KEY"),
        "gemini_direct": ("GEMINI_API_KEY_FLASH_LITE", "GEMINI_API_KEY"),
    }.get(provider, ())
    out: list[str] = []
    seen: set[str] = set()
    for name in env_names:
        raw = os.environ.get(name, "")
        for part in raw.replace("\n", ",").replace(" ", ",").split(","):
            k = part.strip()
            if k and k not in seen:
                seen.add(k)
                out.append(k)
    return out


class ResilientProxyState:
    def __init__(self) -> None:
        self.provider = os.environ.get("PLE_UPSTREAM_PROVIDER", "openrouter").strip().lower()
        self.base_url = os.environ.get("PLE_UPSTREAM_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        self.primary_model = os.environ.get("MODEL_NAME", "particle-ai/particle-1:free").strip()
        self.fallback_model = os.environ.get("PLE_FALLBACK_MODEL", "").strip()
        self.reasoning_effort = os.environ.get("PLE_REASONING_EFFORT", "").strip()
        self.keys = _load_keys(self.provider)
        self.lock = threading.Lock()
        self.idx = 0
        self.cooldown: dict[str, float] = {}
        print(
            f"[proxy] provider={self.provider} model={self.primary_model} fallback={self.fallback_model or '-'} "
            f"keys={len(self.keys)} fps={[ _fp(k) for k in self.keys ]}",
            flush=True,
        )

    def next_key(self) -> str:
        with self.lock:
            if not self.keys:
                raise RuntimeError(f"No API keys loaded for provider={self.provider}")
            now = time.time()
            for _ in range(len(self.keys)):
                k = self.keys[self.idx % len(self.keys)]
                self.idx += 1
                if self.cooldown.get(k, 0.0) <= now:
                    return k
            return min(self.keys, key=lambda x: self.cooldown.get(x, 0.0))

    def mark_cooldown(self, key: str, seconds: float) -> None:
        with self.lock:
            self.cooldown[key] = time.time() + seconds


def make_handler(state: ResilientProxyState):
    class ProxyHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:
            if self.path.rstrip("/") == "/health":
                body = json.dumps({
                    "ok": True,
                    "provider": state.provider,
                    "primary_model": state.primary_model,
                    "key_count": len(state.keys),
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                self.send_error(400, "Invalid JSON")
                return

            models_to_try = [state.primary_model]
            if state.fallback_model and state.fallback_model != state.primary_model:
                models_to_try.append(state.fallback_model)

            target_path = self.path if self.path.startswith("/v1/") else "/v1/chat/completions"
            if state.base_url.endswith("/v1") and target_path.startswith("/v1/"):
                url = state.base_url + target_path[3:]
            else:
                url = state.base_url + target_path

            last_err = b'{"error":{"message":"No attempts executed"}}'
            last_code = 502
            for model_id in models_to_try:
                attempts = max(4, len(state.keys) * 2)
                for attempt in range(attempts):
                    key = state.next_key()
                    body_obj = dict(payload)
                    body_obj["model"] = model_id
                    if state.provider == "openrouter" and state.reasoning_effort:
                        body_obj["reasoning"] = {"effort": state.reasoning_effort}
                    elif state.reasoning_effort and state.provider in ("gemini_direct", "docker_ai"):
                        body_obj["reasoning_effort"] = state.reasoning_effort
                    data = json.dumps(body_obj).encode("utf-8")

                    headers = {
                        "Content-Type": "application/json",
                        "Accept": "text/event-stream" if body_obj.get("stream") else "application/json",
                    }
                    if state.provider != "docker_ai":
                        headers["Authorization"] = f"Bearer {key}"
                    if state.provider == "openrouter":
                        headers["HTTP-Referer"] = "https://github.com/sahmadrizwan-blip/ple-pe-harness"
                        headers["X-Title"] = "ple-pe-harness"

                    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
                    try:
                        with urllib.request.urlopen(req, timeout=600) as resp:
                            ct = resp.headers.get("Content-Type", "application/json")
                            self.send_response(resp.status)
                            self.send_header("Content-Type", ct)
                            self.send_header("Connection", "close")
                            if "text/event-stream" in ct:
                                self.end_headers()
                                while True:
                                    chunk = resp.read(4096)
                                    if not chunk:
                                        break
                                    self.wfile.write(chunk)
                                    self.wfile.flush()
                            else:
                                body = resp.read()
                                self.send_header("Content-Length", str(len(body)))
                                self.end_headers()
                                self.wfile.write(body)
                            return
                    except urllib.error.HTTPError as e:
                        last_code = e.code
                        last_err = e.read()
                        if e.code in (429, 502, 503, 504):
                            wait = min(30.0, 2.0 * (attempt + 1))
                            state.mark_cooldown(key, wait)
                            time.sleep(min(wait, 8.0))
                            continue
                        break
                    except Exception as exc:
                        last_code = 502
                        last_err = json.dumps({"error": {"message": str(exc)}}).encode("utf-8")
                        time.sleep(2.0)
                        continue

            self.send_response(last_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(last_err)))
            self.end_headers()
            self.wfile.write(last_err)

    return ProxyHandler


def start_proxy(host: str = "127.0.0.1", port: int = 8789) -> http.server.ThreadingHTTPServer:
    state = ResilientProxyState()
    srv = http.server.ThreadingHTTPServer((host, port), make_handler(state))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


if __name__ == "__main__":
    p = int(os.environ.get("PLE_PROXY_PORT", "8789"))
    srv = start_proxy("127.0.0.1", p)
    print(f"[proxy] listening on http://127.0.0.1:{p}/v1", flush=True)
    srv.serve_forever()
