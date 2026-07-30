#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/laguna-s21/vllm_api_key}"
BASE_URL="${LAGUNA_BASE_URL:-http://127.0.0.1:8000/v1}"
ROOT_URL="${BASE_URL%/v1}"
MODEL="poolside/Laguna-S-2.1-NVFP4"
RESULT_FILE="$SCRIPT_DIR/bench-results/smoke-test.json"

[[ -s "$KEY_FILE" ]] || {
  echo "API key missing at $KEY_FILE." >&2
  exit 1
}
api_key="$(<"$KEY_FILE")"

unauth_code="$(curl -sS -o /dev/null -w '%{http_code}' "$BASE_URL/models")"
[[ "$unauth_code" == "401" ]] || {
  echo "Expected unauthenticated /v1/models to return 401, got $unauth_code." >&2
  exit 1
}

models_json="$(curl -fsS \
  -H "Authorization: Bearer $api_key" \
  "$BASE_URL/models")"
jq -e --arg model "$MODEL" '.data | any(.id == $model)' <<<"$models_json" >/dev/null

response_json="$(curl -fsS \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [{\"role\": \"user\", \"content\": \"Reply with exactly: LAGUNA_READY\"}],
    \"temperature\": 0,
    \"max_tokens\": 64
  }")"

content="$(jq -r '.choices[0].message.content // empty' <<<"$response_json")"
reasoning="$(jq -r '.choices[0].message.reasoning // .choices[0].message.reasoning_content // empty' <<<"$response_json")"

[[ -n "$content" ]] || {
  echo "Smoke completion returned empty content." >&2
  jq . <<<"$response_json" >&2
  exit 1
}
[[ -z "$reasoning" ]] || {
  echo "Thinking-off check failed: a reasoning field was returned." >&2
  exit 1
}

unknown_field_code="$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [{\"role\": \"user\", \"content\": \"hi\"}],
    \"max_tokens\": 8,
    \"__laguna_unknown_field_probe__\": true
  }")"
[[ "$unknown_field_code" == "400" ]] || {
  echo "Strict request validation failed: unknown field returned HTTP $unknown_field_code." >&2
  exit 1
}

thinking_override_code="$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [{\"role\": \"user\", \"content\": \"hi\"}],
    \"max_tokens\": 8,
    \"chat_template_kwargs\": {\"enable_thinking\": true}
  }")"
[[ "$thinking_override_code" == "400" ]] || {
  echo "Thinking hard gate failed: enable_thinking=true returned HTTP $thinking_override_code." >&2
  exit 1
}

reasoning_effort_code="$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [{\"role\": \"user\", \"content\": \"hi\"}],
    \"max_tokens\": 8,
    \"reasoning_effort\": \"high\"
  }")"
[[ "$reasoning_effort_code" == "400" ]] || {
  echo "Thinking hard gate failed: reasoning_effort=high returned HTTP $reasoning_effort_code." >&2
  exit 1
}

unknown_kwarg_code="$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [{\"role\": \"user\", \"content\": \"hi\"}],
    \"max_tokens\": 8,
    \"chat_template_kwargs\": {\"__laguna_unknown_kwarg_probe__\": true}
  }")"
[[ "$unknown_kwarg_code" == "400" ]] || {
  echo "Template-kwarg validation failed: unknown kwarg returned HTTP $unknown_kwarg_code." >&2
  exit 1
}

render_json="$(curl -fsS \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$BASE_URL/chat/completions/render" \
  -d "{
    \"model\": \"$MODEL\",
    \"messages\": [
      {\"role\": \"user\", \"content\": \"step 1\"},
      {\"role\": \"assistant\", \"content\": \"done 1\"},
      {\"role\": \"user\", \"content\": \"step 2\"},
      {\"role\": \"assistant\", \"content\": \"done 2\"},
      {\"role\": \"user\", \"content\": \"step 3\"}
    ],
    \"chat_template_kwargs\": {\"enable_thinking\": true}
  }")"
render_token_ids="$(jq -c '.token_ids' <<<"$render_json")"
[[ "$render_token_ids" != "null" ]] || {
  echo "Template render check failed: render endpoint returned no token_ids." >&2
  exit 1
}
detokenized_json="$(curl -fsS \
  -H "Authorization: Bearer $api_key" \
  -H 'Content-Type: application/json' \
  "$ROOT_URL/detokenize" \
  -d "{\"model\":\"$MODEL\",\"tokens\":$render_token_ids}")"
rendered_prompt="$(jq -r '.prompt // .text // empty' <<<"$detokenized_json")"
[[ -n "$rendered_prompt" ]] || {
  echo "Template render check failed: detokenize returned no prompt." >&2
  exit 1
}
if grep -Eq '<think>[[:space:]]*</think>' <<<"$rendered_prompt"; then
  echo "Template render check failed: empty thinking history block found." >&2
  exit 1
fi

echo "Authentication: PASS"
echo "Pinned model identity: PASS"
echo "Chat completion: PASS"
echo "Thinking disabled by default: PASS"
echo "Unknown request fields rejected: PASS"
echo "Unknown template kwargs rejected: PASS"
echo "Thinking re-enable attempts rejected: PASS"
echo "Empty thinking history blocks omitted: PASS"
printf 'Model response: %s\n' "$content"

python3 - "$RESULT_FILE" "$MODEL" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

result = {
    "benchmark": "laguna_authenticated_smoke_v1",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "model": sys.argv[2],
    "passed": True,
    "authentication": True,
    "model_identity": True,
    "chat_completion": True,
    "thinking_disabled_by_default": True,
    "unknown_request_fields_rejected": True,
    "unknown_template_kwargs_rejected": True,
    "thinking_override_rejected": True,
    "empty_thinking_history_omitted": True,
}
path = Path(sys.argv[1])
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(result, indent=2) + "\n")
PY
