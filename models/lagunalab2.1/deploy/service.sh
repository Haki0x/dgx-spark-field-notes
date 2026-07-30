#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/compose.yaml"
ACTION="${1:-status}"

export MODEL_ROOT="${MODEL_ROOT:-${HOME}/models/hf}"
export FLASHINFER_CACHE_ROOT="${FLASHINFER_CACHE_ROOT:-${HOME}/models/flashinfer-cache}"
export SERVE_PROFILE="${SERVE_PROFILE:-interactive}"
export LAGUNA_API_KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/laguna-s21/vllm_api_key}"
export BIND_IP="127.0.0.1"

BENCH_GATE="$SCRIPT_DIR/bench-results/READY_FOR_TAILNET"

require_docker() {
  if ! docker info >/dev/null 2>&1; then
    echo "Docker access is unavailable for $(id -un)." >&2
    echo "Run: sudo usermod -aG docker $(id -un)" >&2
    echo "Then sign out and back in, or run: newgrp docker" >&2
    exit 1
  fi
}

require_inputs() {
  [[ -f "$MODEL_ROOT/poolside--Laguna-S-2.1-NVFP4-0761412/config.json" ]] || {
    echo "Pinned Laguna target is missing; run ./download-models.sh." >&2
    exit 1
  }
  [[ -f "$MODEL_ROOT/poolside--Laguna-S-2.1-DFlash-NVFP4/config.json" ]] || {
    echo "Pinned DFlash draft is missing; run ./download-models.sh." >&2
    exit 1
  }
  [[ -s "$LAGUNA_API_KEY_FILE" ]] || {
    echo "API key is missing at $LAGUNA_API_KEY_FILE." >&2
    echo "Run ./generate-api-key.sh." >&2
    exit 1
  }
  mkdir -p "$FLASHINFER_CACHE_ROOT"
}

compose() {
  docker compose -f "$COMPOSE_FILE" "$@"
}

case "$ACTION" in
  build)
    require_docker
    require_inputs
    compose build --no-cache
    ;;
  up)
    require_docker
    require_inputs
    compose up -d --no-build
    ;;
  install)
    require_docker
    require_inputs
    compose build --no-cache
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
  expose-tailnet)
    require_docker
    require_inputs
    [[ -f "$BENCH_GATE" ]] || {
      echo "Benchmark gate is closed: $BENCH_GATE is missing." >&2
      echo "Run and review the pre-exposure benchmark suite first." >&2
      exit 1
    }
    BIND_IP="$(tailscale ip -4 | head -n 1)"
    export BIND_IP
    [[ -n "$BIND_IP" ]] || {
      echo "No Tailscale IPv4 address found; refusing broad network exposure." >&2
      exit 1
    }
    compose up -d --no-build --force-recreate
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
    echo "Usage: $0 {build|up|install|down|restart|expose-tailnet|logs|status}" >&2
    exit 64
    ;;
esac
