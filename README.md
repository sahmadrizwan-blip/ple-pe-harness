# PLE Verification-Gated Physical Engineering Agent Harness (`ple-pe-harness`)

Open-source autonomous agent harness (**Apache-2.0** code · **CC BY 4.0** writeup & figures) for the **Kaggle Physical Engineering (PLE) Benchmark**, combining a custom 6-phase WebSocket JSON v1 engine with a clean, zero-leakage `harness2` engineering overlay.

- **Phase 1 Repo**: `https://github.com/sahmadrizwan-blip/ple-pe-harness` (public, `main`)
- **Primary Model (`submission.yaml`)**: `google-cloud/gemini-helium` (allowlisted in `google-research/ple` `kit/models.py`)
- **Artifacts Status (`kit/artifacts.py review()`)**: `format: 1`, **`problems: []`**, **`warnings: []`**, **`29/29 ok`, `0 empty`**, **`0` hard zeros** (verified with `kit/artifacts.py review()`)
- **Competition Writeup**: [`WRITEUP.md`](./WRITEUP.md) · **Full Report**: [`reports/PHASE1_EVALUATION_REPORT.md`](./reports/PHASE1_EVALUATION_REPORT.md)

---

## Official-Setting Evaluation Results (`claude-opus-5-5-default`, `reasoning=default`)

All primary Phase 1 evaluations were audited inside isolated Kaggle Benchmark runs with the official `tests/` vault mounted (`29/29` archives) using **`anthropic/claude-opus-5-5@default`** at **`reasoningLevel: "default"`** (matching `google-research/ple/eval/README.md`'s `<model>-judge` setting verbatim). Total settled Opus 5.5 audit spend: **`$14.3506`** across 12 runs (`$11.3866` across 9 official `reasoning=default` runs + `$2.9640` across 3 `reasoning=high` control runs).

| Book / Run | Environment | Graded (`n`) | Mean (Completed) | Mean (`29`) | `checks` | `checks-judge` | `rubric` | Exec-Gated | Settled Cost |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **AGY Helium (`h2v2-oneshot` + `mep3-fix`)** | Docker-Fresh | **29 / 29** | **0.5169** | **0.5169** | **0.5392** (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | **0** | `$1.8348`+ |
| **AGY Helium (`h2v2-oneshot`, orig)** | Docker-Fresh | **29 / 29** | 0.4797 | 0.4797 | 0.4492 (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | 2 | `$1.8348` |
| **Muse Ember (`harness2`)** | Harness2 | 18 | **0.4878** | 0.3028 | 0.3700 (`9`) | – | **0.6056** (`9`) | 3 | `$2.5204`* |
| **AGY G3.8 Flash** | Docker-Fresh | 4 | **0.5425** | 0.0748 | 0.3350 (`2`) | – | **0.7500** (`2`) | 1 | `$1.6342`* |
| **AGY v10fix Helium** | Baseline | 10 | 0.4780 | 0.1648 | 0.4980 (`5`) | 0.5250 (`2`) | 0.4133 (`3`) | 1 | `$1.6927`* |
| **Muse Realtime (`h2-top`)** | Baseline | 13 | 0.4631 | 0.2076 | 0.3275 (`8`) | – | **0.6800** (`5`) | 3 | `$0.7121` |
| **Muse Ember (`h2v2-100t`)** | Harness2 | **28 / 29** | 0.4357 | **0.4207** | 0.4891 (`11`) | **0.5533** (`3`) | 0.3686 (`14`) | 1 | `$2.5204`* |
| **AGY Hydrogen (`h2v2-oneshot`)** | Docker-Fresh | 15 / 29 | 0.4347 | 0.2248 | 0.4800 (`5`) | 0.4000 (`2`) | 0.4150 (`8`) | 1 | `$0.9213` |
| **AGY v10x Helium** | Baseline | 16 | 0.4331 | 0.2390 | **0.5633** (`6`) | 0.5000 (`2`) | 0.3188 (`8`) | 0 | `$1.6927`* |
| **Muse Ember (`h2v3-100t`)** | Harness2 | **28 / 29** | 0.4071 | 0.3931 | 0.3136 (`11`) | 0.5167 (`3`) | 0.4571 (`14`) | 4 | `$1.6342`* |
| **OR Nemotron Ultra 550B** | Docker-Fresh | 2 / 29 | 0.3850 | 0.0266 | 0.4400 (`1`) | 0.3300 (`1`) | – | 0 | `$0.2753`* |
| **Nemotron 3.5 Super VL (`h2v2`)** | Baseline | 16 | 0.2656 | 0.1466 | 0.0240 (`5`) | – | 0.3755 (`11`) | 5 | `$0.8676`* |
| **Nemotron 3.5 Super VL 120B** | Docker-Fresh | 20 / 29 | 0.2595 | 0.1790 | 0.1320 (`5`) | 0.0467 (`3`) | 0.3658 (`12`) | 3 | `$0.9282` |
| **G3.5 Flash Lite** | Docker-Fresh | 1 / 29 | 0.3300 | 0.0114 | – | 0.3300 (`1`) | – | 0 | `$1.6927`* |
| **AGY Helium (`mep3-fix`, vault)** | Docker-Fresh | 2 / 29 | **0.6400** | 0.0441 | **0.6400** (`2`) | – | – | **0** | `run 10626094` |
| **AGY Helium (`mep2-fix`)** | Docker-Fresh | 2 / 29 | 0.1200 | 0.0083 | 0.1200 (`2`) | – | – | 2 | `$0.2753`* |
| **AGY v11 Nvidia VL** | Baseline | 12 | 0.0583 | 0.0241 | 0.0350 (`4`) | 0.0250 (`2`) | 0.0850 (`6`) | 0 | `$0.8676`* |
| **Gemini Gemma 4 26B** | Docker-Fresh | 1 / 29 | 0.0200 | 0.0007 | 0.0200 (`1`) | – | – | 0 | `$0.2753`* |

`*` Shared batch run cost across multiple books inside one Kaggle Benchmark run.

- **Judge-Setting Stability Control**: On identical `docker-fresh-agy-helium` (`29/29`) outputs, Opus 5.5 scored **`0.4797`** at `reasoning=default` vs **`0.5003`** at `reasoning=high` (`Δ = -0.0206`).
- **Docker-Fresh Parity Control**: `nemotron-3.5-super-vl` scored **`0.2595`** (`n=20`) in Docker-Fresh vs **`0.2656`** (`n=16`) in non-Docker `h2v2` (`Δ = -0.0061`).
- **Cross-Judge Calibration (Opus 5.5 vs Gemini Helium AGY)**: Across **`n = 65`** paired tasks (`11` completed AGY waves), `Opus = 0.3897`, `AGY = 0.3493`, `Δ = +0.0404`, `MAE = 0.2313`, `Pearson r = 0.407`.

---

## Figures

| Model Comparison | Official Opus 5.5 by Grading Mode |
| :---: | :---: |
| ![Model Scores Comparison](./reports/fig1_model_scores_comparison.svg) | ![Official Opus 5.5 Breakdown by Grading Mode](./reports/fig5_opus_official_modes.svg) |

| Cross-Judge Agreement (`n=65`) | Task Completion & Grading Modes |
| :---: | :---: |
| ![Cross-Judge Agreement Scatter](./reports/fig2_judge_agreement_scatter.svg) | ![Task Completion and Grading Modes](./reports/fig3_task_completion_and_modes.svg) |

| Per-Task Heatmap | OpenRouter Cost & Cache Projections |
| :---: | :---: |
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

## Honest Known Gap & Phase 1 Submission Checklist

- [x] Public GitHub repository (`sahmadrizwan-blip/ple-pe-harness`, `main`)
- [x] Verbatim **Apache-2.0** `LICENSE` (`spdx_id: Apache-2.0`)
- [x] Valid `submission.yaml` with allowlisted `model_api: google-cloud/gemini-helium`
- [x] Official `artifacts/manifest.json` (`format: 1`, `kit/artifacts.py review()` → `problems: []`, `warnings: []`, `provenance.edited: []`)
- [x] Zero embedded secrets and zero `tests/**` mounted in solver containers
- [x] Official-setting Opus 5.5 (`reasoning=default`) + independent Gemini Helium AGY cross-judge reports & 6 SVG figures
- [x] **MEP routing tasks fixed (`29/29 ok`, `0` empty)**: Fixed the deliverable-packaging bug in `collect_and_package_deliverables()` (explicit `dc_model__hall_seed...__mep_routing/output/solution.py` probes + merging loose `real_changed` files into agent-built `submission.zip`) and ran a clean Docker-Fresh Gemini Helium rerun (`phase1_docker_fresh/agy-helium__mep3-fix`, zero `tests/**` mounted). Both tasks now ship valid `solution.py` (`36,161 B` and `44,258 B`, AST-valid, `ifcopenshell`), scoring **`0.68`** and **`0.60`** under official Opus 5.5 (`reasoning=default`, `vault_mounted=True`, `run=10626094`), lifting the full 29-task submission mean to **`0.5169`** (`0` hard zeros, `0` exec-gated).

## License

- Source code, harness, runners, and scripts: **Apache-2.0** ([`LICENSE`](./LICENSE))
- Writeup (`WRITEUP.md`), reports, and figures (`reports/*.svg`): **CC BY 4.0**
