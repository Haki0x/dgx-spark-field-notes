#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/run-vllm-serve.sh" \
  --input-lens 2048,8192,16384,32768,65536 \
  --output-len 256 \
  --requests 1 \
  --concurrency 1 \
  --warmups 0

"$SCRIPT_DIR/run-vllm-serve.sh" \
  --input-len 512 \
  --output-len 256 \
  --requests 4 \
  --concurrencies 1,2,3,4 \
  --warmups 1
