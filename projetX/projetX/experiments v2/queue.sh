#!/bin/bash
# Exécute une file de campagnes l'une après l'autre : queue.sh <fichier de file>
# Chaque ligne du fichier : <tag> <arguments de campaign.py>
Q="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
cd "$(dirname "$0")/code"
export PYTHONUTF8=1
PY='C:\Users\siand\dev\X_3A\RO_EDF\.venv\Scripts\python.exe'
while read -r tag args; do
  [ -z "$tag" ] && continue
  case "$tag" in \#*) continue;; esac
  echo "[$(date +%H:%M:%S)] début $tag" >> "../results/queue_$(basename $1 .txt).log"
  eval "\"$PY\" campaign.py $args" > "../results/$tag.out" 2>&1
  echo "[$(date +%H:%M:%S)] fin $tag" >> "../results/queue_$(basename $1 .txt).log"
done < "$Q"
