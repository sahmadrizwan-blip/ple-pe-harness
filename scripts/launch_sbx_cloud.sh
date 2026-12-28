#!/usr/bin/env bash
# Two-container PLE Docker Cloud Sandbox launcher (sbx --cloud):
#   - Harness sandbox: FIXED small (2 vCPU / 4 GB RAM, matches official PLE harness spec)
#   - Worker sandbox:  SIZED PER QUESTION from scripts/task_container_specs.json
#       * small  (6 tasks):  2 vCPU / 4 GB RAM
#       * medium (18 tasks): 4 vCPU / 8 GB RAM
#       * large  (5 tasks):  8 vCPU / 16 GB RAM (covers 4 vCPU / 12 GB task.toml spec)
# Usage: bash scripts/launch_sbx_cloud.sh <task-id> <book-id>
set -euo pipefail

TASK_ID="${1:-backfeed-energization-reply}"
BOOK_ID="${2:-h2v2-openrouter-particle1}"
SBX_BIN="${SBX_BIN:-sbx}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

WORKER_SHAPE="$(python3 -c '
import json, sys
data = json.load(open(sys.argv[1]))
tid = sys.argv[2]
match = next((t for t in data["tasks"] if t["task"] == tid), None)
print(match["sbxShape"] if match else "medium")
' "${SCRIPT_DIR}/task_container_specs.json" "${TASK_ID}")"

echo "=== Harness Sandbox: small (2 vCPU / 4 GB RAM, fixed PLE spec) ==="
"$SBX_BIN" --cloud create --name "ple-harness-${BOOK_ID}" --type small --ttl 14h --on-timeout stop \
  --image-ref python:3.12-slim --no-progress || true

echo "=== Worker Sandbox for ${TASK_ID}: ${WORKER_SHAPE} (from official task.toml) ==="
"$SBX_BIN" --cloud create --name "ple-worker-${TASK_ID}" --type "${WORKER_SHAPE}" --ttl 3h --on-timeout stop \
  --image-ref python:3.12-slim --no-progress || true

echo "=== Both containers provisioned matching official PLE separation & per-task sizing ==="
"$SBX_BIN" --cloud ls
