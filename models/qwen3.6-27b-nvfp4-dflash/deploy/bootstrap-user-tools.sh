#!/usr/bin/env bash
set -euo pipefail

TOOLS_VENV="${TOOLS_VENV:-${HOME}/.local/share/qwen36-dflash/hf-tools}"

python3 -m venv "$TOOLS_VENV"
"$TOOLS_VENV/bin/python" -m pip install --upgrade pip
"$TOOLS_VENV/bin/python" -m pip install --upgrade "huggingface_hub[hf_xet]"

"$TOOLS_VENV/bin/hf" --version
"$TOOLS_VENV/bin/python" -c \
  'import huggingface_hub, hf_xet; print("huggingface_hub", huggingface_hub.__version__); print("hf_xet import OK")'
