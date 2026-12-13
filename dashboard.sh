#!/bin/sh
# Interactive dashboard: opens http://127.0.0.1:8050/ in the browser (Ctrl+C to stop).
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
PYTHONUTF8=1 exec "$PY" dashboard/server.py --open "$@"
