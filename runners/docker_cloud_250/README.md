# PLE on Docker Cloud Sandboxes / Docker Offload ($250 Free Credit)

> **Why Docker Offload for PLE?** Kaggle and Colab notebooks cannot run `dockerd`, so you cannot execute the official PLE evaluator (`eval/run.py`) or `python -m kit check` inside them. **Docker Offload** routes your local `docker` CLI transparently to a managed remote Docker daemon on Docker Cloud, giving you **100% official `eval/run.py`, `verifier_image = "task"`, `kit check`, and `artifacts/manifest.json` compliance** from any laptop or lightweight VM.

---

## 1. Claim the $250 Free Docker Cloud Credit

1. Visit the Docker Sandbox / Cloud promo page:
   - **URL:** https://www.docker.com/c/sbx-promo/
   - **Validity:** Promo credit valid through **January 31, 2027** (subject to Docker account eligibility and promo terms).
2. Sign in (or create) your Docker Hub account and redeem the `$250` credit into your Docker Billing / Cloud organization.
3. Ensure **Docker Desktop** (or Docker Engine + the `docker-offload` CLI plugin) is installed and signed into that account:
   ```bash
   docker login
   docker offload status
   ```
4. Configure your Docker Offload instance size in Docker Desktop (**Settings -> Docker Offload**) or via CLI flags (recommended: **Medium — 4 vCPU / 8 GB RAM** for balanced cost and `--trials 4` parallelism).

---

## 2. Cost & Runway Math ($250 Credit)

| Docker Offload Tier | Specs | Est. Hourly Rate | Total Hours on $250 | Est. Cost per 29-Task Sweep (`--trials 4`, ~12–18h wall) | Full 29-Task Sweeps on $250 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Medium** (Recommended) | 4 vCPU / 8 GB RAM | ~$0.28 / hr | **~892 hrs** | ~$3.36 – $5.04 | **~50 – 74 sweeps** |
| **Large** (Heavy BIM/IFC) | 8 vCPU / 16 GB RAM | ~$0.56 / hr | **~446 hrs** | ~$4.48 – $6.72 (`--trials 6`) | **~37 – 55 sweeps** |

- **Zero-cost inference pairing:** Pair Docker Offload (`~$0.28/hr` covered by `$250` credit) with a free **Kaggle TPU v5e-8** (`20h/wk`) or **Kaggle GPU T4x2** (`30h/wk`) Cloudflare Tunnel via `--model-base-url` for **$0 out-of-pocket** full 29-task dev sweeps with real Docker grading.
- **Official pre-submission pairing:** Point `--env-file local.env` at `MODEL_PROXY_URL` / `google-cloud/gemini-4-neon` (or `google-cloud/gemini-4-hydrogen`) to produce competition-ready `artifacts/manifest.json` bundles and pass `python -m kit check`.

---

## 3. Quick Start

### Option A: Automated Script (Recommended — Auto-Stops on Exit)

The included [`run_ple_docker_offload.sh`](run_ple_docker_offload.sh) script checks/starts Docker Offload, validates `ple-winning-harness`, runs `eval/run.py` in parallel batches (`--trials 4`), runs `kit artifacts` + `kit check`, and **always calls `docker offload stop` on exit via `trap`** so zero idle credit is burned.

```bash
# 1. Against a free Kaggle TPU v5e-8 / GPU T4x2 Cloudflare Tunnel:
export MODEL_API_KEY="<your-tunnel-bearer-key>"
./runners/docker_cloud_250/run_ple_docker_offload.sh \
  --model-base-url "https://<tunnel-id>.trycloudflare.com/v1" \
  --trials 4

# 2. Against official Google-sponsored models (MODEL_PROXY_URL in local.env):
./runners/docker_cloud_250/run_ple_docker_offload.sh \
  --env-file /home/antigravity/ple-repo/local.env \
  --trials 4

# 3. Smoke-test a subset of tasks first:
./runners/docker_cloud_250/run_ple_docker_offload.sh \
  --env-file /home/antigravity/ple-repo/local.env \
  --tasks "data-center-site-model,wind-diaphragm-shear" \
  --trials 2

# 4. Preview exact commands without starting Offload or running eval:
./runners/docker_cloud_250/run_ple_docker_offload.sh --dry-run
```

### Option B: Manual Commands

```bash
# Start Docker Offload (switches active Docker context to cloud)
docker offload start
docker offload status

# Validate submission.yaml and run full official 29-task eval
cd /home/antigravity/ple-repo
uv run python -m kit validate /home/antigravity/ple-winning-harness
uv run python eval/run.py /home/antigravity/ple-winning-harness \
  --env-file local.env \
  --trials 4

# Verify artifacts/manifest.json compliance and run official kit check
uv run python -m kit artifacts /home/antigravity/ple-winning-harness
uv run python -m kit check /home/antigravity/ple-winning-harness

# ALWAYS stop Docker Offload when finished to stop billing
docker offload stop
```

---

## 4. Preventing Idle Billing (Auto-Stop Discipline)

Docker Offload bills per active minute while the cloud session is running—even if no containers are executing.

1. **Always wrap runs with a `trap`:** `run_ple_docker_offload.sh` registers `trap cleanup EXIT INT TERM` so Ctrl-C, errors, or normal completion immediately invoke `docker offload stop`.
2. **Verify shutdown after every session:**
   ```bash
   docker offload stop
   docker offload status
   ```
3. **Configure Docker Desktop auto-idle timeout:** In Docker Desktop -> **Settings -> Docker Offload**, set the idle auto-stop timeout to **10–15 minutes** as a secondary safety net.
4. **Avoid `--keep-running` unless actively debugging:** Only pass `--keep-running` to `run_ple_docker_offload.sh` when you plan to run another command immediately, and run `docker offload stop` as soon as you finish.

---

## 5. Artifacts & Compliance Checklist

After a full 29-task run completes on Docker Offload:
- `ple-winning-harness/artifacts/manifest.json` is automatically generated by `eval/run.py` (unless `--no-export` is set).
- `uv run python -m kit artifacts /home/antigravity/ple-winning-harness` confirms all 29/29 dev tasks have valid deliverables and `< 5,000` files total.
- `uv run python -m kit check /home/antigravity/ple-winning-harness` verifies `submission.yaml`, read-only rootfs Docker build, and live WebSocket smoke check on the cloud daemon.
