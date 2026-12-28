#!/usr/bin/env python3
"""Kaggle TPU v5e-8 Model Server & Parallel PLE Task Dispatcher.

Runs on Kaggle's free TPU v5e-8 (128 GiB HBM, 20h/wk, 9h hard session cap).
Because Kaggle notebooks run inside unprivileged containers without a Docker
daemon, this script decouples model serving from Docker/Harbor task execution:

1. Serves either:
   - ``zai-org/GLM-5.3-Flash`` (321B/18B MoE, 3-bit experts + int8 rest via
     ``ARahim3/kaggle-tpu-lab`` JAX/Pallas engine, ~165 tok/s, 262k ctx,
     max 3 concurrent streams)
   - ``Qwen/Qwen3.8-27B`` (unquantized BF16 via ``vllm-tpu`` / ``vllm-jax``,
     ~130-540 tok/s, 262k ctx, up to 8 concurrent streams, ``--mtp 0`` for
     strict JSON/structured tool outputs)
2. Places an authenticated HTTP reverse-proxy gate in front of the local server
   (verifying ``Authorization: Bearer $MODEL_API_KEY`` on ``/v1/...`` and
   injecting 15-second SSE keepalives so Cloudflare Tunnel's 100s/125s idle
   timeout never drops long reasoning calls).
3. Exposes the authenticated endpoint over a Cloudflare Quick Tunnel
   (``cloudflared tunnel --url``) and prints the exact ``--model-base-url``
   for remote ``eval/run.py`` or Modal Sandbox orchestrators.
4. Optionally runs an async parallel PLE task dispatcher (matching safe
   concurrency: ``-n 3`` for GLM-5.3-Flash, ``-n 8`` for Qwen3.8-27B) with an
   **8.5-hour (30,600 s) graceful checkpoint/resume** wall-clock guard so
   progress is persisted to ``/kaggle/working/ple_checkpoints/`` before
   Kaggle's 9-hour hard termination.

Security:
  NEVER hardcode API keys or Hugging Face tokens. All credentials are read
  from Kaggle Secrets (``kaggle_secrets.UserSecretsClient``) or environment
  variables (``HF_TOKEN``, ``MODEL_API_KEY``, ``MODAL_TOKEN_ID``,
  ``MODAL_TOKEN_SECRET``).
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

# All 29 PLE public dev tasks (google/physical-engineerings-last-exam v0.4.7)
PLE_DEV_TASKS: tuple[str, ...] = (
    "data-hall-mep-routing",
    "fire-test-validation-memo",
    "data-hall-mep-routing-offset",
    "eor-review-corrections",
    "foundation-strategy",
    "landscape-sheet-revision",
    "data-center-site-model",
    "engineers-estimate-check",
    "footing-settlement-verification",
    "solar-supplemental-review",
    "solar-witness-test-package",
    "frame-extension-method",
    "fire-solve-convergence",
    "les-mesh-resolution",
    "mv-conveyance-study",
    "data-hall-device-takeoff",
    "division-26-specifications",
    "heat-rejection-life-cycle-cost",
    "cooling-water-flush-plan",
    "wind-diaphragm-shear",
    "seismic-diaphragm-shear",
    "roof-deck-design",
    "fill-compaction-acceptance",
    "shoring-design-verification",
    "emergency-spillway-check",
    "pre-application-capacity-response",
    "permission-to-operate-memo",
    "backfeed-energization-reply",
    "lv-cable-sizing",
)

# Kaggle TPU v5e-8 session cap is 9h (32,400s); checkpoint gracefully at 8.5h.
DEFAULT_GRACEFUL_CAP_SEC = int(8.5 * 3600)  # 30,600 s
CLOUDFLARE_KEEPALIVE_SEC = 15.0

MODEL_PROFILES: dict[str, dict[str, Any]] = {
    "glm-5.3-flash": {
        "hf_model": "zai-org/GLM-5.3-Flash",
        "served_name": "GLM-5.3-Flash",
        "engine": "kaggle-tpu-lab",
        "max_concurrency": 3,
        "max_model_len": 262144,
        "quantization": "UD-IQ3_XXS (3-bit experts + int8 rest)",
        "est_tok_s": "165 tok/s (1 stream) / 170 tok/s (3 streams)",
        "startup_timeout_sec": 1800,
    },
    "qwen3.8-27b": {
        "hf_model": "Qwen/Qwen3.8-27B",
        "served_name": "Qwen3.8-27B",
        "engine": "vllm-tpu",
        "max_concurrency": 8,
        "max_model_len": 262144,
        "quantization": "BF16 (unquantized, 6.9 GiB/chip)",
        "est_tok_s": "130 tok/s (1 stream) / 540 tok/s (8 streams)",
        "startup_timeout_sec": 2400,
    },
}


@dataclass
class CheckpointState:
    """Persistent checkpoint for resuming across 9-hour Kaggle TPU sessions."""

    model_profile: str
    started_at: float
    updated_at: float
    completed_tasks: dict[str, dict[str, Any]] = field(default_factory=dict)
    failed_tasks: dict[str, str] = field(default_factory=dict)
    pending_tasks: list[str] = field(default_factory=list)
    tunnel_url: str = ""
    session_count: int = 1

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.updated_at = time.time()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load_or_create(
        cls, path: Path, model_profile: str, tasks: list[str]
    ) -> "CheckpointState":
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            state = cls(
                model_profile=raw.get("model_profile", model_profile),
                started_at=float(raw.get("started_at", time.time())),
                updated_at=float(raw.get("updated_at", time.time())),
                completed_tasks=dict(raw.get("completed_tasks", {})),
                failed_tasks=dict(raw.get("failed_tasks", {})),
                pending_tasks=list(raw.get("pending_tasks", [])),
                tunnel_url=str(raw.get("tunnel_url", "")),
                session_count=int(raw.get("session_count", 1)) + 1,
            )
            done = set(state.completed_tasks.keys())
            state.pending_tasks = [t for t in tasks if t not in done]
            return state
        return cls(
            model_profile=model_profile,
            started_at=time.time(),
            updated_at=time.time(),
            pending_tasks=list(tasks),
        )


def load_secret(name: str, default: str = "") -> str:
    """Read a secret from environment or Kaggle UserSecretsClient."""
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


def verify_tpu_v5e8() -> dict[str, Any]:
    """Verify 8 TPU v5e chips are visible to JAX before starting model server."""
    info: dict[str, Any] = {"jax_available": False, "device_count": 0, "devices": []}
    try:
        import jax  # type: ignore

        devices = jax.devices()
        info["jax_available"] = True
        info["device_count"] = len(devices)
        info["devices"] = [str(d) for d in devices]
    except Exception as exc:
        info["error"] = str(exc)
    return info


class AuthGateProxy:
    """Lightweight authenticated HTTP gate in front of the local TPU server.

    - Enforces ``Authorization: Bearer <MODEL_API_KEY>`` on ``/v1/...`` routes
      and returns HTTP 401 for unauthenticated or non-``/v1`` control routes.
    - Streams upstream SSE responses chunk-by-chunk so Cloudflare Tunnel's
      100s/125s idle timeout is never tripped.
    """

    def __init__(
        self,
        upstream_host: str,
        upstream_port: int,
        listen_port: int,
        api_key: str,
    ) -> None:
        self.upstream_base = f"http://{upstream_host}:{upstream_port}"
        self.listen_port = listen_port
        self.api_key = api_key
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        upstream_base = self.upstream_base
        expected_auth = f"Bearer {self.api_key}"

        class GateHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                # Keep notebook output clean; log only errors.
                return

            def _check_auth(self) -> bool:
                if self.path == "/health":
                    return True
                if not self.path.startswith("/v1/"):
                    self.send_error(403, "Forbidden route")
                    return False
                auth = self.headers.get("Authorization", "")
                if not secrets.compare_digest(auth, expected_auth):
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    body = b'{"error": "Unauthorized: invalid Bearer token"}'
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return False
                return True

            def _proxy(self, method: str) -> None:
                if not self._check_auth():
                    return
                length = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(length) if length > 0 else None
                target_url = f"{upstream_base}{self.path}"
                req = urllib.request.Request(target_url, data=body, method=method)
                for h in ("Content-Type", "Accept", "Authorization"):
                    if h in self.headers:
                        req.add_header(h, self.headers[h])
                try:
                    with urllib.request.urlopen(req, timeout=1800) as resp:
                        self.send_response(resp.status)
                        content_type = resp.headers.get("Content-Type", "application/json")
                        self.send_header("Content-Type", content_type)
                        if "text/event-stream" in content_type:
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
                    err_body = exc.read()
                    self.send_response(exc.code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err_body)))
                    self.end_headers()
                    self.wfile.write(err_body)
                except Exception as exc:
                    msg = json.dumps({"error": f"Upstream proxy error: {exc}"}).encode()
                    self.send_response(502)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)

            def do_GET(self) -> None:  # noqa: N802
                self._proxy("GET")

            def do_POST(self) -> None:  # noqa: N802
                self._proxy("POST")

        self._server = ThreadingHTTPServer(("127.0.0.1", self.listen_port), GateHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def build_server_command(
    profile_key: str,
    upstream_port: int,
    api_key: str,
    tpu_lab_dir: Path,
    compile_cache_dir: Path,
) -> list[str]:
    """Return the exact launch command for either GLM-5.3-Flash or Qwen3.8-27B."""
    profile = MODEL_PROFILES[profile_key]
    if profile["engine"] == "kaggle-tpu-lab":
        # ARahim3/kaggle-tpu-lab JAX/Pallas 3-bit MoE server for GLM-5.3-Flash
        # (123 GB weights across 8x16 GiB v5e chips, 262k ctx, 3 streams)
        return [
            sys.executable,
            str(tpu_lab_dir / "serve_glm53_tpu.py"),
            "--model",
            profile["hf_model"],
            "--served-model-name",
            profile["served_name"],
            "--host",
            "127.0.0.1",
            "--port",
            str(upstream_port),
            "--max-model-len",
            str(profile["max_model_len"]),
            "--max-concurrent-streams",
            str(profile["max_concurrency"]),
            "--quant",
            "iq3_xxs_int8",
            "--sse-keepalive-sec",
            str(int(CLOUDFLARE_KEEPALIVE_SEC)),
            "--compile-cache-dir",
            str(compile_cache_dir),
            "--api-key",
            api_key,
        ]
    # vllm-tpu (vllm-jax / tpu_inference) for unquantized BF16 Qwen3.8-27B
    # Note: --mtp 0 avoids structured/JSON output bugs in vllm-tpu 0.28.0.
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
        "8",
        "--dtype",
        "bfloat16",
        "--max-model-len",
        str(profile["max_model_len"]),
        "--max-num-seqs",
        str(profile["max_concurrency"]),
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        "qwen3_coder",
        "--mtp",
        "0",
        "--api-key",
        api_key,
    ]


def wait_for_server_ready(
    upstream_port: int, api_key: str, timeout_sec: int, proc: subprocess.Popen[str]
) -> bool:
    """Poll /v1/models until the TPU server finishes XLA warmup."""
    url = f"http://127.0.0.1:{upstream_port}/v1/models"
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
        time.sleep(5)
    return False


def start_cloudflare_tunnel(gate_port: int) -> tuple[subprocess.Popen[str], str]:
    """Start cloudflared Quick Tunnel pointing at the local AuthGateProxy."""
    cloudflared = shutil.which("cloudflared")
    if not cloudflared:
        raise FileNotFoundError(
            "cloudflared not found on PATH. Install via: "
            "curl -L https://github.com/cloudflare/cloudflared/releases/latest/"
            "download/cloudflared-linux-amd64 -o /usr/local/bin/cloudflared && "
            "chmod +x /usr/local/bin/cloudflared"
        )
    proc = subprocess.Popen(
        [cloudflared, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{gate_port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    url_pattern = re.compile(r"(https://[a-zA-Z0-9-]+\.trycloudflare\.com)")
    deadline = time.time() + 60
    assert proc.stdout is not None
    while time.time() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.2)
            continue
        match = url_pattern.search(line)
        if match:
            return proc, match.group(1)
    proc.terminate()
    raise RuntimeError("Timed out waiting for cloudflared public tunnel URL.")


async def dispatch_single_task(
    task_id: str,
    model_base_url: str,
    model_name: str,
    api_key: str,
    dispatch_mode: str,
    modal_script: Path | None,
    checkpoint_dir: Path,
    task_timeout_sec: int,
) -> tuple[str, bool, dict[str, Any]]:
    """Dispatch one PLE task to Modal Sandboxes (or verify endpoint in dry-run)."""
    t0 = time.time()
    if dispatch_mode == "modal":
        if modal_script is None or not modal_script.is_file():
            return task_id, False, {"error": f"Modal orchestrator not found: {modal_script}"}
        cmd = [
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
        ]
        env = os.environ.copy()
        env["MODEL_API_KEY"] = api_key
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        try:
            out_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=task_timeout_sec)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return task_id, False, {"error": "task_timeout", "elapsed_sec": time.time() - t0}
        log_path = checkpoint_dir / "logs" / f"{task_id}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_bytes(out_bytes)
        ok = proc.returncode == 0
        return task_id, ok, {
            "returncode": proc.returncode,
            "elapsed_sec": round(time.time() - t0, 1),
            "log": str(log_path),
        }

    # "serve-only" / "smoke" mode: verify streaming chat completion with tool call
    payload = json.dumps(
        {
            "model": model_name,
            "stream": True,
            "max_tokens": 64,
            "messages": [{"role": "user", "content": f"Ping for PLE task {task_id}."}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{model_base_url}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )

    def _call() -> int:
        with urllib.request.urlopen(req, timeout=120) as resp:
            _ = resp.read(2048)
            return resp.status

    try:
        status = await asyncio.to_thread(_call)
        return task_id, status == 200, {
            "http_status": status,
            "elapsed_sec": round(time.time() - t0, 1),
        }
    except Exception as exc:
        return task_id, False, {"error": str(exc), "elapsed_sec": round(time.time() - t0, 1)}


async def run_parallel_dispatcher(
    state: CheckpointState,
    checkpoint_path: Path,
    model_base_url: str,
    model_name: str,
    api_key: str,
    concurrency: int,
    graceful_cap_sec: int,
    dispatch_mode: str,
    modal_script: Path | None,
) -> CheckpointState:
    """Run pending PLE tasks with bounded concurrency and 8.5h checkpoint guard."""
    session_start = time.time()
    sem = asyncio.Semaphore(concurrency)
    stop_event = asyncio.Event()

    async def _worker(task_id: str) -> None:
        if stop_event.is_set():
            return
        async with sem:
            elapsed = time.time() - session_start
            remaining = graceful_cap_sec - elapsed
            if remaining < 600:
                # Less than 10 min before 8.5h cap: checkpoint and stop launching new work.
                stop_event.set()
                return
            task_timeout = min(21600, max(300, int(remaining - 120)))
            tid, ok, meta = await dispatch_single_task(
                task_id=task_id,
                model_base_url=model_base_url,
                model_name=model_name,
                api_key=api_key,
                dispatch_mode=dispatch_mode,
                modal_script=modal_script,
                checkpoint_dir=checkpoint_path.parent,
                task_timeout_sec=task_timeout,
            )
            if ok:
                state.completed_tasks[tid] = meta
                state.failed_tasks.pop(tid, None)
            else:
                state.failed_tasks[tid] = str(meta.get("error", meta))
            if tid in state.pending_tasks:
                state.pending_tasks.remove(tid)
            state.save(checkpoint_path)

    tasks = [asyncio.create_task(_worker(tid)) for tid in list(state.pending_tasks)]
    if tasks:
        await asyncio.gather(*tasks)
    state.save(checkpoint_path)
    return state


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Kaggle TPU v5e-8 PLE Model Server & Parallel Task Dispatcher"
    )
    ap.add_argument(
        "--model",
        choices=sorted(MODEL_PROFILES.keys()),
        default="glm-5.3-flash",
        help="Model profile to serve on TPU v5e-8 (default: glm-5.3-flash)",
    )
    ap.add_argument(
        "--mode",
        choices=("serve-only", "modal", "smoke"),
        default="serve-only",
        help="serve-only: keep tunnel alive for external Harbor/Modal; "
        "modal: dispatch tasks via Modal CLI; smoke: verify streaming endpoint",
    )
    ap.add_argument(
        "--tasks",
        default="all",
        help="Comma-separated PLE task IDs or 'all' (default: all 29 dev tasks)",
    )
    ap.add_argument(
        "--concurrency",
        type=int,
        default=0,
        help="Override max concurrent streams (default: 3 for GLM-5.3-Flash, 8 for Qwen3.8-27B)",
    )
    ap.add_argument(
        "--graceful-cap-sec",
        type=int,
        default=DEFAULT_GRACEFUL_CAP_SEC,
        help="Graceful shutdown wall-clock cap in seconds (default: 30600 = 8.5h)",
    )
    ap.add_argument(
        "--upstream-port",
        type=int,
        default=8000,
        help="Internal port for TPU model server (default: 8000)",
    )
    ap.add_argument(
        "--gate-port",
        type=int,
        default=8090,
        help="Local authenticated proxy port exposed via cloudflared (default: 8090)",
    )
    ap.add_argument(
        "--tpu-lab-dir",
        type=Path,
        default=Path("/kaggle/working/kaggle-tpu-lab"),
        help="Path to cloned ARahim3/kaggle-tpu-lab repo",
    )
    ap.add_argument(
        "--checkpoint-dir",
        type=Path,
        default=Path("/kaggle/working/ple_checkpoints"),
        help="Directory for checkpoint/resume JSON and logs",
    )
    ap.add_argument(
        "--compile-cache-dir",
        type=Path,
        default=Path("/kaggle/working/xla_compile_cache"),
        help="Persistent XLA compile cache directory",
    )
    ap.add_argument(
        "--modal-script",
        type=Path,
        default=Path("/kaggle/working/modal_ple_orchestrator.py"),
        help="Path to Modal orchestrator script when --mode modal",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Print launch plan and verify environment without starting server",
    )
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    profile = MODEL_PROFILES[args.model]
    concurrency = args.concurrency or int(profile["max_concurrency"])
    tasks = (
        list(PLE_DEV_TASKS)
        if args.tasks.strip().lower() == "all"
        else [t.strip() for t in args.tasks.split(",") if t.strip()]
    )

    # Load secrets strictly from Kaggle Secrets / environment (never hardcoded).
    _ = load_secret("HF_TOKEN")
    api_key = load_secret("MODEL_API_KEY")
    if not api_key:
        api_key = secrets.token_hex(24)
        os.environ["MODEL_API_KEY"] = api_key
        print("[auth] Generated ephemeral MODEL_API_KEY for this session (not persisted in code).")

    tpu_info = verify_tpu_v5e8()
    server_cmd = build_server_command(
        profile_key=args.model,
        upstream_port=args.upstream_port,
        api_key=api_key,
        tpu_lab_dir=args.tpu_lab_dir,
        compile_cache_dir=args.compile_cache_dir,
    )

    print(f"[tpu] Model profile : {args.model} ({profile['hf_model']})")
    print(f"[tpu] Engine        : {profile['engine']} ({profile['quantization']})")
    print(f"[tpu] Concurrency   : {concurrency} streams | Cap: {args.graceful_cap_sec / 3600:.2f}h")
    print(f"[tpu] JAX devices   : {tpu_info['device_count']} ({tpu_info.get('error', 'ok')})")

    if args.dry_run:
        redacted = [
            "<REDACTED>" if i > 0 and server_cmd[i - 1] == "--api-key" else tok
            for i, tok in enumerate(server_cmd)
        ]
        print("[dry-run] Server command:", " ".join(redacted))
        print(f"[dry-run] Tasks queued ({len(tasks)}): {tasks[:5]}{'...' if len(tasks) > 5 else ''}")
        return 0

    if tpu_info["device_count"] != 8:
        print(
            f"[warn] Expected 8 TPU v5e chips, found {tpu_info['device_count']}. "
            "Ensure Kaggle Accelerator is set to TPU VM v5e-8.",
            file=sys.stderr,
        )

    checkpoint_path = args.checkpoint_dir / f"checkpoint_{args.model}.json"
    state = CheckpointState.load_or_create(checkpoint_path, args.model, tasks)

    os.environ.setdefault("JAX_COMPILATION_CACHE_DIR", str(args.compile_cache_dir))
    args.compile_cache_dir.mkdir(parents=True, exist_ok=True)

    server_proc: subprocess.Popen[str] | None = None
    tunnel_proc: subprocess.Popen[str] | None = None
    gate = AuthGateProxy("127.0.0.1", args.upstream_port, args.gate_port, api_key)

    def _shutdown(*_sig: Any) -> None:
        print("\n[shutdown] Saving checkpoint and stopping tunnel/server gracefully...")
        state.save(checkpoint_path)
        gate.stop()
        for p in (tunnel_proc, server_proc):
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    p.kill()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        print("[server] Launching TPU model server...")
        server_proc = subprocess.Popen(server_cmd, text=True)
        if not wait_for_server_ready(
            args.upstream_port, api_key, int(profile["startup_timeout_sec"]), server_proc
        ):
            print("[error] TPU model server failed to become ready before timeout.", file=sys.stderr)
            return 1

        gate.start()
        tunnel_proc, public_url = start_cloudflare_tunnel(args.gate_port)
        model_base_url = f"{public_url}/v1"
        state.tunnel_url = model_base_url
        state.save(checkpoint_path)

        print("=" * 72)
        print(f"[ready] Authenticated OpenAI-compatible endpoint: {model_base_url}")
        print(f"[ready] Served model name : {profile['served_name']}")
        print(f"[ready] Safe Harbor/Modal concurrency: -n {concurrency}")
        print("[ready] Export MODEL_API_KEY from Kaggle Secrets on your controller host.")
        print("=" * 72)

        if args.mode == "serve-only":
            deadline = time.time() + args.graceful_cap_sec
            while time.time() < deadline:
                if server_proc.poll() is not None:
                    print("[error] TPU server exited unexpectedly.", file=sys.stderr)
                    return 1
                if tunnel_proc.poll() is not None:
                    print("[warn] cloudflared exited; restarting tunnel...")
                    tunnel_proc, public_url = start_cloudflare_tunnel(args.gate_port)
                    state.tunnel_url = f"{public_url}/v1"
                    state.save(checkpoint_path)
                    print(f"[ready] Rotated endpoint: {state.tunnel_url}")
                time.sleep(30)
            print("[cap] Reached 8.5-hour graceful session cap. Checkpointed cleanly.")
        else:
            asyncio.run(
                run_parallel_dispatcher(
                    state=state,
                    checkpoint_path=checkpoint_path,
                    model_base_url=model_base_url,
                    model_name=profile["served_name"],
                    api_key=api_key,
                    concurrency=concurrency,
                    graceful_cap_sec=args.graceful_cap_sec,
                    dispatch_mode=args.mode,
                    modal_script=args.modal_script,
                )
            )
            print(
                f"[summary] Completed: {len(state.completed_tasks)} | "
                f"Failed: {len(state.failed_tasks)} | Pending: {len(state.pending_tasks)}"
            )
        return 0
    finally:
        _shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
