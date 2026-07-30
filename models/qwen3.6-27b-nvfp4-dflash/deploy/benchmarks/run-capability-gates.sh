#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
SHARED_DIR="$DEPLOY_DIR/../../lagunalab2.1/deploy/benchmarks"

export BENCH_API_KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/qwen36-dflash/vllm_api_key}"
export BENCH_BASE_URL="${QWEN36_BASE_URL:-http://127.0.0.1:8888/v1}"
export BENCH_MODEL="${QWEN36_BENCH_MODEL:-qwen36-27b-nvidia-nvfp4-dflash}"
export BENCH_SENTINEL_PREFIX="QWEN36"

export BENCH_TOOL_OUTPUT="$DEPLOY_DIR/bench-results/native-tool-smoke.json"
export BENCH_TOOL_NAME="qwen36_native_tool_smoke_v1"
export BENCH_TOOL_SENTINEL="QWEN36_TOOL_RESULT_6F2C9A"

export BENCH_CONCURRENT_OUTPUT="$DEPLOY_DIR/bench-results/concurrent-correctness/gate-summary.json"
export BENCH_CONCURRENT_NAME="qwen36_concurrent_correctness_v1"

export BENCH_LONG_CONTEXT_OUTPUT="$DEPLOY_DIR/bench-results/long-context/gate-summary.json"
export BENCH_LONG_CONTEXT_NAME="qwen36_long_context_recall_v1"
export BENCH_CONTEXT_LIMIT="262144"

python3 "$SHARED_DIR/native_tool_smoke.py"
python3 "$SHARED_DIR/concurrent_correctness.py"
python3 "$SHARED_DIR/long_context_smoke.py"

echo "Native tools, concurrent isolation, and 32K semantic recall: PASS"
