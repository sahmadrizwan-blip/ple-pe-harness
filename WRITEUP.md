# Phase 1 Writeup: Verification-Gated Physical Engineering Agent Harness (`ple-pe-harness`)

## 1. Executive Summary

`ple-pe-harness` is an Apache-2.0 autonomous engineering agent harness designed for the **Kaggle Physical Engineering (PLE) Benchmark** (`google-research/ple`). Across **12 isolated Kaggle Benchmark audits** using the official judge model (**`anthropic/claude-opus-5-5@default`** at **`reasoningLevel: "default"`**, matching `eval/README.md`) plus **14 independent AGY-Helium executable cross-judge waves**, our full 29-task Docker-Fresh submission book (**`google-cloud/gemini-helium`**, executed via AGY Helium with the `mep3-fix` packaging upgrade) achieved **`0.5169` strict mean across all 29 tasks** (`checks: 0.5392`, `checks-judge: 0.5200`, `rubric: 0.4971`, **`0` hard zeros**, **`0` exec-gated**; `29/29 ok` via `kit/artifacts.py review()`). On the independent AGY-Helium executable verifier, the 29-task baseline scored **`0.4384`** (`11/29` hard constraints passed; incremental evaluation of the 2 `mep3-fix` upgrades is underway).

Key engineering findings from Phase 1:
1. **Prompt caching dominates unit economics**: Measured 29/29 runs hit **94.8%–96.9% cache rates** (`103.2M–234.2M` cached vs `5.7M–7.5M` uncached input tokens), reducing full 29-task run costs to **`$1.17–$1.84`** on reference runs and projected **`$0.60–$0.98`** on Qwen 4 35B A3B `:tee`.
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

Per `google-research/ple` `eval/README.md`, `eval/run.py` requests `<model>-judge` so `kit/model_proxy` uses the judge's **standard default reasoning effort** rather than maximum harness reasoning effort. We evaluated all primary deliverables under **two complementary judges**:

1. **Official Primary Judge — Claude Opus 5.5 (`reasoning=default`)**:
   - **Target**: `claude-opus-5-5` → `claude-opus-5-5-default` (`anthropic/claude-opus-5-5@default`, `reasoningLevel: "default"`).
   - **Vault Isolation**: Official `tests/` archive vault (`29/29` tasks) mounted **only** inside isolated judge runs — **never** inside solver containers.
2. **Independent Secondary Judge — AGY-Helium Executable Verifier (`gemini-helium`)**:
   - Unpacks each deliverable ZIP in an isolated judge sandbox with `tests/` mounted, executes the actual `tests/*.py` verification scripts directly, and applies the official `S = 0.4·p + 0.6·[h=1]·O′` hard-constraint scoring rule across **14 completed waves** (with incremental waves `df_w15`–`df_w19` running for newly completed deliverables).

Total settled Kaggle Benchmark spend across primary and partner evaluation accounts: **`$14.3506`** (`$11.3866` across 9 official `reasoning=default` runs + `$2.9640` across 3 `reasoning=high` control runs).

![Official Opus 5.5 Breakdown by Grading Mode](./reports/fig5_opus_official_modes.svg)

---

## 4. Complete Results & Controlled Ablations

### 4.1 Primary Book & Nemotron Results (Both Judges)

| Book / Run | Verified OK | Opus 5.5 `default` (Graded) | **Opus 5.5 (`/29`)** | `checks` | `checks-judge` | `rubric` | AGY-Helium Judge (Graded) | AGY HC Pass |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`docker-fresh-agy-helium` (`+mep3-fix`)** | **29/29** | **0.5169** (`29`) | **0.5169** | **0.5392** (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | **0.4384** (`29`, pre-MEP3)* | 11/29 |
| `docker-fresh-agy-helium` (orig) | 29/29 | 0.4797 (`29`) | 0.4797 | 0.4492 (`12`) | 0.5200 (`3`) | 0.4971 (`14`) | 0.4384 (`29`) | 11/29 |
| `docker-fresh-agy-helium-mep3` (2 MEP tasks) | 2/2 | **0.6400** (`2`) | 0.0441 | **0.6400** (`2`) | – | – | Wave 15 running | – |
| **`docker-fresh-nemotron-vl` (`h2v2`)** | **23/29** | 0.2595 (`20`) | 0.1790 | 0.1320 (`5`) | 0.0467 (`3`) | 0.3658 (`12`) | 0.1366 (`22`, `0.1036`/29) | 1/22 |

- **Nemotron Completion Status**: `nvidia/nemotron-3.5-super-vl-120b` currently has **23/29** verified deliverables on the Docker-Fresh `h2v2` cohort (`20` graded on Opus 5.5 `default`, `22` graded on AGY-Helium). The remaining **6 pending tasks** (`data-center-site-model`, `data-hall-device-takeoff`, `data-hall-mep-routing`, `data-hall-mep-routing-offset`, `fire-test-validation-memo`, `seismic-diaphragm-shear`) are actively running (`PLE_FRESH_RUN=0`) for an updated follow-up re-submission once completed.

### 4.2 Other Models Evaluated on the Same Docker-Fresh Cohort (Short Summary)

To assess harness portability across model families without over-indexing on incomplete secondary sweeps, we report concise dual-judge figures for other models run under the same Docker-Fresh protocol (falling back to AGY-Helium executable scores where Opus 5.5 runs are not yet complete):

| Model (Docker-Fresh `h2v2` Cohort) | Verified OK | Opus 5.5 `default` | AGY-Helium Executable Judge | AGY HC Pass |
| :--- | ---: | ---: | ---: | ---: |
| `agy-hydrogen` (`gemini-4-hydrogen`) | 23/29 | 0.4347 (`n=15`, `0.2248`/29) | **0.4683** (`n=16`, `0.2584`/29) | 7/16 |
| `or-nemotron-ultra-550b` | 21/29 | 0.3850 (`n=2`, `0.0266`/29) | 0.1108 (`n=3`, `0.0115`/29) | 0/3 |
| `agy-g38-flash` (`gemini-3.8-flash`) | 6/29 | 0.5425 (`n=4`, `0.0748`/29) | 0.2545 (`n=4`, `0.0351`/29) | 0/4 |
| `flint-v1.1` | 4/29 | 0.0875 (`n=4`, `high` ctrl) | 0.1427 (`n=4`, `0.0197`/29) | 0/4 |
| `g35-flash-lite` | 1/29 | 0.3300 (`n=1`, `0.0114`/29) | 0.0459 (`n=1`, `0.0016`/29) | 0/1 |
| `gemma-4-26b` | 14/29 | 0.0200 (`n=1`, `0.0007`/29) | 0.0000 (`n=1`) | 0/1 |
| `gemma-4-31b` | 4/29 | – | Wave 19 queued | – |

*(Earlier non-Docker Harness2 reference runs: `muse-ember-h2v2-100t` `0.4357` [`28/29` Opus `default`], `muse-ember-h2v3-100t` `0.4071` [`28/29` Opus `default`], `muse-ember-harness2` `0.4878` [`18` Opus `default`].)*

### 4.3 Controlled Experiments

1. **Judge Reasoning Effort (`default` vs `high`)**:
   - `docker-fresh-agy-helium` (`29/29`): `0.4797` (`default`, `$1.8348`) vs `0.5003` (`high`, combined `b1`+`b3`: `$2.2371`) → `Δ = -0.0206`.
2. **Environment Isolation (`Docker-Fresh` vs non-Docker `h2v2`)**:
   - `nemotron-3.5-super-vl-120b`: `0.2595` (`n=20`, Docker-Fresh) vs `0.2656` (`n=16`, `h2v2`) → `Δ = -0.0061`, confirming minimal harness drift.
3. **Harness2 Iteration (`h2v2-100t` vs `h2v3-100t` on Muse Ember, both `28/29`)**:
   - `h2v2-100t` outperformed `h2v3-100t` overall (`0.4357` vs `0.4071`, `0` vs `1` hard zero, `1` vs `4` exec-gated) driven by stronger `checks` (`0.4891` vs `0.3136`), whereas `h2v3-100t` lifted `rubric` (`0.4571` vs `0.3686`).

![Model Scores Comparison](./reports/fig1_model_scores_comparison.svg)

---

## 5. Cross-Judge Calibration & How the Two Judges Behave

Across **`n = 74` paired tasks** spanning **14 completed AGY-Helium waves**:
- **Opus 5.5 (`reasoning=default`) mean**: `0.3689`
- **AGY-Helium Executable Judge mean**: `0.3223`
- **Mean bias (`Δ`)**: `+0.0466` (AGY-Helium is stricter on average)
- **MAE**: `0.2256`
- **Pearson `r`**: **`0.450`**

### Behavioral Differences Between Judges
- **AGY-Helium Executable Judge** unpacks each deliverable ZIP inside an isolated sandbox and *executes* the official `tests/*.py` verifier scripts directly. Any failing numerical assertion or missing dependency immediately trips the hard-constraint cap (`S = 0.4·p + 0.6·[h=1]·O′`), pulling scores sharply down on `checks` tasks (which explains why Nemotron VL drops from `0.2595` on Opus 5.5 to `0.1366` with `1/22` HC on AGY-Helium).
- **Official Opus 5.5 (`reasoning=default`)** inspects mounted `tests/` rubric criteria + precheck outputs inside Kaggle Benchmarks. It is slightly less punitive on minor sandbox/library execution quirks on `checks`, while being markedly stricter on **core engineering conclusions** in `rubric` memos (e.g., heavily penalizing reversed go/no-go determinations or missed regulatory clauses even when formatting and arithmetic are clean).
- Together, the two judges expose complementary failure modes: AGY-Helium catches executable/schema/hard-constraint regressions, while Opus 5.5 catches forensic reasoning and verdict reversals.

![Cross-Judge Agreement Scatter](./reports/fig2_judge_agreement_scatter.svg)

---

## 6. Failure Analysis & Honest Gaps

1. **Missing mandatory `solution.py` on 2 MEP routing tasks (`data-hall-mep-routing`, `data-hall-mep-routing-offset`)**:
   - In `eval/dev_set.yaml`, both tasks require `/app/files/dc_model__hall_seed000_d000__mep_routing/output/solution.py` and `/app/files/dc_model__hall_seed005_d100__mep_routing/output/solution.py`.
   - **Root cause & fix (`mep3-fix`)**: Inspecting `final_message.md` proved the solver *had* authored `solution.py`, while `collect_and_package_deliverables()` omitted explicit nested `output/solution.py` probes and let agent-built `submission.zip` drop loose `real_changed` files. After fixing both bugs and running a clean Docker-Fresh `agy-helium__mep3-fix` rerun (zero `tests/**`), both tasks exported real `solution.py` (`36,161 B` and `44,258 B`, AST-valid, `ifcopenshell`) alongside valid IFC4 models (`6,998` and `7,755` entities) and `reconciliation.json`. Official vault-mounted Opus 5.5 (`reasoning=default`, `run=10626094`) scored **`0.68`** and **`0.60`**, bringing `artifacts/` to **`29/29 ok`** (`problems: []`, `warnings: []`, `provenance.edited: []`).
2. **File-format mismatches on rubric tasks**: Cross-judge audits flagged cases where strong memos were submitted only in Markdown instead of required `.docx` deliverables (e.g., `landscape-sheet-revision`). Adding explicit `.docx` extension checks in the pre-exit gate recovers easy rubric points.
3. **Forensic lock-in vs quantitative rigor trade-off**: Heavy early-write scaffolding improves quantitative `checks` but can cause premature conclusion lock-in on forensic `rubric` tasks—motivating our Phase 2 modality-aware 4-stage architecture.

![Task Completion and Modes](./reports/fig3_task_completion_and_modes.svg)
![Per-Task Heatmap](./reports/fig4_per_task_heatmap.svg)

---

## 7. Token & Cost Economics (OpenRouter Measured & Projected)

From completed 29/29 `harness2` runs, we measured three full-benchmark token envelopes:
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

1. **Modality-Aware 4-Stage Architecture (`6h` Docker ceiling / `5h 20m` soft guard)**: Separate clean Evidence-First forensic solving on `rubric` tasks from heavy deterministic `params.json` + CAD/MEP verification on `checks` tasks, with atomic Never-Empty checkpointing after every stage and harness-driven context-threshold respins.
2. **Mandatory-path pre-exit gate (`harness/verifier_gate.py`)**: Enforce `solution.py` generation and execution for IFC/MEP routing tasks and required `.docx` extensions for memo deliverables before exiting.
3. **Final Google-sponsored model sweep**: Evaluate `gemini-helium` and `gemini-4-neon` via `python -m kit check --cancel-test .` on a Docker host and re-submit once the upgraded harness surpasses `0.5169`.
