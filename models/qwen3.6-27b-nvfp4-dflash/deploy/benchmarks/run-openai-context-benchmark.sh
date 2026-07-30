#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
SHARED_RUNNER="$DEPLOY_DIR/../../lagunalab2.1/deploy/benchmarks/run-openai-context-benchmark.sh"

export LAGUNA_CONTEXT_BENCH_BASE_URL="http://127.0.0.1:8888/v1"
export LAGUNA_CONTEXT_BENCH_MODEL="qwen36-27b-nvidia-nvfp4-dflash"
export LAGUNA_CONTEXT_BENCH_OUT="$DEPLOY_DIR/bench-results/openai-context"
export LAGUNA_CONTEXT_BENCH_REQUIRE_API_KEY="0"

exec "$SHARED_RUNNER" "$@"
