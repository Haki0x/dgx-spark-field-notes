#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/laguna-s21/vllm_api_key}"
RESULT_DIR="${LAGUNA_CONTEXT_BENCH_OUT:-$DEPLOY_DIR/bench-results/openai-context}"
REQUIRE_API_KEY="${LAGUNA_CONTEXT_BENCH_REQUIRE_API_KEY:-1}"

UPSTREAM_URL="https://github.com/ivanfioravanti/llm_context_benchmarks.git"
UPSTREAM_REVISION="622aabc424ac9783f18c7db8621f8422d20250a7"
BASE_URL="${LAGUNA_CONTEXT_BENCH_BASE_URL:-http://127.0.0.1:8000/v1}"
MODEL="${LAGUNA_CONTEXT_BENCH_MODEL:-poolside/Laguna-S-2.1-NVFP4}"
CONTEXTS="${LAGUNA_CONTEXT_BENCH_CONTEXTS:-0.5,1,2,4,8,16,32,64,128}"
MAX_TOKENS="${LAGUNA_CONTEXT_BENCH_MAX_TOKENS:-128}"
RUNS="${LAGUNA_CONTEXT_BENCH_RUNS:-1}"

usage() {
  cat <<'EOF'
Usage:
  run-openai-context-benchmark.sh

Run the pinned llm_context_benchmarks OpenAI-compatible cold-prefill sweep
against the loopback-only Laguna endpoint.

Optional environment overrides:
  LAGUNA_CONTEXT_BENCH_CONTEXTS    Context sizes in thousands of tokens
                                   (default: 0.5,1,2,4,8,16,32,64,128)
  LAGUNA_CONTEXT_BENCH_MAX_TOKENS Maximum generated tokens (default: 128)
  LAGUNA_CONTEXT_BENCH_RUNS       Runs per context size (default: 1)
  LAGUNA_CONTEXT_BENCH_OUT        Generated result directory

The upstream batch sweep is deliberately disabled because the required suite
already has a concurrent-isolation benchmark. The runner executes a pinned
upstream revision from a temporary checkout, replaces host-derived labels with
"NVIDIA DGX Spark", and retains only CSV, chart, table, and X-post artifacts.
EOF
}

if (($#)); then
  case "$1" in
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
fi

if [[ "$REQUIRE_API_KEY" == "1" ]]; then
  [[ -s "$KEY_FILE" ]] || {
    echo "API key is missing at $KEY_FILE." >&2
    exit 1
  }
elif [[ "$REQUIRE_API_KEY" != "0" ]]; then
  echo "LAGUNA_CONTEXT_BENCH_REQUIRE_API_KEY must be 0 or 1." >&2
  exit 64
fi

[[ "$MAX_TOKENS" =~ ^[1-9][0-9]*$ ]] || {
  echo "LAGUNA_CONTEXT_BENCH_MAX_TOKENS must be a positive integer." >&2
  exit 64
}
[[ "$RUNS" =~ ^[1-9][0-9]*$ ]] || {
  echo "LAGUNA_CONTEXT_BENCH_RUNS must be a positive integer." >&2
  exit 64
}

for required_command in git python3; do
  command -v "$required_command" >/dev/null || {
    echo "$required_command is required." >&2
    exit 69
  }
done

task_temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/laguna-openai-context.XXXXXX")"
cleanup() {
  rm -rf -- "$task_temp_dir"
}
trap cleanup EXIT

source_dir="$task_temp_dir/source"
venv_dir="$task_temp_dir/venv"

git init --quiet "$source_dir"
git -C "$source_dir" remote add origin "$UPSTREAM_URL"
git -C "$source_dir" fetch --quiet --depth 1 origin "$UPSTREAM_REVISION"
git -C "$source_dir" checkout --quiet --detach FETCH_HEAD

actual_revision="$(git -C "$source_dir" rev-parse HEAD)"
[[ "$actual_revision" == "$UPSTREAM_REVISION" ]] || {
  echo "Unexpected upstream revision: $actual_revision" >&2
  exit 1
}

python3 -m venv --system-site-packages "$venv_dir"
"$venv_dir/bin/python" -m pip install \
  --quiet \
  --disable-pip-version-check \
  "openai==2.33.0"

export OPENAI_API_KEY
if [[ "$REQUIRE_API_KEY" == "1" ]]; then
  OPENAI_API_KEY="$(<"$KEY_FILE")"
else
  OPENAI_API_KEY="EMPTY"
fi

(
  cd -- "$source_dir"
  "$venv_dir/bin/python" -c '
import benchmark_common as common
import openai_benchmark

# Keep generated artifacts suitable for a public repository: do not derive a
# directory label or hardware record from the local host, and do not sample
# host-wide RAM while the server is running.
common._get_machine_name = lambda: "DGXSpark"
common.get_hardware_info = lambda: {"chip": "NVIDIA DGX Spark"}
common.is_local_base_url = lambda _base_url: False
common.mark_client_hardware = lambda info, _base_url: info

raise SystemExit(openai_benchmark.main())
' \
    --model "$MODEL" \
    --base-url "$BASE_URL" \
    --contexts "$CONTEXTS" \
    --max-tokens "$MAX_TOKENS" \
    --runs "$RUNS" \
    --timeout 7200 \
    --no-batch
)

mapfile -t upstream_outputs < <(
  find "$source_dir/output" -mindepth 1 -maxdepth 1 -type d -print
)
[[ "${#upstream_outputs[@]}" -eq 1 ]] || {
  echo "Expected one upstream output directory; found ${#upstream_outputs[@]}." >&2
  exit 1
}

upstream_output="${upstream_outputs[0]}"
result_name="$(basename -- "$upstream_output")"
destination="$RESULT_DIR/$result_name"
mkdir -p "$destination"

for artifact in benchmark_results.csv benchmark_chart.png table.txt xpost.txt; do
  [[ -s "$upstream_output/$artifact" ]] || {
    echo "Missing upstream artifact: $artifact" >&2
    exit 1
  }
  cp -- "$upstream_output/$artifact" "$destination/$artifact"
done

printf 'OpenAI-compatible context benchmark complete: %s\n' "$destination"
printf 'Upstream: %s @ %s\n' "$UPSTREAM_URL" "$UPSTREAM_REVISION"
