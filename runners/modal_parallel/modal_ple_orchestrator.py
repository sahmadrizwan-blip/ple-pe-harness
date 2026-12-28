#!/usr/bin/env python3
"""Modal Parallel PLE Dev-Set Orchestrator (All 29 Tasks in Modal Sandboxes).

Executes the 29 public dev tasks of Physical-Engineering's Last Exam (PLE)
in parallel inside Modal Sandboxes while respecting:
1. ``eval/run.py`` & Harbor 0.20.0 grading semantics, including
   ``verifier_image="task"`` (builds the verifier layer on top of the task's
   own base image + ``tests/``) and isolated deliverable + ``final_message.md``
   scoring for ``checks``, ``checks-judge``, and ``rubric`` tasks.
2. **Automatic Budget Guard** to stay inside Modal's **$30/mo free Starter
   credits** (non-preemptible active-resource rates: ``$0.1419/core/hr`` CPU,
   ``$0.0240/GiB/hr`` RAM; requests minimal baseline ``0.125`` physical cores
   and ``128 MiB`` RAM so Modal bursts only when FEA/CAD/Python solvers run).
3. **Three Pluggable Inference Backends:**
   - ``tunnel``: Free inference via Kaggle TPU v5e-8 (``GLM-5.3-Flash`` at
     ``-n 3`` or ``Qwen3.8-27B`` at ``-n 8``) or Colab Pro A100-80GB tunnel URL.
   - ``modal-api``: Modal Model API (``Qwen4-35B-A3B`` at $0.06/$0.003/$0.36
     or ``GLM-5.3-Flash-NVFP4`` at $0.15/$0.03/$0.50) at full ``-n 29``
     parallelism. *Note (Sept 1, 2026 policy): Modal Starter $30/mo credits
     cover Sandboxes & Functions ONLY, not Modal Model APIs.*
   - ``google-cloud``: Google-sponsored ``google-cloud/*`` endpoints (e.g.
     ``google-cloud/gemini-4-neon``) via ``MODEL_PROXY_URL`` + ``MODEL_PROXY_KEY``.

Usage:
  # 1. Store secrets in Modal once (never commit keys):
  #    modal secret create ple-secrets HF_TOKEN=... MODEL_API_KEY=... JUDGE_API_KEY=...
  # 2. Run 29 tasks against free Kaggle TPU v5e-8 tunnel:
  #    modal run modal_ple_orchestrator.py --backend tunnel \\
  #      --model-base-url https://<id>.trycloudflare.com/v1 \\
  #      --model-name GLM-5.3-Flash --concurrency 3
  # 3. Run all 29 tasks simultaneously against Modal Model API:
  #    modal run modal_ple_orchestrator.py --backend modal-api \\
  #      --model-name Qwen4-35B-A3B --concurrency 29
  # 4. Run against Google-sponsored model proxy:
  #    modal run modal_ple_orchestrator.py --backend google-cloud \\
  #      --model-name google-cloud/gemini-4-neon --concurrency 8
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
    import modal
except ImportError:  # Allow local syntax/unit checks without modal installed
    modal = None  # type: ignore

# Modal Sandbox non-preemptible active-resource rates (verified Dec 8, 2026)
MODAL_CPU_RATE_PER_CORE_HR = 0.1419
MODAL_RAM_RATE_PER_GIB_HR = 0.0240
DEFAULT_SANDBOX_BUDGET_USD = 25.0  # Safety margin under $30/mo Starter credit

# Minimal baseline reservations to leverage Modal active-resource bursting
SANDBOX_BASE_CPU = 0.125
SANDBOX_BASE_MEM_MIB = 128

# Complete 29-task PLE public dev set metadata (matches eval/dev_set.yaml)
PLE_TASK_SPECS: dict[str, dict[str, Any]] = {
    "data-hall-mep-routing": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "B"},
    "fire-test-validation-memo": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "C"},
    "data-hall-mep-routing-offset": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "B"},
    "eor-review-corrections": {"grading": "checks-judge", "verifier_image": "task", "final_message": False, "family": "A"},
    "foundation-strategy": {"grading": "checks-judge", "verifier_image": "task", "final_message": False, "family": "A"},
    "landscape-sheet-revision": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "C"},
    "data-center-site-model": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "B"},
    "engineers-estimate-check": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "footing-settlement-verification": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "solar-supplemental-review": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "solar-witness-test-package": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "frame-extension-method": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "fire-solve-convergence": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "les-mesh-resolution": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "mv-conveyance-study": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "data-hall-device-takeoff": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "division-26-specifications": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "heat-rejection-life-cycle-cost": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "cooling-water-flush-plan": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "wind-diaphragm-shear": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "seismic-diaphragm-shear": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "roof-deck-design": {"grading": "checks", "verifier_image": "task", "final_message": False, "family": "A"},
    "fill-compaction-acceptance": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "shoring-design-verification": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "emergency-spillway-check": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "pre-application-capacity-response": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "permission-to-operate-memo": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "backfeed-energization-reply": {"grading": "rubric", "verifier_image": "default", "final_message": True, "family": "D"},
    "lv-cable-sizing": {"grading": "checks-judge", "verifier_image": "task", "final_message": False, "family": "A"},
}

MODAL_MODEL_API_ENDPOINTS: dict[str, dict[str, Any]] = {
    "Qwen4-35B-A3B": {
        "base_url": "https://api.modal.com/v1",
        "pricing_note": "$0.06/1M in, $0.003/1M cached, $0.36/1M out (~$6.40/29-task sweep)",
        "recommended_concurrency": 29,
    },
    "GLM-5.3-Flash-NVFP4": {
        "base_url": "https://api.modal.com/v1",
        "pricing_note": "$0.15/1M in, $0.03/1M cached, $0.50/1M out (~$12.80/29-task sweep)",
        "recommended_concurrency": 29,
    },
    "GLM-5.3-Flash": {
        "base_url": "https://api.modal.com/v1",
        "pricing_note": "$0.45/1M in, $0.09/1M cached, $1.50/1M out (~$38.30/29-task sweep)",
        "recommended_concurrency": 29,
    },
}


@dataclass
class TaskTrialResult:
    task_id: str
    family: str
    grading: str
    verifier_image: str
    status: str
    score: float | None
    wall_sec: float
    est_sandbox_usd: float
    artifact_dir: str
    error: str = ""


class SandboxBudgetGuard:
    """Tracks estimated Modal Sandbox spend to stay inside $30/mo Starter credit."""

    def __init__(
        self,
        budget_usd: float = DEFAULT_SANDBOX_BUDGET_USD,
        assumed_avg_cores: float = 0.35,
        assumed_avg_gib: float = 2.0,
    ) -> None:
        self.budget_usd = budget_usd
        self.assumed_avg_cores = assumed_avg_cores
        self.assumed_avg_gib = assumed_avg_gib
        self.spent_usd = 0.0

    def estimate_task_usd(self, wall_sec: float, avg_cores: float | None = None, avg_gib: float | None = None) -> float:
        hours = max(0.0, wall_sec) / 3600.0
        cores = avg_cores if avg_cores is not None else self.assumed_avg_cores
        gib = avg_gib if avg_gib is not None else self.assumed_avg_gib
        return round(hours * (cores * MODAL_CPU_RATE_PER_CORE_HR + gib * MODAL_RAM_RATE_PER_GIB_HR), 4)

    def record(self, wall_sec: float) -> float:
        cost = self.estimate_task_usd(wall_sec)
        self.spent_usd = round(self.spent_usd + cost, 4)
        return cost

    def remaining_usd(self) -> float:
        return round(max(0.0, self.budget_usd - self.spent_usd), 4)

    def can_launch_wave(self, wave_size: int, est_hours_per_task: float = 2.0) -> bool:
        projected = wave_size * self.estimate_task_usd(est_hours_per_task * 3600.0)
        return (self.spent_usd + projected) <= self.budget_usd


def resolve_backend_config(
    backend: str,
    model_name: str,
    model_base_url: str,
    concurrency: int,
) -> dict[str, Any]:
    """Validate and resolve inference endpoint configuration for all 3 backends."""
    if backend == "tunnel":
        if not model_base_url or not model_base_url.startswith("https://"):
            raise ValueError(
                "--backend tunnel requires --model-base-url https://<id>.trycloudflare.com/v1"
            )
        default_conc = 3 if "glm-5.3" in model_name.lower() else 8
        return {
            "backend": "tunnel",
            "model_api": f"openai-compatible/{model_name}",
            "model_name": model_name,
            "model_base_url": model_base_url.rstrip("/"),
            "concurrency": concurrency or default_conc,
            "note": "Free Kaggle TPU v5e-8 / Colab Pro tunnel inference; SSE streaming required.",
        }
    if backend == "modal-api":
        meta = MODAL_MODEL_API_ENDPOINTS.get(model_name, MODAL_MODEL_API_ENDPOINTS["Qwen4-35B-A3B"])
        return {
            "backend": "modal-api",
            "model_api": f"openai-compatible/{model_name}",
            "model_name": model_name,
            "model_base_url": (model_base_url or meta["base_url"]).rstrip("/"),
            "concurrency": concurrency or int(meta["recommended_concurrency"]),
            "note": (
                f"{meta['pricing_note']} | REMINDER: Modal $30/mo Starter credit "
                "covers Sandboxes only, NOT Modal Model API tokens."
            ),
        }
    if backend == "google-cloud":
        proxy_url = model_base_url or os.environ.get("MODEL_PROXY_URL", "")
        if not proxy_url:
            raise ValueError(
                "--backend google-cloud requires --model-base-url or MODEL_PROXY_URL env var."
            )
        full_api = model_name if model_name.startswith("google-cloud/") else f"google-cloud/{model_name}"
        return {
            "backend": "google-cloud",
            "model_api": full_api,
            "model_name": full_api.split("/", 1)[1],
            "model_base_url": proxy_url.rstrip("/"),
            "concurrency": concurrency or 8,
            "note": "Google-sponsored google-cloud/* endpoint via MODEL_PROXY_URL.",
        }
    raise ValueError(f"Unsupported backend: {backend}")


if modal is not None:
    app = modal.App("ple-parallel-orchestrator")
    artifacts_vol = modal.Volume.from_name("ple-eval-artifacts", create_if_missing=True)
    tasks_cache_vol = modal.Volume.from_name("ple-tasks-cache", create_if_missing=True)

    orchestrator_image = (
        modal.Image.debian_slim(python_version="3.12")
        .apt_install("git", "curl", "unzip", "zip")
        .pip_install(
            "harbor==0.20.0",
            "websockets>=13.0",
            "huggingface-hub>=0.26.0",
            "pyyaml>=6.0",
            "httpx>=0.27.0",
        )
    )

    @app.function(
        image=orchestrator_image,
        cpu=SANDBOX_BASE_CPU,
        memory=SANDBOX_BASE_MEM_MIB,
        timeout=23400,  # 6.5h (6h PLE task limit + setup + verifier grading)
        volumes={
            "/artifacts": artifacts_vol,
            "/tasks_cache": tasks_cache_vol,
        },
        secrets=[modal.Secret.from_name("ple-secrets")],
    )
    def run_ple_task_sandbox(
        task_id: str,
        run_id: str,
        backend_cfg: dict[str, Any],
        harness_repo_path: str = "/artifacts/harness_bundle",
        judge_model: str = "claude-opus-5-5",
    ) -> dict[str, Any]:
        """Execute a single PLE task + isolated verifier inside a Modal Sandbox."""
        spec = PLE_TASK_SPECS[task_id]
        t0 = time.time()
        out_dir = Path("/artifacts") / run_id / task_id
        out_dir.mkdir(parents=True, exist_ok=True)

        # Ensure task definition is staged in /tasks_cache
        task_dir = Path("/tasks_cache") / "tasks" / task_id
        if not task_dir.is_dir():
            from huggingface_hub import snapshot_download  # type: ignore

            snapshot_download(
                repo_id="google/physical-engineerings-last-exam",
                repo_type="dataset",
                allow_patterns=[f"tasks/{task_id}/**"],
                local_dir="/tasks_cache",
                token=os.environ.get("HF_TOKEN"),
            )

        # Respect verifier_image="task" by ensuring tests/Dockerfile builds on
        # top of the task image (matching eval/run.py lines 1397-1409).
        verifier_dockerfile = task_dir / "tests" / "Dockerfile"
        task_dockerfile = task_dir / "environment" / "Dockerfile"
        if spec["verifier_image"] == "task" and not verifier_dockerfile.is_file():
            base_ref = f"ple-task-{task_id}:latest"
            verifier_dockerfile.write_text(
                f"FROM {base_ref}\nCOPY . /tests\n", encoding="utf-8"
            )

        # Build environment for Harbor + WebSocket v1 harness execution.
        # Credentials come strictly from Modal Secrets (never written to disk).
        env = os.environ.copy()
        env["MODEL_API"] = backend_cfg["model_api"]
        env["MODEL_NAME"] = backend_cfg["model_name"]
        env["MODEL_BASE_URL"] = backend_cfg["model_base_url"]
        env["OPENAI_BASE_URL"] = backend_cfg["model_base_url"]
        if "MODEL_API_KEY" in env:
            env["OPENAI_API_KEY"] = env["MODEL_API_KEY"]
        env["JUDGE_MODEL"] = judge_model
        env["PLE_VERIFIER_IMAGE_MODE"] = spec["verifier_image"]

        # Run Harbor in Modal sandbox mode against the staged task & harness.
        cmd = [
            "harbor",
            "run",
            "-y",
            "--env",
            "modal",
            "--task-dir",
            str(task_dir),
            "--agent",
            "kit.harbor_agent:ServeAgent",
            "--agent-kwarg",
            f"submission_dir={harness_repo_path}",
            "--agent-kwarg",
            f"model_base_url={backend_cfg['model_base_url']}",
            "--output-dir",
            str(out_dir),
        ]
        log_path = out_dir / "harbor_sandbox.log"
        proc = subprocess.run(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=22800,
        )
        log_path.write_text(proc.stdout, encoding="utf-8")

        # Parse verifier reward / grade.json if produced
        score: float | None = None
        grade_file = out_dir / "verifier" / "grade.json"
        if grade_file.is_file():
            try:
                grade_data = json.loads(grade_file.read_text(encoding="utf-8"))
                score = float(grade_data.get("normalized_score", grade_data.get("score", 0.0)))
            except Exception:
                score = None

        wall_sec = round(time.time() - t0, 1)
        guard = SandboxBudgetGuard()
        est_usd = guard.estimate_task_usd(wall_sec)
        result = TaskTrialResult(
            task_id=task_id,
            family=spec["family"],
            grading=spec["grading"],
            verifier_image=spec["verifier_image"],
            status="ok" if proc.returncode == 0 else "failed",
            score=score,
            wall_sec=wall_sec,
            est_sandbox_usd=est_usd,
            artifact_dir=str(out_dir),
            error="" if proc.returncode == 0 else f"harbor exit {proc.returncode}",
        )
        (out_dir / "trial_summary.json").write_text(
            json.dumps(asdict(result), indent=2), encoding="utf-8"
        )
        artifacts_vol.commit()
        return asdict(result)

    @app.local_entrypoint()
    def modal_main(
        backend: str = "tunnel",
        model_name: str = "GLM-5.3-Flash",
        model_base_url: str = "",
        tasks: str = "all",
        concurrency: int = 0,
        budget_usd: float = DEFAULT_SANDBOX_BUDGET_USD,
        run_id: str = "",
        judge_model: str = "claude-opus-5-5",
        dry_run: bool = False,
    ) -> None:
        """Launch parallel PLE dev-set waves in Modal Sandboxes with budget guard."""
        cfg = resolve_backend_config(backend, model_name, model_base_url, concurrency)
        selected = (
            list(PLE_TASK_SPECS.keys())
            if tasks.strip().lower() == "all"
            else [t.strip() for t in tasks.split(",") if t.strip()]
        )
        unknown = [t for t in selected if t not in PLE_TASK_SPECS]
        if unknown:
            raise ValueError(f"Unknown PLE task IDs: {unknown}")

        rid = run_id or f"ple-{backend}-{int(time.time())}"
        guard = SandboxBudgetGuard(budget_usd=budget_usd)

        print("=" * 72)
        print(f"[modal] Run ID       : {rid}")
        print(f"[modal] Backend      : {cfg['backend']} ({cfg['model_api']})")
        print(f"[modal] Endpoint     : {cfg['model_base_url']}")
        print(f"[modal] Concurrency  : {cfg['concurrency']} parallel Modal Sandboxes")
        print(f"[modal] Tasks        : {len(selected)} / 29 dev tasks")
        print(f"[modal] Budget Guard : ${budget_usd:.2f} USD (Modal $30/mo Starter credit cap)")
        print(f"[modal] Policy Note  : {cfg['note']}")
        print("=" * 72)

        if dry_run:
            est_total = len(selected) * guard.estimate_task_usd(2.0 * 3600)
            print(f"[dry-run] Projected typical 2h/task sandbox cost: ${est_total:.2f}")
            return

        results: list[dict[str, Any]] = []
        wave_size = int(cfg["concurrency"])
        for i in range(0, len(selected), wave_size):
            wave = selected[i : i + wave_size]
            if not guard.can_launch_wave(len(wave), est_hours_per_task=1.5):
                print(
                    f"[budget-guard] Stopping before wave {i // wave_size + 1}: "
                    f"spent=${guard.spent_usd:.2f}, remaining=${guard.remaining_usd():.2f}"
                )
                break
            print(f"[wave {i // wave_size + 1}] Launching {len(wave)} tasks: {wave}")
            handles = [
                run_ple_task_sandbox.spawn(
                    task_id=tid,
                    run_id=rid,
                    backend_cfg=cfg,
                    judge_model=judge_model,
                )
                for tid in wave
            ]
            for h in handles:
                res = h.get()
                guard.record(float(res.get("wall_sec", 0.0)))
                results.append(res)
                print(
                    f"  -> {res['task_id']}: status={res['status']} "
                    f"score={res['score']} wall={res['wall_sec']}s "
                    f"est=${res['est_sandbox_usd']:.3f}"
                )

        summary_path = Path(f"{rid}_summary.json")
        summary_path.write_text(
            json.dumps(
                {
                    "run_id": rid,
                    "backend": cfg,
                    "spent_usd_est": guard.spent_usd,
                    "budget_usd": budget_usd,
                    "results": results,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"[done] Saved summary to {summary_path} | Est sandbox spend: ${guard.spent_usd:.2f}")


def _cli_dry_run(argv: list[str] | None = None) -> int:
    """Allow local CLI validation without requiring `modal run`."""
    ap = argparse.ArgumentParser(description="Modal PLE Parallel Orchestrator (local dry-run checker)")
    ap.add_argument("--backend", choices=("tunnel", "modal-api", "google-cloud"), default="modal-api")
    ap.add_argument("--model-name", default="Qwen4-35B-A3B")
    ap.add_argument("--model-base-url", default="")
    ap.add_argument("--concurrency", type=int, default=0)
    ap.add_argument("--budget-usd", type=float, default=DEFAULT_SANDBOX_BUDGET_USD)
    args = ap.parse_args(argv)
    cfg = resolve_backend_config(args.backend, args.model_name, args.model_base_url, args.concurrency)
    guard = SandboxBudgetGuard(budget_usd=args.budget_usd)
    est_29 = 29 * guard.estimate_task_usd(2.0 * 3600)
    print(json.dumps({"config": cfg, "tasks_total": len(PLE_TASK_SPECS), "est_29_task_sandbox_usd": est_29}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli_dry_run())
