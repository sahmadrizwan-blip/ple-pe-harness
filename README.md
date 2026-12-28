# PLE Verification-Gated Physical Engineering Agent Harness (`ple-pe-harness`)

Apache-2.0 open-source autonomous agent harness combining:
1. **`serve.py` + `harness/*.py`** — Custom 6-phase WebSocket JSON v1 competition engine built for `google-research/ple` (`uid 1000`, read-only rootfs, `/opt/harness/venv`, 2 CPU / 4 GB RAM, `linux/amd64`).
2. **`harness2/` (`ple-harness2-general-v2`)** — Baked-in, zero-leakage Professional Engineering overlay (`c1..c8`, `c6_scripts.py`, clean `experience_md`).

## Phase 2 One-Line Model Switch
Edit **only** line 2 of `submission.yaml`:
```yaml
model_api: google-cloud/gemini-4-neon  # switch to gemini-4-hydrogen / gemini-4-carbon if desired
```
All runtime limits (`PLE_MAX_TURNS=100`, `PLE_COMPACT_AT_TOKENS=140000`, `PLE_MAX_ACTIVE_IMAGES=5`, `PLE_VERIFY_REQUIRED=1`, `PLE_ENABLE_PROMPT_CACHE=1`) are pre-aligned for both Phase 1 dev runs and Phase 2 official evaluation.

## Phase 1 Dev / Ablation Books (Zero Secrets in Repo)
| Book ID | Runner | Model | Provider / Credits |
| :--- | :--- | :--- | :--- |
| `h2v2-openrouter-particle1` | `serve.py` + H2v2 (100t) | `particle-ai/particle-1:free` | OpenRouter (7-key rotation, free) |
| `h2v2-nvidia-nemotron-vl` | `serve.py` + H2v2 (100t) | `nvidia/nemotron-3.5-super-vl-120b-a12b` | NVIDIA NIM (dual-key rotation) |
| `h2v2-docker-glm53-flash` | `serve.py` + H2v2 (100t) | `glm-5.3-flash` | Docker.com AI Inference ($30/mo sbx+) |
| `h2v2-gemini-35-flash-lite` | `serve.py` + H2v2 (100t) | `gemini-3.5-flash-lite` | Single Google AIza key |
| `h2v2-agy-helium-oneshot` | Single-call per-Q AGY | `gemini-helium` | Separate Google AIza key (AGY ONLY) |

## Quickstart (Docker & Docker Cloud Sandboxes)
```bash
cp .env.example .env   # fill in your keys locally; never commit .env
docker compose build
docker compose up ple-harness-openrouter
docker compose up ple-harness-nemotron
docker compose up ple-harness-g35-flash-lite
# Docker Cloud Sandboxes (including GLM-5.3 Flash via Docker AI inference):
bash scripts/launch_sbx_cloud.sh
```

## Official Kit Verification
```bash
python -m kit check .
python -m kit artifacts .
```

## Phase 1 Artifacts & Reports
- `artifacts/manifest.json` — Unpacked `google-research/ple` artifact manifest (`<task-id>/{final_message.md, files/..., trajectory.json}`, ≤512 MiB, no LFS/symlinks)
- `reports/phase1_summary.json` — Structured official scores across all audited books
- `reports/PHASE1_REPORT.md` — Full comparison, success/failure analysis & contamination audit
- `reports/figures/official_leaderboard.svg` — Mean completed vs. /29 coverage chart
- `reports/figures/h2v2_helium_ablation.svg` — Controlled `gemini-helium` H2v2 lift chart
- `reports/submission_manifest.json` — SHA-256 checksums of repo files (commit: `Update via git rev-parse HEAD`)

## License & Compliance
- **Code:** Apache-2.0 (`LICENSE`)
- **Writeup / Figures:** CC BY 4.0
- **Transparency:** Open-weight/free-tier runs are dev ablations only. Official Stage 1/2 Kaggle submission artifacts must match the Google-sponsored model declared in `submission.yaml`.
