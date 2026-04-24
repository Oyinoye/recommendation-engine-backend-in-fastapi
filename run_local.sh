#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-api}"

cd "$ROOT_DIR"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

if [ ! -f ".env" ]; then
  cp .env.example .env
fi

case "$MODE" in
  api)
    env NODE_ENV=production PORT=3000 MOCK_PUBSUB=true USE_MOCK_VERTEX=true ./.venv/bin/python server.py
    ;;
  worker)
    env NODE_ENV=production MOCK_PUBSUB=true USE_MOCK_VERTEX=true ./.venv/bin/python worker.py
    ;;
  *)
    echo "Usage: ./run_local.sh [api|worker]"
    exit 1
    ;;
esac
