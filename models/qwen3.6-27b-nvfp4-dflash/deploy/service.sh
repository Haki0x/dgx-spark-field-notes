#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/compose.yaml"
ACTION="${1:-status}"

export MODEL_ROOT="${MODEL_ROOT:-${HOME}/models/hf}"
export VLLM_CACHE_ROOT="${VLLM_CACHE_ROOT:-${HOME}/models/qwen36-vllm-cache}"
export QWEN36_API_KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/qwen36-dflash/vllm_api_key}"
export BIND_IP="${BIND_IP:-127.0.0.1}"

require_docker() {
  docker info >/dev/null 2>&1 || {
    echo "Docker access is unavailable for $(id -un)." >&2
    exit 1
  }
}

require_inputs() {
  [[ -f "$MODEL_ROOT/nvidia--Qwen3.6-27B-NVFP4-0893e16/config.json" ]] || {
    echo "Pinned target model is missing; run ./download-models.sh." >&2
    exit 1
  }
  [[ -f "$MODEL_ROOT/z-lab--Qwen3.6-27B-DFlash-0919688/config.json" ]] || {
    echo "Pinned DFlash draft is missing; run ./download-models.sh." >&2
    exit 1
  }
  [[ -s "$QWEN36_API_KEY_FILE" ]] || {
    echo "API key is missing at $QWEN36_API_KEY_FILE." >&2
    echo "Run ./generate-api-key.sh." >&2
    exit 1
  }
  mkdir -p "$VLLM_CACHE_ROOT"
}

compose() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

case "$ACTION" in
  build)
    require_docker
    require_inputs
    compose build
    ;;
  up)
    require_docker
    require_inputs
    compose up -d --no-build
    ;;
  install)
    require_docker
    require_inputs
    compose build
    compose up -d --no-build
    ;;
  down)
    require_docker
    compose down
    ;;
  restart)
    require_docker
    require_inputs
    compose restart
    ;;
  logs)
    require_docker
    compose logs -f --tail 200
    ;;
  status)
    require_docker
    compose ps
    ;;
  *)
    echo "Usage: $0 {build|up|install|down|restart|logs|status}" >&2
    exit 64
    ;;
esac
