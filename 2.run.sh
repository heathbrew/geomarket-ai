#!/usr/bin/env bash
# GeoMarket AI - run both servers (macOS / Linux / Git Bash). Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then VPY=.venv/Scripts/python.exe; else
  echo "[ERROR] No virtual environment found. Run ./1.start.sh first."; exit 1; fi
[ -f gods-eye-view/dist/index.html ] || { echo "[ERROR] God's Eye View is not built. Run ./1.start.sh first."; exit 1; }
[ -f GeoMarket-AI/data/processed/grid_features.csv ] || { echo "[ERROR] The real dataset is missing: GeoMarket-AI/data/processed/grid_features.csv"; exit 1; }

# Real data only: the API loads data/processed and never falls back to synthetic data.
export GEOMARKET_BOOT_SOURCE=processed

PIDS=()
cleanup() { echo; echo "Stopping servers ..."; for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT INT TERM

echo "Starting GeoMarket AI API on http://127.0.0.1:8000 ..."
"$VPY" -m uvicorn --app-dir GeoMarket-AI api.main:app --host 127.0.0.1 --port 8000 &
PIDS+=($!)

echo "Starting God's Eye View (production build) on http://127.0.0.1:4173 ..."
( cd gods-eye-view && exec npm run preview -- --host 127.0.0.1 --port 4173 --strictPort ) &
PIDS+=($!)

echo "Waiting for both servers ..."
for i in $(seq 1 40); do
  if curl -fs http://127.0.0.1:8000/api/health >/dev/null 2>&1 && curl -fs http://127.0.0.1:4173/ >/dev/null 2>&1; then break; fi
  sleep 1
done

GLOBE="http://127.0.0.1:4173/#v=2&lat=20.2961&lon=85.8245&alt=22000&heading=360&pitch=-90&roll=0&map=esri-imagery&l=03"
UI="http://127.0.0.1:8000/ui/"
opener=""
for o in xdg-open open start; do command -v "$o" >/dev/null 2>&1 && { opener="$o"; break; }; done
if [ -n "$opener" ]; then "$opener" "$GLOBE" >/dev/null 2>&1 || true; "$opener" "$UI" >/dev/null 2>&1 || true; fi

echo
echo "============================================================"
echo " Globe:      $GLOBE"
echo " Web app:    $UI"
echo " API docs:   http://127.0.0.1:8000/docs"
echo " Press Ctrl+C to stop both servers."
echo "============================================================"
wait
