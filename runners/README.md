# PLE Parallel Execution Runners — Zero-Cost & Free-Trial Playbook (Dec 2026)

> **Core architectural rule:** Docker/Harbor **cannot** run inside Kaggle or Colab notebooks (unprivileged containers, no `dockerd`). Always **decouple model serving** (Kaggle TPU v5e-8 / Colab Pro / Modal GPU) from **task sandbox execution** (Modal Sandboxes or a Docker host running `eval/run.py`).

## Runner Directory Overview

| Directory | Platform & Quota | Primary Model(s) | Key Files |
| :--- | :--- | :--- | :--- |
| [`kaggle_tpu_v5e8/`](kaggle_tpu_v5e8/) | **Kaggle TPU v5e-8** (128 GiB HBM, **20h/wk free**, 9h cap) | `zai-org/GLM-5.3-Flash` (3-bit JAX/Pallas `kaggle-tpu-lab`, 165 tok/s, `-n 3`) & `Qwen/Qwen3.8-27B` (BF16 `vllm-tpu`, 540 tok/s, `-n 8`) | `ple_tpu_v5e8_server_and_runner.ipynb`, `tpu_serve_and_dispatch.py` |
| [`kaggle_gpu_t4x2/`](kaggle_gpu_t4x2/) | **Kaggle GPU T4×2** (32 GB VRAM, **30h/wk free**; +15h/wk Colab Pro link, +30h/wk Pro+ link; 12h cap) | `Qwen/Qwen3.8-27B-AWQ` (vLLM TP=2 FP16/INT4), `Qwen/Qwen4-35B-A3B` (Q4_K_M GGUF CPU-offload), `Qwen3-14B` | `ple_gpu_t4x2_runner.ipynb`, `gpu_t4x2_serve_and_dispatch.py` |
| [`colab_pro/`](colab_pro/) | **Colab Pro / Pro+** (A100-80GB High-RAM, A100-40GB, L4, TPU) | `Qwen/Qwen4-35B-A3B-FP8` (39.7 GB VRAM + 20.5 GB host RAM on A100-80GB) & `Qwen3.8-27B` | `ple_colab_pro_runner.ipynb`, `colab_pro_serve_and_dispatch.py` |
| [`modal_parallel/`](modal_parallel/) | **Modal Sandboxes & GPUs** (`$30/mo` free Starter compute credit, 250 containers) | Pluggable: **(a)** Kaggle/Colab tunnel (free!), **(b)** Modal Model API (`-n 29`), **(c)** `google-cloud/*` proxy | `modal_ple_orchestrator.py`, `modal_vllm_server.py` |

---

## Zero-Cost & Low-Cost Execution Recipes

### Recipe 1: $0 Full Dev Iteration (Kaggle TPU v5e-8 + Modal `$30/mo` Free Credits)
1. **Start the free LLM server on Kaggle TPU v5e-8** (phone + Persona ID verified):
   - Open `kaggle_tpu_v5e8/ple_tpu_v5e8_server_and_runner.ipynb` (Accelerator: **TPU VM v5e-8**).
   - Set Kaggle Secrets: `HF_TOKEN` and `MODEL_API_KEY` (never hardcode keys).
   - Choose `MODEL_PROFILE = "qwen3.8-27b"` (8 parallel streams, ~540 tok/s, fast harness debugging) or `"glm-5.3-flash"` (3 parallel streams, 165 tok/s, high-intelligence validation).
   - Copy the printed Cloudflare Tunnel URL: `https://<id>.trycloudflare.com/v1`.
2. **Launch parallel PLE Sandboxes on Modal** (covered by `$30/mo` Starter credit; ~$0.20/task → ~$5.70 per 29-task sweep):
   ```bash
   modal secret create ple-secrets HF_TOKEN="$HF_TOKEN" MODEL_API_KEY="$MODEL_API_KEY" JUDGE_API_KEY="$JUDGE_API_KEY"
   modal run runners/modal_parallel/modal_ple_orchestrator.py \
     --backend tunnel \
     --model-base-url https://<id>.trycloudflare.com/v1 \
     --model-name GLM-5.3-Flash \
     --concurrency 3 \
     --budget-usd 25.0
   ```
   - **Checkpointing:** `tpu_serve_and_dispatch.py` checkpoints gracefully at **8.5h** (30 min before Kaggle's 9h hard kill), and `modal_ple_orchestrator.py` commits every task's artifacts and `trial_summary.json` to `modal.Volume("ple-eval-artifacts")`.

### Recipe 2: 29-Task Simultaneous Sweep (~$6–$13 Inference + $0 Modal Sandboxes)
When Kaggle TPU weekly quota (20h/wk) is exhausted, run all 29 PLE dev tasks in **one wall-clock wave (`-n 29`)** via Modal Model API:
```bash
# Qwen4-35B-A3B ($0.06/$0.003/$0.36 per 1M tokens -> ~$6.40 for all 29 tasks)
modal run runners/modal_parallel/modal_ple_orchestrator.py \
  --backend modal-api --model-name Qwen4-35B-A3B --concurrency 29

# GLM-5.3-Flash-NVFP4 ($0.15/$0.03/$0.50 per 1M tokens -> ~$12.80 for all 29 tasks)
modal run runners/modal_parallel/modal_ple_orchestrator.py \
  --backend modal-api --model-name GLM-5.3-Flash-NVFP4 --concurrency 29
```

### Recipe 3: Official `google-cloud/*` Pre-Submission Check & Local Docker/GCP Host
- **On a local Docker host or GCP `$300` Free Trial CPU VM** (`c3-standard-16`, ~$0.68/hr → ~440h free):
  ```bash
  # Against your Kaggle TPU / Colab Pro tunnel:
  uv run python eval/run.py ../ple-winning-harness --env-file local.env \
    --model-base-url https://<id>.trycloudflare.com/v1 --trials 3

  # Against official Google-sponsored models (via kit/model_proxy):
  uv run python eval/run.py ../ple-winning-harness --env-file local.env
  ```
- **Or on Modal Sandboxes against `MODEL_PROXY_URL`:**
  ```bash
  modal run runners/modal_parallel/modal_ple_orchestrator.py \
    --backend google-cloud --model-name google-cloud/gemini-4-neon --concurrency 8
  ```

### Recipe 4: High-Leverage Free Grants & Upgrades
- **Google TPU Research Cloud (TRC):** Apply for free Cloud TPU `v5e-8` / `v6e-8` quota (citing open-source Apache 2.0 PLE harness research) for 24/7 unqueued serving with no 9h Kaggle cap.
- **Modal for Academics / Startups:** Up to `$10,000` in free compute credits if affiliated with a university/research lab.
- **Colab Pro (`$9.99/mo`) → Kaggle Account Link:** Adds **+15h/wk Kaggle GPU** (45h/wk total) without burning Colab CUs, plus A100-80GB High-RAM for `Qwen4-35B-A3B-FP8` (39.7 GB VRAM) with Google Drive persistence.

---

## Critical December 2026 Policy Caveats (Do Not Trip Over These!)

1. **GCP `$300` Free Trial (Nov 16, 2026 policy change):** Can **no longer** pay for Vertex AI, Gemini API / AI Studio, MaaS partner models, or free-trial GPUs. Use it **strictly** for GCE CPU VMs running Docker + `eval/run.py` and Cloud Storage.
2. **Modal Starter `$30/mo` Credit (Sept 1, 2026 policy change):** Covers **Modal Functions, Sandboxes, and Serverless GPUs** (`modal_vllm_server.py`, `modal_ple_orchestrator.py`), **NOT** Modal Model APIs (per-token APIs bill out-of-pocket from request #1).
3. **Hugging Face Inference Providers (Autumn 2026):** Free inference tier is **discontinued** (returns HTTP 402). Use HF Hub strictly for storing weights/compile caches.
4. **Kaggle PLE Data Privacy ("Competition Use Only"):** Do **not** send gated PLE task prompts to free hosted APIs that log or train on inputs (e.g., Google AI Studio free tier). Self-hosted Kaggle TPU, Colab Pro, and Modal endpoints keep competition data private.
5. **Cloudflare Tunnel Idle Timeout (100s / 125s):** Always keep `stream=True` enabled in the harness LLM client so SSE chunks/keepalives prevent HTTP 524 disconnects during long reasoning calls.
6. **`verifier_image = "task"`:** 17 of 29 dev tasks build their verifier on top of the task image + `tests/`. Both `eval/run.py` and `modal_ple_orchestrator.py` handle this automatically.
7. **Secrets Hygiene:** Never commit `HF_TOKEN`, `MODEL_API_KEY`, `JUDGE_API_KEY`, or Modal tokens. Always inject via Kaggle Secrets, Colab `userdata`, Modal Secrets (`ple-secrets`), or an untracked `local.env`.
