#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

"$DEPLOY_DIR/smoke-test.sh"
python3 "$SCRIPT_DIR/native_tool_smoke.py"
"$SCRIPT_DIR/run-hermes-quick.sh"

echo "Required pre-exposure checks passed."
echo "Review the JSON files under $DEPLOY_DIR/bench-results before opening the tailnet gate."
