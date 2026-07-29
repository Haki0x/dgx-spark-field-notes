#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
KEY_FILE="$SCRIPT_DIR/secrets/vllm_api_key"

if [[ -s "$KEY_FILE" ]]; then
  echo "API key already exists at $KEY_FILE; leaving it unchanged."
  exit 0
fi

umask 077
openssl rand -hex -out "$KEY_FILE" 32
chmod 600 "$KEY_FILE"
echo "Generated API key at $KEY_FILE (contents intentionally not printed)."
