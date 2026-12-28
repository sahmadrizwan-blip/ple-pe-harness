# Antigravity CLI (`agy` 1.4.10) on Gemini 4 Hydrogen & Private Gemma-4-26B Self-Hosting

Concise technical playbook for:
1. Running Google's official `agy` 1.4.10 harness on `google-cloud/gemini-4-hydrogen`.
2. Avoiding OpenRouter `:free` and free Gemini API key rate-limit & PLE NDA/data-retention traps.
3. Self-hosting `google/gemma-4-26b-a4b-it` privately at **$0 cost** on **Kaggle GPU T4x2 (32 GB VRAM)** or **Kaggle TPU v5e-8 (128 GiB HBM)**.

---

## 1. Running `agy` 1.4.10 with `google-cloud/gemini-4-hydrogen`

`ple-repo/sample_submissions/agy-gemini/` installs the pinned `agy` **1.4.10** binary and bridges task tools (`shell`, `read_file`, `write_file`, `edit_file`) plus task MCP servers into the task container.

### `-byom` Dynamic Thinking Budget & `AGY_CONTEXT_WINDOW=1048576`

- `agy` 1.4.10's built-in `CATALOG` contains `gemini-4-argon`, `gemini-3.8-flash`, `gemini-3.7-flash`, `gemini-3.6-flash`, and `gemini-3.1-pro`.
- Because `gemini-4-hydrogen` is **not** in that built-in list, `serve.py` automatically registers it as a custom model (`gemini-4-hydrogen-byom`) in `settings.json` (`customModelsConfig`):
  - **Dynamic thinking budget:** `-byom` models use `agy`'s dynamic thinking budget rather than static `AGY_EFFORT` (`low`/`medium`/`high`) suffixes.
  - **1M context window compaction:** Setting `AGY_CONTEXT_WINDOW: "1048576"` tells `serve.py` to set the custom model's token budget to `max(W - 70000, W / 2 + 70000)` = `978,576`, so `agy` triggers automatic context compaction ~70,000 tokens below the 1M ceiling instead of overflowing.
- Drop [`submission_agy_hydrogen.yaml`](submission_agy_hydrogen.yaml) into a copy of `ple-repo/sample_submissions/agy-gemini/` as `submission.yaml`:
  ```bash
  cp -r /home/antigravity/ple-repo/sample_submissions/agy-gemini ./agy-hydrogen
  cp runners/agy_hydrogen_and_gemma4/submission_agy_hydrogen.yaml ./agy-hydrogen/submission.yaml
  uv run --directory /home/antigravity/ple-repo python -m kit validate ./agy-hydrogen
  ```

### Why Progressive Workspace Reading Beats 1-Shot Data-Pack Dumping

Never concatenate an entire PLE task folder (PDFs, DXFs, IFCs, spreadsheets, CSVs) into the initial prompt or a single giant tool response. Always inspect the directory tree first and read files progressively with targeted `shell`/`read_file` calls to avoid four hard runtime ceilings:

| Failure Mode | Exact Limit | What Happens on 1-Shot Dumping | Progressive Reading Fix |
| :--- | :--- | :--- | :--- |
| **`MAX_ARGV_PROMPT`** | `100_000` bytes (100 KB; Linux `MAX_ARG_STRLEN` = 128 KiB) | Prompts > 100 KB cannot pass via `-p` argv (forced onto `--input-format stream-json` stdin) and bloat turn-1 context immediately. | Keep the initial prompt strictly to the task instruction + path pointers; inspect workspace files via `mcp_*_shell` / `mcp_*_read_file`. |
| **WebSocket Frame Limit** | `16 MiB` (`MAX_FRAME_BYTES`) | Giant base64 image dumps or massive file reads exceed the PLE WS v1 16 MiB frame cap and drop the `taskbridge` relay connection. | Read files in bounded slices, extract text/vectors via Python in the task container, and resize/page-select drawings before visual inspection. |
| **Serve Container RAM** | `4 GB` RAM (`~300–400 MB` baseline per `agy` session) | Loading multi-megabyte JSON/image payloads into `agy` + `task_mcp.py` spikes RSS and triggers container OOM kills under concurrent trials. | Process large CAD/IFC/PDF datasets inside the task container with `python3` scripts and return compact structured summaries. |
| **Eager MCP Schema Overhead** | `~75k` input tokens (e.g., 264 tools) | `agy-gemini` registers task MCP servers with `"eager": true`, injecting ~75k tokens of tool schemas on **every** turn. Combined with a 1-shot dump, context hits compaction/OOM rapidly. | Keep per-turn tool outputs small (`head`/filtered queries), compact intermediate calculations into files on disk, and avoid echoing raw dumps into conversation history. |

---

## 2. Why OpenRouter `:free` Gemma-4 & Free Gemini API Keys Fail PLE

Do **not** use OpenRouter `:free` endpoints or unpaid Google AI Studio / Gemini API keys for PLE dev sweeps:

1. **Severe Rate-Limit Traps:**
   - **OpenRouter `:free` routes** (e.g., `google/gemma-4-*:free`) enforce strict RPM/RPD caps (typically ~20 RPM and low daily request ceilings) and suffer frequent `429` / `503` upstream saturation. A single 29-task PLE agent sweep generates thousands of sequential tool turns and stalls or aborts mid-task.
   - **Free Gemini API keys (AI Studio unpaid tier)** enforce tight RPM/TPM/RPD quotas that cannot sustain parallel multi-turn engineering loops (`--trials 4`), triggering repeated `RESOURCE_EXHAUSTED` backoffs and task timeouts.
2. **PLE NDA & Data-Retention Traps:**
   - Kaggle PLE competition tasks are gated under **"Competition Use Only"** / NDA confidentiality rules.
   - **OpenRouter `:free`** upstream providers commonly log prompts and completions for model evaluation/training unless paid **Zero Data Retention (ZDR)** routing is enabled.
   - **Free Google AI Studio / Gemini API** terms permit Google to log and use unpaid-tier prompts/outputs to improve products.
   - **Safe alternatives:** Only send gated PLE tasks to (a) official competition `MODEL_PROXY_URL` (`google-cloud/*`), (b) paid ZDR enterprise endpoints, or (c) **self-hosted open-weights models** running inside your own private Kaggle/Colab/Modal session.

---

## 3. Self-Hosting `google/gemma-4-26b-a4b-it` Privately for Free

`google/gemma-4-26b-a4b-it` (26B total parameters, ~4B active MoE parameters per token) delivers fast agentic decode and strong tool-calling while keeping 100% of PLE competition data inside your private compute session.

### Option A: Kaggle GPU T4x2 (32 GB VRAM, 30h/wk Free, 12h Cap)

Use the ready-to-run notebook [`kaggle_gemma4_26b_t4x2.ipynb`](kaggle_gemma4_26b_t4x2.ipynb):

- **Hardware notes (Turing `sm_75`):** T4 GPUs do **not** have native BF16 or FP8 Tensor Cores.
  - **Recommended:** 4-bit **AWQ** (W4A16 Marlin) or **`bitsandbytes` 4-bit** (`--dtype half --tensor-parallel-size 2`) fits comfortably in ~14–16 GB VRAM across the 2×16 GB T4s, leaving ~14–16 GB for KV cache and multimodal inputs.
  - **FP8 caveat:** An FP8 checkpoint can only run on T4 via software dequantization to FP16 (higher memory/latency); prefer 4-bit AWQ or `bitsandbytes` on T4x2.
- **Security & Tunneling:** The notebook loads `HF_TOKEN` and `MODEL_API_KEY` from **Kaggle Secrets** (or generates an ephemeral `MODEL_API_KEY` per session), enforces Bearer authentication on vLLM (`--api-key`), and exposes an HTTPS endpoint via `cloudflared` (`https://<id>.trycloudflare.com/v1`).
- **Connecting to `eval/run.py`:**
  ```bash
  export MODEL_API_KEY="<your-kaggle-secret-key>"
  uv run --directory /home/antigravity/ple-repo python /home/antigravity/ple-repo/eval/run.py \
    /home/antigravity/ple-winning-harness \
    --model-base-url "https://<id>.trycloudflare.com/v1" \
    --trials 2
  ```

### Option B: Kaggle TPU v5e-8 (128 GiB HBM, 20h/wk Free, 9h Cap)

When you have Kaggle TPU v5e-8 quota available, `google/gemma-4-26b-a4b-it` fits in **full unquantized BF16** (~52 GB weights across 128 GiB HBM, leaving ~76 GiB for KV cache and high concurrency):

```bash
# Inside a Kaggle TPU VM v5e-8 session (with HF_TOKEN & MODEL_API_KEY from Kaggle Secrets):
python -m vllm.entrypoints.openai.api_server \
  --model google/gemma-4-26b-a4b-it \
  --served-model-name gemma-4-26b-a4b-it \
  --dtype bfloat16 \
  --tensor-parallel-size 8 \
  --max-model-len 65536 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --api-key "$MODEL_API_KEY" \
  --host 127.0.0.1 --port 8000
```

Expose port `8000` with `cloudflared tunnel --url http://127.0.0.1:8000` (same Bearer-auth pattern as `runners/kaggle_tpu_v5e8/`), and pair it with `runners/docker_cloud_250/run_ple_docker_offload.sh --model-base-url https://<id>.trycloudflare.com/v1 --trials 4` for a **$0, 100% NDA-safe** full 29-task dev sweep.
