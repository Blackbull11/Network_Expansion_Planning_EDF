#!/bin/bash
# Attend la fin des campagnes en cours puis lance les files suivantes.
cd "$(dirname "$0")"
count() { grep -c "=== fin" "$1" 2>/dev/null || echo 0; }
# voie 2 : bornes Grand/TrèsGrand après Petit/Moyen
( while [ "$(count results/E4/bounds.log)" -lt 1 ]; do sleep 60; done; ./queue.sh queue_L2.txt ) &
# voies 3, 4, 5 : après la fin des 4 campagnes E3 (2e « === fin » dans chaque journal)
( while true; do ok=1; for f in naive naive_ws compact compact_ws; do [ "$(count results/E3/$f.log)" -lt 2 ] && ok=0; done; [ $ok = 1 ] && break; sleep 60; done
  echo "[$(date +%H:%M:%S)] E3 terminé" >> results/orchestrate.log
  ./queue.sh queue_L3.txt &
  ./queue.sh queue_L4.txt &
  ./queue.sh queue_P2.txt &
  wait ) &
wait
