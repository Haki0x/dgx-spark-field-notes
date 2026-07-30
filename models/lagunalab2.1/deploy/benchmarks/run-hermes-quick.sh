#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ROOT_DIR="$(cd -- "$DEPLOY_DIR/.." && pwd)"
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/laguna-s21/vllm_api_key}"
OUT_DIR="$DEPLOY_DIR/bench-results/hermes"
PROFILE="local_interactive_thinking_off"

[[ -s "$KEY_FILE" ]] || {
  echo "API key is missing at $KEY_FILE." >&2
  exit 1
}

export HERMES_BENCH_API_KEY="$(<"$KEY_FILE")"
export HERMES_BENCH_BASE="${HERMES_BENCH_BASE:-http://127.0.0.1:8000/v1}"
export HERMES_BENCH_MODEL="poolside/Laguna-S-2.1-NVFP4"
export HERMES_BENCH_PROFILE="$PROFILE"
export HERMES_BENCH_OUT="$OUT_DIR"

python3 "$ROOT_DIR/bench/hermes_bench_v1.py" --quick

latest="$OUT_DIR/HERMES_BENCH_V1_${PROFILE}_LATEST.json"
python3 - "$latest" "$OUT_DIR/gate-summary.json" <<'PY'
import json
import sys
from pathlib import Path

source = Path(sys.argv[1])
destination = Path(sys.argv[2])
data = json.loads(source.read_text())
failed_rows = [row for row in data["rows"] if not row.get("ok")]
metrics = {
    "overall_median_decode_c1": data.get("overall_median_decode_c1"),
    "code_median": data.get("code_median"),
    "prose_floor_median": data.get("prose_floor_median"),
    "failed_rows": len(failed_rows),
}
thresholds = {
    "overall_median_decode_c1": 15.0,
    "code_median": 30.0,
    "prose_floor_median": 12.0,
    "failed_rows": 0,
}
passed = (
    metrics["failed_rows"] == 0
    and metrics["overall_median_decode_c1"] >= thresholds["overall_median_decode_c1"]
    and metrics["code_median"] >= thresholds["code_median"]
    and metrics["prose_floor_median"] >= thresholds["prose_floor_median"]
)
summary = {
    "passed": passed,
    "source": source.name,
    "metrics": metrics,
    "thresholds": thresholds,
}
destination.write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
if not passed:
    raise SystemExit(1)
PY
