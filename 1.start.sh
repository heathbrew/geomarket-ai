#!/usr/bin/env bash
# GeoMarket AI - one-time setup (macOS / Linux / Git Bash)
set -euo pipefail
cd "$(dirname "$0")"

echo "============================================================"
echo " GeoMarket AI - one-time setup"
echo "============================================================"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
  done
fi
[ -n "$PY" ] || { echo "[ERROR] Python 3.11+ not found"; exit 1; }
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || { echo "[ERROR] Python 3.11+ required"; exit 1; }
command -v node >/dev/null 2>&1 || { echo "[ERROR] Node.js 24+ not found"; exit 1; }
NODE_MAJOR="$(node -p "process.versions.node.split('.')[0]")"
[ "$NODE_MAJOR" -ge 24 ] || { echo "[ERROR] Node.js 24+ required, found $NODE_MAJOR"; exit 1; }

echo; echo "[1/4] Creating the Python virtual environment in .venv ..."
[ -d .venv ] || "$PY" -m venv .venv

# venv layout differs between Windows (Git Bash) and Unix
if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; else VPY=.venv/Scripts/python.exe; fi

echo; echo "[2/4] Installing Python requirements ..."
"$VPY" -m pip install --upgrade pip
"$VPY" -m pip install -r requirements.txt

echo; echo "[3/4] Installing God's Eye View dependencies ..."
( cd gods-eye-view && npm ci --ignore-scripts --no-audit --no-fund )

echo; echo "[4/4] Building God's Eye View for production ..."
( cd gods-eye-view && npm run build )

echo
echo "============================================================"
echo " Setup complete. Start the project with ./2.run.sh"
echo "============================================================"
