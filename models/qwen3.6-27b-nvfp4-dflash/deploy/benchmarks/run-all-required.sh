#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPLOY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

QWEN36_SERVICE_LANE="${QWEN36_SERVICE_LANE:-exact-upstream}" \
  "$DEPLOY_DIR/smoke-test.sh"
"$SCRIPT_DIR/run-capability-gates.sh"
"$SCRIPT_DIR/run-hermes-quick.sh"
"$SCRIPT_DIR/run-evalplus-humaneval.sh"

echo "All required Qwen3.6 qualification gates passed."
