#!/usr/bin/env bash
set -euo pipefail

KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/qwen36-dflash/vllm_api_key}"

if [[ -s "$KEY_FILE" ]]; then
  echo "API key already exists at $KEY_FILE; leaving it unchanged."
  exit 0
fi

umask 077
mkdir -p -- "$(dirname -- "$KEY_FILE")"
openssl rand -hex -out "$KEY_FILE" 32
chmod 600 "$KEY_FILE"
echo "Generated API key at $KEY_FILE (contents intentionally not printed)."
