#!/usr/bin/env python3
"""
PLE Parent General Harness^2 v2 Runner (Non-AGY: h2v2-nemotron-vl-nim / nvidia/nemotron-3.5-super-vl-120b-a12b)
- Preserves parent book `rizahmed83/ple-muse-ember-gen-h2v2-100t-all29-cpu` original settings:
    * `ple-winning-harness-code` (`serve.py` WS JSON v1 engine)
    * `ple-harness2-general-v2` (`c1..c8` + `c6_scripts.py`)
    * `PLE_MAX_TURNS = 100`, `PLE_MAX_VERIFY_RETRIES = 4`
    * Context `1000000`, Max Output `131072`, Thinking `model-default`
- Zero-leakage: NEVER mounts `corpus-vault` and NEVER downloads `tests/**`!
- Local resilient proxy on 127.0.0.1:8789 handles transient HTTP 503/502/429 retry-backoff,
  strict individual key pinning (for Gemini), multi-key rotation (for NVIDIA/OpenRouter), and
  non-NVIDIA/non-Gemini fallback (nvidia/nemotron-3-nano-omni-30b-a3b-reasoning) if primary hits persistent upstream 429.
- Syncs verified `done/<tid>.json` + `artifacts/<tid>/submission.zip` to private HF + Kaggle ckpts.
"""
from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import hashlib
import http.server
import io
import json
import os
import pathlib
import py_compile
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import websockets
from huggingface_hub import HfApi, snapshot_download

CFG = json.loads("{\"id\":\"h2v2-nemotron-vl-nim\",\"provider\":\"nvidia_nim\",\"owner\":\"drmariarizwan\",\"kernel_slug\":\"ple-h2v2-100t-nemotron-vl-nim\",\"ckpt_slug\":\"ple-h2v2-100t-nemotron-vl-nim-ckpts\",\"ckpt_title\":\"PLE H2v2 100t Nemotron VL NIM Ckpts\",\"ckpt_full\":\"drmariarizwan/ple-h2v2-100t-nemotron-vl-nim-ckpts\",\"hf_ns\":\"h2v2_5model_runs/nvidia-nemotron-3.5-super-vl-120b__h2v2-100t\",\"primary_model\":\"nvidia/nemotron-3.5-super-vl-120b-a12b\",\"fallback_model\":\"nvidia/nemotron-3-nano-omni-30b-a3b-reasoning\",\"upstream_base_url\":\"https://integrate.api.nvidia.com/v1\",\"pinned_key_fps\":[\"8fdd43\",\"e74e50\"],\"avoid_key_fps\":[],\"context_window\":1000000,\"compact_at_tokens\":820000,\"max_output_tokens\":131072,\"reasoning_effort\":\"\",\"max_turns\":100,\"max_concurrent_tasks\":1,\"soft_cutoff_sec\":29880,\"source_repo\":\"google/physical-engineerings-last-exam\",\"hf_ckpt_repo\":\"binterizwan678/ple-harness-checkpoints\"}")
CFG["hf_ns"] = "phase1_docker_fresh/nvidia-nemotron-3.5-super-vl-120b__h2v2-100t"
CFG["compact_at_tokens"] = 140000
CFG["max_output_tokens"] = 65536

PLE_TASK_CATALOG = json.loads("[{\"task_id\":\"eor-review-corrections\",\"title\":\"Issue an engineer-of-record review's corrections to two bid packages\",\"discipline\":\"Structural\",\"grading\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"eor_corrections_report.md\"]},{\"task_id\":\"wind-diaphragm-shear\",\"title\":\"Roof diaphragm shears and shear-wall loads for wind\",\"discipline\":\"Structural\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"wind_diaphragm_calc.py\"]},{\"task_id\":\"seismic-diaphragm-shear\",\"title\":\"Seismic diaphragm shears and shear-wall loads\",\"discipline\":\"Structural\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"seismic_diaphragm_calc.py\"]},{\"task_id\":\"roof-deck-design\",\"title\":\"Roof deck design for gravity and lateral loads\",\"discipline\":\"Structural\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"roof_deck_calc.py\"]},{\"task_id\":\"foundation-strategy\",\"title\":\"Spread footings or aggregate piers for six data-campus building pads\",\"discipline\":\"Civil\",\"grading\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"foundation_strategy_memo.md\"]},{\"task_id\":\"landscape-sheet-revision\",\"title\":\"Street-tree revision worked into a landscape resubmittal\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"C\",\"workdir\":\"/app/files\",\"deliverables\":[\"resubmittal_package.md\",\"landscape_revisions.csv\"]},{\"task_id\":\"data-center-site-model\",\"title\":\"Feasible data-center site design as an IFC model\",\"discipline\":\"Civil\",\"grading\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"site_model.ifc\"]},{\"task_id\":\"engineers-estimate-check\",\"title\":\"Engineer's estimate checked before a bond conversation\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"estimate_audit_memo.md\",\"estimate_reconciliation.csv\"]},{\"task_id\":\"footing-settlement-verification\",\"title\":\"Settlement verification of a building block's spread footings on clay\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"settlement_verification.md\",\"settlement_calc.py\"]},{\"task_id\":\"frame-extension-method\",\"title\":\"Method package for a frame extension over an occupied floor\",\"discipline\":\"Civil\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"constructability_method.md\"]},{\"task_id\":\"fill-compaction-acceptance\",\"title\":\"Acceptance of slab-on-grade fill compaction testing\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"compaction_acceptance_memo.md\",\"compaction_summary.csv\"]},{\"task_id\":\"shoring-design-verification\",\"title\":\"Verification of a revised shoring design ahead of an excavation\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"shoring_verification_memo.md\",\"shoring_check.py\"]},{\"task_id\":\"emergency-spillway-check\",\"title\":\"Emergency spillway check behind a plan-check comment\",\"discipline\":\"Civil\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"spillway_check_memo.md\",\"spillway_hydraulics.py\"]},{\"task_id\":\"solar-supplemental-review\",\"title\":\"Supplemental interconnection review memo for a solar project\",\"discipline\":\"Electrical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"supplemental_review_memo.md\",\"screening_results.csv\"]},{\"task_id\":\"solar-witness-test-package\",\"title\":\"Witness-test scope and schedule for municipal solar arrays\",\"discipline\":\"Electrical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"witness_test_package.md\",\"witness_schedule.csv\"]},{\"task_id\":\"mv-conveyance-study\",\"title\":\"Conveyance study for a 13.8 kV site distribution\",\"discipline\":\"Electrical\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"mv_conveyance_calc.py\"]},{\"task_id\":\"data-hall-device-takeoff\",\"title\":\"Device takeoff and priced bill of materials for a data hall\",\"discipline\":\"Electrical\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"device_takeoff_bom.csv\"]},{\"task_id\":\"division-26-specifications\",\"title\":\"Division 26 project specifications for an Army facility\",\"discipline\":\"Electrical\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"division_26_specs.md\"]},{\"task_id\":\"pre-application-capacity-response\",\"title\":\"Response to a pre-application request for feeder capacity\",\"discipline\":\"Electrical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"pre_application_response.md\",\"feeder_capacity_calc.py\"]},{\"task_id\":\"permission-to-operate-memo\",\"title\":\"Permission-to-operate memo for an office complex's PV system\",\"discipline\":\"Electrical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"pto_memo.md\",\"pto_checklist.json\"]},{\"task_id\":\"backfeed-energization-reply\",\"title\":\"Reply on a community solar site's backfeed energization date\",\"discipline\":\"Electrical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"backfeed_reply_memo.md\",\"energization_audit.json\"]},{\"task_id\":\"lv-cable-sizing\",\"title\":\"Low-voltage wire schedule with voltage drop and duct-bank ampacity\",\"discipline\":\"Electrical\",\"grading\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"lv_cable_sizing.py\"]},{\"task_id\":\"data-hall-mep-routing\",\"title\":\"Clash-free MEP routing through a data hall\",\"discipline\":\"Mechanical\",\"grading\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"hall_mep_routing.ifc\"]},{\"task_id\":\"fire-test-validation-memo\",\"title\":\"Validation memo for a fire-resistance simulation against its test\",\"discipline\":\"Mechanical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"fire_test_validation_memo.md\",\"validation_calc.py\"]},{\"task_id\":\"data-hall-mep-routing-offset\",\"title\":\"Clash-free MEP routing through a data hall on an offset structural grid\",\"discipline\":\"Mechanical\",\"grading\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"hall_offset_routing.ifc\"]},{\"task_id\":\"fire-solve-convergence\",\"title\":\"Disposition of a non-converging fire-simulation solve\",\"discipline\":\"Mechanical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"convergence_disposition.md\",\"residual_analysis.py\"]},{\"task_id\":\"les-mesh-resolution\",\"title\":\"Mesh-resolution basis for an LES fire case\",\"discipline\":\"Mechanical\",\"grading\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"les_mesh_basis_memo.md\",\"mesh_resolution_calc.py\"]},{\"task_id\":\"heat-rejection-life-cycle-cost\",\"title\":\"Life-cycle cost of a condenser-water heat rejection replacement\",\"discipline\":\"Mechanical\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"lcc_analysis.py\"]},{\"task_id\":\"cooling-water-flush-plan\",\"title\":\"Flushing and passivation of a data hall's process cooling water\",\"discipline\":\"Mechanical\",\"grading\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"pcw_flush_mop.md\"]}]")

START_TS = time.time()
SOURCE_REPO = CFG["source_repo"]
HF_CKPT_REPO = CFG["hf_ckpt_repo"]

TMP_WORK_ROOT = Path(f"/tmp/ple_h2v2_work_{CFG['id']}")
PLE_ENV_CACHE_DIR = Path(f"/tmp/ple_env_cache_{CFG['id']}")
HARNESS_RUNTIME_SRC = Path(f"/tmp/ple_harness_src_{CFG['id']}")
HARNESS_RUNTIME_TMP = Path(f"/tmp/ple_harness_tmp_{CFG['id']}")
HARNESS2_OVERLAY_DIR = Path(f"/tmp/ple_h2v2_overlay_{CFG['id']}")
OUT_ROOT = Path(os.environ.get("PLE_OUT_ROOT", "/tmp/h2v2-nemotron-vl-nim"))

for _d in (TMP_WORK_ROOT, PLE_ENV_CACHE_DIR, HARNESS_RUNTIME_TMP, HARNESS2_OVERLAY_DIR, OUT_ROOT):
    _d.mkdir(parents=True, exist_ok=True)

HARNESS_WS_HOST = "127.0.0.1"
HARNESS_WS_PORT = 8765
HARNESS_WS_URL = f"ws://{HARNESS_WS_HOST}:{HARNESS_WS_PORT}"
PROXY_PORT = 8789
PROXY_BASE_URL = f"http://127.0.0.1:{PROXY_PORT}/v1"

MAX_OUTPUT_BYTES = 128 * 1024
MAX_READ_FILE_BYTES = 10 * 1024 * 1024
PER_TASK_TIMEOUT_SEC = 1800

_SECRET_ENV_KEYS = frozenset({
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "KAGGLE_API_TOKEN",
    "KAGGLE_API_TOKEN_ACC2",
    "KAGGLE_KEY",
    "OPENROUTER_API_KEY",
    "OPENROUTER_API_KEYS",
    "NVIDIA_API_KEY",
    "NVIDIA_API_KEYS",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "KAGGLE_GEMINI_API_KEY",
    "GITHUB_TOKEN",
    "ENDPOINT_BEARER",
    "DOCKER_PAT",
    "MODEL_API_KEY",
    "OPENAI_API_KEY",
})

SYNTHETIC_NAMES = {
    "_ple_task_manifest.json",
    "_resource_guard.py",
    "TOOL_CATALOG_ON_DEMAND.md",
    "submission_zip_manifest.json",
    "_done_meta.json",
    "_repair_meta.json",
    "_agent_summary.md",
    "submission.zip",
}


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def is_real_deliverable_name(rel: str) -> bool:
    norm = str(rel).replace("\\", "/").lstrip("/")
    if not norm or norm.endswith("/"):
        return False
    parts = norm.split("/")
    if any(p in (".agents", "__pycache__", ".git", ".venv", "node_modules", "tests") for p in parts):
        return False
    if parts[-1] in SYNTHETIC_NAMES:
        return False
    if norm.startswith("_work/"):
        return False
    return True


def load_private_env() -> dict:
    _merged = dict(os.environ)
    _ef = Path("/tmp/.ple_env_json")
    if _ef.is_file():
        _merged.update(json.loads(_ef.read_text(encoding="utf-8")))
    if _merged.get("HF_TOKEN"):
        return _merged
    for p in [
        Path("/kaggle/input/ple-private-env/env.json"),
        Path(f"/kaggle/input/datasets/{CFG['owner']}/ple-private-env/env.json"),
        Path("/kaggle/input/datasets/rizahmed83/ple-private-env/env.json"),
        Path("/kaggle/input/datasets/drmariarizwan/ple-private-env/env.json"),
    ]:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    for p in Path("/kaggle/input").rglob("env.json"):
        if "ple-private-env" in str(p):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {}


def collect_provider_keys(secrets: dict) -> list[dict]:
    provider = CFG["provider"]
    prefix = {"gemini_direct": "AIza", "nvidia_nim": "nvapi-", "openrouter": "sk-or-"}[provider]
    seen = set()
    all_keys = []

    def _add(lbl: str, val: Any):
        if not isinstance(val, str):
            return
        for piece in val.replace(",", " ").split():
            v = piece.strip()
            if v.startswith(prefix) and len(v) >= 20 and v not in seen:
                seen.add(v)
                all_keys.append({"label": lbl, "key": v, "fp": sha256_str(v)[:6]})

    for k, v in secrets.items():
        _add(f"env.json:{k}", v)
    for k, v in os.environ.items():
        _add(f"os:{k}", v)

    pinned = set(CFG["pinned_key_fps"])
    avoid = set(CFG["avoid_key_fps"])
    if pinned:
        selected = [x for x in all_keys if x["fp"] in pinned]
        if selected:
            print(f"[keys:{provider}] Pinned keys={[x['fp'] for x in selected]}", flush=True)
            return selected
    filtered = [x for x in all_keys if x["fp"] not in avoid]
    if not filtered:
        raise RuntimeError(f"No valid {provider} ({prefix}*) keys found! pinned={CFG['pinned_key_fps']}")
    print(f"[keys:{provider}] Selected {len(filtered)} key(s): {[x['fp'] for x in filtered]}", flush=True)
    return filtered


SECRETS = load_private_env()
HF_TOKEN = (SECRETS.get("HF_TOKEN") or os.environ.get("HF_TOKEN") or "").strip()
KAGGLE_TOKEN = (
    (SECRETS.get("KAGGLE_API_TOKEN_ACC2") if CFG["owner"] == "drmariarizwan" else None)
    or SECRETS.get("KAGGLE_API_TOKEN")
    or ""
).strip()
PROVIDER_KEYS = collect_provider_keys(SECRETS)
assert HF_TOKEN, "Missing HF_TOKEN"

print(
    f"[init] id={CFG['id']} provider={CFG['provider']} owner={CFG['owner']} "
    f"model={CFG['primary_model']} fallback={CFG['fallback_model']} "
    f"turns={CFG['max_turns']} ctx={CFG['context_window']} out={CFG['max_output_tokens']} "
    f"effort={CFG['reasoning_effort'] or 'default'} keys={[k['fp'] for k in PROVIDER_KEYS]}",
    flush=True,
)


# ---------- 1. LOCAL RESILIENT RETRY & KEY-ROTATION PROXY FOR serve.py ----------
class ResilientOpenAIProxy:
    """Forwards serve.py OpenAI-compatible calls to upstream with retry/backoff, key rotation, and fallback."""

    def __init__(self, port: int = PROXY_PORT):
        self.port = port
        self.key_idx = 0
        self.lock = threading.Lock()
        self.httpd: socketserver.ThreadingTCPServer | None = None

    def _next_key(self) -> dict:
        with self.lock:
            k = PROVIDER_KEYS[self.key_idx % len(PROVIDER_KEYS)]
            self.key_idx += 1
            return k

    def start(self) -> None:
        proxy = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                clen = int(self.headers.get("Content-Length") or 0)
                raw_body = self.rfile.read(clen) if clen > 0 else b"{}"
                try:
                    payload = json.loads(raw_body.decode("utf-8"))
                except Exception:
                    payload = {}

                # Strip provider ZDR restrictions on OpenRouter free endpoints so free models aren't blocked
                if CFG["provider"] == "openrouter" and isinstance(payload, dict):
                    payload.pop("provider", None)

                # Strip unsupported reasoning_effort on NVIDIA NIM if empty
                if CFG["provider"] == "nvidia_nim" and isinstance(payload, dict):
                    if not CFG["reasoning_effort"]:
                        payload.pop("reasoning_effort", None)
                        payload.pop("reasoning", None)

                # Build upstream path (e.g. /v1/chat/completions -> /chat/completions appended to upstream_base_url)
                rel = self.path
                if rel.startswith("/v1/"):
                    rel = rel[3:]
                elif rel == "/v1":
                    rel = ""
                upstream_url = CFG["upstream_base_url"].rstrip("/") + rel

                models_to_try = [payload.get("model") or CFG["primary_model"]]
                if CFG["fallback_model"] and CFG["fallback_model"] not in models_to_try:
                    models_to_try.append(CFG["fallback_model"])

                last_status = 502
                last_bytes = b'{"error":{"message":"proxy upstream failed"}}'
                last_ctype = "application/json"

                for m_idx, model_id in enumerate(models_to_try):
                    max_attempts = 4 if m_idx == 0 else 3
                    req_body = dict(payload)
                    req_body["model"] = model_id
                    if CFG["provider"] == "openrouter" and model_id == CFG["fallback_model"]:
                        # Ensure fallback max_tokens fits 262K context cleanly
                        if isinstance(req_body.get("max_tokens"), int) and req_body["max_tokens"] > 65536:
                            req_body["max_tokens"] = 65536

                    for attempt in range(max_attempts):
                        kobj = proxy._next_key()
                        hdrs = {
                            "Authorization": f"Bearer {kobj['key']}",
                            "Content-Type": "application/json",
                            "Accept": self.headers.get("Accept") or "application/json",
                        }
                        if CFG["provider"] == "openrouter":
                            hdrs["HTTP-Referer"] = "https://ple-harness-studio.local"
                            hdrs["X-Title"] = f"PLE {CFG['id']}"
                        is_stream = bool(req_body.get("stream"))
                        try:
                            r = requests.post(
                                upstream_url,
                                headers=hdrs,
                                json=req_body,
                                stream=is_stream,
                                timeout=(30, 360),
                            )
                            last_status = r.status_code
                            last_ctype = r.headers.get("Content-Type") or ("text/event-stream" if is_stream else "application/json")
                            if r.status_code == 200:
                                if m_idx > 0:
                                    print(f"[proxy] Fallback {model_id} HTTP 200 (key={kobj['fp']})", flush=True)
                                if is_stream:
                                    self.send_response(200)
                                    self.send_header("Content-Type", last_ctype)
                                    self.send_header("Cache-Control", "no-cache")
                                    self.end_headers()
                                    for chunk in r.iter_content(chunk_size=1024):
                                        if chunk:
                                            self.wfile.write(chunk)
                                            self.wfile.flush()
                                    r.close()
                                    return
                                last_bytes = r.content
                                self.send_response(200)
                                self.send_header("Content-Type", last_ctype)
                                self.send_header("Content-Length", str(len(last_bytes)))
                                self.end_headers()
                                self.wfile.write(last_bytes)
                                return
                            last_bytes = r.content
                            r.close()
                            if r.status_code in (429, 500, 502, 503, 504):
                                wait_s = min(45.0, 4.0 * (2 ** attempt))
                                print(
                                    f"[proxy] {model_id} key={kobj['fp']} HTTP {r.status_code} "
                                    f"(try {attempt+1}/{max_attempts}) sleep {wait_s:.0f}s: {r.text[:120]}",
                                    flush=True,
                                )
                                time.sleep(wait_s)
                                continue
                            # Non-retryable 4xx (e.g. 400): return immediately
                            self.send_response(last_status)
                            self.send_header("Content-Type", last_ctype)
                            self.send_header("Content-Length", str(len(last_bytes)))
                            self.end_headers()
                            self.wfile.write(last_bytes)
                            return
                        except Exception as exc:
                            wait_s = min(30.0, 3.0 * (attempt + 1))
                            print(f"[proxy] {model_id} net err (try {attempt+1}/{max_attempts}): {str(exc)[:120]}", flush=True)
                            time.sleep(wait_s)

                self.send_response(last_status)
                self.send_header("Content-Type", last_ctype)
                self.send_header("Content-Length", str(len(last_bytes)))
                self.end_headers()
                self.wfile.write(last_bytes)

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", self.port), Handler)
        t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        t.start()
        print(f"[proxy] Resilient local proxy online at {PROXY_BASE_URL} -> {CFG['upstream_base_url']}", flush=True)

    def stop(self) -> None:
        if self.httpd:
            try:
                self.httpd.shutdown()
            except Exception:
                pass


# ---------- 2. STAGE PARENT HARNESS CODE + GENERAL HARNESS^2 v2 OVERLAY ----------
def find_input_dataset(slug: str) -> Path | None:
    for cand in [
        Path(f"/kaggle/input/{slug}"),
        Path(f"/kaggle/input/datasets/{CFG['owner']}/{slug}"),
        Path(f"/kaggle/input/datasets/rizahmed83/{slug}"),
        Path(f"/kaggle/input/datasets/drmariarizwan/{slug}"),
    ]:
        if cand.is_dir():
            return cand
    for p in Path("/kaggle/input").rglob("*"):
        if p.is_dir() and p.name == slug:
            return p
    return None


def stage_parent_harness_and_overlay() -> None:
    src_harness = Path(__file__).resolve().parent.parent
    if not src_harness or not (src_harness / "serve.py").is_file():
        raise FileNotFoundError("ple-winning-harness-code (serve.py) not found under /kaggle/input")
    if HARNESS_RUNTIME_SRC.exists():
        shutil.rmtree(HARNESS_RUNTIME_SRC, ignore_errors=True)
    shutil.copytree(src_harness, HARNESS_RUNTIME_SRC, ignore=shutil.ignore_patterns(".git", "artifacts", "reports", "__pycache__"))

    # Apply parent book llm_client.py max_tokens/reasoning patch cleanly
    llm_py = HARNESS_RUNTIME_SRC / "harness" / "llm_client.py"
    if llm_py.is_file():
        lcode = llm_py.read_text(encoding="utf-8")
        old_max_tok = '            "max_tokens": min(max_tokens or cfg.max_tokens, cfg.max_tokens),'
        new_max_tok = (
            '            "max_tokens": max(2048, min(\n'
            '                min(min(max_tokens or cfg.max_tokens, cfg.max_tokens), int(os.environ.get("PLE_MAX_OUTPUT_TOKENS", "65536"))),\n'
            '                int(os.environ.get("PLE_CONTEXT_WINDOW", "1048576")) - (len(json.dumps(prepared_msgs, default=str)) // 3) - 8192,\n'
            '            )),'
        )
        if old_max_tok in lcode:
            lcode = lcode.replace(old_max_tok, new_max_tok, 1)
        old_eff = '        if self._send_reasoning_effort and eff:\n            payload["reasoning_effort"] = eff'
        new_eff = (
            '        if self._send_reasoning_effort and eff:\n'
            '            payload["reasoning_effort"] = eff\n'
            '            if "openrouter" in os.environ.get("PLE_UPSTREAM_PROVIDER", "").lower():\n'
            '                payload["reasoning"] = {"effort": eff}'
        )
        if old_eff in lcode:
            lcode = lcode.replace(old_eff, new_eff, 1)
        compile(lcode, str(llm_py), "exec")
        llm_py.write_text(lcode, encoding="utf-8")
    for rel_py in ("serve.py", "harness/engine.py", "harness/llm_client.py", "harness/overlay.py", "harness/protocol.py"):
        fp = HARNESS_RUNTIME_SRC / rel_py
        if fp.is_file():
            py_compile.compile(str(fp), doraise=True)

    # Load ple-harness2-general-v2 overlay
    src_h2 = Path(__file__).resolve().parent.parent / "harness2"
    if not src_h2:
        raise FileNotFoundError("ple-harness2-general-v2 not found under /kaggle/input")
    state_fp = src_h2 / "harness2_state.json"
    if state_fp.is_file():
        st = json.loads(state_fp.read_text(encoding="utf-8"))
        for fname, content in (st.get("components") or {}).items():
            (HARNESS2_OVERLAY_DIR / fname).write_text(str(content), encoding="utf-8")
        (HARNESS2_OVERLAY_DIR / "EXPERIENCE.md").write_text(str(st.get("experience_md", "")), encoding="utf-8")
        (HARNESS2_OVERLAY_DIR / "harness2_state.json").write_text(json.dumps(st, indent=2), encoding="utf-8")
        print(f"[h2v2] Loaded {len(st.get('components') or {})} General Harness^2 v2 components -> {HARNESS2_OVERLAY_DIR}", flush=True)
    else:
        for fp in sorted(src_h2.iterdir()):
            if fp.is_file():
                shutil.copy2(fp, HARNESS2_OVERLAY_DIR / fp.name)


class HarnessWSServerManager:
    def __init__(self):
        self.proc: subprocess.Popen[Any] | None = None
        self.log_path = Path(f"/tmp/ple_harness_ws_{CFG['id']}.log")

    def start(self) -> None:
        self.stop()
        env = os.environ.copy()
        env.update({
            "PORT": str(HARNESS_WS_PORT),
            "MODEL_API": f"openai-compatible/{CFG['primary_model']}",
            "MODEL_NAME": CFG["primary_model"],
            "MODEL_BASE_URL": PROXY_BASE_URL,
            "MODEL_API_KEY": "local-proxy-managed",
            "OPENAI_BASE_URL": PROXY_BASE_URL,
            "OPENAI_API_KEY": "local-proxy-managed",
            "PLE_UPSTREAM_PROVIDER": CFG["provider"],
            "PLE_OPENROUTER_ZDR": "0",
            "PLE_ENABLE_PROMPT_CACHE": "1",
            "PLE_REASONING_EFFORT": CFG["reasoning_effort"],
            "PLE_TMP_DIR": str(HARNESS_RUNTIME_TMP),
            "PLE_CONTEXT_WINDOW": str(CFG["context_window"]),
            "PLE_COMPACT_AT_TOKENS": str(CFG["compact_at_tokens"]),
            "PLE_MAX_OUTPUT_TOKENS": str(CFG["max_output_tokens"]),
            "PLE_HARNESS2_OVERLAY_DIR": str(HARNESS2_OVERLAY_DIR),
            "PLE_MAX_TURNS": str(CFG["max_turns"]),
            "PLE_MAX_VERIFY_RETRIES": "4",
        })
        fh = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(HARNESS_RUNTIME_SRC / "serve.py")],
            cwd=str(HARNESS_RUNTIME_SRC),
            env=env,
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 30.0
        while time.time() < deadline:
            if self.proc.poll() is not None:
                tail = self.log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
                raise RuntimeError(f"serve.py exited ({self.proc.returncode}):\n{tail}")
            try:
                with socket.create_connection((HARNESS_WS_HOST, HARNESS_WS_PORT), timeout=1.0):
                    print(f"[Harness WS] serve.py online at {HARNESS_WS_URL} | model={CFG['primary_model']} | turns={CFG['max_turns']}", flush=True)
                    return
            except OSError:
                time.sleep(0.3)
        raise TimeoutError("serve.py did not bind port within 30s")

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None


# ---------- 3. ZERO-LEAKAGE TASK STAGING & WS BRIDGE (EXACT PARENT BOOK PROTOCOL) ----------
def stage_task_zero_leakage(task_id: str) -> tuple[str, Path, Path | None]:
    cached = PLE_ENV_CACHE_DIR / task_id
    if not (cached / "instruction.md").is_file():
        tmp_dl = TMP_WORK_ROOT / f"_dl_{task_id}"
        if tmp_dl.exists():
            shutil.rmtree(tmp_dl, ignore_errors=True)
        snapshot_download(
            repo_id=SOURCE_REPO,
            repo_type="dataset",
            allow_patterns=[f"tasks/{task_id}/instruction.md", f"tasks/{task_id}/environment/**"],
            ignore_patterns=[f"tasks/{task_id}/tests/**", "**/tests/**"],
            local_dir=str(tmp_dl),
            token=HF_TOKEN,
            max_workers=2,
        )
        src = tmp_dl / "tasks" / task_id
        for tp in list(src.rglob("tests")):
            if tp.is_dir():
                shutil.rmtree(tp, ignore_errors=True)
        if cached.exists():
            shutil.rmtree(cached, ignore_errors=True)
        shutil.copytree(src, cached)
        shutil.rmtree(tmp_dl, ignore_errors=True)

    stage_root = TMP_WORK_ROOT / task_id
    if stage_root.exists():
        shutil.rmtree(stage_root, ignore_errors=True)
    stage_root.mkdir(parents=True, exist_ok=True)
    instruction = (cached / "instruction.md").read_text(encoding="utf-8", errors="replace")
    env_dir = cached / "environment"
    workspace_dir = stage_root / "workspace"
    tools_data_dir: Path | None = None
    if (env_dir / "filesystem").is_dir():
        shutil.copytree(env_dir / "filesystem", workspace_dir)
    elif (env_dir / "files").is_dir():
        shutil.copytree(env_dir / "files", workspace_dir)
        if (env_dir / "tools").is_dir():
            tools_data_dir = stage_root / "tools_data"
            shutil.copytree(env_dir / "tools", tools_data_dir)
    elif env_dir.is_dir():
        shutil.copytree(env_dir, workspace_dir)
    else:
        workspace_dir.mkdir(parents=True, exist_ok=True)
    return instruction, workspace_dir, tools_data_dir


def snapshot_workspace_files(workspace_dir: Path) -> dict[str, tuple[int, int]]:
    snap = {}
    for p in workspace_dir.rglob("*"):
        if p.is_file():
            try:
                st = p.stat()
                snap[p.relative_to(workspace_dir).as_posix()] = (st.st_size, st.st_mtime_ns)
            except OSError:
                pass
    return snap


class PLELocalWSBridge:
    def __init__(self, task_id: str, instruction: str, workspace_dir: Path, container_workdir: str, tools_data_dir: Path | None):
        self.task_id = task_id
        self.instruction = instruction
        self.workspace_dir = workspace_dir.resolve()
        self.container_workdir = container_workdir.rstrip("/") or "/app/files"
        self.tools_data_dir = tools_data_dir.resolve() if (tools_data_dir and tools_data_dir.is_dir()) else None
        self.trajectory: dict[str, Any] = {
            "task_id": task_id,
            "events": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "calls": 0},
        }

    def _resolve_path(self, req_path: str) -> Path:
        raw = (req_path or "").strip()
        if not raw or raw == self.container_workdir:
            return self.workspace_dir
        if raw.startswith(self.container_workdir + "/"):
            cand = (self.workspace_dir / raw[len(self.container_workdir) + 1 :]).resolve()
        elif raw.startswith("/filesystem/"):
            cand = (self.workspace_dir / raw[len("/filesystem/") :]).resolve()
        elif self.tools_data_dir and raw.startswith("/app/tools_data"):
            return (self.tools_data_dir / raw[len("/app/tools_data") :].lstrip("/")).resolve()
        elif raw.startswith("/tmp/"):
            cand = Path(raw).resolve()
        elif raw.startswith("/"):
            cand = (self.workspace_dir / raw.lstrip("/")).resolve()
        else:
            cand = (self.workspace_dir / raw).resolve()
        if "tests" in cand.parts and not str(cand).startswith(str(self.workspace_dir)):
            return self.workspace_dir
        return cand

    def _sanitized_env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in _SECRET_ENV_KEYS}
        env["PLE_WORKSPACE"] = str(self.workspace_dir)
        return env

    async def _handle_exec(self, req: dict[str, Any]) -> dict[str, Any]:
        rid = req.get("id")
        cmd = str(req.get("command", ""))
        cwd = self._resolve_path(str(req.get("cwd") or self.container_workdir))
        if not cwd.is_dir():
            cwd = self.workspace_dir
        timeout = min(max(5, int(req.get("timeout_sec") or 120)), 600)
        rewritten = cmd.replace(self.container_workdir, str(self.workspace_dir))
        if self.container_workdir != "/filesystem" and "/filesystem/" in rewritten:
            rewritten = rewritten.replace("/filesystem", str(self.workspace_dir))
        if self.tools_data_dir:
            rewritten = rewritten.replace("/app/tools_data", str(self.tools_data_dir))
        proc = await asyncio.create_subprocess_shell(
            rewritten,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._sanitized_env(),
        )
        timed_out = False
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            rc = int(proc.returncode or 0)
        except asyncio.TimeoutError:
            timed_out = True
            proc.kill()
            stdout_b, stderr_b = await proc.communicate()
            rc = -1
        combined = stdout_b + (b"\n[stderr]\n" + stderr_b if stderr_b else b"")
        trunc = len(combined) > MAX_OUTPUT_BYTES
        out_s = combined[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
        self.trajectory["events"].append({"type": "exec", "cmd": cmd[:180], "rc": rc, "timed_out": timed_out})
        return {"type": "result", "id": rid, "ok": True, "exit_code": rc, "output": out_s, "truncated": trunc, "timed_out": timed_out}

    def _handle_read_file(self, req: dict[str, Any]) -> dict[str, Any]:
        rid = req.get("id")
        req_p = str(req.get("path", ""))
        p = self._resolve_path(req_p)
        if not p.is_file():
            return {"type": "result", "id": rid, "ok": False, "error": f"File not found: {req_p}"}
        raw = p.read_bytes()
        trunc = len(raw) > MAX_READ_FILE_BYTES
        raw = raw[:MAX_READ_FILE_BYTES]
        return {"type": "result", "id": rid, "ok": True, "content_b64": base64.b64encode(raw).decode("ascii"), "size": len(raw), "truncated": trunc}

    def _handle_write_file(self, req: dict[str, Any]) -> dict[str, Any]:
        rid = req.get("id")
        req_p = str(req.get("path", ""))
        p = self._resolve_path(req_p)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            data = base64.b64decode(req.get("content_b64") or "") if "content_b64" in req else str(req.get("content") or "").encode("utf-8")
            p.write_bytes(data)
            return {"type": "result", "id": rid, "ok": True, "size": len(data)}
        except Exception as exc:
            return {"type": "result", "id": rid, "ok": False, "error": str(exc)}

    async def run(self) -> tuple[str, dict[str, Any]]:
        final_message = ""
        instr = self.instruction
        if self.tools_data_dir:
            instr += f"\n\n[Environment Note: Project files are in `{self.container_workdir}`. Additional enterprise tool datasets/emails/logs are readable under `/app/tools_data`.]"
        send_lock = asyncio.Lock()
        pending: set[asyncio.Task[Any]] = set()
        cancelled_sent = False
        async with websockets.connect(HARNESS_WS_URL, max_size=32 * 1024 * 1024, ping_interval=None, ping_timeout=None) as ws:
            async def _safe_send(obj: dict[str, Any]) -> None:
                async with send_lock:
                    await ws.send(json.dumps(obj, allow_nan=False))

            await _safe_send({
                "type": "task",
                "protocol": 1,
                "session": f"{self.task_id}-{int(time.time())}",
                "instruction": instr,
                "workdir": self.container_workdir,
                "limits": {"agent_timeout_sec": PER_TASK_TIMEOUT_SEC, "exec_timeout_sec": 600},
                "mcp_servers": [],
            })
            deadline = time.time() + PER_TASK_TIMEOUT_SEC
            last_prog = time.time()

            async def _dispatch(frame: dict[str, Any]) -> None:
                ft = frame.get("type", "")
                try:
                    if ft == "exec":
                        rep = await self._handle_exec(frame)
                    elif ft == "read_file":
                        rep = self._handle_read_file(frame)
                    elif ft == "write_file":
                        rep = self._handle_write_file(frame)
                    else:
                        rep = {"type": "result", "id": frame.get("id"), "ok": True, "status": 501, "headers": {}, "body_b64": "", "truncated": False}
                    await _safe_send(rep)
                except Exception as exc:
                    try:
                        await _safe_send({"type": "result", "id": frame.get("id"), "ok": False, "error": str(exc)})
                    except Exception:
                        pass

            while True:
                rem = deadline - time.time()
                if rem <= 0 and not cancelled_sent:
                    cancelled_sent = True
                    try:
                        await _safe_send({"type": "cancel", "reason": "timeout"})
                    except Exception:
                        break
                    deadline = time.time() + 10.0
                    rem = 10.0
                elif rem <= 0:
                    break
                try:
                    raw_msg = await asyncio.wait_for(ws.recv(), timeout=min(rem, 60.0))
                except asyncio.TimeoutError:
                    continue
                except websockets.exceptions.ConnectionClosed:
                    break
                msg = json.loads(raw_msg)
                mt = msg.get("type", "")
                if mt in ("exec", "read_file", "write_file", "http"):
                    t = asyncio.create_task(_dispatch(msg))
                    pending.add(t)
                    t.add_done_callback(pending.discard)
                elif mt == "usage":
                    u = self.trajectory["usage"]
                    u["input_tokens"] += int(msg.get("input_tokens") or 0)
                    u["output_tokens"] += int(msg.get("output_tokens") or 0)
                    u["cache_read_tokens"] += int(msg.get("cache_read_tokens") or 0)
                    u["calls"] += 1
                    if u["calls"] <= 2 or (time.time() - last_prog >= 45.0):
                        last_prog = time.time()
                        print(f"[WS:{self.task_id}] call#{u['calls']} in={u['input_tokens']:,} out={u['output_tokens']:,}", flush=True)
                elif mt == "log":
                    txt = str(msg.get("text") or "")[:240]
                    if any(k in txt.lower() for k in ("error", "429", "503", "verify", "phase")):
                        print(f"[WS:{self.task_id}] log: {txt}", flush=True)
                elif mt == "done":
                    final_message = str(msg.get("final_message") or msg.get("message") or "")
                    break
                elif mt == "error":
                    final_message = str(msg.get("message") or "")
                    print(f"[WS:{self.task_id}] error: {final_message[:220]}", flush=True)
                    break
            for t in list(pending):
                t.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        return final_message, self.trajectory


# ---------- 4. HF RESUME-SKIP + DELIVERABLE PACKAGING & SYNC ----------
def load_hf_completed_tasks() -> set[str]:
    if os.environ.get("PLE_FRESH_RUN", "1") == "1":
        print("[fresh] PLE_FRESH_RUN=1 -> starting fresh from task 1 (ignoring prior HF checkpoints)", flush=True)
        return set()
    done = set()
    try:
        api = HfApi(token=HF_TOKEN)
        files = set(api.list_repo_files(repo_id=HF_CKPT_REPO, repo_type="dataset"))
        ns = CFG["hf_ns"]
        for tm in PLE_TASK_CATALOG:
            tid = tm["task_id"]
            if f"{ns}/done/{tid}.json" in files and f"{ns}/artifacts/{tid}/submission.zip" in files:
                zurl = f"https://huggingface.co/datasets/{HF_CKPT_REPO}/resolve/main/{ns}/artifacts/{tid}/submission.zip"
                rz = requests.get(zurl, headers={"Authorization": f"Bearer {HF_TOKEN}"}, timeout=25)
                if rz.ok and rz.content:
                    try:
                        with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                            real_m = [n for n in zf.namelist() if is_real_deliverable_name(n)]
                        if real_m:
                            done.add(tid)
                    except Exception:
                        pass
        print(f"[resume] HF {ns}: {len(done)}/{len(PLE_TASK_CATALOG)} already complete with real submission.zip", flush=True)
    except Exception as exc:
        print(f"[resume] HF warn: {str(exc)[:160]}", flush=True)
    return done


def package_and_sync_task(tm: dict, workspace_dir: Path, pre_snap: dict, final_msg: str, traj: dict, dt: float) -> dict:
    tid = tm["task_id"]
    out_dir = OUT_ROOT / tid
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    changed: list[Path] = []
    for p in sorted(workspace_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(workspace_dir).as_posix()
        if not is_real_deliverable_name(rel):
            continue
        try:
            st = p.stat()
            prev = pre_snap.get(rel)
            if prev is None or prev != (st.st_size, st.st_mtime_ns):
                changed.append(p)
        except OSError:
            continue

    zpath = out_dir / "submission.zip"
    # Prefer agent-built output/submission.zip or submission.zip if valid & non-scaffolding
    agent_zips = [p for p in workspace_dir.rglob("submission.zip") if p.is_file() and p.stat().st_size > 0]
    used_agent_zip = False
    for az in sorted(agent_zips, key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            with zipfile.ZipFile(az) as zf:
                if zf.testzip() is None and any(is_real_deliverable_name(n) for n in zf.namelist()):
                    shutil.copy2(az, zpath)
                    used_agent_zip = True
                    break
        except Exception:
            pass

    if not used_agent_zip and changed:
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fp in changed:
                if fp.stat().st_size > 0 and fp.stat().st_size <= 50 * 1024 * 1024:
                    zf.write(fp, arcname=fp.relative_to(workspace_dir).as_posix())

    real_delivs = [p.relative_to(workspace_dir).as_posix() for p in changed[:40]]
    has_zip = zpath.is_file() and zpath.stat().st_size > 0
    rec = {
        "task": tid,
        "book_id": CFG["id"],
        "provider": CFG["provider"],
        "model": CFG["primary_model"],
        "grading_mode": tm["grading"],
        "family": tm["family"],
        "discipline": tm["discipline"],
        "status": "completed_verified" if has_zip else "no_deliverables",
        "verify_ok": has_zip,
        "zip_valid": has_zip,
        "used_agent_zip": used_agent_zip,
        "deliverables_count": len(changed),
        "deliverables": real_delivs,
        "usage": traj.get("usage", {}),
        "events_count": len(traj.get("events", [])),
        "elapsed_sec": round(dt, 1),
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }
    meta_fp = out_dir / "_done_meta.json"
    meta_fp.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    if final_msg:
        (out_dir / "_agent_summary.md").write_text(final_msg[:16000], encoding="utf-8")
    _fpairs = [(p.relative_to(workspace_dir).as_posix(), p) for p in changed if p.is_file()]
    _export_ple_task_artifacts(tid, tm.get("workdir", "/app/files"), _fpairs, final_msg, traj, rec)

    try:
        api = HfApi(token=HF_TOKEN)
        api.upload_file(
            path_or_fileobj=str(meta_fp),
            path_in_repo=f"{CFG['hf_ns']}/done/{tid}.json",
            repo_id=HF_CKPT_REPO,
            repo_type="dataset",
            commit_message=f"{CFG['id']} {tid} ok={has_zip}",
        )
        if has_zip:
            api.upload_file(
                path_or_fileobj=str(zpath),
                path_in_repo=f"{CFG['hf_ns']}/artifacts/{tid}/submission.zip",
                repo_id=HF_CKPT_REPO,
                repo_type="dataset",
                commit_message=f"{CFG['id']} {tid} submission.zip",
            )
            print(f"[hf] synced {tid} done+zip ({zpath.stat().st_size}B, {len(changed)} delivs)", flush=True)
        else:
            print(f"[hf] synced {tid} done-only (0 real deliverables)", flush=True)
    except Exception as exc:
        print(f"[hf] sync warn {tid}: {str(exc)[:160]}", flush=True)
    return rec


async def run_all_tasks() -> None:
    already_done = load_hf_completed_tasks()
    proxy = ResilientOpenAIProxy()
    proxy.start()
    stage_parent_harness_and_overlay()
    ws_server = HarnessWSServerManager()
    ws_server.start()

    results = {}
    try:
        for idx, tm in enumerate(PLE_TASK_CATALOG, start=1):
            tid = tm["task_id"]
            if tid in already_done:
                print(f"[skip {idx}/{len(PLE_TASK_CATALOG)}] {tid} already on HF with real submission.zip", flush=True)
                continue
            if (time.time() - START_TS) >= CFG["soft_cutoff_sec"]:
                print(f"[cutoff] Soft cutoff hit at task {idx}/{len(PLE_TASK_CATALOG)}", flush=True)
                break
            t0 = time.time()
            print(f"\n[START {idx}/{len(PLE_TASK_CATALOG)}] {tid} ({tm['family']}/{tm['discipline']}, {tm['grading']})", flush=True)
            try:
                instruction, workspace_dir, tools_data_dir = stage_task_zero_leakage(tid)
                req_path = (
                    "output/submission.zip (inside the task workspace directory)"
                    if tm["family"] == "A"
                    else ("output/solution.py" if "mep-routing" in tid else "submission/model.ifc")
                    if tm["family"] == "B"
                    else "the exact output path/filename requested in the instructions above"
                )
                instruction_aug = (
                    instruction
                    + "\n\n[MANDATORY DELIVERABLE PATH & EFFICIENCY CHECKLIST]\n"
                    + f"1. Exact required deliverable path: `{req_path}` (relative to your task working directory; create parent folders with `mkdir -p`).\n"
                    + "2. Batch your initial file inspection in ONE Python script on Turn 1; save an early feasible deliverable well before timeout and verify it exists & is non-empty before finishing.\n"
                )
                pre_snap = snapshot_workspace_files(workspace_dir)
                bridge = PLELocalWSBridge(tid, instruction_aug, workspace_dir, tm["workdir"], tools_data_dir)
                final_msg, traj = await bridge.run()
                rec = package_and_sync_task(tm, workspace_dir, pre_snap, final_msg, traj, time.time() - t0)
                results[tid] = rec
                print(
                    f"[DONE {idx}/{len(PLE_TASK_CATALOG)}] {tid} ok={rec['verify_ok']} delivs={rec['deliverables_count']} "
                    f"calls={rec['usage'].get('calls', 0)} dt={rec['elapsed_sec']}s",
                    flush=True,
                )
            except Exception as exc:
                print(f"[ERROR] {tid}: {str(exc)[:220]}", flush=True)
                traceback.print_exc()
            finally:
                shutil.rmtree(TMP_WORK_ROOT / tid, ignore_errors=True)
    finally:
        ws_server.stop()
        proxy.stop()

    summary_fp = OUT_ROOT / "run_summary.json"
    summary_obj = {
        "book_id": CFG["id"],
        "provider": CFG["provider"],
        "model": CFG["primary_model"],
        "completed_new": len(results),
        "resumed": len(already_done),
        "total_completed": len(already_done) + sum(1 for r in results.values() if r.get("verify_ok")),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }
    summary_fp.write_text(json.dumps(summary_obj, indent=2), encoding="utf-8")
    if KAGGLE_TOKEN:
        try:
            raw = summary_fp.read_bytes()
            hdrs = {"Authorization": f"Bearer {KAGGLE_TOKEN}"}
            r1 = requests.post(
                "https://www.kaggle.com/api/v1/blobs/upload",
                headers={**hdrs, "Content-Type": "application/json"},
                json={"type": "DATASET", "name": "run_summary.json", "contentLength": len(raw), "lastModifiedEpochSeconds": int(time.time())},
                timeout=30,
            )
            if r1.ok:
                j1 = r1.json()
                requests.put(j1["createUrl"], data=raw, timeout=60)
                requests.post(
                    f"https://www.kaggle.com/api/v1/datasets/create/version/{CFG['owner']}/{CFG['ckpt_slug']}",
                    headers={**hdrs, "Content-Type": "application/json"},
                    json={"versionNotes": f"{CFG['id']} {summary_obj['total_completed']}/{len(PLE_TASK_CATALOG)}", "files": [{"token": j1["token"]}], "deleteOldVersions": False},
                    timeout=60,
                )
        except Exception:
            pass
    print(f"[ALL_DONE] {CFG['id']} resumed={len(already_done)} new={len(results)} total={len(already_done) + len(results)}/{len(PLE_TASK_CATALOG)}", flush=True)


def _run_coro(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as _pool:
        return _pool.submit(asyncio.run, coro).result()



# --- Official google-research/ple unpacked artifacts/ exporter ---
_PLE_ART_MAX_FILE = 95 * 1024 * 1024
_PLE_ART_MAX_TASK = 256 * 1024 * 1024
_PLE_ART_MAX_TASK_FILES = 2000
_PLE_ART_MAX_TOTAL = 512 * 1024 * 1024
_PLE_ART_MAX_TOTAL_FILES = 10000

def _export_ple_task_artifacts(tid, workdir, file_pairs, final_msg, traj_obj, meta_obj):
    import pathlib as _pl, shutil as _sh, json as _js
    art_root = _pl.Path(os.environ.get("PLE_ARTIFACTS_DIR", str(_pl.Path(__file__).resolve().parent.parent / "artifacts")))
    art_root.mkdir(parents=True, exist_ok=True)
    # Count existing total bytes/files excluding this task & manifest
    total_b = 0
    total_f = 0
    for _p in art_root.rglob("*"):
        if _p.is_file() and not _p.is_symlink() and _p.name not in ("manifest.json", ".gitignore", ".gitattributes"):
            if _p.parts and tid not in _p.parts:
                try:
                    total_b += _p.stat().st_size
                    total_f += 1
                except OSError:
                    pass
    tdir = art_root / tid
    if tdir.exists():
        _sh.rmtree(tdir, ignore_errors=True)
    fdir = tdir / "files"
    fdir.mkdir(parents=True, exist_ok=True)
    wd_prefix = str(workdir or "/app/files").strip().strip("/")
    if not wd_prefix:
        wd_prefix = "app/files"
    task_b = 0
    task_f = 0
    skipped = []
    exported = []
    for rel, src_path in sorted(file_pairs):
        sp = _pl.Path(src_path)
        if not sp.is_file() or sp.is_symlink():
            continue
        sz = sp.stat().st_size
        if sz > _PLE_ART_MAX_FILE:
            skipped.append({"rel": rel, "reason": "exceeds_95MiB", "bytes": sz})
            continue
        if task_b + sz > _PLE_ART_MAX_TASK or task_f + 1 > _PLE_ART_MAX_TASK_FILES:
            skipped.append({"rel": rel, "reason": "exceeds_task_limit", "bytes": sz})
            continue
        if total_b + task_b + sz > _PLE_ART_MAX_TOTAL or total_f + task_f + 1 > _PLE_ART_MAX_TOTAL_FILES:
            skipped.append({"rel": rel, "reason": "exceeds_total_512MiB_limit", "bytes": sz})
            continue
        clean_rel = str(rel).replace("\\", "/").lstrip("/")
        if ".." in _pl.Path(clean_rel).parts:
            continue
        dest = fdir / wd_prefix / clean_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        _sh.copy2(sp, dest)
        task_b += sz
        task_f += 1
        exported.append(f"{wd_prefix}/{clean_rel}")
    (tdir / "final_message.md").write_text(str(final_msg or "").strip() + "\n", encoding="utf-8")
    (tdir / "trajectory.json").write_text(_js.dumps(traj_obj or {}, indent=2), encoding="utf-8")
    mf = art_root / "manifest.json"
    try:
        mdata = _js.loads(mf.read_text(encoding="utf-8")) if mf.is_file() else {}
    except Exception:
        mdata = {}
    if not isinstance(mdata.get("tasks"), dict):
        mdata["tasks"] = {}
    mdata["schema"] = "ple-dev-artifacts-manifest/v1"
    mdata["book_id"] = CFG.get("id")
    mdata["model"] = CFG.get("primary_model") or CFG.get("backing_model")
    mdata["hf_ns"] = CFG.get("hf_ns")
    mdata["fresh_run"] = os.environ.get("PLE_FRESH_RUN", "1") == "1"
    mdata["tasks"][tid] = {
        "ok": bool(meta_obj.get("verify_ok")),
        "exported_files": task_f,
        "exported_bytes": task_b,
        "skipped": skipped[:20],
        "deliverables": exported[:40],
        "workdir": f"/{wd_prefix}",
    }
    mdata["total_files_est"] = sum(int(v.get("exported_files", 0)) for v in mdata["tasks"].values())
    mdata["total_bytes_est"] = sum(int(v.get("exported_bytes", 0)) for v in mdata["tasks"].values())
    mf.write_text(_js.dumps(mdata, indent=2), encoding="utf-8")
    print(f"[artifacts] exported {tid}: {task_f} files ({task_b}B), skipped={len(skipped)} -> {tdir}", flush=True)

if __name__ == "__main__":
    _run_coro(run_all_tasks())
