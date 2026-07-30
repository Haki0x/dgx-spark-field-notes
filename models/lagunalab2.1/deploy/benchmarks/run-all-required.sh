#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/run-pre-exposure.sh"
"$SCRIPT_DIR/run-evalplus-humaneval.sh"
python3 "$SCRIPT_DIR/review-release-gate.py"
"$SCRIPT_DIR/refresh-vllm-dashboard.sh"

echo "All required benchmark gates passed. Tailnet publication is now permitted."
