#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/laguna-s21/vllm_api_key}"
CACHE_ROOT="${XDG_CACHE_HOME:-${HOME}/.cache}/laguna-s21/model-serving-minefield"
REPORT_FILE="${MINEFIELD_REPORT_FILE:-$SCRIPT_DIR/bench-results/minefield-report.json}"
BASE_URL="${LAGUNA_BASE_URL:-http://127.0.0.1:8000/v1}"

DOCTOR_REPOSITORY="https://github.com/Blackwellboy/model-serving-minefield"
DOCTOR_REVISION="8e969c419bad9ef8263fde2560c7dd0d19755686"
DOCTOR_SHA256="9f95abed141c0c11880b5e3ce298f8c7e8f3ebe90f7cafe21748448fdeb94c22"
DOCTOR_FILE="$CACHE_ROOT/minefield_doctor-$DOCTOR_REVISION.py"

[[ -s "$KEY_FILE" ]] || {
  echo "API key is missing at $KEY_FILE; run ./generate-api-key.sh." >&2
  exit 1
}

mkdir -p -- "$CACHE_ROOT" "$(dirname -- "$REPORT_FILE")"
if [[ ! -s "$DOCTOR_FILE" ]] \
  || [[ "$(sha256sum "$DOCTOR_FILE" | cut -d' ' -f1)" != "$DOCTOR_SHA256" ]]; then
  download="$DOCTOR_FILE.download"
  curl -fsSLo "$download" \
    "$DOCTOR_REPOSITORY/raw/$DOCTOR_REVISION/doctor/minefield_doctor.py"
  printf '%s  %s\n' "$DOCTOR_SHA256" "$download" | sha256sum --check --status
  mv -- "$download" "$DOCTOR_FILE"
fi

# Inject the key inside Python so it never appears in the process command line
# or environment. The doctor is pinned and checksum-verified above.
python3 - "$DOCTOR_FILE" "$KEY_FILE" "$BASE_URL" "$REPORT_FILE" <<'PY'
from pathlib import Path
import runpy
import sys

doctor, key_file, base_url, report_file = sys.argv[1:]
api_key = Path(key_file).read_text(encoding="utf-8").strip()
if not api_key:
    raise SystemExit(f"API key is empty at {key_file}")

sys.argv = [
    doctor,
    "--base-url",
    base_url,
    "--model",
    "poolside/Laguna-S-2.1-NVFP4",
    "--api-key",
    api_key,
    "--hf-repo",
    "poolside/Laguna-S-2.1-NVFP4",
    "--hf-revision",
    "07614121b31898586430f189d27a25a0be310843",
    "--json",
    report_file,
]
runpy.run_path(doctor, run_name="__main__")
PY

printf 'Minefield report: %s\n' "$REPORT_FILE"
printf 'Diagnostic source: %s @ %s\n' "$DOCTOR_REPOSITORY" "$DOCTOR_REVISION"
