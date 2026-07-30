#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BASE_URL="${QWEN36_BASE_URL:-http://127.0.0.1:8888/v1}"
MODEL="${QWEN36_BENCH_MODEL:-qwen36-27b-nvidia-nvfp4-dflash}"
KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/qwen36-dflash/vllm_api_key}"
RESULT_FILE="$SCRIPT_DIR/bench-results/smoke-test.json"
SERVICE_LANE="${QWEN36_SERVICE_LANE:-exact-upstream}"

command -v jq >/dev/null
headers=()
expected_unauth_status=200
authentication_enabled=false
if [[ "$SERVICE_LANE" == "hardened" ]]; then
  [[ -s "$KEY_FILE" ]] || {
    echo "API key is missing at $KEY_FILE." >&2
    exit 1
  }
  api_key="$(<"$KEY_FILE")"
  headers=(-H "Authorization: Bearer $api_key")
  expected_unauth_status=401
  authentication_enabled=true
elif [[ "$SERVICE_LANE" != "exact-upstream" ]]; then
  echo "Unknown QWEN36_SERVICE_LANE: $SERVICE_LANE" >&2
  exit 64
fi

unauth_code="$(curl -sS -o /dev/null -w '%{http_code}' "$BASE_URL/models")"
[[ "$unauth_code" == "$expected_unauth_status" ]] || {
  echo "Unexpected unauthenticated /models status: $unauth_code." >&2
  exit 1
}

models_json="$(
  curl -fsS \
    "${headers[@]}" \
    "$BASE_URL/models"
)"
jq -e --arg model "$MODEL" '.data | any(.id == $model)' \
  <<<"$models_json" >/dev/null

chat_json="$(
  curl -fsS \
    "${headers[@]}" \
    -H "Content-Type: application/json" \
    "$BASE_URL/chat/completions" \
    -d "{
      \"model\": \"$MODEL\",
      \"messages\": [{
        \"role\": \"user\",
        \"content\": \"Reply with exactly: QWEN36_READY\"
      }],
      \"temperature\": 0,
      \"max_tokens\": 32,
      \"chat_template_kwargs\": {\"enable_thinking\": false}
    }"
)"

content="$(jq -r '.choices[0].message.content // ""' <<<"$chat_json")"
[[ "$(tr -d '[:space:]' <<<"$content")" == "QWEN36_READY" ]] || {
  echo "Chat smoke returned unexpected content." >&2
  jq '{choices,usage}' <<<"$chat_json" >&2
  exit 1
}

reasoning_chars="$(
  jq -r '[
    .choices[0].message.reasoning_content // "",
    .choices[0].message.reasoning // ""
  ] | join("") | length' <<<"$chat_json"
)"
[[ "$reasoning_chars" == "0" ]] || {
  echo "Thinking-off smoke emitted reasoning." >&2
  exit 1
}

mkdir -p "$(dirname -- "$RESULT_FILE")"
python3 - "$RESULT_FILE" "$MODEL" "$SERVICE_LANE" "$authentication_enabled" "$expected_unauth_status" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

Path(sys.argv[1]).write_text(json.dumps({
    "benchmark": "qwen36_service_smoke_v1",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "model": sys.argv[2],
    "service_lane": sys.argv[3],
    "passed": True,
    "authentication_enabled": sys.argv[4] == "true",
    "unauthenticated_models_status": int(sys.argv[5]),
    "model_discovery": True,
    "thinking_off_chat": True,
}, indent=2) + "\n")
PY

echo "Model discovery and thinking-off chat: PASS ($SERVICE_LANE)"
