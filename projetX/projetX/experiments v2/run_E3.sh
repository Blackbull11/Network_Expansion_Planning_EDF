#!/bin/bash
# Expérience 3 : 4 variantes du PLNE, 900 s, 3 threads, arrêt après 5 échecs
cd "$(dirname "$0")/code"
PY='C:\Users\siand\dev\X_3A\RO_EDF\.venv\Scripts\python.exe'
export PYTHONUTF8=1
"$PY" campaign.py naive   --exp E3 --time-limit 900 --threads 3 --workers 1 --stop-after 5 --tag naive    > ../results/E3_naive.out 2>&1 &
"$PY" campaign.py naive   --exp E3 --time-limit 900 --threads 3 --workers 1 --stop-after 5 --tag naive_ws --cfg '{"warm": true}' > ../results/E3_naive_ws.out 2>&1 &
"$PY" campaign.py compact --exp E3 --time-limit 900 --threads 3 --workers 1 --stop-after 5 --tag compact  > ../results/E3_compact.out 2>&1 &
"$PY" campaign.py compact --exp E3 --time-limit 900 --threads 3 --workers 1 --stop-after 5 --tag compact_ws --cfg '{"warm": true}' > ../results/E3_compact_ws.out 2>&1 &
wait
