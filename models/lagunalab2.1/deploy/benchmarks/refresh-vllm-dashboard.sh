#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
RESULT_DIR="${LAGUNA_VLLM_BENCH_OUT:-$DEPLOY_DIR/bench-results/vllm-serve}"
OUTPUT="${LAGUNA_DASHBOARD_OUT:-$RESULT_DIR/dashboard-latest.html}"

mapfile -t results < <(
  find "$RESULT_DIR" -maxdepth 1 -type f -name '*.json' -print | sort
)
if ((${#results[@]} == 0)); then
  echo "No vLLM serving JSON files found; dashboard refresh skipped."
  exit 0
fi

python3 "$SCRIPT_DIR/generate-vllm-dashboard.py" \
  --output "$OUTPUT" \
  --qualification-dir "$DEPLOY_DIR/bench-results" \
  "${results[@]}"
echo "Dashboard: $OUTPUT"
