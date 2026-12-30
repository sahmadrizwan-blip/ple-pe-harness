# Phase 1 Writeup: Verification-Gated Physical Engineering Agent Harness (`ple-pe-harness`)

## 1. Executive Summary

`ple-pe-harness` is an Apache-2.0 autonomous engineering agent harness designed for the **Kaggle Physical Engineering (PLE) Benchmark** (`google-research/ple`). Across **12 isolated Kaggle Benchmark audits** using the official judge model (**`anthropic/claude-opus-5-5@default`** at **`reasoningLevel: "default"`**, matching `eval/README.md`) plus **11 independent Gemini Helium AGY cross-judge waves**, our full 29-task Docker-Fresh run (**`google-cloud/gemini-helium`**, including the `mep3-fix` rerun that resolved the deliverable-packaging bug) achieved **`0.5169` strict mean across all 29 tasks** (`checks: 0.5392`, `checks-judge: 0.5200`, `rubric: 0.4971`, **`0` hard zeros**, **`0` exec-gated**; `29/29 ok` via `kit/artifacts.py review()`). Without the `mep3-fix` packaging fix, the original 29-task run scored `0.4797` (`27/29 ok`, `2` MEP tasks capped at `0.10`).

Key engineering findings from Phase 1:
1. **Prompt caching dominates unit economics**: Measured 29/29 runs hit **94.8%–96.9% cache rates** (`103.2M–234.2M` cached vs `5.7M–7.5M` uncached input tokens), bringing full 29-task Muse Ember 1.1 runs down to **`$1.17–$1.84`** and projected Qwen 4 35B A3B `:tee` runs to **`$0.60–$0.98`**.
2. **Official judge-setting robustness**: Re-evaluating identical `docker-fresh-agy-helium` (`29/29`) artifacts at `reasoning=default` (`0.4797`) vs `reasoning=high` (`0.5003`) showed only a **`-0.0206` delta**.
3. **Docker-Fresh parity verified**: `nemotron-3.5-super-vl-120b` scored **`0.2595`** (`n=20`) in strict Docker-Fresh isolation vs **`0.2656`** (`n=16`) in non-Docker `h2v2` (`Δ = -0.0061`).
4. **Root-cause MEP packaging fix (`27/29` → `29/29 ok`)**: Forensic inspection of `final_message.md` revealed Gemini Helium *had* generated `solution.py` on MEP tasks, but `collect_and_package_deliverables()` failed to probe the nested `dc_model__hall_seed...__mep_routing/output/solution.py` paths and allowed an agent-built `submission.zip` to shadow loose files. Patching both bugs and re-running clean Docker-Fresh `agy-helium__mep3-fix` recovered genuine `36,161 B` and `44,258 B` `ifcopenshell` generators, raising official vault-mounted Opus 5.5 (`reasoning=default`) scores to **`0.68`** and **`0.60`**.

---

## 2. System Architecture (`serve.py` + `harness/` + `harness2/`)

The runtime strictly obeys the PLE competition container contract (`uid 1000`, read-only rootfs, `/opt/harness/venv`, 2 CPU / 4 GB RAM, `linux/amd64`):

- **Protocol & Transport (`serve.py`, `harness/protocol.py`)**: Implements the PLE WebSocket JSON v1 agent server using `uv`-managed Python 3.12 dependencies.
- **6-Phase Execution Engine (`harness/engine.py`, `harness/triage.py`)**: Classifies task deliverables and grading modality (`checks`, `checks-judge`, `rubric`), runs disciplined tool-calling loops up to `PLE_MAX_TURNS=100`, enforces retryable self-verification (`PLE_MAX_VERIFY_RETRIES=4`), and checks mandatory deliverable paths before terminating.
- **Context & Vision Budget (`harness/context_mgr.py`)**: Configured for `1,048,576` context window with adaptive compaction at `140,000` tokens, `PLE_MAX_OUTPUT_TOKENS=65536`, `PLE_MAX_ACTIVE_IMAGES=5`, and `PLE_ENABLE_PROMPT_CACHE=1` to protect reasoning headroom and maximize prefix cache hits.
- **Lazy Tooling (`harness/mcp_lazy.py`, `harness/constraints.py`, `harness/verifier_gate.py`)**: Connects to MCP World DB lazily, tracks regulatory/numerical constraints, and gates completion on structural/file verification checks.
- **Zero-Leakage Overlay (`harness2/`)**: Modular prompt/guardrail/skill/script package (`c1_system_prompt.md` through `c8_plugins.json`, `c6_scripts.py`) plus six discipline playbooks under `harness/skills/` (BIM/IFC4, electrical, mechanical, structural/civil, Corrino EQ1, MCP World DB).
- **One-Line Phase 2 Portability**: Switching target models requires changing only line 2 (`model_api`) of `submission.yaml`.

---

## 3. Evaluation Methodology & Official Settings

Per `google-research/ple` `eval/README.md`, `eval/run.py` requests `<model>-judge` so `kit/model_proxy` uses the judge's **standard default reasoning effort** rather than maximum harness reasoning effort. We verified the exact Kaggle Benchmarks target:

- **Judge Model**: `claude-opus-5-5` → `claude-opus-5-5-default` (`versionId: 179`, `anthropic/claude-opus-5-5@default`)
- **Reasoning Level**: `reasoningLevel: "default"`
- **Vault Isolation**: Official `tests/` archive vault (`29/29` tasks) mounted **only** inside isolated judge runs — **never** inside solver containers.
- **Independent Cross-Judge**: `gemini-helium` via AGY `/v1beta/interactions` (`gemini-4-neon` was probed first and returned Free Tier HTTP 429 `limit: 0`, so the runner fell back transparently to `gemini-helium` HTTP 200).

Total settled Kaggle Benchmark spend across both accounts (`rizahmed83` & `drmariarizwan`): **`$14.3506`** (`$11.3866` across 9 official `reasoning=default` runs + `$2.9640` across 3 `reasoning=high` control runs).

![Official Opus 5.5 Breakdown by Grading Mode](./reports/fig5_opus_official_modes.svg)

---

## 4. Complete Results & Controlled Ablations

### 4.1 Official-Setting Opus 5.5 (`reasoning=default`) Leaderboard

| Book / Run | Cohort | Graded (`n`) | Mean (Completed) | Mean (`29`) | `checks` | `checks-judge` | `rubric` | Exec-Gated | Hard 0s |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `docker-fresh-agy-helium` (`+mep3-fix`) | Docker-Fresh | **29/29** | **0.5169** | **0.5169** | **0.5392** (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | **0** | **0** |
| `docker-fresh-agy-helium` (orig) | Docker-Fresh | **29/29** | 0.4797 | 0.4797 | 0.4492 (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | 2 | **0** |
| `muse-ember-harness2` | Harness2 | 18 | **0.4878** | 0.3028 | 0.3700 (`9`) | – | **0.6056** (`9`) | 3 | 2 |
| `docker-fresh-agy-g38-flash` | Docker-Fresh | 4/29 | **0.5425** | 0.0748 | 0.3350 (`2`) | – | **0.7500** (`2`) | 1 | 0 |
| `agy-v10fix-helium` | Baseline | 10 | 0.4780 | 0.1648 | 0.4980 (`5`) | 0.5250 (`2`) | 0.4133 (`3`) | 1 | 0 |
| `muse-realtime-h2-top` | Baseline | 13 | 0.4631 | 0.2076 | 0.3275 (`8`) | – | **0.6800** (`5`) | 3 | 1 |
| `muse-ember-h2v2-100t` | Harness2 | **28/29** | 0.4357 | **0.4207** | 0.4891 (`11`) | **0.5533** (`3`) | 0.3686 (`14`) | 1 | **0** |
| `docker-fresh-agy-hydrogen` | Docker-Fresh | 15/29 | 0.4347 | 0.2248 | 0.4800 (`5`) | 0.4000 (`2`) | 0.4150 (`8`) | 1 | **0** |
| `agy-v10x-helium` | Baseline | 16 | 0.4331 | 0.2390 | **0.5633** (`6`) | 0.5000 (`2`) | 0.3188 (`8`) | 0 | **0** |
| `muse-ember-h2v3-100t` | Harness2 | **28/29** | 0.4071 | 0.3931 | 0.3136 (`11`) | 0.5167 (`3`) | 0.4571 (`14`) | 4 | 1 |
| `docker-fresh-or-nemotron-ultra` | Docker-Fresh | 2/29 | 0.3850 | 0.0266 | 0.4400 (`1`) | 0.3300 (`1`) | – | 0 | 0 |
| `docker-fresh-g35-lite` | Docker-Fresh | 1/29 | 0.3300 | 0.0114 | – | 0.3300 (`1`) | – | 0 | 0 |
| `nemotron-3.5-super-vl-h2v2` | Baseline | 16 | 0.2656 | 0.1466 | 0.0240 (`5`) | – | 0.3755 (`11`) | 5 | 2 |
| `docker-fresh-nemotron-vl` | Docker-Fresh | 20/29 | 0.2595 | 0.1790 | 0.1320 (`5`) | 0.0467 (`3`) | 0.3658 (`12`) | 3 | 2 |
| `docker-fresh-agy-helium-mep3` (`vault=True`) | Docker-Fresh | 2/29 | **0.6400** | 0.0441 | **0.6400** (`2`) | – | – | **0** | 0 |
| `docker-fresh-agy-helium-mep2` | Docker-Fresh | 2/29 | 0.1200 | 0.0083 | 0.1200 (`2`) | – | – | 2 | 0 |
| `agy-v11-nvidia-vl` | Baseline | 12 | 0.0583 | 0.0241 | 0.0350 (`4`) | 0.0250 (`2`) | 0.0850 (`6`) | 0 | 1 |
| `docker-fresh-gemini-gemma4-26b` | Docker-Fresh | 1/29 | 0.0200 | 0.0007 | 0.0200 (`1`) | – | – | 0 | 0 |

### 4.2 Controlled Experiments

1. **Judge Reasoning Effort (`default` vs `high`)**:
   - `docker-fresh-agy-helium` (`29/29`): `0.4797` (`default`, `$1.8348`) vs `0.5003` (`high`, combined `b1`+`b3`: `$2.2371`) → `Δ = -0.0206`.
   - `docker-fresh-nemotron-vl` (`13` overlapping early tasks): `0.3323` (`high`, `b2`) vs `0.2595` (`default`, `20` tasks including 7 harder additions).
2. **Environment Isolation (`Docker-Fresh` vs non-Docker `h2v2`)**:
   - `nemotron-3.5-super-vl-120b`: `0.2595` (`n=20`, Docker-Fresh) vs `0.2656` (`n=16`, `h2v2`) → `Δ = -0.0061`, confirming minimal harness drift.
3. **Harness2 Iteration (`h2v2-100t` vs `h2v3-100t` on Muse Ember, both `28/29`)**:
   - `h2v2-100t` outperformed `h2v3-100t` overall (`0.4357` vs `0.4071`, `0` vs `1` hard zero, `1` vs `4` exec-gated) driven by stronger `checks` (`0.4891` vs `0.3136`), whereas `h2v3-100t` lifted `rubric` (`0.4571` vs `0.3686`). Merging `h2v2`'s deterministic verification gates with `h2v3`'s memo/rubric structure is a clear Phase 2 lever.
4. **Open-Weights Viability**:
   - `or-nemotron-ultra-550b` opened strongly (`wind-diaphragm-shear: 0.44`, `eor-review-corrections: 0.33`, mean `0.3850` on its first 2 Docker-Fresh tasks).
   - `nemotron-3.5-super-vl-120b` showed solid `rubric` writing (`0.3658`) but struggled on strict numerical `checks` (`0.1320`) and `checks-judge` (`0.0467`).
   - Early `gemma-4-26b` (`0.0200` on `wind-diaphragm-shear`) and `flint-v1.1` (`0.0875` at `high`, `n=4`) lagged significantly on tool-calling/code-execution tasks.

![Model Scores Comparison](./reports/fig1_model_scores_comparison.svg)

---

## 5. Cross-Judge Calibration (Opus 5.5 vs Gemini Helium AGY)

Across **`n = 65` paired tasks** spanning `11` completed Gemini Helium AGY waves:
- **Opus 5.5 mean**: `0.3897`
- **AGY Helium mean**: `0.3493`
- **Mean bias (`Δ`)**: `+0.0404` (AGY slightly stricter on average)
- **MAE**: `0.2313`
- **Pearson `r`**: `0.407`

Moderate correlation (`r = 0.407`) highlights why **official Opus 5.5 (`reasoning=default`) with the real `tests/` vault** is essential for final calibration: independent LLM judges agree on broad quality tiers and catch distinct rubric defects (e.g., missing `.docx` format or citation dates), while disagreeing sharply on exec-gated/numerical tolerances when exact verifier outputs differ.

![Cross-Judge Agreement Scatter](./reports/fig2_judge_agreement_scatter.svg)

---

## 6. Failure Analysis & Honest Gaps

1. **Missing mandatory `solution.py` on 2 MEP routing tasks (`data-hall-mep-routing`, `data-hall-mep-routing-offset`)**:
   - In `eval/dev_set.yaml`, both tasks require `/app/files/dc_model__hall_seed000_d000__mep_routing/output/solution.py` and `/app/files/dc_model__hall_seed005_d100__mep_routing/output/solution.py`.
   - Neither `agy-helium__h2v2-oneshot` nor the targeted `mep2-fix` retry emitted `solution.py` — both emitted valid IFC4 `.ifc` models + `reconciliation.json` (`7,420` and `9,071` entities), triggering `cap_missing_mandatory_0.15` (`0.12` each on `mep2-fix` vs `0.10` original).
   - **Root cause & fix (`mep3-fix`)**: Inspecting `final_message.md` proved the solver *had* authored `solution.py`, while `collect_and_package_deliverables()` omitted explicit `dc_model__hall_seed.../output/solution.py` probes and let agent-built `submission.zip` drop loose `real_changed` files. After fixing both bugs in `src/lib/h2v2FiveModelGenerator.ts` and running a clean Docker-Fresh `agy-helium__mep3-fix` rerun (zero `tests/**`), both tasks exported real `solution.py` (`36,161 B` and `44,258 B`, AST-valid, `ifcopenshell`) alongside valid IFC4 models (`6,998` and `7,755` entities) and `reconciliation.json`. Official vault-mounted Opus 5.5 (`reasoning=default`, `run=10626094`) scored **`0.68`** and **`0.60`** (`missing_mandatory: []`, `stub_detected: false`, `exec_gate: null`), bringing `artifacts/` to **`29/29 ok`** (`problems: []`, `warnings: []`, `provenance.edited: []`).
   - **Phase 2 fix**: Add a hard `output/solution.py` presence check inside `harness/verifier_gate.py` so the solver cannot finalize MEP routing tasks until a runnable generator script is written and executed cleanly.
2. **File-format mismatches on rubric tasks**: AGY cross-judge audits flagged cases where strong substantive memos were submitted only in Markdown instead of required `.docx` deliverables (e.g., `landscape-sheet-revision`). Adding explicit `.docx` extension checks in the pre-exit gate recovers easy rubric points.
3. **Containerized artifact layout drift**: One older dataset (`agy-v10x-apex-helium`) used a non-standard directory nesting and yielded `0` readable tasks in automated judging. All Phase 1 submissions use exact `format: 1` `artifacts/manifest.json` verified via `kit/artifacts.py review()`.

![Task Completion and Modes](./reports/fig3_task_completion_and_modes.svg)
![Per-Task Heatmap](./reports/fig4_per_task_heatmap.svg)

---

## 7. Token & Cost Economics (OpenRouter Measured & Projected)

From completed 29/29 Muse Ember 1.1 `harness2` runs, we measured three full-benchmark token envelopes:
- **Low**: `5.639M` uncached input / `102.563M` cache read / `1.622M` output → **`$1.17`**
- **Mid**: `5.688M` uncached input / `103.204M` cache read / `1.921M` output → **`$1.28`** (94.8% cache hit)
- **High**: `7.507M` uncached input / `234.180M` cache read / `2.424M` output → **`$1.84`** (96.9% cache hit)

Projecting live OpenRouter pricing onto those identical 29-task envelopes gives:
- **`qwen/qwen4-35b-a3b`**: `$1.23–$2.03` std (`$0.67–$1.13` `:batch`, `$0.60–$0.98` `:tee`)
- **`z-ai/glm-5.3-flash`**: `$2.37–$4.68` std (`$1.16–$2.45` `:batch`)
- **`z-ai/glm-5.3` main**: `$10.80–$22.26` std

![OpenRouter Cost and Cache Projections](./reports/fig6_cost_and_cache_projections.svg)

---

## 8. Contamination Hygiene, Secrets & Reproducibility

- **Zero Test Leakage**: `tests/**` archives are never mounted inside solver containers and never included in this repository.
- **Zero Secrets**: All published files pass automated secret-pattern scanning (`assertNoEmbeddedSecrets`) before committing.
- **License Compliance**: Code is verbatim **Apache-2.0** (`LICENSE`); this writeup and figures under `reports/` are **CC BY 4.0**.
- **Artifact Integrity**: `artifacts/manifest.json` (`format: 1`) passes `google-research/ple` `kit/artifacts.py review()` with **`problems: []`**, **`warnings: []`**, **`provenance.edited: []`**, and **`29/29 ok`, `0 empty`**.

## 9. Phase 2 Roadmap

1. **Mandatory-path pre-exit gate (`harness/verifier_gate.py`)**: Enforce `solution.py` generation and execution for IFC/MEP routing tasks and required `.docx` extensions for memo deliverables before exiting the turn loop.
2. **Merge `h2v2` + `h2v3` strengths**: Combine `h2v2`'s stronger deterministic `checks` execution (`0.4891`) with `h2v3`'s stronger `rubric` structure (`0.4571`).
3. **Final Google-sponsored model sweep**: Flip only `model_api` in `submission.yaml` to evaluate `gemini-helium`, `gemini-4-hydrogen`, and `gemini-4-neon` (once available on target tier) via `python -m kit check .` on a Docker host.
4. **Full Kaggle Phase 2 submission**: Execute on official hidden eval with deterministic container builds and unchanged `serve.py`.
