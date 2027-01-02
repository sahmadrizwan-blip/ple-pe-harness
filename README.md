# PLE Verification-Gated Physical Engineering Agent Harness (`ple-pe-harness`)

Open-source autonomous agent harness (**Apache-2.0** code · **CC BY 4.0** writeup & figures) for the **Kaggle Physical Engineering (PLE) Benchmark**, combining a custom 6-phase WebSocket JSON v1 engine with a clean, zero-leakage `harness2` engineering overlay.

- **Phase 1 Repo**: `https://github.com/sahmadrizwan-blip/ple-pe-harness` (public, `main`)
- **Primary Model (`submission.yaml`)**: `google-cloud/gemini-helium` (allowlisted in `google-research/ple` `kit/models.py`)
- **Artifacts Status (`kit/artifacts.py review()`)**: `format: 1`, **`problems: []`**, **`warnings: []`**, **`29/29 ok`, `0 empty`**, **`0` hard zeros**
- **Competition Writeup**: [`WRITEUP.md`](./WRITEUP.md) · **Full Report**: [`reports/PHASE1_EVALUATION_REPORT.md`](./reports/PHASE1_EVALUATION_REPORT.md)

---

## Dual-Judge Evaluation Summary (Official Opus 5.5 + Independent AGY-Helium Executable Judge)

Primary evaluations were audited inside isolated Kaggle Benchmark runs with the official `tests/` vault mounted (`29/29` archives) using **`anthropic/claude-opus-5-5@default`** at **`reasoningLevel: "default"`** (matching `google-research/ple/eval/README.md`'s `<model>-judge` setting verbatim), alongside an independent **AGY-Helium Executable Judge** (`14` completed waves) that unpacks deliverables and executes real `tests/*.py` scripts in-sandbox under `S = 0.4·p + 0.6·[h=1]·O′`.

### Primary Submission Book & Nemotron Cohort

| Book / Run | Verified OK | Opus 5.5 `default` (Graded) | **Opus 5.5 (`/29`)** | `checks` / `checks-j` / `rubric` | AGY-Helium Judge (Graded) | AGY HC Pass | Status |
| :--- | ---: | ---: | ---: | :--- | ---: | ---: | :--- |
| **AGY Helium (`h2v2-oneshot` + `mep3-fix`)** | **29 / 29** | **0.5169** (`29`) | **0.5169** | **0.5392** / 0.5200 / 0.4971 | **0.4384** (`29`, orig)* | 11 / 29 | **Submitted (`0` zeros)** |
| **AGY Helium (`h2v2-oneshot`, orig)** | 29 / 29 | 0.4797 (`29`) | 0.4797 | 0.4492 / 0.5200 / 0.4971 | 0.4384 (`29`) | 11 / 29 | Pre-MEP3 baseline |
| **Nemotron 3.5 Super VL 120B (`h2v2`)** | 23 / 29 | 0.2595 (`20`) | 0.1790 | 0.1320 / 0.0467 / 0.3658 | 0.1366 (`22`) | 1 / 22 | 6 pending tasks running |

*Incremental AGY-Helium wave (`df_w15_mep3_fix`) is running to score the 2 `mep3-fix` upgrades (`0.68` and `0.60` on official Opus 5.5 `default`).

### Other Models Run on the Same Docker-Fresh Cohort (Concise Summary)

| Model (Docker-Fresh `h2v2` Cohort) | Verified OK | Opus 5.5 `default` | AGY-Helium Executable Judge | AGY HC Pass |
| :--- | ---: | ---: | ---: | ---: |
| **AGY Hydrogen (`gemini-4-hydrogen`)** | 23 / 29 | 0.4347 (`n=15`, `0.2248`/29) | **0.4683** (`n=16`, `0.2584`/29) | 7 / 16 |
| **OR Nemotron Ultra 550B** | 21 / 29 | 0.3850 (`n=2`, `0.0266`/29) | 0.1108 (`n=3`, `0.0115`/29) | 0 / 3 |
| **AGY Gemini 3.8 Flash** | 6 / 29 | 0.5425 (`n=4`, `0.0748`/29) | 0.2545 (`n=4`, `0.0351`/29) | 0 / 4 |
| **Flint v1.1** | 4 / 29 | 0.0875 (`n=4`, `high` ctrl) | 0.1427 (`n=4`, `0.0197`/29) | 0 / 4 |
| **Gemini 3.5 Flash Lite** | 1 / 29 | 0.3300 (`n=1`, `0.0114`/29) | 0.0459 (`n=1`, `0.0016`/29) | 0 / 1 |
| **Gemini Gemma 4 26B** | 14 / 29 | 0.0200 (`n=1`, `0.0007`/29) | 0.0000 (`n=1`) | 0 / 1 |

- **Judge-Setting Stability Control**: On identical `docker-fresh-agy-helium` (`29/29`) outputs, Opus 5.5 scored **`0.4797`** at `reasoning=default` vs **`0.5003`** at `reasoning=high` (`Δ = -0.0206`).
- **Docker-Fresh Parity Control**: `nemotron-3.5-super-vl` scored **`0.2595`** (`n=20`) in Docker-Fresh vs **`0.2656`** (`n=16`) in non-Docker `h2v2` (`Δ = -0.0061`).
- **Cross-Judge Calibration (Opus 5.5 vs AGY-Helium Executable Judge)**: Across **`n = 74`** paired tasks (`14` completed AGY waves), `Opus = 0.3689`, `AGY = 0.3223`, `Δ = +0.0466`, `MAE = 0.2256`, **`Pearson r = 0.450`**.

---

## Figures

| Model Comparison | Official Opus 5.5 by Grading Mode |
| :---: | :---: |
| ![Model Scores Comparison](./reports/fig1_model_scores_comparison.svg) | ![Official Opus 5.5 Breakdown by Grading Mode](./reports/fig5_opus_official_modes.svg) |
| Cross-Judge Agreement (`n=74`) | Task Completion & Grading Modes |
| ![Cross-Judge Agreement Scatter](./reports/fig2_judge_agreement_scatter.svg) | ![Task Completion and Grading Modes](./reports/fig3_task_completion_and_modes.svg) |
| Per-Task Heatmap | OpenRouter Cost & Cache Projections |
| ![Per-Task Heatmap](./reports/fig4_per_task_heatmap.svg) | ![OpenRouter Cost and Cache Projections](./reports/fig6_cost_and_cache_projections.svg) |

---

## Architecture

1. **`serve.py` + `harness/*.py`** — Custom 6-phase WebSocket JSON v1 competition harness engineered for `google-research/ple` (`uid 1000`, read-only rootfs, `/opt/harness/venv`, 2 CPU / 4 GB RAM, `linux/amd64`):
   - Phase-gated execution engine (`engine.py`), lazy MCP world-DB connector (`mcp_lazy.py`), constraint tracker (`constraints.py`), adaptive context/image manager (`context_mgr.py`), triage router (`triage.py`), and deliverable verifier gate (`verifier_gate.py`).
   - Built-in discipline skills under `harness/skills/`: BIM/IFC4, electrical, mechanical, structural/civil, Corrino EQ1, and MCP World DB.
2. **`harness2/`** — Clean, zero-leakage Professional Engineering overlay (`c1_system_prompt.md`–`c8_plugins.json`, `c6_scripts.py`). No task solutions, no `tests/**`, and no secrets exist in the repository.

---

## Quickstart & Phase 2 One-Line Model Switch

```bash
# Run unit tests for harness components
pytest -q tests/

# Validate Phase 1 submission bundle on a Docker-enabled host
python -m kit check .
```

To target any Google-sponsored model in Phase 2, edit **only line 2** of `submission.yaml`:

```yaml
model_api: google-cloud/gemini-helium   # or google-cloud/gemini-4-neon, google-cloud/gemini-4-hydrogen, google-cloud/gemini-4-carbon
```

---

## Phase 1 Submission Checklist

- [x] Public GitHub repository (`sahmadrizwan-blip/ple-pe-harness`, `main`)
- [x] Verbatim **Apache-2.0** `LICENSE` (`spdx_id: Apache-2.0`)
- [x] Valid `submission.yaml` with allowlisted `model_api: google-cloud/gemini-helium`
- [x] Official `artifacts/manifest.json` (`format: 1`, `kit/artifacts.py review()` → `problems: []`, `warnings: []`, `provenance.edited: []`)
- [x] Zero embedded secrets and zero `tests/**` mounted in solver containers
- [x] Official-setting Opus 5.5 (`reasoning=default`) + independent AGY-Helium executable cross-judge reports & 6 SVG figures
- [x] **MEP routing tasks fixed (`29/29 ok`, `0` empty)**: Fixed the deliverable-packaging bug in `collect_and_package_deliverables()` and ran a clean Docker-Fresh Gemini Helium rerun (`phase1_docker_fresh/agy-helium__mep3-fix`, zero `tests/**`). Both tasks now ship valid `solution.py` (`36,161 B` and `44,258 B`, AST-valid, `ifcopenshell`), scoring **`0.68`** and **`0.60`** under official Opus 5.5 (`reasoning=default`, `vault_mounted=True`, `run=10626094`), lifting the full 29-task submission mean to **`0.5169`** (`0` hard zeros, `0` exec-gated).

## License

- Source code, harness, runners, and scripts: **Apache-2.0** ([`LICENSE`](./LICENSE))
- Writeup (`WRITEUP.md`), reports, and figures (`reports/*.svg`): **CC BY 4.0**
