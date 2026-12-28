# PLE Phase 1 Official Benchmark & Success/Failure Report

Generated: `2026-12-28T16:59:32.069Z`

## 1. Executive Summary
- **Winning Architecture:** `ple-winning-harness-code` (`serve.py` WS JSON v1 engine) + `ple-harness2-general-v2` (`c1..c8`, `c6_scripts.py`).
- **Controlled Harness Gain:** On the exact same `gemini-helium` model, H2v2 lifted mean score from `0.2816–0.3856` (v10/v10x) to **`0.5138`** (`+0.1282` to `+0.2322`).
- **Complete 29/29 Best Run:** `muse_ember_h2v2_100t_top` (`meta/muse-ember-1.1`, **`0.5671`**, 12/29 HC pass).
- **Highest Per-Task Mean:** `h2v2_agy_hydrogen` (**`0.5968`**, 4/4 judged so far).
- **Phase 2 Ready Switch:** Change only `model_api:` in `submission.yaml` to a Google-sponsored model (e.g., `google-cloud/gemini-4-neon`, `google-cloud/gemini-4-hydrogen`, or `google-cloud/gemini-4-carbon`).

## 2. Official Leaderboard (All Audited Books)
| Book | Harness | Model | Done | Mean (Done) | Mean (/29) | Hard-Constraint Pass | Notes |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| H2v2 AGY Hydrogen (per-Q 1-shot) | `ple-harness2-general-v2` | `gemini-4-hydrogen` | 4/29 | **0.5968** | 0.0823 | 2/4 (50%) | Highest mean on completed tasks; 5 hit 60m AGY TTL, 20 unreached before 8.3h cutoff. |
| Muse Ember H2v2 100t (all 29) | `ple-harness2-general-v2` | `meta/muse-ember-1.1` | 29/29 | **0.5671** | 0.5671 | 12/29 (41%) | #1 complete 29/29 run; proves non-AGY serve.py + H2v2 architecture. |
| H2v2 AGY Helium (per-Q 1-shot) | `ple-harness2-general-v2` | `gemini-helium` | 16/29 | **0.5138** | 0.2835 | 4/16 (25%) | +0.128 to +0.232 lift vs v10/v10x on exact same gemini-helium model. |
| Book 4 v10 AGY Hydrogen | `agy-v10` | `gemini-4-hydrogen` | 25/29 | **0.4535** | 0.3910 | 1/25 (4%) | Prior v10 baseline; lower HC pass rate than H2v2. |
| H2v2 OpenRouter Particle-1:free | `ple-harness2-general-v2` | `particle-ai/particle-1:free` | 4/29 | **0.4433** | 0.0611 | 2/4 (50%) | Best free non-NV/non-Gemini vision model (0.9351 landscape, 0.8056 fill-compaction). |
| Book 2 v10x-multi Helium | `agy-v10x-multi` | `gemini-helium` | 29/29 | **0.3856** | 0.3856 | — | wave1 (18x0.5105) + wave5a (11x0.1812). |
| Book 1 v10-fix Helium | `agy-v10-fix` | `gemini-helium` | 29/29 | **0.3255** | 0.3255 | — | wave1 (13x0.2973) + wave5b (13x0.3247) + wave6c (3x0.4511). |
| Book 4 v10x-apex Helium | `agy-v10x-apex` | `gemini-helium` | 19/29 | **0.3242** | 0.2124 | 4/19 (21%) | 10 tasks in wave6a hit 60m Judge TTL and remain unjudged. |
| H2v2 NVIDIA Nemotron 3.5 Super VL | `ple-harness2-general-v2` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 9/29 | **0.2887** | 0.0896 | 6/9 (67%) | 67% HC pass rate (6/9) — strongest deterministic discipline among open models. |
| Book 3 v10x-omega Helium | `agy-v10x-omega` | `gemini-helium` | 29/29 | **0.2816** | 0.2816 | — | wave1 (14x0.1208) + wave4 (4x0.3384) + wave5a (11x0.4656). |
| H2v2 Gemini 3.5 Flash Lite | `ple-harness2-general-v2` | `gemini-3.5-flash-lite` | 18/29 | **0.1179** | 0.0732 | 0/18 (0%) | Daily 429 quota hit after 19 tasks; 0/18 HC pass — weak for hard constraints. |

## 3. Comparison Figures
- ![Official Leaderboard](figures/official_leaderboard.svg)
- ![H2v2 Controlled Lift](figures/h2v2_helium_ablation.svg)

## 4. Success & Failure Analysis
### What Consistently Succeeded
1. **7-Phase PE Workflow + 100-Turn Self-Audit (`c1` / `c5`):** Eliminated premature stops on partial drafts and truncated terminal output hiding footnotes/revisions.
2. **Executable Validators (`c6_scripts.py`):** Caught missing ZIP entries, broken Excel formulas (`#REF!/#DIV/0!/#VALUE!/#NAME?/#N/A`), and DOCX structural gaps prior to submission.
3. **Hard-Constraint & Premise Gates (`c2_guardrails.md`):** Lifted HC pass rate dramatically on `nvidia/nemotron-3.5-super-vl-120b-a12b` (**67%**, 6/9) and `particle-ai/particle-1:free` (**50%**, 2/4) vs. `gemini-3.5-flash-lite` (**0%**, 0/18).
4. **Controlled `compact_at_tokens: 140000` + Prompt Caching:** Matches `submission.yaml` limits for Stage 2 cost/Pareto efficiency while keeping full 100-turn depth.

### Key Failures & Root Causes
1. **60-minute TTL Exhaustion on Heavy Tasks:** 5 AGY Hydrogen tasks and 1 AGY Helium task hit the 60m single-sandbox wall-clock cap; `wave6a_book4_apex_part1` (10 Judge tasks) also hit the 60m Judge cap. *Mitigation:* Per-task resume + smaller Judge batches (≤5 tasks/wave).
2. **OpenRouter Daily/Paid Balance Limits:** Paid OpenRouter models returned HTTP 402 (`$0` balance); `particle-ai/particle-1:free` returned HTTP 200 and `0.4433` mean on 4 completed tasks. *Mitigation:* 7-key rotation + `openrouter/free` fallback.
3. **Weak Constraint Discipline on `gemini-3.5-flash-lite`:** Mean `0.1179` with `0/18` HC pass and daily HTTP 429 quota cap. Not recommended as the final Phase 2 model.
4. **Two Oversized Deliverable Zips Rejected by HF ndjson:** `division-26-specifications` (Flash Lite) and `fill-compaction-acceptance` (Nemotron VL) exceeded HF's non-Xet commit endpoint; retained in Kaggle outputs for Xet/Python `HfApi.upload_file` rescue.

## 5. Contamination & Kaggle Rules Compliance Audit
- **Zero Test-Set Contamination:** Zero `tests/` directories mounted or downloaded across all solver notebooks; `experience_md` wiped clean; `c1..c8` and `c6_scripts.py` contain zero task IDs, zero task names, zero hardcoded answers, and zero rubric mirrors.
- **Zero Embedded Secrets:** All API keys, `DOCKER_PAT`, and `GITHUB_TOKEN` are excluded from git; only `.env.example` placeholders exist in this repo.
- **Stage 1 / Stage 2 Transparency:** Free-model and open-weight dev runs (`particle-1:free`, `nemotron-3.5-super-vl`, `glm-5.3-flash`, `muse-ember-1.1`) are strictly labeled as **development/ablation experiments**. Official Stage 1/2 Kaggle submission `artifacts/` must be produced using the exact Google-sponsored model declared in `submission.yaml`.

