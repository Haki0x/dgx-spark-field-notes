#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR="${MODEL_DIR:-/models/hf/nvidia--Qwen3.6-27B-NVFP4-0893e16}"
DRAFT_DIR="${DRAFT_DIR:-/models/hf/z-lab--Qwen3.6-27B-DFlash-0919688}"
SERVED_MODEL_NAME="${SERVED_MODEL_NAME:-qwen36-27b-nvfp4-dflash}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8888}"
API_KEY_FILE="${VLLM_API_KEY_FILE:-/run/secrets/vllm_api_key}"
SERVE_PROFILE="${SERVE_PROFILE:-upstream}"

export CUTE_DSL_ARCH="${CUTE_DSL_ARCH:-sm_121a}"
export VLLM_TARGET_DEVICE="${VLLM_TARGET_DEVICE:-cuda}"
export VLLM_FLOAT32_MATMUL_PRECISION="${VLLM_FLOAT32_MATMUL_PRECISION:-high}"

case "$SERVE_PROFILE" in
  upstream)
    NUM_SPECULATIVE_TOKENS=10
    MAX_NUM_SEQS=4
    MAX_NUM_BATCHED_TOKENS=8192
    ;;
  *)
    echo "QWEN36_LAUNCH_REJECTED: unknown SERVE_PROFILE='$SERVE_PROFILE' (expected: upstream)" >&2
    exit 64
    ;;
esac

[[ -f "$MODEL_DIR/config.json" ]] || {
  echo "QWEN36_LAUNCH_REJECTED: target model is missing at $MODEL_DIR" >&2
  exit 66
}
[[ -f "$MODEL_DIR/model.safetensors.index.json" ]] || {
  echo "QWEN36_LAUNCH_REJECTED: target weight index is missing at $MODEL_DIR" >&2
  exit 66
}
[[ -f "$DRAFT_DIR/config.json" && -f "$DRAFT_DIR/model.safetensors" ]] || {
  echo "QWEN36_LAUNCH_REJECTED: DFlash draft is missing at $DRAFT_DIR" >&2
  exit 66
}
[[ -s "$API_KEY_FILE" ]] || {
  echo "QWEN36_LAUNCH_REJECTED: API key is missing at $API_KEY_FILE" >&2
  exit 66
}

api_key="$(<"$API_KEY_FILE")"
[[ "$api_key" != *[[:space:]]* ]] || {
  echo "QWEN36_LAUNCH_REJECTED: API key contains whitespace" >&2
  exit 65
}
export VLLM_API_KEY="$api_key"
unset VLLM_API_KEY_FILE

speculative_config="$(
  printf '{"method":"dflash","model":"%s","num_speculative_tokens":%d}' \
    "$DRAFT_DIR" "$NUM_SPECULATIVE_TOKENS"
)"

args=(
  serve "$MODEL_DIR"
  --served-model-name "$SERVED_MODEL_NAME"
  --host "$HOST"
  --port "$PORT"
  --tensor-parallel-size 1
  --trust-remote-code
  --quantization compressed-tensors
  --moe-backend flashinfer_b12x
  --attention-backend flash_attn
  --kv-cache-dtype bfloat16
  --gpu-memory-utilization 0.84
  --max-model-len 262144
  --max-num-seqs "$MAX_NUM_SEQS"
  --max-num-batched-tokens "$MAX_NUM_BATCHED_TOKENS"
  --enable-chunked-prefill
  --enable-prefix-caching
  --skip-mm-profiling
  --language-model-only
  --reasoning-parser qwen3
  --tool-call-parser qwen3_coder
  --enable-auto-tool-choice
  --generation-config vllm
  --speculative-config "$speculative_config"
  --default-chat-template-kwargs '{"enable_thinking":false,"preserve_thinking":false}'
)

printf 'Launching vLLM with profile=%s model=%s draft=%s served_model=%s\n' \
  "$SERVE_PROFILE" "$MODEL_DIR" "$DRAFT_DIR" "$SERVED_MODEL_NAME"
exec vllm "${args[@]}"
