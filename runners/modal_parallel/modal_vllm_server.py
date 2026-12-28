#!/usr/bin/env python3
"""Modal Serverless vLLM GPU Server for PLE Harness Development.

Deploys an authenticated, OpenAI-compatible streaming vLLM server on Modal GPUs
(covered by Modal's **$30/mo free Starter compute credit** — unlike Modal Model
APIs which bill out-of-pocket).

Supported GPU + Model Presets (verified Dec 8, 2026):
- ``qwen4-35b-fp8-h100`` (Default): ``Qwen/Qwen4-35B-A3B-FP8`` on **1x H100 80GB**
  ($4.29/hr -> ~7.0h per $30 credit; 39.7 GB VRAM + ~40 GB KV cache).
- ``qwen4-35b-fp8-a100``: ``Qwen/Qwen4-35B-A3B-FP8`` on **1x A100-80GB**
  ($2.69/hr -> ~11.2h per $30 credit; best hours/$ on Modal Starter credit!).
- ``qwen3.8-27b-a100``: ``Qwen/Qwen3.8-27B`` (unquantized BF16, ~55 GB VRAM)
  on **1x A100-80GB** ($2.69/hr).
- ``glm-5.3-flash-nvfp4-b200``: ``nvidia/GLM-5.3-Flash-NVFP4`` (~170 GiB)
  on **2x B200 (360 GB)** ($14.98/hr; short high-accuracy validation bursts).

Features:
- Persistent Hugging Face weight cache in ``modal.Volume("ple-hf-cache")``
  so cold starts take ~30-60s instead of re-downloading 40-170 GB weights.
- Aggressive ``scaledown_window=120`` (2 min) to avoid wasting Starter credit
  on idle GPU keepalive.
- Bearer token authentication via ``modal.Secret.from_name("ple-secrets")``
  (``MODEL_API_KEY`` + ``HF_TOKEN`` — never hardcoded).
- Streaming SSE + tool calling (``--enable-auto-tool-choice``) + prefix caching
  (``--enable-prefix-caching``) for PLE's long-context multi-turn trajectories.

Deploy:
  modal deploy modal_vllm_server.py
  # Then pass the printed https://...modal.run/v1 URL to eval/run.py or
  # modal_ple_orchestrator.py --backend tunnel --model-base-url <url>
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from typing import Any

try:
    import modal
except ImportError:
    modal = None  # type: ignore

VLLM_PRESETS: dict[str, dict[str, Any]] = {
    "qwen4-35b-fp8-a100": {
        "hf_model": "Qwen/Qwen4-35B-A3B-FP8",
        "served_name": "Qwen4-35B-A3B-FP8",
        "gpu": "A100-80GB",
        "tp": 1,
        "dtype": "auto",
        "quantization": "fp8",
        "max_model_len": 131072,
        "max_num_seqs": 16,
        "tool_parser": "qwen3_coder",
        "rate_usd_hr": 2.69,
    },
    "qwen4-35b-fp8-h100": {
        "hf_model": "Qwen/Qwen4-35B-A3B-FP8",
        "served_name": "Qwen4-35B-A3B-FP8",
        "gpu": "H100",
        "tp": 1,
        "dtype": "auto",
        "quantization": "fp8",
        "max_model_len": 131072,
        "max_num_seqs": 24,
        "tool_parser": "qwen3_coder",
        "rate_usd_hr": 4.29,
    },
    "qwen3.8-27b-a100": {
        "hf_model": "Qwen/Qwen3.8-27B",
        "served_name": "Qwen3.8-27B",
        "gpu": "A100-80GB",
        "tp": 1,
        "dtype": "bfloat16",
        "quantization": None,
        "max_model_len": 131072,
        "max_num_seqs": 16,
        "tool_parser": "qwen3_coder",
        "rate_usd_hr": 2.69,
    },
    "glm-5.3-flash-nvfp4-b200": {
        "hf_model": "nvidia/GLM-5.3-Flash-NVFP4",
        "served_name": "GLM-5.3-Flash-NVFP4",
        "gpu": "B200:2",
        "tp": 2,
        "dtype": "auto",
        "quantization": "modelopt_fp4",
        "max_model_len": 262144,
        "max_num_seqs": 16,
        "tool_parser": "glm47",
        "rate_usd_hr": 14.98,
    },
}

ACTIVE_PRESET_KEY = os.environ.get("PLE_MODAL_VLLM_PRESET", "qwen4-35b-fp8-a100")
ACTIVE_PRESET = VLLM_PRESETS.get(ACTIVE_PRESET_KEY, VLLM_PRESETS["qwen4-35b-fp8-a100"])
VLLM_PORT = 8000


def build_vllm_serve_cmd(preset: dict[str, Any], api_key: str) -> list[str]:
    """Build vLLM serve CLI command with tool calling, prefix caching, and auth."""
    cmd = [
        "vllm",
        "serve",
        preset["hf_model"],
        "--served-model-name",
        preset["served_name"],
        "--host",
        "0.0.0.0",
        "--port",
        str(VLLM_PORT),
        "--tensor-parallel-size",
        str(preset["tp"]),
        "--dtype",
        str(preset["dtype"]),
        "--gpu-memory-utilization",
        "0.92",
        "--max-model-len",
        str(preset["max_model_len"]),
        "--max-num-seqs",
        str(preset["max_num_seqs"]),
        "--enable-prefix-caching",
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        str(preset["tool_parser"]),
        "--api-key",
        api_key,
    ]
    if preset.get("quantization"):
        cmd.extend(["--quantization", str(preset["quantization"])])
    return cmd


if modal is not None:
    app = modal.App("ple-vllm-server")
    hf_cache_vol = modal.Volume.from_name("ple-hf-cache", create_if_missing=True)
    vllm_cache_vol = modal.Volume.from_name("ple-vllm-cache", create_if_missing=True)

    vllm_image = (
        modal.Image.from_registry("nvidia/cuda:12.8.0-devel-ubuntu22.04", add_python="3.12")
        .pip_install(
            "vllm>=0.9.0",
            "huggingface-hub>=0.26.0",
            "hf-transfer>=0.1.8",
        )
        .env(
            {
                "HF_HUB_ENABLE_HF_TRANSFER": "1",
                "HF_HOME": "/root/.cache/huggingface",
                "VLLM_CACHE_ROOT": "/root/.cache/vllm",
            }
        )
    )

    @app.function(
        image=vllm_image,
        gpu=ACTIVE_PRESET["gpu"],
        memory=65536,  # 64 GiB host RAM (ample for Qwen4-35B 20.5B Engram table)
        scaledown_window=120,  # Scale to zero after 2 min idle to preserve $30 credit
        timeout=3600,
        volumes={
            "/root/.cache/huggingface": hf_cache_vol,
            "/root/.cache/vllm": vllm_cache_vol,
        },
        secrets=[modal.Secret.from_name("ple-secrets")],
    )
    @modal.concurrent(max_inputs=ACTIVE_PRESET["max_num_seqs"])
    @modal.web_server(port=VLLM_PORT, startup_timeout=600)
    def serve_vllm() -> None:
        """Start authenticated vLLM OpenAI-compatible server on Modal GPU."""
        api_key = os.environ.get("MODEL_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "MODEL_API_KEY missing in Modal Secret 'ple-secrets'. "
                "Create it with: modal secret create ple-secrets MODEL_API_KEY=... HF_TOKEN=..."
            )
        cmd = build_vllm_serve_cmd(ACTIVE_PRESET, api_key)
        subprocess.Popen(cmd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Inspect Modal vLLM presets and cost estimates.")
    ap.add_argument("--preset", choices=sorted(VLLM_PRESETS.keys()), default=ACTIVE_PRESET_KEY)
    args = ap.parse_args(argv)
    preset = VLLM_PRESETS[args.preset]
    hours_per_30 = round(30.0 / float(preset["rate_usd_hr"]), 2)
    print(
        json.dumps(
            {
                "preset": args.preset,
                "config": preset,
                "hours_per_30_usd_starter_credit": hours_per_30,
                "deploy_cmd": f"PLE_MODAL_VLLM_PRESET={args.preset} modal deploy modal_vllm_server.py",
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
