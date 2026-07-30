#!/usr/bin/env bash
set -euo pipefail

TOOLS_VENV="${BENCH_TOOLS_VENV:-${HOME}/.local/share/laguna-s21/bench-tools}"

python3 -m venv "$TOOLS_VENV"
"$TOOLS_VENV/bin/python" -m pip install --upgrade pip
"$TOOLS_VENV/bin/python" -m pip install --upgrade "evalplus==0.3.1"

"$TOOLS_VENV/bin/python" - <<'PY'
import importlib.metadata

assert importlib.metadata.version("evalplus") == "0.3.1"
print("EvalPlus 0.3.1 benchmark tools are ready.")
PY
