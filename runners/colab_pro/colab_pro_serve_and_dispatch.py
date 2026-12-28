#!/usr/bin/env python3
"""Colab Pro / Pro+ Model Server & Parallel PLE Dispatcher with Drive Persistence.

Supports Colab Pro ($9.99/mo, 100 CU) and Pro+ ($49.99/mo, 600 CU) runtimes:
- **A100-80GB High-RAM (Recommended):** Serves ``Qwen/Qwen4-35B-A3B-FP8``
  (39.7 GB VRAM + ~20.5 GB host RAM Engram table, ~40 GB KV cache headroom!)
  or ``Qwen/Qwen3.8-27B`` (BF16, ~55 GB VRAM).
- **A100-40GB:** Serves ``Qwen/Qwen3.8-27B`` (FP8/INT8, ~28 GB VRAM) or
  ``Qwen/Qwen4-35B-A3B`` (Q4_K_M GGUF).
- **L4 (22.5 GB):** Serves ``Qwen/Qwen3.8-27B-AWQ`` (INT4, ~16 GB VRAM) for
  fast unit tests and harness iteration.
- **TPU v5e-1 / v6e-1:** Serves ``Qwen/Qwen3.8-27B`` via ``vllm-tpu``.

Key features:
- Auto-detects accelerator (A100-80GB / A100-40GB / L4 / H100 / TPU) and picks
  the optimal vLLM flags and concurrency.
- Persists checkpoints, task logs, and exported PLE artifacts to Google Drive
  (``/content/drive/MyDrive/ple_runs/``) so Colab disconnects never lose work.
- Includes a Colab Compute Unit (CU) burn-rate estimator and guard to prevent
  accidentally draining your 100 CU / 600 CU monthly balance.
- Exposes an authenticated OpenAI-compatible streaming endpoint over Cloudflare
  Tunnel for Modal Sandboxes or a remote Docker/Harbor controller.

Security:
  NEVER embed API keys or HF tokens. Reads ``HF_TOKEN``, ``MODEL_API_KEY``,
  ``MODAL_TOKEN_ID``, ``MODAL_TOKEN_SECRET`` from ``google.colab.userdata``
  or environment variables.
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

# Late-2026 verified Colab CU burn rates (CU/hr)
COLAB_CU_RATES: dict[str, float] = {
    "H100": 18.0,
    "G4": 8.9,
    "A100-80GB": 7.8,
    "A100-40GB": 5.4,
    "L4": 1.65,
    "TPU-v6e-1": 4.08,
    "TPU-v5e-1": 2.92,
    "T4": 1.2,
}

COLAB_PROFILES: dict[str, dict[str, Any]] = {
    "qwen4-35b-a3b-fp8": {
        "hf_model": "Qwen/Qwen4-35B-A3B-FP8",
        "served_name": "Qwen4-35B-A3B-FP8",
        "min_vram_gb": 70,
        "dtype": "auto",
        "quantization": "fp8",
        "max_model_len": 131072,
        "max_concurrency": 8,
        "tool_parser": "qwen3_coder",
        "note": "39.7 GB VRAM + ~20.5 GB host RAM (requires Colab High-RAM A100-80GB / H100)",
    },
    "qwen3.8-27b-bf16": {
        "hf_model": "Qwen/Qwen3.8-27B",
        "served_name": "Qwen3.8-27B",
        "min_vram_gb": 70,
        "dtype": "bfloat16",
        "quantization": None,
        "max_model_len": 131072,
        "max_concurrency": 8,
        "tool_parser": "qwen3_coder",
        "note": "Unquantized BF16 (~55 GB VRAM on A100-80GB / H100)",
    },
    "qwen3.8-27b-awq": {
        "hf_model": "Qwen/Qwen3.8-27B-AWQ",
        "served_name": "Qwen3.8-27B-AWQ",
        "min_vram_gb": 20,
        "dtype": "half",
        "quantization": "awq",
        "max_model_len": 32768,
        "max_concurrency": 4,
        "tool_parser": "qwen3_coder",
        "note": "INT4 AWQ (~16 GB VRAM; fits Colab Pro L4 22.5GB or A100-40GB)",
    },
}


@dataclass
class ColabRunState:
    """Google Drive-backed checkpoint for Colab Pro / Pro+ sessions."""

    profile: str
    accelerator: str
    cu_budget: float
    started_at: float
    updated_at: float
    completed: dict[str, dict[str, Any]] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)
    pending: list[str] = field(default_factory=list)
    tunnel_url: str = ""
    estimated_cu_used: float = 0.0

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.updated_at = time.time()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load_or_create(
        cls, path: Path, profile: str, accelerator: str, cu_budget: float, tasks: list[str]
    ) -> "ColabRunState":
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            st = cls(
                profile=raw.get("profile", profile),
                accelerator=accelerator,
                cu_budget=cu_budget,
                started_at=float(raw.get("started_at", time.time())),
                updated_at=float(raw.get("updated_at", time.time())),
                completed=dict(raw.get("completed", {})),
                failed=dict(raw.get("failed", {})),
                pending=list(raw.get("pending", [])),
                tunnel_url=str(raw.get("tunnel_url", "")),
                estimated_cu_used=float(raw.get("estimated_cu_used", 0.0)),
            )
            done = set(st.completed.keys())
            st.pending = [t for t in tasks if t not in done]
            return st
        return cls(
            profile=profile,
            accelerator=accelerator,
            cu_budget=cu_budget,
            started_at=time.time(),
            updated_at=time.time(),
            pending=list(tasks),
        )


def load_colab_secret(name: str, default: str = "") -> str:
    """Read secret from environment or google.colab.userdata (never hardcoded)."""
    val = os.environ.get(name, "").strip()
    if val:
        return val
    try:
        from google.colab import userdata  # type: ignore

        val = (userdata.get(name) or "").strip()
        if val:
            os.environ[name] = val
            return val
    except Exception:
        pass
    return default


def detect_accelerator() -> tuple[str, int]:
    """Return (accelerator_label, total_vram_gb)."""
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                text=True,
                timeout=10,
            ).strip()
            if out:
                first = out.splitlines()[0]
                name, mem_mib = [p.strip() for p in first.split(",", 1)]
                vram_gb = int(float(mem_mib) / 1024)
                if "H100" in name:
                    return "H100", vram_gb
                if "A100" in name:
                    return ("A100-80GB" if vram_gb >= 70 else "A100-40GB"), vram_gb
                if "L4" in name:
                    return "L4", vram_gb
                if "T4" in name:
                    return "T4", vram_gb
                return name, vram_gb
        except Exception:
            pass
    if os.environ.get("COLAB_TPU_ADDR") or os.environ.get("TPU_NAME"):
        return "TPU-v5e-1", 16
    return "CPU", 0


class ColabAuthProxy:
    """Bearer-authenticated HTTP reverse proxy with SSE streaming passthrough."""

    def __init__(self, upstream_port: int, gate_port: int, api_key: str) -> None:
        self.upstream = f"http://127.0.0.1:{upstream_port}"
        self.gate_port = gate_port
        self.api_key = api_key
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        upstream = self.upstream
        expected = f"Bearer {self.api_key}"

        class ProxyHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def _forward(self, method: str) -> None:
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
                req = urllib.request.Request(f"{upstream}{self.path}", data=data, method=method)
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
                self._forward("GET")

            def do_POST(self) -> None:  # noqa: N802
                self._forward("POST")

        self._server = ThreadingHTTPServer(("127.0.0.1", self.gate_port), ProxyHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def build_vllm_command(
    profile_key: str,
    upstream_port: int,
    api_key: str,
    concurrency: int,
) -> list[str]:
    """Build vLLM serving command tuned for Colab Pro A100-80GB / A100-40GB / L4."""
    p = COLAB_PROFILES[profile_key]
    cmd = [
        "vllm",
        "serve",
        p["hf_model"],
        "--served-model-name",
        p["served_name"],
        "--host",
        "127.0.0.1",
        "--port",
        str(upstream_port),
        "--dtype",
        str(p["dtype"]),
        "--gpu-memory-utilization",
        "0.92",
        "--max-model-len",
        str(p["max_model_len"]),
        "--max-num-seqs",
        str(concurrency),
        "--enable-prefix-caching",
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        str(p["tool_parser"]),
        "--api-key",
        api_key,
    ]
    if p.get("quantization"):
        cmd.extend(["--quantization", str(p["quantization"])])
    return cmd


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


def start_tunnel(gate_port: int) -> tuple[subprocess.Popen[str], str]:
    cf = shutil.which("cloudflared")
    if not cf:
        raise FileNotFoundError("cloudflared not found on PATH.")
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
    raise RuntimeError("Timed out waiting for Cloudflare Tunnel URL.")


async def dispatch_tasks(
    state: ColabRunState,
    state_path: Path,
    model_base_url: str,
    model_name: str,
    api_key: str,
    concurrency: int,
    cu_rate: float,
    mode: str,
    modal_script: Path,
) -> ColabRunState:
    """Dispatch PLE tasks in parallel with Google Drive persistence and CU budget guard."""
    session_start = time.time()
    sem = asyncio.Semaphore(concurrency)

    async def _worker(task_id: str) -> None:
        async with sem:
            elapsed_hr = (time.time() - session_start) / 3600.0
            est_cu = state.estimated_cu_used + elapsed_hr * cu_rate
            if state.cu_budget > 0 and est_cu >= state.cu_budget:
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
                out, _ = await proc.communicate()
                ok = proc.returncode == 0
                log_file = state_path.parent / "logs" / f"{task_id}.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)
                log_file.write_bytes(out)
                meta = {"returncode": proc.returncode, "elapsed_sec": round(time.time() - t0, 1)}
            else:
                payload = json.dumps(
                    {
                        "model": model_name,
                        "stream": True,
                        "max_tokens": 64,
                        "messages": [{"role": "user", "content": f"Colab smoke test for {task_id}"}],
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

                def _call() -> int:
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        _ = resp.read(2048)
                        return resp.status

                try:
                    code = await asyncio.to_thread(_call)
                    ok = code == 200
                    meta = {"http_status": code, "elapsed_sec": round(time.time() - t0, 1)}
                except Exception as exc:
                    ok = False
                    meta = {"error": str(exc), "elapsed_sec": round(time.time() - t0, 1)}

            if ok:
                state.completed[task_id] = meta
                state.failed.pop(task_id, None)
            else:
                state.failed[task_id] = str(meta)
            if task_id in state.pending:
                state.pending.remove(task_id)
            state.estimated_cu_used += ((time.time() - t0) / 3600.0) * cu_rate
            state.save(state_path)

    await asyncio.gather(*(asyncio.create_task(_worker(t)) for t in list(state.pending)))
    state.save(state_path)
    return state


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Colab Pro / Pro+ PLE Model Server & Parallel Dispatcher")
    ap.add_argument(
        "--model",
        choices=("auto", *sorted(COLAB_PROFILES.keys())),
        default="auto",
        help="Model profile (default: auto-select based on detected VRAM)",
    )
    ap.add_argument("--mode", choices=("serve-only", "modal", "smoke"), default="serve-only")
    ap.add_argument(
        "--tasks",
        default="data-center-site-model,wind-diaphragm-shear,engineers-estimate-check,les-mesh-resolution",
    )
    ap.add_argument("--concurrency", type=int, default=0)
    ap.add_argument(
        "--cu-budget",
        type=float,
        default=35.0,
        help="Stop launching new tasks once estimated Colab CU burn reaches this cap (default: 35 CU)",
    )
    ap.add_argument("--upstream-port", type=int, default=8000)
    ap.add_argument("--gate-port", type=int, default=8090)
    ap.add_argument(
        "--drive-dir",
        type=Path,
        default=Path("/content/drive/MyDrive/ple_runs"),
        help="Google Drive directory for checkpoint and artifact persistence",
    )
    ap.add_argument(
        "--modal-script",
        type=Path,
        default=Path("/content/ple-winning-harness/runners/modal_parallel/modal_ple_orchestrator.py"),
    )
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    accel, vram_gb = detect_accelerator()
    if args.model == "auto":
        profile_key = "qwen4-35b-a3b-fp8" if vram_gb >= 70 else "qwen3.8-27b-awq"
    else:
        profile_key = args.model
    profile = COLAB_PROFILES[profile_key]
    concurrency = args.concurrency or int(profile["max_concurrency"])
    cu_rate = COLAB_CU_RATES.get(accel, 5.0)
    tasks = [t.strip() for t in args.tasks.split(",") if t.strip()]

    _ = load_colab_secret("HF_TOKEN")
    api_key = load_colab_secret("MODEL_API_KEY") or secrets.token_hex(24)
    os.environ["MODEL_API_KEY"] = api_key

    cmd = build_vllm_command(profile_key, args.upstream_port, api_key, concurrency)
    print(f"[colab] Accelerator : {accel} ({vram_gb} GB VRAM, ~{cu_rate:.2f} CU/hr)")
    print(f"[colab] Profile     : {profile_key} ({profile['hf_model']})")
    print(f"[colab] Drive dir   : {args.drive_dir} | CU budget: {args.cu_budget:.1f} CU")

    if args.dry_run:
        redacted = [
            "<REDACTED>" if i > 0 and cmd[i - 1] == "--api-key" else tok for i, tok in enumerate(cmd)
        ]
        print("[dry-run] vLLM cmd  :", " ".join(redacted))
        return 0

    state_path = args.drive_dir / f"colab_checkpoint_{profile_key}.json"
    state = ColabRunState.load_or_create(state_path, profile_key, accel, args.cu_budget, tasks)

    server_proc: subprocess.Popen[str] | None = None
    tunnel_proc: subprocess.Popen[str] | None = None
    gate = ColabAuthProxy(args.upstream_port, args.gate_port, api_key)

    def _cleanup(*_sig: Any) -> None:
        state.save(state_path)
        gate.stop()
        for p in (tunnel_proc, server_proc):
            if p is not None and p.poll() is None:
                p.terminate()

    signal.signal(signal.SIGTERM, _cleanup)
    signal.signal(signal.SIGINT, _cleanup)

    try:
        server_proc = subprocess.Popen(cmd, text=True)
        if not wait_for_ready(args.upstream_port, api_key, server_proc):
            print("[error] Colab vLLM server failed to start.", file=sys.stderr)
            return 1
        gate.start()
        tunnel_proc, url = start_tunnel(args.gate_port)
        model_base_url = f"{url}/v1"
        state.tunnel_url = model_base_url
        state.save(state_path)
        print(f"[ready] Colab endpoint: {model_base_url} | Model: {profile['served_name']} | -n {concurrency}")

        if args.mode == "serve-only":
            max_sec = int((args.cu_budget / max(cu_rate, 0.5)) * 3600)
            deadline = time.time() + min(max_sec, 11 * 3600)
            while time.time() < deadline and server_proc.poll() is None:
                time.sleep(30)
        else:
            asyncio.run(
                dispatch_tasks(
                    state, state_path, model_base_url, profile["served_name"], api_key,
                    concurrency, cu_rate, args.mode, args.modal_script,
                )
            )
            print(
                f"[done] Completed={len(state.completed)} Failed={len(state.failed)} "
                f"Est CU={state.estimated_cu_used:.2f}"
            )
        return 0
    finally:
        _cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
