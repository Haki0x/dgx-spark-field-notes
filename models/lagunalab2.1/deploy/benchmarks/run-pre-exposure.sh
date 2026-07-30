#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

"$DEPLOY_DIR/smoke-test.sh"
python3 "$SCRIPT_DIR/native_tool_smoke.py"
python3 "$SCRIPT_DIR/concurrent_correctness.py"
python3 "$SCRIPT_DIR/long_context_smoke.py"
"$SCRIPT_DIR/run-hermes-quick.sh"

python3 "$SCRIPT_DIR/public_artifact.py" \
  "$DEPLOY_DIR/bench-results/smoke-test.json" \
  "$DEPLOY_DIR/bench-results/native-tool-smoke.json" \
  "$DEPLOY_DIR/bench-results/concurrent-correctness/gate-summary.json" \
  "$DEPLOY_DIR/bench-results/long-context/gate-summary.json" \
  "$DEPLOY_DIR/bench-results/hermes/gate-summary.json"

echo "Required pre-exposure checks passed."
echo "Review the JSON files under $DEPLOY_DIR/bench-results before opening the tailnet gate."
