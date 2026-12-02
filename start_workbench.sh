#!/usr/bin/env bash
# Cross-platform launcher for PCB Lamination Workbench (Linux / macOS)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PY=""
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PY="$ROOT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >/dev/null 2>&1; then
  PY="python3"
elif command -v python >/dev/null 2>&1 && python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >/dev/null 2>&1; then
  PY="python"
fi

if [ -z "$PY" ]; then
  echo "[Error] Python 3.11+ not found (.venv/bin/python or system python3)." >&2
  echo "Please install Python 3.11+ and retry." >&2
  exit 1
fi

case "${1:-}" in
  --doctor)
    exec "$PY" -X utf8 -B knowledge_catalog.py doctor --probe-llm
    ;;
  --init-venv)
    if [ ! -x "$ROOT_DIR/.venv/bin/python" ]; then
      echo "Creating virtualenv .venv ..."
      "$PY" -m venv .venv
    fi
    echo "Installing core CJK tokenizer (requirements-core.txt) ..."
    exec "$ROOT_DIR/.venv/bin/python" -m pip install -r requirements/requirements-core.txt
    ;;
  --shortcut)
    exec "$PY" -X utf8 -B knowledge_catalog.py web --create-shortcut
    ;;
  --lan)
    echo "Starting PCB Workbench in shop-floor LAN mode (0.0.0.0 + persistent token + keep-alive) ..."
    exec "$PY" -X utf8 -B knowledge_catalog.py web --lan --desktop --auto-port
    ;;
  --restart)
    exec "$PY" -X utf8 -B knowledge_catalog.py web --desktop --restart --auto-port --auto-exit-on-close
    ;;
  --keep-alive)
    exec "$PY" -X utf8 -B knowledge_catalog.py web --desktop --reuse-running --auto-port --keep-alive
    ;;
  *)
    CATALOG_ARGS=()
    if [ -n "${1:-}" ]; then
      CATALOG_ARGS=(--catalog "$1")
    fi
    exec "$PY" -X utf8 -B knowledge_catalog.py "${CATALOG_ARGS[@]}" web --desktop --reuse-running --auto-port --auto-exit-on-close
    ;;
esac
