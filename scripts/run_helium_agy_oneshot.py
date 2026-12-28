#!/usr/bin/env python3
"""
PLE H2v2 Per-Question One-Shot Autonomous AGY Runner (h2v2-agy-helium / gemini-helium)
- Strictly private & zero contamination (ZERO tests/ mounted or downloaded).
- Per question: creates a fresh Antigravity sandbox, pushes THAT single task's files + ALL
  ple-harness2-general-v2 components (c1..c8, c6_scripts.py) ONCE (auto-chunked <=18 MB if a
  single task is unusually large), and executes ONE autonomous call (max tokens, NO questions,
  NO multi-turn repair loops).
- Downloads & verifies real deliverables immediately after each task finishes and syncs
  done/<tid>.json + artifacts/<tid>/submission.zip to private HF
  (`binterizwan678/ple-harness-checkpoints` under `h2v2_5model_runs/agy-helium__h2v2-oneshot`).
- Strictly pinned to individual Gemini key fp=["5a16a4"] (avoids ["96fb02","fbb09a","549c14"]).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import tarfile
import time
import traceback
import zipfile
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from huggingface_hub import HfApi, snapshot_download

CFG = json.loads("{\"id\":\"h2v2-agy-helium\",\"owner\":\"drmariarizwan\",\"kernel_slug\":\"ple-h2v2-agy-helium-oneshot\",\"ckpt_slug\":\"ple-h2v2-agy-helium-oneshot-ckpts\",\"ckpt_title\":\"PLE H2v2 AGY Helium OneShot Ckpts\",\"ckpt_full\":\"drmariarizwan/ple-h2v2-agy-helium-oneshot-ckpts\",\"hf_ns\":\"h2v2_5model_runs/agy-helium__h2v2-oneshot\",\"agent_id\":\"antigravity-preview-09-2026\",\"backing_model\":\"gemini-helium\",\"pinned_key_fps\":[\"5a16a4\"],\"avoid_key_fps\":[\"96fb02\",\"fbb09a\",\"549c14\"],\"soft_cutoff_sec\":29880,\"source_repo\":\"google/physical-engineerings-last-exam\",\"hf_ckpt_repo\":\"binterizwan678/ple-harness-checkpoints\"}")
CFG["hf_ns"] = "phase1_docker_fresh/agy-helium__h2v2-oneshot"

TASKS = json.loads("[{\"code\":\"eor-review-corrections\",\"title\":\"Issue an engineer-of-record review's corrections to two bid packages\",\"discipline\":\"Structural\",\"gradingMode\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"eor_corrections_report.md\"]},{\"code\":\"wind-diaphragm-shear\",\"title\":\"Roof diaphragm shears and shear-wall loads for wind\",\"discipline\":\"Structural\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"wind_diaphragm_calc.py\"]},{\"code\":\"seismic-diaphragm-shear\",\"title\":\"Seismic diaphragm shears and shear-wall loads\",\"discipline\":\"Structural\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"seismic_diaphragm_calc.py\"]},{\"code\":\"roof-deck-design\",\"title\":\"Roof deck design for gravity and lateral loads\",\"discipline\":\"Structural\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"roof_deck_calc.py\"]},{\"code\":\"foundation-strategy\",\"title\":\"Spread footings or aggregate piers for six data-campus building pads\",\"discipline\":\"Civil\",\"gradingMode\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"foundation_strategy_memo.md\"]},{\"code\":\"landscape-sheet-revision\",\"title\":\"Street-tree revision worked into a landscape resubmittal\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"C\",\"workdir\":\"/app/files\",\"deliverables\":[\"resubmittal_package.md\",\"landscape_revisions.csv\"]},{\"code\":\"data-center-site-model\",\"title\":\"Feasible data-center site design as an IFC model\",\"discipline\":\"Civil\",\"gradingMode\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"site_model.ifc\"]},{\"code\":\"engineers-estimate-check\",\"title\":\"Engineer's estimate checked before a bond conversation\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"estimate_audit_memo.md\",\"estimate_reconciliation.csv\"]},{\"code\":\"footing-settlement-verification\",\"title\":\"Settlement verification of a building block's spread footings on clay\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"settlement_verification.md\",\"settlement_calc.py\"]},{\"code\":\"frame-extension-method\",\"title\":\"Method package for a frame extension over an occupied floor\",\"discipline\":\"Civil\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"constructability_method.md\"]},{\"code\":\"fill-compaction-acceptance\",\"title\":\"Acceptance of slab-on-grade fill compaction testing\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"compaction_acceptance_memo.md\",\"compaction_summary.csv\"]},{\"code\":\"shoring-design-verification\",\"title\":\"Verification of a revised shoring design ahead of an excavation\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"shoring_verification_memo.md\",\"shoring_check.py\"]},{\"code\":\"emergency-spillway-check\",\"title\":\"Emergency spillway check behind a plan-check comment\",\"discipline\":\"Civil\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"spillway_check_memo.md\",\"spillway_hydraulics.py\"]},{\"code\":\"solar-supplemental-review\",\"title\":\"Supplemental interconnection review memo for a solar project\",\"discipline\":\"Electrical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"supplemental_review_memo.md\",\"screening_results.csv\"]},{\"code\":\"solar-witness-test-package\",\"title\":\"Witness-test scope and schedule for municipal solar arrays\",\"discipline\":\"Electrical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"witness_test_package.md\",\"witness_schedule.csv\"]},{\"code\":\"mv-conveyance-study\",\"title\":\"Conveyance study for a 13.8 kV site distribution\",\"discipline\":\"Electrical\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"mv_conveyance_calc.py\"]},{\"code\":\"data-hall-device-takeoff\",\"title\":\"Device takeoff and priced bill of materials for a data hall\",\"discipline\":\"Electrical\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"device_takeoff_bom.csv\"]},{\"code\":\"division-26-specifications\",\"title\":\"Division 26 project specifications for an Army facility\",\"discipline\":\"Electrical\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"division_26_specs.md\"]},{\"code\":\"pre-application-capacity-response\",\"title\":\"Response to a pre-application request for feeder capacity\",\"discipline\":\"Electrical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"pre_application_response.md\",\"feeder_capacity_calc.py\"]},{\"code\":\"permission-to-operate-memo\",\"title\":\"Permission-to-operate memo for an office complex's PV system\",\"discipline\":\"Electrical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"pto_memo.md\",\"pto_checklist.json\"]},{\"code\":\"backfeed-energization-reply\",\"title\":\"Reply on a community solar site's backfeed energization date\",\"discipline\":\"Electrical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"backfeed_reply_memo.md\",\"energization_audit.json\"]},{\"code\":\"lv-cable-sizing\",\"title\":\"Low-voltage wire schedule with voltage drop and duct-bank ampacity\",\"discipline\":\"Electrical\",\"gradingMode\":\"checks-judge\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"lv_cable_sizing.py\"]},{\"code\":\"data-hall-mep-routing\",\"title\":\"Clash-free MEP routing through a data hall\",\"discipline\":\"Mechanical\",\"gradingMode\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"hall_mep_routing.ifc\"]},{\"code\":\"fire-test-validation-memo\",\"title\":\"Validation memo for a fire-resistance simulation against its test\",\"discipline\":\"Mechanical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"fire_test_validation_memo.md\",\"validation_calc.py\"]},{\"code\":\"data-hall-mep-routing-offset\",\"title\":\"Clash-free MEP routing through a data hall on an offset structural grid\",\"discipline\":\"Mechanical\",\"gradingMode\":\"checks\",\"family\":\"B\",\"workdir\":\"/app/files\",\"deliverables\":[\"solution.py\",\"hall_offset_routing.ifc\"]},{\"code\":\"fire-solve-convergence\",\"title\":\"Disposition of a non-converging fire-simulation solve\",\"discipline\":\"Mechanical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"convergence_disposition.md\",\"residual_analysis.py\"]},{\"code\":\"les-mesh-resolution\",\"title\":\"Mesh-resolution basis for an LES fire case\",\"discipline\":\"Mechanical\",\"gradingMode\":\"rubric\",\"family\":\"D\",\"workdir\":\"/app/files\",\"deliverables\":[\"les_mesh_basis_memo.md\",\"mesh_resolution_calc.py\"]},{\"code\":\"heat-rejection-life-cycle-cost\",\"title\":\"Life-cycle cost of a condenser-water heat rejection replacement\",\"discipline\":\"Mechanical\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"lcc_analysis.py\"]},{\"code\":\"cooling-water-flush-plan\",\"title\":\"Flushing and passivation of a data hall's process cooling water\",\"discipline\":\"Mechanical\",\"gradingMode\":\"checks\",\"family\":\"A\",\"workdir\":\"/filesystem\",\"deliverables\":[\"submission.zip\",\"pcw_flush_mop.md\"]}]")

API_BASE_URL = "https://generativelanguage.googleapis.com"
SOURCE_REPO = CFG["source_repo"]
HF_CKPT_REPO = CFG["hf_ckpt_repo"]
START_TS = time.time()
MAX_BUNDLE_BYTES = 18 * 1024 * 1024

WORK_ROOT = pathlib.Path(f"/tmp/ple_h2v2_perq_{CFG['id']}")
OUT_ROOT = pathlib.Path(os.environ.get("PLE_OUT_ROOT", "/tmp/h2v2-agy-helium"))
WORK_ROOT.mkdir(parents=True, exist_ok=True)
OUT_ROOT.mkdir(parents=True, exist_ok=True)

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


class SandboxExpiredError(RuntimeError):
    pass


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_real_deliverable_name(rel: str) -> bool:
    norm = str(rel).replace("\\", "/").lstrip("/")
    if not norm or norm.endswith("/"):
        return False
    parts = norm.split("/")
    if any(p in (".agents", "__pycache__", ".git", ".venv", "node_modules", "tests") for p in parts):
        return False
    if parts[-1] in SYNTHETIC_NAMES:
        return False
    if norm.startswith("_work/") or norm.startswith("harness2/"):
        return False
    return True


def load_private_env() -> dict:
    _merged = dict(os.environ)
    _ef = pathlib.Path("/tmp/.ple_env_json")
    if _ef.is_file():
        _merged.update(json.loads(_ef.read_text(encoding="utf-8")))
    if _merged.get("HF_TOKEN"):
        return _merged
    candidates = [
        pathlib.Path("/kaggle/input/ple-private-env/env.json"),
        pathlib.Path(f"/kaggle/input/datasets/{CFG['owner']}/ple-private-env/env.json"),
        pathlib.Path("/kaggle/input/datasets/rizahmed83/ple-private-env/env.json"),
        pathlib.Path("/kaggle/input/datasets/drmariarizwan/ple-private-env/env.json"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    root = pathlib.Path("/kaggle/input")
    if root.is_dir():
        for p in root.rglob("env.json"):
            if "ple-private-env" in str(p):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        return data
                except Exception:
                    pass
    return {}


def collect_pinned_gemini_key(secrets: dict) -> tuple[str, str]:
    seen = set()
    found = []
    for k, v in secrets.items():
        if not isinstance(v, str):
            continue
        for piece in v.replace(",", " ").split():
            val = piece.strip()
            if len(val) >= 20 and val.startswith("AIza") and val not in seen:
                seen.add(val)
                found.append((k, val, sha256_str(val)[:6]))
    for env_k in ("GEMINI_API_KEY", "KAGGLE_GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(env_k) or "").strip()
        if len(val) >= 20 and val.startswith("AIza") and val not in seen:
            seen.add(val)
            found.append((f"env:{env_k}", val, sha256_str(val)[:6]))

    pinned = set(CFG["pinned_key_fps"])
    avoid = set(CFG["avoid_key_fps"])
    for lbl, val, fp in found:
        if fp in pinned:
            print(f"[keys] Strictly pinned individual key fp={fp} (source={lbl})", flush=True)
            return val, fp
    for lbl, val, fp in found:
        if fp not in avoid:
            print(f"[keys] Non-conflicting fallback key fp={fp} (source={lbl})", flush=True)
            return val, fp
    raise RuntimeError(f"Pinned Gemini key fp={CFG['pinned_key_fps']} not found! Available fps={[x[2] for x in found]}")


def load_h2v2_overlay_files() -> dict[str, str]:
    _local_h2 = pathlib.Path(__file__).resolve().parent.parent / "harness2"
    if (_local_h2 / "harness2_state.json").is_file():
        _st = json.loads((_local_h2 / "harness2_state.json").read_text(encoding="utf-8"))
        _files = {str(k): str(v) for k, v in (_st.get("components") or {}).items()}
        if _st.get("experience_md"):
            _files["EXPERIENCE.md"] = str(_st["experience_md"])
        for _fp in sorted(_local_h2.iterdir()):
            if _fp.is_file() and _fp.stat().st_size < 250_000 and _fp.name not in _files:
                _files[_fp.name] = _fp.read_text(encoding="utf-8", errors="replace")
        print(f"[h2v2] Loaded {len(_files)} local Harness^2 v2 files from {_local_h2}", flush=True)
        return _files
    roots = [
        pathlib.Path("/kaggle/input/ple-harness2-general-v2"),
        pathlib.Path(f"/kaggle/input/datasets/{CFG['owner']}/ple-harness2-general-v2"),
        pathlib.Path("/kaggle/input/datasets/rizahmed83/ple-harness2-general-v2"),
        pathlib.Path("/kaggle/input/datasets/drmariarizwan/ple-harness2-general-v2"),
    ]
    src_dir = next((r for r in roots if r.is_dir()), None)
    if not src_dir:
        for p in pathlib.Path("/kaggle/input").rglob("harness2_state.json"):
            if "ple-harness2-general-v2" in str(p):
                src_dir = p.parent
                break
    files: dict[str, str] = {}
    if src_dir:
        state_fp = src_dir / "harness2_state.json"
        if state_fp.is_file():
            try:
                st = json.loads(state_fp.read_text(encoding="utf-8"))
                for fname, content in (st.get("components") or {}).items():
                    files[str(fname)] = str(content)
                if st.get("experience_md"):
                    files["EXPERIENCE.md"] = str(st["experience_md"])
            except Exception:
                pass
        for fp in sorted(src_dir.iterdir()):
            if fp.is_file() and fp.stat().st_size < 250_000 and fp.name not in files:
                files[fp.name] = fp.read_text(encoding="utf-8", errors="replace")
        print(f"[h2v2] Loaded {len(files)} Harness^2 v2 files from {src_dir}: {sorted(files.keys())}", flush=True)
    else:
        print("[h2v2] WARN: ple-harness2-general-v2 mount not found; proceeding with embedded PE protocol.", flush=True)
    return files


SECRETS = load_private_env()
HF_TOKEN = (SECRETS.get("HF_TOKEN") or os.environ.get("HF_TOKEN") or "").strip()
KAGGLE_TOKEN = (
    (SECRETS.get("KAGGLE_API_TOKEN_ACC2") if CFG["owner"] == "drmariarizwan" else None)
    or SECRETS.get("KAGGLE_API_TOKEN")
    or ""
).strip()
API_KEY, KEY_FP = collect_pinned_gemini_key(SECRETS)
H2V2_FILES = load_h2v2_overlay_files()

assert HF_TOKEN, "Missing HF_TOKEN"
print(
    f"[init] id={CFG['id']} mode=per_question_oneshot owner={CFG['owner']} agent={CFG['agent_id']} "
    f"model={CFG['backing_model']} key_fp={KEY_FP} hf_repo={HF_CKPT_REPO} hf_ns={CFG['hf_ns']} tasks={len(TASKS)}",
    flush=True,
)


def load_hf_completed_tasks() -> set[str]:
    if os.environ.get("PLE_FRESH_RUN", "1") == "1":
        print("[fresh] PLE_FRESH_RUN=1 -> starting fresh from task 1 (ignoring prior HF checkpoints)", flush=True)
        return set()
    done = set()
    scaffolding_only: list[str] = []
    try:
        api = HfApi(token=HF_TOKEN)
        files = set(api.list_repo_files(repo_id=HF_CKPT_REPO, repo_type="dataset"))
        ns = CFG["hf_ns"]
        for tspec in TASKS:
            tid = tspec["code"]
            done_path = f"{ns}/done/{tid}.json"
            zip_path = f"{ns}/artifacts/{tid}/submission.zip"
            if done_path in files and zip_path in files:
                try:
                    zurl = f"https://huggingface.co/datasets/{HF_CKPT_REPO}/resolve/main/{zip_path}"
                    rz = requests.get(zurl, headers={"Authorization": f"Bearer {HF_TOKEN}"}, timeout=25)
                    if rz.ok and rz.content:
                        with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                            real_members = [n for n in zf.namelist() if is_real_deliverable_name(n)]
                        if not real_members:
                            scaffolding_only.append(tid)
                            continue
                        done.add(tid)
                except Exception:
                    continue
        print(
            f"[resume] HF {HF_CKPT_REPO}/{ns}: {len(done)}/{len(TASKS)} complete with real submission.zip; "
            f"scaffolding_rejected={scaffolding_only}",
            flush=True,
        )
    except Exception as exc:
        print(f"[resume] HF check warn: {str(exc)[:180]}", flush=True)
    return done


def download_single_task_env(tid: str, cache_dir: pathlib.Path) -> tuple[str, pathlib.Path, pathlib.Path | None]:
    """Download ONLY instruction.md + environment/** (ZERO tests/**) for one single task."""
    t_cache = cache_dir / "tasks" / tid
    if not (t_cache / "instruction.md").is_file():
        print(f"[data] Downloading {tid} (contamination-free, ZERO tests/**)...", flush=True)
        snapshot_download(
            repo_id=SOURCE_REPO,
            repo_type="dataset",
            allow_patterns=[f"tasks/{tid}/instruction.md", f"tasks/{tid}/environment/**"],
            ignore_patterns=[f"tasks/{tid}/tests/**", "**/tests/**"],
            local_dir=str(cache_dir),
            token=HF_TOKEN,
            max_workers=2,
        )
    # Hard defensive strip of any tests directory
    for p in list(t_cache.rglob("tests")):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
    instr = (t_cache / "instruction.md").read_text(encoding="utf-8", errors="replace")
    env_dir = t_cache / "environment"
    if (env_dir / "filesystem").is_dir():
        ws_dir = env_dir / "filesystem"
    elif (env_dir / "files").is_dir():
        ws_dir = env_dir / "files"
    elif env_dir.is_dir():
        ws_dir = env_dir
    else:
        ws_dir = t_cache
    tools_dir = (env_dir / "tools") if (env_dir / "tools").is_dir() else None
    return instr, ws_dir, tools_dir


def stage_single_task_entries(
    tid: str, ws_dir: pathlib.Path, tools_dir: pathlib.Path | None
) -> tuple[list[tuple[str, bytes]], dict[str, str]]:
    """Collect (arcname, bytes) for 1 task + harness2 overlay, plus initial_hashes of workspace files."""
    entries: list[tuple[str, bytes]] = []
    initial_hashes: dict[str, str] = {}

    for fname, content in sorted(H2V2_FILES.items()):
        arc = f"harness2/{fname}"
        raw = content.encode("utf-8")
        entries.append((arc, raw))
        initial_hashes[arc] = sha256_bytes(raw)

    if ws_dir.is_dir():
        for fp in sorted(ws_dir.rglob("*")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(ws_dir)
            if any(part in ("tests", "__pycache__", ".git", ".venv", "node_modules") for part in rel.parts):
                continue
            sz = fp.stat().st_size
            if sz > 35 * 1024 * 1024:
                print(f"[stage] skip huge input >35MB: {rel.as_posix()} ({sz/1e6:.1f} MB)", flush=True)
                continue
            arc = rel.as_posix()
            raw = fp.read_bytes()
            entries.append((arc, raw))
            initial_hashes[arc] = sha256_bytes(raw)

    if tools_dir and tools_dir.is_dir():
        for fp in sorted(tools_dir.rglob("*")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(tools_dir)
            if any(part in ("tests", "__pycache__", ".git") for part in rel.parts):
                continue
            sz = fp.stat().st_size
            if sz > 20 * 1024 * 1024:
                continue
            arc = f"tools_data/{rel.as_posix()}"
            raw = fp.read_bytes()
            entries.append((arc, raw))
            initial_hashes[arc] = sha256_bytes(raw)

    return entries, initial_hashes


def create_agy_sandbox() -> str:
    r = requests.post(
        f"{API_BASE_URL}/v1beta/environments",
        headers={"x-goog-api-key": API_KEY, "Content-Type": "application/json"},
        json={},
        timeout=60,
    )
    if not r.ok:
        raise RuntimeError(f"CreateEnvironment HTTP {r.status_code}: {r.text[:240]}")
    env_id = str((r.json() or {}).get("id") or "").strip()
    if not env_id:
        raise RuntimeError("CreateEnvironment returned no id")
    return env_id


def delete_agy_sandbox(env_id: str) -> None:
    try:
        requests.delete(
            f"{API_BASE_URL}/v1beta/environments/{env_id}",
            headers={"x-goog-api-key": API_KEY},
            timeout=30,
        )
    except Exception:
        pass


def _upload_single_tarball(env_id: str, tgz_bytes: bytes, label: str) -> None:
    sz = len(tgz_bytes)
    sr = requests.put(
        f"{API_BASE_URL}/upload/v1beta/environments/{env_id}/files/workspace/",
        params={"extract": "true", "overwrite": "true"},
        headers={
            "x-goog-api-key": API_KEY,
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(sz),
            "X-Goog-Upload-Header-Content-Type": "application/gzip",
            "Accept": "*/*",
        },
        timeout=90,
    )
    if not sr.ok:
        raise RuntimeError(f"Upload start ({label}) HTTP {sr.status_code}: {sr.text[:240]}")
    up_url = sr.headers.get("X-Goog-Upload-URL") or sr.headers.get("x-goog-upload-url")
    if not up_url:
        raise RuntimeError(f"Upload start ({label}) missing X-Goog-Upload-URL")
    chunk = 8 * 1024 * 1024
    off = 0
    while off < sz or (sz == 0 and off == 0):
        end = min(off + chunk, sz)
        is_fin = end >= sz
        ur = requests.post(
            up_url,
            headers={
                "X-Goog-Upload-Command": "upload, finalize" if is_fin else "upload",
                "X-Goog-Upload-Offset": str(off),
                "Content-Type": "application/gzip",
            },
            data=tgz_bytes[off:end],
            timeout=240,
        )
        if not ur.ok:
            raise RuntimeError(f"Upload chunk ({label}) HTTP {ur.status_code}: {ur.text[:240]}")
        off = end
        if is_fin:
            break


def upload_task_entries(env_id: str, tid: str, entries: list[tuple[str, bytes]]) -> int:
    """Pack and upload a single task's files (+ harness2/) into env_id, auto-splitting <=18 MB chunks if needed."""
    batches: list[list[tuple[str, bytes]]] = []
    cur: list[tuple[str, bytes]] = []
    cur_raw = 0
    for arc, raw in entries:
        if cur and (cur_raw + len(raw)) > MAX_BUNDLE_BYTES:
            batches.append(cur)
            cur = []
            cur_raw = 0
        cur.append((arc, raw))
        cur_raw += len(raw)
    if cur:
        batches.append(cur)

    total_bytes = 0
    for bidx, batch in enumerate(batches, start=1):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=5) as tf:
            for arc, raw in batch:
                ti = tarfile.TarInfo(name=arc)
                ti.size = len(raw)
                tf.addfile(ti, io.BytesIO(raw))
        tgz = buf.getvalue()
        total_bytes += len(tgz)
        lbl = f"{tid} part {bidx}/{len(batches)}"
        print(f"[upload] {lbl}: {len(batch)} file(s), {len(tgz)/1024:.1f} KB -> env={env_id}", flush=True)
        _upload_single_tarball(env_id, tgz, lbl)
    return total_bytes


def build_single_task_oneshot_prompt(tspec: dict, instruction: str, has_tools: bool) -> str:
    tid = tspec["code"]
    c1 = H2V2_FILES.get("c1_system_prompt.md", "")
    c2 = H2V2_FILES.get("c2_guardrails.md", "")
    c3 = H2V2_FILES.get("c3_memory.md", "")
    c4 = H2V2_FILES.get("c4_skills.md", "")
    c5 = H2V2_FILES.get("c5_tool_guidance.md", "")
    expected = ", ".join(tspec.get("deliverables") or []) or "all deliverables requested in the instruction"
    req_zip_note = (
        "Build a CRC-clean `output/submission.zip` (and keep a copy at `submission.zip` in `/workspace/`) "
        "containing all required deliverables at their exact requested relative paths."
        if tspec["family"] == "A"
        else ("Save your primary deliverable at `output/solution.py` (and any IFC/outputs requested)." if "mep-routing" in tid else "Save your primary deliverable at `submission/model.ifc` (and any scripts/outputs requested).")
        if tspec["family"] == "B"
        else "Save every required deliverable at its exact requested relative path inside `/workspace/`."
    )
    tools_note = (
        "Additional task tool datasets/emails/logs are staged in `/workspace/tools_data/`."
        if has_tools
        else "All task input files are staged directly inside `/workspace/`."
    )
    return f"""You are a Licensed Professional Engineer (PE) solving ONE engineering task (**`{tid}`**) autonomously under **PLE General Harness^2 v2** inside this Antigravity sandbox.

{tools_note}
The full Harness^2 v2 protocol & self-audit script toolkit are staged in `/workspace/harness2/` (including `/workspace/harness2/c6_scripts.py`).

OPERATING RULES (FULL AUTONOMY — ONE-SHOT — ZERO QUESTIONS — MAX ENGINEERING RIGOR):
1. **DO NOT ASK ANY QUESTIONS. DO NOT WAIT FOR CONFIRMATION.** Complete the entire engineering task end-to-end in this single autonomous turn.
2. **READ FULL CONTEXT FIRST**: Run a batched Python script to inventory & inspect ALL files in `/workspace/` (and `/workspace/tools_data/` if present). Redirect long listings/tables to scratch files and paginate — NEVER guess from truncated output.
3. **FOLLOW GENERAL HARNESS^2 v2**: Check revision dates, conflicting tables vs narratives, and prerequisites BEFORE calculating; explicitly HOLD/WITHHOLD and propagate holds when controlling inputs conflict or prerequisites are unmet.
4. **FIRST-PRINCIPLES VERIFICATION**: Run Python calculations, independent cross-checks, and programmatic self-audits (including `/workspace/harness2/c6_scripts.py` where applicable: zero Excel formula errors, zero 3D IFC hard clashes, valid IFC4 schema, exact-terminology registers without abbreviations, clean PDF/DOCX layout).
5. **REQUIRED DELIVERABLES**: {expected}
   - {req_zip_note}
   - Do NOT put scratch logs, `TOOL_CATALOG_ON_DEMAND.md`, or `_resource_guard.py` into `submission.zip`.
   - Finish cleanly well before the 60-minute sandbox lifetime with all deliverables verified on disk.

=== TASK INSTRUCTION (`{tid}`) ===
{instruction}

=== HARNESS^2 v2 SYSTEM PROTOCOL (c1_system_prompt.md) ===
{c1}

=== HARNESS^2 v2 GUARDRAILS (c2_guardrails.md) ===
{c2}

=== HARNESS^2 v2 MEMORY & TOOL DISCIPLINE (c3 + c5) ===
{c3}
{c5}

=== HARNESS^2 v2 DISCIPLINE PLAYBOOKS (c4_skills.md) ===
{c4}

Execute immediately and autonomously until all verified deliverables for `{tid}` are saved in `/workspace/`.
"""


def poll_interaction(interaction_id: str, tid: str, max_wait_sec: float = 900.0) -> dict | None:
    if not interaction_id:
        return None
    t_start = time.monotonic()
    print(f"[agy] polling {interaction_id} after SSE drop for {tid}...", flush=True)
    while (time.monotonic() - t_start) < max_wait_sec:
        try:
            r = requests.get(
                f"{API_BASE_URL}/v1beta/interactions/{interaction_id}",
                headers={"x-goog-api-key": API_KEY},
                timeout=30,
            )
        except Exception:
            time.sleep(10.0)
            continue
        if r.status_code == 404:
            raise SandboxExpiredError(f"Interaction/sandbox expired (HTTP 404) while polling {interaction_id}")
        if not r.ok:
            time.sleep(10.0)
            continue
        data = r.json() or {}
        st = str(data.get("status") or "").lower()
        if st in ("completed", "failed", "cancelled", "incomplete"):
            usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            out_text = ""
            for out_item in (data.get("outputs") or []):
                if isinstance(out_item, dict) and out_item.get("text"):
                    out_text += str(out_item["text"])
            return {
                "text": out_text.strip(),
                "interaction_id": interaction_id,
                "status": st,
                "steps": 0,
                "prompt_tokens": int(usage.get("total_input_tokens") or 0),
                "output_tokens": int(usage.get("total_output_tokens") or 0),
                "thought_tokens": int(usage.get("total_thought_tokens") or 0),
                "total_tokens": int(usage.get("total_tokens") or 0),
            }
        time.sleep(12.0)
    return None


def run_single_autonomous_call(env_id: str, tid: str, prompt: str, env_created_at: float) -> dict:
    """EXACTLY ONE autonomous Interactions call per question (omit thinking_level/generation_config/max_total_tokens)."""
    payload = {
        "agent": CFG["agent_id"],
        "environment": env_id,
        "input": prompt,
        "agent_config": {
            "type": "antigravity",
            "model": CFG["backing_model"],
        },
        "stream": True,
    }
    last_err = ""
    for attempt in range(1, 5):
        t0 = time.monotonic()
        output_parts: list[str] = []
        interaction_id = ""
        final_status = "completed"
        prompt_tokens = 0
        output_tokens = 0
        thought_tokens = 0
        total_tokens = 0
        step_count = 0
        last_log_t = t0
        try:
            with requests.post(
                f"{API_BASE_URL}/v1beta/interactions",
                headers={
                    "x-goog-api-key": API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream",
                },
                json=payload,
                stream=True,
                timeout=(60, 960),
            ) as resp:
                if not resp.ok:
                    err_body = resp.text[:360]
                    last_err = f"HTTP {resp.status_code}: {err_body}"
                    if resp.status_code == 404:
                        raise SandboxExpiredError(f"Interactions SSE HTTP 404: {err_body}")
                    if resp.status_code in (429, 503, 504):
                        m_retry = re.search(r"retry in\s+(\d+(?:\.\d+)?)s", err_body, re.I)
                        wait_s = min(90.0, float(m_retry.group(1)) + 8.0) if m_retry else min(60.0, attempt * 12.0)
                        print(f"[agy:{tid}] transient HTTP {resp.status_code}; sleep {wait_s:.0f}s", flush=True)
                        time.sleep(wait_s)
                        continue
                    raise RuntimeError(f"Interactions SSE HTTP {resp.status_code}: {err_body}")

                for raw_line in resp.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    line = raw_line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    try:
                        ev = json.loads(data_str)
                    except Exception:
                        continue
                    ev_type = str(ev.get("event_type") or "")
                    inter = ev.get("interaction") if isinstance(ev.get("interaction"), dict) else None
                    if inter:
                        if inter.get("id"):
                            interaction_id = str(inter["id"])
                        if inter.get("status"):
                            final_status = str(inter["status"])
                        usage = inter.get("usage") if isinstance(inter.get("usage"), dict) else None
                        if usage:
                            prompt_tokens = int(usage.get("total_input_tokens") or prompt_tokens)
                            output_tokens = int(usage.get("total_output_tokens") or output_tokens)
                            thought_tokens = int(usage.get("total_thought_tokens") or thought_tokens)
                            total_tokens = int(usage.get("total_tokens") or total_tokens)
                    elif ev.get("interaction_id") and not interaction_id:
                        interaction_id = str(ev["interaction_id"])

                    if ev_type == "step.start":
                        step_count += 1
                        if step_count <= 4 or (time.monotonic() - last_log_t) >= 30.0:
                            print(
                                f"[agy:{tid}] +{time.monotonic()-t0:.0f}s step#{step_count} "
                                f"tok={total_tokens:,} thought={thought_tokens:,}",
                                flush=True,
                            )
                            last_log_t = time.monotonic()
                    elif ev_type == "step.delta":
                        delta = ev.get("delta") if isinstance(ev.get("delta"), dict) else {}
                        if delta.get("type") == "text" and delta.get("text"):
                            output_parts.append(str(delta["text"]))
                    elif ev_type == "step.stop":
                        usage = ev.get("usage") if isinstance(ev.get("usage"), dict) else None
                        if usage and usage.get("total_tokens"):
                            total_tokens = int(usage["total_tokens"])
                    elif ev_type in ("interaction.completed", "interaction.complete"):
                        break

            return {
                "interaction_id": interaction_id,
                "status": final_status,
                "steps": step_count,
                "prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "thought_tokens": thought_tokens,
                "total_tokens": total_tokens,
                "elapsed_sec": round(time.monotonic() - t0, 1),
                "text": "".join(output_parts).strip(),
            }
        except (requests.exceptions.ReadTimeout, requests.exceptions.ChunkedEncodingError, requests.exceptions.ConnectionError) as exc:
            last_err = str(exc)[:220]
            print(f"[agy:{tid}] stream drop {attempt}/4: {last_err}", flush=True)
            if interaction_id:
                polled = poll_interaction(interaction_id, tid)
                if polled:
                    polled["steps"] = max(polled["steps"], step_count)
                    polled["total_tokens"] = max(polled["total_tokens"], total_tokens)
                    polled["thought_tokens"] = max(polled["thought_tokens"], thought_tokens)
                    polled["elapsed_sec"] = round(time.monotonic() - t0, 1)
                    if not polled["text"] and output_parts:
                        polled["text"] = "".join(output_parts).strip()
                    return polled
            if (time.monotonic() - env_created_at) >= 3300:
                raise SandboxExpiredError(f"Sandbox expired after stream drop: {last_err}")
            time.sleep(min(30.0, attempt * 8.0))
    raise RuntimeError(f"Antigravity call failed for {tid}: {last_err}")


def collect_and_package_deliverables(
    env_id: str, tid: str, initial_hashes: dict[str, str], out_dir: pathlib.Path
) -> tuple[pathlib.Path | None, list[str], bool]:
    deliv_dir = out_dir / "files"
    deliv_dir.mkdir(parents=True, exist_ok=True)
    all_entries: list[dict] = []
    seen_paths: set[str] = set()
    for subtree in ("workspace", "workspace/output", "workspace/submission"):
        page_token = None
        for _pg in range(25):
            params = {"recursive": "true", "page_size": "500"}
            if page_token:
                params["page_token"] = page_token
            try:
                resp = requests.get(
                    f"{API_BASE_URL}/v1beta/environments/{env_id}/files/{subtree}",
                    params=params,
                    headers={"x-goog-api-key": API_KEY},
                    timeout=90,
                )
            except Exception:
                break
            if not resp.ok:
                break
            data = resp.json() or {}
            for entry in data.get("files", []) or []:
                p = str(entry.get("path") or "").replace("\\", "/").lstrip("/")
                if p and p not in seen_paths:
                    seen_paths.add(p)
                    all_entries.append(entry)
            next_tok = data.get("next_page_token") or data.get("nextPageToken")
            if not next_tok or next_tok == page_token:
                break
            page_token = str(next_tok)

    deliv_exts = {
        ".zip", ".xlsx", ".docx", ".pptx", ".pdf", ".dxf", ".ifc",
        ".csv", ".md", ".json", ".py", ".png", ".jpg", ".jpeg", ".txt",
    }
    direct_probes = [
        "workspace/submission.zip",
        "workspace/output/submission.zip",
        "workspace/submission/submission.zip",
        "workspace/submission/model.ifc",
        "workspace/model.ifc",
        "workspace/output/hall_mep_routing.ifc",
        "workspace/solution.py",
        "workspace/output/solution.py",
    ]
    candidates: list[tuple[str, str]] = []
    seen_rels: set[str] = set()
    for entry in all_entries:
        if str(entry.get("type") or "").upper() != "FILE":
            continue
        api_path = str(entry.get("path") or "").replace("\\", "/").lstrip("/")
        rel = api_path[len("workspace/"):] if api_path.startswith("workspace/") else api_path
        if not rel or ".." in pathlib.Path(rel).parts:
            continue
        low = rel.lower()
        is_zip = low.endswith("/submission.zip") or low == "submission.zip"
        if not is_zip and not is_real_deliverable_name(rel):
            continue
        is_out = low.startswith(("output/", "submission/"))
        is_new = rel not in initial_hashes
        ext = pathlib.Path(rel).suffix.lower()
        size_b = int(entry.get("size_bytes") or 0)
        if not is_new and not is_zip and not is_out:
            continue
        if size_b > 95 * 1024 * 1024 and not is_zip:
            continue
        if not is_zip and not is_out and ext not in deliv_exts:
            continue
        if rel not in seen_rels:
            seen_rels.add(rel)
            candidates.append((api_path, rel))
    for probe in direct_probes:
        rel = probe[len("workspace/"):]
        if rel not in seen_rels:
            seen_rels.add(rel)
            candidates.append((probe, rel))

    changed: list[str] = []
    base_resolved = deliv_dir.resolve()
    for api_path, rel in candidates:
        try:
            enc = quote(api_path, safe="/")
            r = requests.get(
                f"{API_BASE_URL}/v1beta/environments/{env_id}/files/{enc}",
                params={"alt": "media"},
                headers={"x-goog-api-key": API_KEY},
                timeout=180,
            )
            if not r.ok or not r.content:
                continue
            if initial_hashes.get(rel) == sha256_bytes(r.content):
                continue
            dest = (deliv_dir / rel).resolve()
            if dest != base_resolved and not str(dest).startswith(str(base_resolved) + os.sep):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
            changed.append(rel)
        except Exception as exc:
            print(f"[dl:{tid}] warn {rel}: {str(exc)[:100]}", flush=True)

    # Prefer agent-built valid submission.zip containing real deliverables
    final_zip = out_dir / "submission.zip"
    used_agent_zip = False
    zip_cands = [deliv_dir / r for r in changed if r.lower().endswith("submission.zip")]
    for zc in sorted(zip_cands, key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            with zipfile.ZipFile(zc) as zf:
                if zf.testzip() is None and any(is_real_deliverable_name(n) for n in zf.namelist()):
                    shutil.copy2(zc, final_zip)
                    used_agent_zip = True
                    break
        except Exception:
            pass

    real_changed = [r for r in changed if is_real_deliverable_name(r)]
    if not used_agent_zip and real_changed:
        with zipfile.ZipFile(final_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for r in sorted(real_changed):
                fp = deliv_dir / r
                if fp.is_file() and 0 < fp.stat().st_size <= 95 * 1024 * 1024:
                    zf.write(fp, arcname=r)

    valid_zip = False
    real_in_zip: list[str] = []
    if final_zip.is_file() and final_zip.stat().st_size > 0:
        try:
            with zipfile.ZipFile(final_zip) as zf:
                if zf.testzip() is None:
                    real_in_zip = [n for n in zf.namelist() if is_real_deliverable_name(n)]
                    valid_zip = len(real_in_zip) > 0
        except Exception:
            valid_zip = False
    return (final_zip if valid_zip else None), real_in_zip, used_agent_zip


def sync_kaggle_ckpt(state: dict) -> None:
    if not KAGGLE_TOKEN:
        return
    try:
        sp = OUT_ROOT / "run_state.json"
        sp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        hdrs = {"Authorization": f"Bearer {KAGGLE_TOKEN}"}
        raw = sp.read_bytes()
        r1 = requests.post(
            "https://www.kaggle.com/api/v1/blobs/upload",
            headers={**hdrs, "Content-Type": "application/json"},
            json={"type": "DATASET", "name": "run_state.json", "contentLength": len(raw), "lastModifiedEpochSeconds": int(time.time())},
            timeout=30,
        )
        if not r1.ok:
            return
        j1 = r1.json()
        requests.put(j1["createUrl"], data=raw, timeout=60)
        requests.post(
            f"https://www.kaggle.com/api/v1/datasets/create/version/{CFG['owner']}/{CFG['ckpt_slug']}",
            headers={**hdrs, "Content-Type": "application/json"},
            json={"versionNotes": f"{CFG['id']} {len(state.get('completed_tasks', []))}/{len(TASKS)}", "files": [{"token": j1["token"]}], "deleteOldVersions": False},
            timeout=60,
        )
    except Exception:
        pass


def main():
    already_done = load_hf_completed_tasks()
    cache_dir = WORK_ROOT / "hf_ple_envs"
    cache_dir.mkdir(parents=True, exist_ok=True)
    api = HfApi(token=HF_TOKEN)

    state = {
        "book_id": CFG["id"],
        "mode": "per_question_oneshot",
        "harness": "ple-harness2-general-v2-agy-perq",
        "owner": CFG["owner"],
        "agent_id": CFG["agent_id"],
        "backing_model": CFG["backing_model"],
        "key_fp": KEY_FP,
        "hf_ckpt_repo": HF_CKPT_REPO,
        "hf_ns": CFG["hf_ns"],
        "contamination_free": True,
        "tests_mounted": False,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_tasks": sorted(already_done),
        "results": {},
    }

    for idx, tspec in enumerate(TASKS, start=1):
        tid = tspec["code"]
        if tid in already_done:
            print(f"[skip {idx}/{len(TASKS)}] {tid} already verified on HF", flush=True)
            continue
        if (time.time() - START_TS) >= CFG["soft_cutoff_sec"]:
            print(f"[cutoff] Soft cutoff reached at task {idx}/{len(TASKS)}", flush=True)
            break

        print(f"\n========== [{CFG['id']}] Task {idx}/{len(TASKS)}: {tid} ({tspec['family']}/{tspec['discipline']}) ==========", flush=True)
        out_dir = OUT_ROOT / tid
        if out_dir.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
        out_dir.mkdir(parents=True, exist_ok=True)

        env_id = ""
        try:
            instr, ws_dir, tools_dir = download_single_task_env(tid, cache_dir)
            entries, initial_hashes = stage_single_task_entries(tid, ws_dir, tools_dir)
            env_id = create_agy_sandbox()
            env_created_at = time.monotonic()
            up_bytes = upload_task_entries(env_id, tid, entries)
            prompt = build_single_task_oneshot_prompt(tspec, instr, has_tools=(tools_dir is not None))
            res = run_single_autonomous_call(env_id, tid, prompt, env_created_at)
            zpath, real_members, used_agent_zip = collect_and_package_deliverables(env_id, tid, initial_hashes, out_dir)
            ok = zpath is not None and len(real_members) > 0
            meta = {
                "task": tid,
                "book_id": CFG["id"],
                "mode": "per_question_oneshot",
                "agent_id": CFG["agent_id"],
                "backing_model": CFG["backing_model"],
                "key_fp": KEY_FP,
                "status": "completed_verified" if ok else "no_deliverables",
                "verify_ok": ok,
                "zip_valid": ok,
                "used_agent_zip": used_agent_zip,
                "zip_bytes": zpath.stat().st_size if zpath else 0,
                "upload_bytes": up_bytes,
                "deliverables_count": len(real_members),
                "deliverables": real_members[:40],
                "interaction_id": res.get("interaction_id"),
                "agy_status": res.get("status"),
                "steps": res.get("steps", 0),
                "promptTokens": res.get("prompt_tokens", 0),
                "outputTokens": res.get("output_tokens", 0),
                "thoughtTokens": res.get("thought_tokens", 0),
                "totalTokens": res.get("total_tokens", 0),
                "elapsedSeconds": res.get("elapsed_sec", 0),
                "synced_at": datetime.now(timezone.utc).isoformat(),
            }
            mpath = out_dir / "_done_meta.json"
            mpath.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            if res.get("text"):
                (out_dir / "_agent_summary.md").write_text(res["text"][:16000], encoding="utf-8")
            _fpairs = [(r, out_dir / "files" / r) for r in real_members if (out_dir / "files" / r).is_file()]
            _export_ple_task_artifacts(tid, tspec.get("workdir", "/app/files"), _fpairs, res.get("text", ""), {"interaction_id": res.get("interaction_id"), "steps": res.get("steps", 0), "usage": {"prompt_tokens": res.get("prompt_tokens", 0), "output_tokens": res.get("output_tokens", 0), "thought_tokens": res.get("thought_tokens", 0), "total_tokens": res.get("total_tokens", 0)}, "status": res.get("status"), "elapsed_sec": res.get("elapsed_sec", 0)}, meta)

            api.upload_file(
                path_or_fileobj=str(mpath),
                path_in_repo=f"{CFG['hf_ns']}/done/{tid}.json",
                repo_id=HF_CKPT_REPO,
                repo_type="dataset",
                commit_message=f"{CFG['id']} {tid} ok={ok} ({len(real_members)} files)",
            )
            if ok and zpath:
                api.upload_file(
                    path_or_fileobj=str(zpath),
                    path_in_repo=f"{CFG['hf_ns']}/artifacts/{tid}/submission.zip",
                    repo_id=HF_CKPT_REPO,
                    repo_type="dataset",
                    commit_message=f"{CFG['id']} {tid} submission.zip",
                )
                already_done.add(tid)
                print(
                    f"[hf] SYNCED {tid} OK ({len(real_members)} files, {zpath.stat().st_size}B, "
                    f"steps={meta['steps']}, tok={meta['totalTokens']:,}, dt={meta['elapsedSeconds']}s) [{len(already_done)}/{len(TASKS)}]",
                    flush=True,
                )
            else:
                print(f"[hf] {tid} synced done-only (no real deliverables; status={res.get('status')})", flush=True)

            state["results"][tid] = {
                "ok": ok,
                "files": len(real_members),
                "steps": meta["steps"],
                "totalTokens": meta["totalTokens"],
                "elapsedSeconds": meta["elapsedSeconds"],
            }
            state["completed_tasks"] = sorted(already_done)
            sync_kaggle_ckpt(state)
        except Exception as exc:
            print(f"[ERROR:{tid}] {str(exc)[:260]}", flush=True)
            traceback.print_exc()
            state["results"][tid] = {"ok": False, "error": str(exc)[:240]}
            sync_kaggle_ckpt(state)
        finally:
            if env_id:
                delete_agy_sandbox(env_id)
            shutil.rmtree(cache_dir / "tasks" / tid, ignore_errors=True)
            shutil.rmtree(out_dir / "files", ignore_errors=True)

    state["finished_at"] = datetime.now(timezone.utc).isoformat()
    state["completed_tasks"] = sorted(already_done)
    sync_kaggle_ckpt(state)
    print(f"[DONE] {CFG['id']} final completed={len(already_done)}/{len(TASKS)}", flush=True)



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
    main()
