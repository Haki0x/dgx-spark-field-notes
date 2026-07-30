#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

CONTAINER="${LAGUNA_CONTAINER:-laguna-s21}"
MODEL="${LAGUNA_BENCH_MODEL:-poolside/Laguna-S-2.1-NVFP4}"
TOKENIZER_PATH="${LAGUNA_TOKENIZER_PATH:-/models/hf/poolside--Laguna-S-2.1-NVFP4-0761412}"
PROFILE_LABEL="${LAGUNA_BENCH_PROFILE:-interactive}"
RESULT_DIR="${LAGUNA_VLLM_BENCH_OUT:-$DEPLOY_DIR/bench-results/vllm-serve}"
MAX_CONTEXT="${LAGUNA_MAX_CONTEXT:-262144}"
CONTEXT_MARGIN="${LAGUNA_CONTEXT_MARGIN:-64}"
MAX_ACTIVE_SEQS="${LAGUNA_MAX_ACTIVE_SEQS:-8}"
KV_TOKEN_BUDGET="${LAGUNA_KV_TOKEN_BUDGET:-327000}"
BENCH_PORT="${LAGUNA_BENCH_PORT:-8000}"
LABEL_PREFIX="${LAGUNA_BENCH_LABEL_PREFIX:-laguna}"
DFLASH_K="${LAGUNA_BENCH_DFLASH_K:-7}"
QUALIFICATION_DIR="${LAGUNA_QUALIFICATION_DIR:-$DEPLOY_DIR/bench-results}"
REQUIRE_API_KEY="${LAGUNA_BENCH_REQUIRE_API_KEY:-1}"

input_lens_csv="4096"
output_len="256"
requests="10"
concurrencies_csv="1"
warmups="1"
request_rate="inf"
ignore_eos="1"

usage() {
  cat <<'EOF'
Usage:
  run-vllm-serve.sh [options]

Benchmark the running authenticated Laguna chat endpoint with vLLM's serving
benchmark. Results are copied out of the service container as JSON and logs.

Options:
  -i, --input-len N           One synthetic user-prompt size (default: 4096)
      --input-lens CSV        Prompt-size sweep, e.g. 512,4096,16384,65536
  -o, --output-len N          Requested output tokens (default: 256)
  -n, --requests N            Measured requests per test cell (default: 10)
  -c, --concurrency N         One maximum concurrency value (default: 1)
      --concurrencies CSV     Concurrency sweep, e.g. 1,2,4,8
  -w, --warmups N             Warmup requests per test cell (default: 1)
      --request-rate RATE     Requests/second or "inf" (default: inf)
      --natural-eos           Let generation stop naturally instead of forcing
                              exactly --output-len tokens
      --result-dir PATH       Host output directory
      --container NAME        Service container (default: laguna-s21)
  -h, --help                  Show this help

Context accounting:
  Approximate context used = input length + output length + 64 template tokens.
  The runner refuses cells estimated to exceed Laguna's configured 262144-token
  context window. The result JSON records the actual server-reported input size.

Examples:
  ./benchmarks/run-vllm-serve.sh

  ./benchmarks/run-vllm-serve.sh \
    --input-lens 512,4096,16384,65536 \
    --output-len 128 \
    --requests 5 \
    --concurrency 1

  ./benchmarks/run-vllm-serve.sh \
    --input-len 4096 \
    --output-len 256 \
    --requests 32 \
    --concurrencies 1,2,4,8

  ./benchmarks/run-vllm-serve.sh \
    --input-lens 65536,131072,200000,250000 \
    --output-len 32 \
    --requests 1
EOF
}

require_value() {
  local option="$1"
  local value="${2:-}"
  [[ -n "$value" ]] || {
    echo "$option requires a value." >&2
    exit 64
  }
}

while (($#)); do
  case "$1" in
    -i|--input-len)
      require_value "$1" "${2:-}"
      input_lens_csv="$2"
      shift 2
      ;;
    --input-lens)
      require_value "$1" "${2:-}"
      input_lens_csv="$2"
      shift 2
      ;;
    -o|--output-len)
      require_value "$1" "${2:-}"
      output_len="$2"
      shift 2
      ;;
    -n|--requests)
      require_value "$1" "${2:-}"
      requests="$2"
      shift 2
      ;;
    -c|--concurrency)
      require_value "$1" "${2:-}"
      concurrencies_csv="$2"
      shift 2
      ;;
    --concurrencies)
      require_value "$1" "${2:-}"
      concurrencies_csv="$2"
      shift 2
      ;;
    -w|--warmups)
      require_value "$1" "${2:-}"
      warmups="$2"
      shift 2
      ;;
    --request-rate)
      require_value "$1" "${2:-}"
      request_rate="$2"
      shift 2
      ;;
    --natural-eos)
      ignore_eos="0"
      shift
      ;;
    --result-dir)
      require_value "$1" "${2:-}"
      RESULT_DIR="$2"
      shift 2
      ;;
    --container)
      require_value "$1" "${2:-}"
      CONTAINER="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 64
      ;;
  esac
done

is_positive_integer() {
  [[ "$1" =~ ^[1-9][0-9]*$ ]]
}

is_nonnegative_integer() {
  [[ "$1" =~ ^[0-9]+$ ]]
}

is_positive_integer "$output_len" || {
  echo "--output-len must be a positive integer." >&2
  exit 64
}
is_positive_integer "$requests" || {
  echo "--requests must be a positive integer." >&2
  exit 64
}
is_nonnegative_integer "$warmups" || {
  echo "--warmups must be a non-negative integer." >&2
  exit 64
}

IFS=',' read -r -a input_lens <<<"$input_lens_csv"
IFS=',' read -r -a concurrencies <<<"$concurrencies_csv"

((${#input_lens[@]} > 0)) || {
  echo "At least one input length is required." >&2
  exit 64
}
((${#concurrencies[@]} > 0)) || {
  echo "At least one concurrency is required." >&2
  exit 64
}

for input_len in "${input_lens[@]}"; do
  is_positive_integer "$input_len" || {
    echo "Invalid input length: $input_len" >&2
    exit 64
  }
done
for concurrency in "${concurrencies[@]}"; do
  is_positive_integer "$concurrency" || {
    echo "Invalid concurrency: $concurrency" >&2
    exit 64
  }
done

command -v docker >/dev/null || {
  echo "docker is required." >&2
  exit 69
}
command -v jq >/dev/null || {
  echo "jq is required." >&2
  exit 69
}

running="$(docker inspect --format '{{.State.Running}}' "$CONTAINER" 2>/dev/null || true)"
[[ "$running" == "true" ]] || {
  echo "Container '$CONTAINER' is not running." >&2
  exit 69
}

docker exec -e BENCH_REQUIRE_API_KEY="$REQUIRE_API_KEY" \
  "$CONTAINER" sh -lc \
  'command -v vllm >/dev/null
   if [ "$BENCH_REQUIRE_API_KEY" = "1" ]; then
     test -s /run/secrets/vllm_api_key
   fi' || {
  echo "The vLLM CLI or required API-key secret is unavailable in '$CONTAINER'." >&2
  exit 69
}

mkdir -p "$RESULT_DIR"
run_id="$(date -u +%Y%m%dT%H%M%SZ)-$$"
container_result_dir="/tmp/laguna-vllm-bench-$run_id"
result_files=()

for input_len in "${input_lens[@]}"; do
  estimated_context=$((input_len + output_len + CONTEXT_MARGIN))
  ((estimated_context <= MAX_CONTEXT)) || {
    echo "Refusing input=$input_len output=$output_len: estimated context " >&2
    echo "$estimated_context exceeds configured maximum $MAX_CONTEXT." >&2
    exit 64
  }

  for concurrency in "${concurrencies[@]}"; do
    if ((concurrency > MAX_ACTIVE_SEQS)); then
      echo "Warning: concurrency $concurrency exceeds the current interactive" >&2
      echo "scheduler limit of $MAX_ACTIVE_SEQS; queueing will affect TTFT." >&2
    fi
    if ((estimated_context * concurrency > KV_TOKEN_BUDGET)); then
      echo "Warning: this cell requests roughly $((estimated_context * concurrency))" >&2
      echo "aggregate context tokens against an approximately $KV_TOKEN_BUDGET-token" >&2
      echo "KV budget; preemption or queueing may affect the result." >&2
    fi

    eos_label="fixed"
    [[ "$ignore_eos" == "1" ]] || eos_label="natural"
    result_file="${LABEL_PREFIX}-${PROFILE_LABEL}-i${input_len}-o${output_len}-c${concurrency}-${eos_label}-${run_id}.json"
    log_file="${result_file%.json}.log"

    echo
    echo "Benchmark cell:"
    echo "  input target:       $input_len tokens"
    echo "  output target:      $output_len tokens"
    echo "  estimated context:  $estimated_context / $MAX_CONTEXT tokens"
    echo "  concurrency:        $concurrency"
    echo "  requests/warmups:   $requests / $warmups"
    echo "  request rate:       $request_rate"
    echo

    docker exec \
      -e BENCH_INPUT_LEN="$input_len" \
      -e BENCH_OUTPUT_LEN="$output_len" \
      -e BENCH_CONCURRENCY="$concurrency" \
      -e BENCH_REQUESTS="$requests" \
      -e BENCH_WARMUPS="$warmups" \
      -e BENCH_REQUEST_RATE="$request_rate" \
      -e BENCH_IGNORE_EOS="$ignore_eos" \
      -e BENCH_RESULT_DIR="$container_result_dir" \
      -e BENCH_RESULT_FILE="$result_file" \
      -e BENCH_MODEL="$MODEL" \
      -e BENCH_TOKENIZER_PATH="$TOKENIZER_PATH" \
      -e BENCH_PROFILE="$PROFILE_LABEL" \
      -e BENCH_PORT="$BENCH_PORT" \
      -e LABEL_PREFIX="$LABEL_PREFIX" \
      -e DFLASH_K="$DFLASH_K" \
      -e BENCH_REQUIRE_API_KEY="$REQUIRE_API_KEY" \
      "$CONTAINER" sh -lc '
        set -eu
        mkdir -p "$BENCH_RESULT_DIR"
        if [ "$BENCH_REQUIRE_API_KEY" = "1" ]; then
          export OPENAI_API_KEY="$(cat /run/secrets/vllm_api_key)"
        else
          export OPENAI_API_KEY="EMPTY"
        fi

        set --
        if [ "$BENCH_IGNORE_EOS" = "1" ]; then
          set -- --ignore-eos
        fi

        vllm bench serve \
          --backend openai-chat \
          --base-url "http://127.0.0.1:$BENCH_PORT" \
          --endpoint /v1/chat/completions \
          --model "$BENCH_MODEL" \
          --tokenizer "$BENCH_TOKENIZER_PATH" \
          --dataset-name random \
          --input-len "$BENCH_INPUT_LEN" \
          --output-len "$BENCH_OUTPUT_LEN" \
          --random-range-ratio 0 \
          --num-prompts "$BENCH_REQUESTS" \
          --num-warmups "$BENCH_WARMUPS" \
          --request-rate "$BENCH_REQUEST_RATE" \
          --max-concurrency "$BENCH_CONCURRENCY" \
          --disable-tqdm \
          --percentile-metrics ttft,tpot,itl,e2el \
          --metric-percentiles 50,90,95,99 \
          --label "$LABEL_PREFIX-$BENCH_PROFILE" \
          --metadata profile="$BENCH_PROFILE" dflash_k="$DFLASH_K" \
          --save-result \
          --save-detailed \
          --result-dir "$BENCH_RESULT_DIR" \
          --result-filename "$BENCH_RESULT_FILE" \
          "$@"
      ' 2>&1 | tee "$RESULT_DIR/$log_file"

    docker cp \
      "$CONTAINER:$container_result_dir/$result_file" \
      "$RESULT_DIR/$result_file" >/dev/null
    result_files+=("$RESULT_DIR/$result_file")

    completed="$(jq -r '.completed' "$RESULT_DIR/$result_file")"
    failed="$(jq -r '.failed' "$RESULT_DIR/$result_file")"
    [[ "$completed" == "$requests" && "$failed" == "0" ]] || {
      echo "Benchmark cell failed: completed=$completed failed=$failed." >&2
      echo "See $RESULT_DIR/$log_file" >&2
      exit 1
    }

    jq '{
      completed,
      failed,
      actual_mean_input_tokens:
        (if (.input_lens | length) > 0
         then ((.input_lens | add) / (.input_lens | length))
         else null end),
      mean_ttft_ms,
      p95_ttft_ms,
      mean_tpot_ms,
      steady_decode_tokens_per_second:
        (if .mean_tpot_ms > 0 then (1000 / .mean_tpot_ms) else null end),
      output_throughput_tokens_per_second: .output_throughput,
      total_token_throughput_tokens_per_second: .total_token_throughput,
      spec_decode_acceptance_rate
    }' "$RESULT_DIR/$result_file"

    echo "JSON: $RESULT_DIR/$result_file"
    echo "Log:  $RESULT_DIR/$log_file"
  done
done

dashboard_file="$RESULT_DIR/dashboard-$run_id.html"
python3 "$SCRIPT_DIR/generate-vllm-dashboard.py" \
  --output "$dashboard_file" \
  --qualification-dir "$QUALIFICATION_DIR" \
  "${result_files[@]}"
echo "Dashboard: $dashboard_file"
