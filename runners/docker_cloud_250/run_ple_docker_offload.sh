#!/usr/bin/env bash
# Run official PLE evaluation (eval/run.py) and kit check on Docker Offload
# using Docker's $250 free Cloud Sandboxes credit, with guaranteed auto-stop
# on exit so zero idle billing occurs.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_SUBMISSION="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DEFAULT_PLE_REPO="/home/antigravity/ple-repo"

SUBMISSION_DIR="${PLE_SUBMISSION_DIR:-$DEFAULT_SUBMISSION}"
PLE_REPO="${PLE_REPO_DIR:-$DEFAULT_PLE_REPO}"
ENV_FILE=""
MODEL_BASE_URL=""
TASKS=""
TRIALS=4
ATTEMPTS=3
OUT_DIR=""
OFFLOAD_CPUS="${OFFLOAD_CPUS:-16}"
OFFLOAD_TTL="${OFFLOAD_TTL:-6h}"
OFFLOAD_IDLE_TIMEOUT="${OFFLOAD_IDLE_TIMEOUT:-20m}"
SKIP_CHECK=0
KEEP_RUNNING=0
DRY_RUN=0
OFFLOAD_STARTED_BY_US=0

if [[ -d "$HOME/.local/bin" && ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
  export PATH="$HOME/.local/bin:$PATH"
fi

usage() {
  cat <<'EOF'
Usage: run_ple_docker_offload.sh [OPTIONS]

Runs PLE validation, eval/run.py, kit artifacts, and kit check on Docker Offload,
automatically stopping Docker Offload on exit (EXIT/INT/TERM) to prevent idle billing.

Options:
  --submission DIR         Path to harness directory (default: ple-winning-harness root)
  --ple-repo DIR           Path to ple-repo checkout (default: /home/antigravity/ple-repo)
  --env-file FILE          Env file for eval/run.py (MODEL_PROXY_URL/KEY, JUDGE_*, etc.)
  --model-base-url URL     OpenAI-compatible tunnel URL (e.g. Kaggle TPU/GPU Cloudflare URL)
  --tasks LIST             Comma-separated dev task IDs (default: all 29 dev tasks)
  --trials N               Parallel tasks/trials at once (default: 4)
  --attempts N             Max attempts per task on evaluator failure (default: 3)
  --out DIR                Output directory for eval/run.py results
  --cpus N                 Docker Offload v0.8+ sandbox CPUs: 1,2,4,8,16,32 (default: 16)
  --ttl DURATION           Docker Offload v0.8+ sandbox TTL (default: 6h)
  --idle-timeout DURATION  Docker Offload v0.8+ idle pause timeout (default: 20m)
  --skip-check             Skip `python -m kit check` after eval/run.py
  --keep-running           Do NOT run `docker offload stop` on exit
  --dry-run                Print planned commands without starting Offload or running eval
  -h, --help               Show this help message and exit

Examples:
  # Kaggle TPU v5e-8 tunnel ($0 inference + $250 Docker Cloud credit):
  ./run_ple_docker_offload.sh --model-base-url https://<id>.trycloudflare.com/v1 --trials 4

  # Official MODEL_PROXY_URL via local.env:
  ./run_ple_docker_offload.sh --env-file /home/antigravity/ple-repo/local.env --trials 4
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --submission)
      SUBMISSION_DIR="$2"
      shift 2
      ;;
    --ple-repo)
      PLE_REPO="$2"
      shift 2
      ;;
    --env-file)
      ENV_FILE="$2"
      shift 2
      ;;
    --model-base-url)
      MODEL_BASE_URL="$2"
      shift 2
      ;;
    --tasks)
      TASKS="$2"
      shift 2
      ;;
    --trials)
      TRIALS="$2"
      shift 2
      ;;
    --attempts)
      ATTEMPTS="$2"
      shift 2
      ;;
    --out)
      OUT_DIR="$2"
      shift 2
      ;;
    --cpus)
      OFFLOAD_CPUS="$2"
      shift 2
      ;;
    --ttl)
      OFFLOAD_TTL="$2"
      shift 2
      ;;
    --idle-timeout)
      OFFLOAD_IDLE_TIMEOUT="$2"
      shift 2
      ;;
    --skip-check)
      SKIP_CHECK=1
      shift
      ;;
    --keep-running)
      KEEP_RUNNING=1
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[error] Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

cleanup() {
  local exit_code=$?
  if [[ "$DRY_RUN" -eq 1 ]]; then
    exit "$exit_code"
  fi
  if [[ "$KEEP_RUNNING" -eq 1 ]]; then
    echo "[offload] --keep-running set; leaving Docker Offload active. Remember to run: docker offload stop"
    exit "$exit_code"
  fi
  if [[ "$OFFLOAD_STARTED_BY_US" -eq 1 ]] || docker offload status >/dev/null 2>&1; then
    echo "[offload] Stopping Docker Offload to prevent idle billing..."
    if docker offload stop; then
      echo "[offload] Docker Offload stopped cleanly."
    else
      echo "[warn] 'docker offload stop' returned non-zero; verify manually with 'docker offload status'." >&2
    fi
  fi
  exit "$exit_code"
}
trap cleanup EXIT INT TERM

run_cmd() {
  echo "+ $*"
  if [[ "$DRY_RUN" -eq 0 ]]; then
    "$@"
  fi
}

# Basic path validation
if [[ ! -d "$SUBMISSION_DIR" ]]; then
  echo "[error] Submission directory not found: $SUBMISSION_DIR" >&2
  exit 1
fi
if [[ ! -d "$PLE_REPO" ]]; then
  echo "[error] ple-repo directory not found: $PLE_REPO" >&2
  exit 1
fi
if [[ -n "$ENV_FILE" && ! -f "$ENV_FILE" ]]; then
  echo "[error] --env-file not found: $ENV_FILE" >&2
  exit 1
fi
if [[ -z "$MODEL_BASE_URL" && -z "$ENV_FILE" && -z "${MODEL_PROXY_URL:-}" ]]; then
  echo "[warn] Neither --model-base-url, --env-file, nor MODEL_PROXY_URL is set." >&2
  echo "[warn] Ensure your environment provides model/judge credentials before eval/run.py runs." >&2
fi

# 1. Verify docker & Docker Offload availability
if [[ "$DRY_RUN" -eq 0 ]]; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "[error] 'docker' CLI is not installed or not on PATH." >&2
    exit 1
  fi
  if ! command -v uv >/dev/null 2>&1; then
    echo "[error] 'uv' CLI is not installed or not on PATH." >&2
    exit 1
  fi

  echo "[offload] Checking Docker Offload status..."
  STATUS_OUT="$(docker offload status 2>&1 || true)"
  echo "$STATUS_OUT"
  if echo "$STATUS_OUT" | grep -qiE "unknown command|is not a docker command"; then
    echo "[error] Docker Offload plugin is not installed. Update Docker Desktop or install docker-offload." >&2
    exit 1
  fi
  if ! echo "$STATUS_OUT" | grep -qiE "running|active|connected|started"; then
    echo "[offload] Docker Offload is not active. Creating/starting sandbox..."
    if docker offload create --help >/dev/null 2>&1; then
      docker offload create \
        --cpus "${OFFLOAD_CPUS}" \
        --ttl "${OFFLOAD_TTL}" \
        --idle-timeout "${OFFLOAD_IDLE_TIMEOUT}"
    else
      docker offload start
    fi
    OFFLOAD_STARTED_BY_US=1
    docker offload status
  else
    echo "[offload] Docker Offload is already active."
  fi
else
  if command -v docker >/dev/null 2>&1 && docker offload create --help >/dev/null 2>&1; then
    echo "[dry-run] Would check 'docker offload status' and run: docker offload create --cpus ${OFFLOAD_CPUS} --ttl ${OFFLOAD_TTL} --idle-timeout ${OFFLOAD_IDLE_TIMEOUT}"
  else
    echo "[dry-run] Would check 'docker offload status' and start if inactive."
  fi
fi

# 2. Validate harness submission.yaml
echo "[step 1/4] Validating submission with kit validate..."
run_cmd uv run --directory "$PLE_REPO" python -m kit validate "$SUBMISSION_DIR"

# 3. Run official eval/run.py in parallel batches
EVAL_CMD=(
  uv run --directory "$PLE_REPO"
  python "${PLE_REPO}/eval/run.py"
  "$SUBMISSION_DIR"
  --trials "$TRIALS"
  --attempts "$ATTEMPTS"
)
if [[ -n "$ENV_FILE" ]]; then
  EVAL_CMD+=(--env-file "$ENV_FILE")
fi
if [[ -n "$MODEL_BASE_URL" ]]; then
  EVAL_CMD+=(--model-base-url "$MODEL_BASE_URL")
fi
if [[ -n "$TASKS" ]]; then
  EVAL_CMD+=(--tasks "$TASKS")
fi
if [[ -n "$OUT_DIR" ]]; then
  EVAL_CMD+=(--out "$OUT_DIR")
fi

echo "[step 2/4] Running official PLE evaluation (trials=${TRIALS}, attempts=${ATTEMPTS})..."
run_cmd "${EVAL_CMD[@]}"

# 4. Verify artifacts/manifest.json compliance
echo "[step 3/4] Checking artifacts/manifest.json compliance..."
run_cmd uv run --directory "$PLE_REPO" python -m kit artifacts "$SUBMISSION_DIR"

# 5. Run full kit check on Docker Offload daemon
if [[ "$SKIP_CHECK" -eq 0 ]]; then
  echo "[step 4/4] Running official kit check..."
  CHECK_CMD=(uv run --directory "$PLE_REPO" python -m kit check "$SUBMISSION_DIR")
  if [[ -n "$ENV_FILE" ]]; then
    CHECK_CMD+=(--env-file "$ENV_FILE")
  fi
  if [[ -n "$MODEL_BASE_URL" ]]; then
    CHECK_CMD+=(--model-base-url "$MODEL_BASE_URL")
  fi
  run_cmd "${CHECK_CMD[@]}"
else
  echo "[step 4/4] Skipping kit check (--skip-check)."
fi

echo "[done] PLE Docker Offload run completed successfully."
