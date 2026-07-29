#!/usr/bin/env bash
set -euo pipefail

TOOLS_VENV="${TOOLS_VENV:-${HOME}/.local/share/laguna-s21/hf-tools}"
MODEL_ROOT="${MODEL_ROOT:-${HOME}/models/hf}"
TARGET_REPO="poolside/Laguna-S-2.1-NVFP4"
TARGET_REVISION="07614121b31898586430f189d27a25a0be310843"
DRAFT_REPO="poolside/Laguna-S-2.1-DFlash-NVFP4"
DRAFT_REVISION="723794750422b3efbf3a7b3af76dffb4ba035943"
TARGET_DIR="$MODEL_ROOT/poolside--Laguna-S-2.1-NVFP4-0761412"
DRAFT_DIR="$MODEL_ROOT/poolside--Laguna-S-2.1-DFlash-NVFP4"
HF="$TOOLS_VENV/bin/hf"

[[ -x "$HF" ]] || {
  echo "Hugging Face CLI missing at $HF; run ./bootstrap-user-tools.sh first." >&2
  exit 1
}

mkdir -p "$TARGET_DIR" "$DRAFT_DIR"
export HF_XET_HIGH_PERFORMANCE="${HF_XET_HIGH_PERFORMANCE:-1}"

"$HF" download "$TARGET_REPO" \
  --revision "$TARGET_REVISION" \
  --local-dir "$TARGET_DIR"

"$HF" download "$DRAFT_REPO" \
  --revision "$DRAFT_REVISION" \
  --local-dir "$DRAFT_DIR"

[[ -f "$TARGET_DIR/config.json" ]]
[[ -f "$TARGET_DIR/model.safetensors.index.json" ]]
[[ -f "$DRAFT_DIR/config.json" ]]
[[ -f "$DRAFT_DIR/model.safetensors" ]]

target_safetensor_bytes="$(
  find "$TARGET_DIR" -maxdepth 1 -type f -name '*.safetensors' -printf '%s\n' |
    awk '{n += $1} END {print n + 0}'
)"
draft_safetensor_bytes="$(stat -c '%s' "$DRAFT_DIR/model.safetensors")"

[[ "$target_safetensor_bytes" == "71916714120" ]] || {
  echo "Unexpected target safetensor byte total: $target_safetensor_bytes" >&2
  exit 1
}
[[ "$draft_safetensor_bytes" == "2229962896" ]] || {
  echo "Unexpected draft safetensor byte total: $draft_safetensor_bytes" >&2
  exit 1
}

printf '%s\n' "$TARGET_REVISION" > "$TARGET_DIR/.pinned-revision"
printf '%s\n' "$DRAFT_REVISION" > "$DRAFT_DIR/.pinned-revision"

echo "Pinned Laguna target and DFlash snapshots verified."
du -sh "$TARGET_DIR" "$DRAFT_DIR"
