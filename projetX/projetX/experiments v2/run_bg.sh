#!/bin/bash
# Lance une campagne détachée : run_bg.sh <tag> <args campaign.py...>
cd "$(dirname "$0")/code"
export PYTHONUTF8=1
tag=$1; shift
nohup 'C:\Users\siand\dev\X_3A\RO_EDF\.venv\Scripts\python.exe' campaign.py "$@" > "../results/$tag.out" 2>&1 &
echo "lancé $tag"
