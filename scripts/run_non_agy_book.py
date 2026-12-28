#!/usr/bin/env python3
"""Launch serve.py + ple-harness2-general-v2 behind the local resilient proxy.

Strictly uses parent H2v2 settings (100 turns, compact_at=140K matching submission.yaml,
max_verify_retries=4, prompt cache ON) so Phase 2 is a single-line model_api change.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from proxy import start_proxy

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", required=True)
    ap.add_argument("--proxy-port", type=int, default=8789)
    ap.add_argument("--serve-port", type=int, default=int(os.environ.get("PORT", "8080")))
    args = ap.parse_args()

    os.environ.setdefault("PLE_HARNESS2_OVERLAY_DIR", str(ROOT / "harness2"))
    os.environ.setdefault("PLE_TMP_DIR", "/tmp/ple_harness")
    os.environ.setdefault("PLE_MAX_TURNS", "100")
    os.environ.setdefault("PLE_MAX_VERIFY_RETRIES", "4")
    os.environ.setdefault("PLE_COMPACT_AT_TOKENS", "140000")
    os.environ.setdefault("PLE_MAX_OUTPUT_TOKENS", "65536")
    os.environ.setdefault("PLE_ENABLE_PROMPT_CACHE", "1")
    os.environ.setdefault("PLE_VERIFY_REQUIRED", "1")
    Path(os.environ["PLE_TMP_DIR"]).mkdir(parents=True, exist_ok=True)

    # Start resilient retry/rotation proxy for non-Docker-gateway books
    if os.environ.get("PLE_UPSTREAM_PROVIDER") != "docker_ai":
        start_proxy("127.0.0.1", args.proxy_port)
        os.environ["MODEL_BASE_URL"] = f"http://127.0.0.1:{args.proxy_port}/v1"
        os.environ["OPENAI_BASE_URL"] = f"http://127.0.0.1:{args.proxy_port}/v1"
        time.sleep(0.3)

    print(
        f"[runner] book={args.book} model={os.environ.get('MODEL_NAME')} "
        f"provider={os.environ.get('PLE_UPSTREAM_PROVIDER')} turns={os.environ.get('PLE_MAX_TURNS')} "
        f"compact={os.environ.get('PLE_COMPACT_AT_TOKENS')} overlay={os.environ.get('PLE_HARNESS2_OVERLAY_DIR')}",
        flush=True,
    )
    cmd = [sys.executable, "-u", str(ROOT / "serve.py")]
    raise SystemExit(subprocess.call(cmd, cwd=str(ROOT), env=os.environ.copy()))


if __name__ == "__main__":
    main()
