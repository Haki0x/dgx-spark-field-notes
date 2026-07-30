#!/usr/bin/env bash
set -euo pipefail

TOOLS_VENV="${TOOLS_VENV:-${HOME}/.local/share/qwen36-dflash/hf-tools}"
MODEL_ROOT="${MODEL_ROOT:-${HOME}/models/hf}"
TARGET_REPO="nvidia/Qwen3.6-27B-NVFP4"
TARGET_REVISION="0893e1606ff3d5f97a441f405d5fc541a6bdf404"
DRAFT_REPO="z-lab/Qwen3.6-27B-DFlash"
DRAFT_REVISION="0919688658996800f86b895034249700e9481106"
TARGET_DIR="$MODEL_ROOT/nvidia--Qwen3.6-27B-NVFP4-0893e16"
DRAFT_DIR="$MODEL_ROOT/z-lab--Qwen3.6-27B-DFlash-0919688"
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

[[ "$target_safetensor_bytes" == "21921697184" ]] || {
  echo "Unexpected target safetensor byte total: $target_safetensor_bytes" >&2
  exit 1
}
[[ "$draft_safetensor_bytes" == "3460432504" ]] || {
  echo "Unexpected draft safetensor byte total: $draft_safetensor_bytes" >&2
  exit 1
}

printf '%s\n' "$TARGET_REVISION" > "$TARGET_DIR/.pinned-revision"
printf '%s\n' "$DRAFT_REVISION" > "$DRAFT_DIR/.pinned-revision"

echo "Pinned Qwen3.6 target and DFlash snapshots verified."
du -sh "$TARGET_DIR" "$DRAFT_DIR"
