#!/usr/bin/env bash
set -euo pipefail

TOOLS_VENV="${BENCH_TOOLS_VENV:-${HOME}/.local/share/qwen36-dflash/bench-tools}"

python3 -m venv "$TOOLS_VENV"
"$TOOLS_VENV/bin/python" -m pip install --upgrade pip
"$TOOLS_VENV/bin/python" -m pip install "evalplus==0.3.1"
"$TOOLS_VENV/bin/evalplus.codegen" --help >/dev/null
echo "Benchmark tools installed at $TOOLS_VENV"
