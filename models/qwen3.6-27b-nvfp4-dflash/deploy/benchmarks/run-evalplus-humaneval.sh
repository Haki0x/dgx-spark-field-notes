#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ROOT_DIR="$(cd -- "$DEPLOY_DIR/.." && pwd)"
TOOLS_VENV="${BENCH_TOOLS_VENV:-${HOME}/.local/share/qwen36-dflash/bench-tools}"
CODEGEN="$TOOLS_VENV/bin/evalplus.codegen"
KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/qwen36-dflash/vllm_api_key}"
RESULT_ROOT="$DEPLOY_DIR/bench-results/evalplus"
MODEL="qwen36-27b-nvidia-nvfp4-dflash"
SAMPLE_RELATIVE="humaneval/qwen36-27b-nvidia-nvfp4-dflash_openai_temp_0.0.jsonl"
SAMPLE_HOST="$RESULT_ROOT/$SAMPLE_RELATIVE"
EVAL_RESULT_HOST="${SAMPLE_HOST%.jsonl}_eval_results.json"
EVAL_IMAGE="qwen36-evalplus:0.3.1-arm64"
EVAL_CACHE_SEED="${EVALPLUS_CACHE_SEED:-${HOME}/.cache/evalplus}"

[[ -x "$CODEGEN" ]] || {
  echo "EvalPlus is missing at $CODEGEN; run ../bootstrap-benchmark-tools.sh." >&2
  exit 1
}
[[ -s "$KEY_FILE" ]] || {
  echo "API key is missing at $KEY_FILE." >&2
  exit 1
}
docker info >/dev/null
mkdir -p "$RESULT_ROOT"

export OPENAI_API_KEY="$(<"$KEY_FILE")"
"$CODEGEN" "$MODEL" humaneval \
  --root="$RESULT_ROOT" \
  --backend=openai \
  --base_url=http://127.0.0.1:8888/v1 \
  --greedy

[[ -s "$SAMPLE_HOST" ]] || {
  echo "EvalPlus did not produce the expected sample file: $SAMPLE_HOST" >&2
  exit 1
}
[[ -s "$EVAL_CACHE_SEED/HumanEvalPlus-v0.1.10.jsonl" ]] || {
  echo "EvalPlus dataset cache is missing at $EVAL_CACHE_SEED." >&2
  exit 1
}

if [[ "${QWEN36_REBUILD_EVALPLUS_IMAGE:-0}" == "1" ]] \
  || ! docker image inspect "$EVAL_IMAGE" >/dev/null 2>&1; then
  docker build --pull --no-cache -t "$EVAL_IMAGE" "$ROOT_DIR/bench/evalplus"
else
  echo "Reusing existing EvalPlus sandbox image: $EVAL_IMAGE"
fi

docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=4g \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 512 \
  --memory 16g \
  --cpus 16 \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -v "$RESULT_ROOT:/results:rw" \
  -v "$EVAL_CACHE_SEED:/seed-cache:ro" \
  --entrypoint /bin/sh \
  "$EVAL_IMAGE" \
  -c 'mkdir -p /tmp/.cache/evalplus \
      && cp -a /seed-cache/. /tmp/.cache/evalplus/ \
      && exec evalplus.evaluate "$@"' \
  evalplus-sandbox \
  humaneval \
  --samples="/results/$SAMPLE_RELATIVE" \
  --parallel=16 \
  --test_details \
  | tee "$RESULT_ROOT/evaluate.log"

python3 - "$EVAL_RESULT_HOST" "$RESULT_ROOT/gate-summary.json" <<'PY'
import json
import sys
from pathlib import Path

source = Path(sys.argv[1])
destination = Path(sys.argv[2])
data = json.loads(source.read_text())
task_results = data["eval"]
total = len(task_results)
base_passed = 0
plus_passed = 0
for rows in task_results.values():
    if len(rows) != 1:
        raise SystemExit("Expected exactly one greedy sample per HumanEval+ task.")
    row = rows[0]
    base_ok = row["base_status"] == "pass"
    plus_ok = row["plus_status"] == "pass"
    base_passed += int(base_ok)
    plus_passed += int(base_ok and plus_ok)

summary = {
    "passed": total == 164 and base_passed / total >= 0.85 and plus_passed / total >= 0.80,
    "source": source.name,
    "total_tasks": total,
    "base_passed": base_passed,
    "base_pass_at_1": base_passed / total,
    "plus_passed": plus_passed,
    "humaneval_plus_pass_at_1": plus_passed / total,
    "thresholds": {
        "total_tasks": 164,
        "base_pass_at_1": 0.85,
        "humaneval_plus_pass_at_1": 0.80,
    },
}
destination.write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
if not summary["passed"]:
    raise SystemExit(1)
PY
