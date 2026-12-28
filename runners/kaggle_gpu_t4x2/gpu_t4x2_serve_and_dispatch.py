#!/usr/bin/env python3
"""Kaggle GPU T4x2 (32 GB VRAM) Quantized Qwen Server & Parallel PLE Dispatcher.

Runs on Kaggle's free GPU T4x2 accelerator (2 x 16 GB GDDR6, 30-32 GB VRAM,
Turing sm_75, 29 GB host RAM, 30h/wk free quota + 15h/wk Colab Pro link or
+30h/wk Colab Pro+ link, 12h max session cap).

Hardware constraints respected:
- Turing sm_75 has NO native BF16 or FP8 tensor cores -> always use FP16
  (``--dtype half``) + INT4/AWQ/GGUF quantization.
- No Docker daemon inside Kaggle containers -> exposes an authenticated
  OpenAI-compatible streaming endpoint over Cloudflare Tunnel for remote
  Modal Sandboxes or a local/GCP Docker Harbor host.
- 29 GB host RAM limit -> warns and tunes ``llama-server`` CPU offload when
  serving ``Qwen4-35B-A3B`` (whose 20.5B Engram n-gram table lives in host RAM).

Supported quantized Qwen profiles:
- ``qwen3.8-27b-awq``: ``Qwen/Qwen3.8-27B-AWQ`` via vLLM (TP=2, INT4 AWQ,
  ~16 GB weights + ~14 GB KV cache, 64k-128k ctx, up to 4 concurrent streams)
- ``qwen4-35b-a3b-gguf``: ``Qwen/Qwen4-35B-A3B`` (Q4_K_M GGUF, CPU-offloaded
  Engram n-gram table) via ``llama-server`` (``--kv-unified``, ``-np 2``)
- ``qwen3-14b``: ``Qwen/Qwen3-14B-AWQ`` via vLLM (TP=2, ~8 GB weights +
  ~22 GB KV cache, fast 8-stream smoke testing / VLM helper)

Security:
  NEVER embed API keys or HF tokens. Reads ``HF_TOKEN``, ``MODEL_API_KEY``,
  ``MODAL_TOKEN_ID``, ``MODAL_TOKEN_SECRET`` from Kaggle Secrets or env vars.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

# Kaggle GPU session cap is 12h (43,200s); gracefully checkpoint at 11.5h.
DEFAULT_GRACEFUL_CAP_SEC = int(11.5 * 3600)  # 41,400 s

GPU_T4X2_PROFILES: dict[str, dict[str, Any]] = {
    "qwen3.8-27b-awq": {
        "hf_model": "Qwen/Qwen3.8-27B-AWQ",
        "served_name": "Qwen3.8-27B-AWQ",
        "engine": "vllm",
        "max_concurrency": 4,
        "max_model_len": 65536,
        "quantization": "awq",
        "tool_parser": "qwen3_coder",
        "vram_note": "~16 GB weights (8 GB/T4) + ~14 GB KV cache",
    },
    "qwen4-35b-a3b-gguf": {
        "hf_model": "Qwen/Qwen4-35B-A3B-GGUF",
        "gguf_file": "Qwen4-35B-A3B-Q4_K_M.gguf",
        "served_name": "Qwen4-35B-A3B",
        "engine": "llama.cpp",
        "max_concurrency": 2,
        "max_model_len": 65536,
        "quantization": "Q4_K_M + CPU-offloaded Engram n-gram table",
        "vram_note": "~20.6 GB VRAM + ~16-20 GB host RAM (tight on 29 GB Kaggle RAM)",
    },
    "qwen3-14b": {
        "hf_model": "Qwen/Qwen3-14B-AWQ",
        "served_name": "Qwen3-14B",
        "engine": "vllm",
        "max_concurrency": 8,
        "max_model_len": 65536,
        "quantization": "awq",
        "tool_parser": "qwen3_coder",
        "vram_note": "~8.5 GB weights (4.3 GB/T4) + ~21 GB KV cache (fast smoke/debug)",
    },
}

DEFAULT_SMOKE_TASKS: tuple[str, ...] = (
    "data-center-site-model",
    "wind-diaphragm-shear",
    "roof-deck-design",
    "engineers-estimate-check",
    "les-mesh-resolution",
    "pre-application-capacity-response",
)


@dataclass
class GpuCheckpoint:
    """Persistent checkpoint across 12-hour Kaggle GPU T4x2 sessions."""

    profile: str
    started_at: float
    updated_at: float
    completed: dict[str, dict[str, Any]] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)
    pending: list[str] = field(default_factory=list)
    tunnel_url: str = ""

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.updated_at = time.time()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load_or_create(cls, path: Path, profile: str, tasks: list[str]) -> "GpuCheckpoint":
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            cp = cls(
                profile=raw.get("profile", profile),
                started_at=float(raw.get("started_at", time.time())),
                updated_at=float(raw.get("updated_at", time.time())),
                completed=dict(raw.get("completed", {})),
                failed=dict(raw.get("failed", {})),
                pending=list(raw.get("pending", [])),
                tunnel_url=str(raw.get("tunnel_url", "")),
            )
            done = set(cp.completed.keys())
            cp.pending = [t for t in tasks if t not in done]
            return cp
        return cls(profile=profile, started_at=time.time(), updated_at=time.time(), pending=list(tasks))


def load_secret(name: str, default: str = "") -> str:
    """Read secret from environment or Kaggle Secrets (never hardcoded)."""
    val = os.environ.get(name, "").strip()
    if val:
        return val
    try:
        from kaggle_secrets import UserSecretsClient  # type: ignore

        val = (UserSecretsClient().get_secret(name) or "").strip()
        if val:
            os.environ[name] = val
            return val
    except Exception:
        pass
    return default


def inspect_gpus() -> dict[str, Any]:
    """Query nvidia-smi for GPU count, names, and VRAM."""
    if not shutil.which("nvidia-smi"):
        return {"gpu_count": 0, "gpus": []}
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            text=True,
            timeout=10,
        )
        gpus = [line.strip() for line in out.strip().splitlines() if line.strip()]
        return {"gpu_count": len(gpus), "gpus": gpus}
    except Exception as exc:
        return {"gpu_count": 0, "gpus": [], "error": str(exc)}


class BearerGateProxy:
    """Authenticates /v1/... requests with Bearer token and streams SSE."""

    def __init__(self, upstream_port: int, gate_port: int, api_key: str) -> None:
        self.upstream_base = f"http://127.0.0.1:{upstream_port}"
        self.gate_port = gate_port
        self.api_key = api_key
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        upstream_base = self.upstream_base
        expected = f"Bearer {self.api_key}"

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def _handle(self, method: str) -> None:
                if self.path != "/health":
                    if not self.path.startswith("/v1/"):
                        self.send_error(403, "Forbidden")
                        return
                    if not secrets.compare_digest(self.headers.get("Authorization", ""), expected):
                        body = b'{"error": "Unauthorized"}'
                        self.send_response(401)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return

                length = int(self.headers.get("Content-Length", "0") or "0")
                data = self.rfile.read(length) if length > 0 else None
                req = urllib.request.Request(f"{upstream_base}{self.path}", data=data, method=method)
                for h in ("Content-Type", "Accept", "Authorization"):
                    if h in self.headers:
                        req.add_header(h, self.headers[h])
                try:
                    with urllib.request.urlopen(req, timeout=1800) as resp:
                        self.send_response(resp.status)
                        ct = resp.headers.get("Content-Type", "application/json")
                        self.send_header("Content-Type", ct)
                        if "text/event-stream" in ct:
                            self.send_header("Cache-Control", "no-cache")
                            self.send_header("Connection", "close")
                            self.end_headers()
                            while True:
                                chunk = resp.read(1024)
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                                self.wfile.flush()
                        else:
                            payload = resp.read()
                            self.send_header("Content-Length", str(len(payload)))
                            self.end_headers()
                            self.wfile.write(payload)
                except urllib.error.HTTPError as exc:
                    err = exc.read()
                    self.send_response(exc.code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err)))
                    self.end_headers()
                    self.wfile.write(err)
                except Exception as exc:
                    err = json.dumps({"error": str(exc)}).encode()
                    self.send_response(502)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err)))
                    self.end_headers()
                    self.wfile.write(err)

            def do_GET(self) -> None:  # noqa: N802
                self._handle("GET")

            def do_POST(self) -> None:  # noqa: N802
                self._handle("POST")

        self._server = ThreadingHTTPServer(("127.0.0.1", self.gate_port), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def build_gpu_server_command(
    profile_key: str,
    upstream_port: int,
    api_key: str,
    gguf_path: Path,
    concurrency: int,
) -> list[str]:
    """Construct vLLM (T4x2 TP=2 FP16/AWQ) or llama-server (CPU-offloaded GGUF) command."""
    profile = GPU_T4X2_PROFILES[profile_key]
    if profile["engine"] == "vllm":
        return [
            "vllm",
            "serve",
            profile["hf_model"],
            "--served-model-name",
            profile["served_name"],
            "--host",
            "127.0.0.1",
            "--port",
            str(upstream_port),
            "--tensor-parallel-size",
            "2",
            "--dtype",
            "half",  # Turing sm_75 requires FP16 (no native BF16/FP8)
            "--quantization",
            str(profile["quantization"]),
            "--gpu-memory-utilization",
            "0.92",
            "--max-model-len",
            str(profile["max_model_len"]),
            "--max-num-seqs",
            str(concurrency),
            "--enable-auto-tool-choice",
            "--tool-call-parser",
            str(profile["tool_parser"]),
            "--api-key",
            api_key,
        ]
    # llama.cpp llama-server for Qwen4-35B-A3B Q4_K_M with CPU-offloaded Engram table
    return [
        "llama-server",
        "-m",
        str(gguf_path),
        "--alias",
        profile["served_name"],
        "--host",
        "127.0.0.1",
        "--port",
        str(upstream_port),
        "-ngl",
        "99",
        "--split-mode",
        "layer",
        "--tensor-split",
        "1,1",
        "-c",
        str(profile["max_model_len"]),
        "-np",
        str(concurrency),
        "--kv-unified",
        "--jinja",
        "--no-mmap",  # Reduce page-cache OOM risk on 29 GB Kaggle host RAM
        "--api-key",
        api_key,
    ]


def wait_for_ready(port: int, api_key: str, proc: subprocess.Popen[str], timeout_sec: int = 900) -> bool:
    url = f"http://127.0.0.1:{port}/v1/models"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False


def launch_tunnel(gate_port: int) -> tuple[subprocess.Popen[str], str]:
    cf = shutil.which("cloudflared")
    if not cf:
        raise FileNotFoundError("cloudflared binary not found on PATH.")
    proc = subprocess.Popen(
        [cf, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{gate_port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    pattern = re.compile(r"(https://[a-zA-Z0-9-]+\.trycloudflare\.com)")
    deadline = time.time() + 60
    assert proc.stdout is not None
    while time.time() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.2)
            continue
        m = pattern.search(line)
        if m:
            return proc, m.group(1)
    proc.terminate()
    raise RuntimeError("Failed to obtain Cloudflare Tunnel URL.")


async def dispatch_batch(
    cp: GpuCheckpoint,
    cp_path: Path,
    model_base_url: str,
    model_name: str,
    api_key: str,
    concurrency: int,
    graceful_cap_sec: int,
    mode: str,
    modal_script: Path,
) -> GpuCheckpoint:
    """Run parallel batch of PLE tasks via Modal CLI or streaming smoke test."""
    t_start = time.time()
    sem = asyncio.Semaphore(concurrency)

    async def _run_one(task_id: str) -> None:
        async with sem:
            remaining = graceful_cap_sec - (time.time() - t_start)
            if remaining < 600:
                return
            t0 = time.time()
            if mode == "modal":
                env = os.environ.copy()
                env["MODEL_API_KEY"] = api_key
                proc = await asyncio.create_subprocess_exec(
                    "modal",
                    "run",
                    str(modal_script),
                    "--tasks",
                    task_id,
                    "--backend",
                    "tunnel",
                    "--model-base-url",
                    model_base_url,
                    "--model-name",
                    model_name,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                    env=env,
                )
                try:
                    out, _ = await asyncio.wait_for(
                        proc.communicate(), timeout=min(21600, max(300, int(remaining - 120)))
                    )
                    ok = proc.returncode == 0
                    meta = {"returncode": proc.returncode, "elapsed_sec": round(time.time() - t0, 1)}
                    log_file = cp_path.parent / "logs" / f"{task_id}.log"
                    log_file.parent.mkdir(parents=True, exist_ok=True)
                    log_file.write_bytes(out)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
                    ok = False
                    meta = {"error": "timeout", "elapsed_sec": round(time.time() - t0, 1)}
            else:
                payload = json.dumps(
                    {
                        "model": model_name,
                        "stream": True,
                        "max_tokens": 64,
                        "messages": [{"role": "user", "content": f"Smoke check for {task_id}"}],
                    }
                ).encode()
                req = urllib.request.Request(
                    f"{model_base_url}/chat/completions",
                    data=payload,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )

                def _req() -> int:
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        _ = resp.read(2048)
                        return resp.status

                try:
                    code = await asyncio.to_thread(_req)
                    ok = code == 200
                    meta = {"http_status": code, "elapsed_sec": round(time.time() - t0, 1)}
                except Exception as exc:
                    ok = False
                    meta = {"error": str(exc), "elapsed_sec": round(time.time() - t0, 1)}

            if ok:
                cp.completed[task_id] = meta
                cp.failed.pop(task_id, None)
            else:
                cp.failed[task_id] = str(meta)
            if task_id in cp.pending:
                cp.pending.remove(task_id)
            cp.save(cp_path)

    await asyncio.gather(*(asyncio.create_task(_run_one(t)) for t in list(cp.pending)))
    cp.save(cp_path)
    return cp


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Kaggle GPU T4x2 Quantized Qwen PLE Runner")
    ap.add_argument("--model", choices=sorted(GPU_T4X2_PROFILES.keys()), default="qwen3.8-27b-awq")
    ap.add_argument("--mode", choices=("serve-only", "modal", "smoke"), default="serve-only")
    ap.add_argument("--tasks", default=",".join(DEFAULT_SMOKE_TASKS))
    ap.add_argument("--concurrency", type=int, default=0)
    ap.add_argument("--graceful-cap-sec", type=int, default=DEFAULT_GRACEFUL_CAP_SEC)
    ap.add_argument("--upstream-port", type=int, default=8000)
    ap.add_argument("--gate-port", type=int, default=8090)
    ap.add_argument(
        "--gguf-path",
        type=Path,
        default=Path("/kaggle/working/models/Qwen4-35B-A3B-Q4_K_M.gguf"),
    )
    ap.add_argument("--checkpoint-dir", type=Path, default=Path("/kaggle/working/ple_gpu_checkpoints"))
    ap.add_argument("--modal-script", type=Path, default=Path("/kaggle/working/modal_ple_orchestrator.py"))
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    profile = GPU_T4X2_PROFILES[args.model]
    concurrency = args.concurrency or int(profile["max_concurrency"])
    tasks = [t.strip() for t in args.tasks.split(",") if t.strip()]

    _ = load_secret("HF_TOKEN")
    api_key = load_secret("MODEL_API_KEY") or secrets.token_hex(24)
    os.environ["MODEL_API_KEY"] = api_key

    gpu_info = inspect_gpus()
    cmd = build_gpu_server_command(args.model, args.upstream_port, api_key, args.gguf_path, concurrency)

    print(f"[gpu] Profile     : {args.model} ({profile['hf_model']})")
    print(f"[gpu] Engine      : {profile['engine']} | {profile['vram_note']}")
    print(f"[gpu] Detected    : {gpu_info['gpu_count']} GPU(s) {gpu_info.get('gpus', [])}")
    print(f"[gpu] Concurrency : {concurrency} | Cap: {args.graceful_cap_sec / 3600:.2f}h")

    if args.dry_run:
        redacted = [
            "<REDACTED>" if i > 0 and cmd[i - 1] == "--api-key" else tok for i, tok in enumerate(cmd)
        ]
        print("[dry-run] Command :", " ".join(redacted))
        return 0

    cp_path = args.checkpoint_dir / f"checkpoint_{args.model}.json"
    cp = GpuCheckpoint.load_or_create(cp_path, args.model, tasks)

    server_proc: subprocess.Popen[str] | None = None
    tunnel_proc: subprocess.Popen[str] | None = None
    gate = BearerGateProxy(args.upstream_port, args.gate_port, api_key)

    def _cleanup(*_sig: Any) -> None:
        cp.save(cp_path)
        gate.stop()
        for p in (tunnel_proc, server_proc):
            if p is not None and p.poll() is None:
                p.terminate()

    signal.signal(signal.SIGTERM, _cleanup)
    signal.signal(signal.SIGINT, _cleanup)

    try:
        server_proc = subprocess.Popen(cmd, text=True)
        if not wait_for_ready(args.upstream_port, api_key, server_proc):
            print("[error] GPU model server failed to start.", file=sys.stderr)
            return 1
        gate.start()
        tunnel_proc, url = launch_tunnel(args.gate_port)
        model_base_url = f"{url}/v1"
        cp.tunnel_url = model_base_url
        cp.save(cp_path)
        print(f"[ready] Endpoint: {model_base_url} | Model: {profile['served_name']} | -n {concurrency}")

        if args.mode == "serve-only":
            deadline = time.time() + args.graceful_cap_sec
            while time.time() < deadline and server_proc.poll() is None:
                time.sleep(30)
        else:
            asyncio.run(
                dispatch_batch(
                    cp, cp_path, model_base_url, profile["served_name"], api_key,
                    concurrency, args.graceful_cap_sec, args.mode, args.modal_script,
                )
            )
            print(f"[done] Completed={len(cp.completed)} Failed={len(cp.failed)} Pending={len(cp.pending)}")
        return 0
    finally:
        _cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
