#!/usr/bin/env bash
# Previews the static site exactly as GitHub Pages will serve it (frontend + Models), without any API server.
set -euo pipefail
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then VPY=.venv/Scripts/python.exe; else echo "Run ./1.start.sh first."; exit 1; fi
rm -rf _site && mkdir _site
cp -r Deployments/. _site/ && cp -r Models _site/Models && rm -rf _site/tests
echo "Static site: http://127.0.0.1:8080/   (Ctrl+C to stop)"
for o in xdg-open open start; do command -v "$o" >/dev/null 2>&1 && { "$o" "http://127.0.0.1:8080/" >/dev/null 2>&1 || true; break; }; done
exec "$VPY" -m http.server 8080 --bind 127.0.0.1 --directory _site
