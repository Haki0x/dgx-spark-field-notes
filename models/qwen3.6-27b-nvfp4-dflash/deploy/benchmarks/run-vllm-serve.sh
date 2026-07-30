#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
SHARED_RUNNER="$DEPLOY_DIR/../../lagunalab2.1/deploy/benchmarks/run-vllm-serve.sh"

export LAGUNA_CONTAINER="qwen3.6-27b-nvidia-nvfp4-dflash"
export LAGUNA_BENCH_MODEL="qwen36-27b-nvidia-nvfp4-dflash"
export LAGUNA_TOKENIZER_PATH="nvidia/Qwen3.6-27B-NVFP4"
export LAGUNA_BENCH_PROFILE="upstream-k10"
export LAGUNA_VLLM_BENCH_OUT="$DEPLOY_DIR/bench-results/vllm-serve"
export LAGUNA_MAX_CONTEXT="262144"
export LAGUNA_MAX_ACTIVE_SEQS="4"
export LAGUNA_KV_TOKEN_BUDGET="262144"
export LAGUNA_BENCH_PORT="8888"
export LAGUNA_BENCH_LABEL_PREFIX="qwen36"
export LAGUNA_BENCH_DFLASH_K="10"
export LAGUNA_QUALIFICATION_DIR="$DEPLOY_DIR/bench-results"
export LAGUNA_BENCH_REQUIRE_API_KEY="0"

exec "$SHARED_RUNNER" "$@"
