# Physical-Engineering's Last Exam (PLE) — Phase 1 Evaluation Report

Generated: **2027-01-02T04:48:36.088Z** · Repository: https://github.com/sahmadrizwan-blip/ple-pe-harness

> **Contamination & Secret Hygiene**: Every solver container ran strictly isolated with **ZERO `tests/**`** mounted and separate per-model API keys (no key sharing, zero raw secrets in code/logs/commits). Official `tests/` scripts were mounted ONLY inside independent Judge sandboxes (`corpus-vault-be597c4933`).

## 1. Executive Summary

- **Docker-Fresh Best Book**: `agy-helium` completed **29/29 verified non-empty ZIP deliverables** (`0` empty), scoring **0.4797** on Opus 5.5 (`29` graded so far) and **0.4384** on AGY-Helium (`29` graded so far).
- **Cross-Judge Calibration (`n = 74` paired tasks)**: Opus 5.5 mean **0.3689** vs AGY-Helium mean **0.3223** (delta `+0.0466`, MAE `0.2256`, Pearson **`r = 0.450`**).
- **Judge Transparency**:
  - **Opus 5.5** (`claude-opus-5-5-default (reasoning=default, official PLE judge setting)`, Kaggle Benchmark AI Credits, runs 10474142, 10474157, 10565048, 10625453, 10625454, 10625455, 10625450, 10625461): settled cost **$7.64**.
  - **Independent AGY-Helium Executable Judge** (`gemini-helium`, 14 waves completed): Executed real official tests/*.py verifiers and weighted rubrics in isolated judge sandboxes using gemini-helium with strict S = 0.4·p + 0.6·[h=1]·O′ hard-constraint scoring.

## 2. Docker-Fresh Leaderboard & Completion Status

| Book | Done | Verified OK | Empty | Unreached | Opus 5.5 (Graded) | Opus 5.5 (/29) | AGY-Helium (Graded) | AGY-Helium (/29) | AGY HC Pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Docker Fresh AGY Helium` | 29/29 | 29 | 0 | 0 | **0.4797** | 0.4797 | **0.4384** | 0.4384 | 11/29 |
| `Docker Fresh AGY Helium (MEP2 Fix)` | 2/29 | 2 | 0 | 27 | **0.1200** | 0.0083 | **0.2692** | 0.0186 | 1/2 |
| `Docker Fresh AGY Helium (MEP3 Fix)` | 2/29 | 2 | 0 | 27 | — | — | — | — | — |
| `Docker Fresh Nemotron VL` | 29/29 | 23 | 6 | 0 | **0.2595** | 0.1790 | **0.1366** | 0.1036 | 1/22 |
| `Docker Fresh OR Nemotron Ultra 550B` | 29/29 | 21 | 8 | 0 | **0.3850** | 0.0266 | **0.1108** | 0.0115 | 0/3 |
| `Docker Fresh AGY Hydrogen` | 29/29 | 23 | 6 | 0 | **0.4347** | 0.2248 | **0.4683** | 0.2584 | 7/16 |
| `Docker Fresh AGY G3.8 Flash` | 29/29 | 6 | 23 | 0 | — | — | **0.2545** | 0.0351 | 0/4 |
| `Docker Fresh Flint v1.1` | 19/29 | 4 | 15 | 10 | **0.0875** | 0.0121 | **0.1427** | 0.0197 | 0/4 |
| `Docker Fresh Gemini Gemma 4 26B` | 29/29 | 14 | 15 | 0 | **0.0200** | 0.0007 | **0.0000** | 0.0000 | 0/1 |
| `Docker Fresh Gemini Gemma 4 31B` | 29/29 | 4 | 25 | 0 | — | — | — | — | — |
| `Docker Fresh G3.5 Flash Lite` | 1/29 | 1 | 0 | 28 | **0.3000** | 0.0103 | **0.0459** | 0.0016 | 0/1 |
| `Docker Fresh Particle-1` | 3/29 | 0 | 3 | 26 | — | — | — | — | — |

![Model Scores Comparison](./fig1_model_scores_comparison.svg)

## 3. Cross-Judge Agreement Analysis (Opus 5.5 vs AGY-Helium)

Why do the two judges diverge (`MAE = 0.2256`, `r = 0.450`)?
- **AGY-Helium Judge** unpacks each deliverable ZIP and *executes* the real official `tests/*.py` verifier scripts in-sandbox, applying strict `S = 0.4·p + 0.6·[h=1]·O'` hard-constraint caps whenever a verifier assertion fails.
- **Opus 5.5 Judge** inspects precheck outputs + real `tests/` rubric excerpts inside Kaggle Benchmarks, scoring slightly higher on `checks` tasks and occasionally stricter on `rubric` synthesis tasks.

![Cross-Judge Scatter](./fig2_judge_agreement_scatter.svg)

## 4. Pipeline Completion & Per-Task Score Heatmap

![Completion Breakdown](./fig3_task_completion_and_modes.svg)

![Per-Task Heatmap](./fig4_per_task_heatmap.svg)

## 5. Earlier Baseline Runs (Separate Cohort — `k4_agy_official` Judge)

| Baseline Book | Completed | Mean (Completed) | Hard-Constraint Notes |
|---|---:|---:|---|
| `h2v2_agy_hydrogen` | 4/29 | 0.5968 | 2/4 HC |
| `muse_ember_h2v2_100t_top` | 29/29 | 0.5671 | 12/29 HC |
| `h2v2_agy_helium` | 16/29 | 0.5138 | 4/16 HC |
| `book4_agy_v10_hydrogen_top` | 25/29 | 0.4535 | 1/25 HC |
| `book2_v10x_multi_helium` | 29/29 | 0.3856 | Prior cohort |
| `book1_v10fix_helium` | 29/29 | 0.3255 | Prior cohort |
| `book4_v10x_apex_helium` | 19/29 | 0.3242 | 4/19 HC |
| `h2v2_nemotron_vl_nim` | 9/29 | 0.2887 | 6/9 HC |
| `book3_v10x_omega_helium` | 29/29 | 0.2816 | Prior cohort |
| `h2v2_g35_flash_lite` | 18/29 | 0.1179 | 0/18 HC |

## 6. Recovery Strategy for Empty & Unreached Tasks (Zero Wasted Runs)

Running any stopped Docker Cloud sandbox with `PLE_FRESH_RUN=0` (zero notebook or harness changes):
1. Checks private Hugging Face (`binterizwan678/ple-harness-checkpoints`) for every task that already has a verified `submission.zip`.
2. **Skips** every verified task immediately.
3. **Automatically retries** every `no_deliverables` (empty) task and completes all **unreached** tasks.
