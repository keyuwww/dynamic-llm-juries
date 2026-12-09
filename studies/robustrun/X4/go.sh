#!/bin/bash
# usage: go.sh <phase> <judge> <workers>; one lock dir per judge
cd /Users/isaac.chang/Downloads/llm-juries-research/interp_oct17 && source env.sh >/dev/null 2>&1
L=overturn/robustrun/X4/.lock_$2
mkdir "$L" 2>/dev/null || { echo "locked $2"; exit 1; }
trap 'rmdir "$L"' EXIT
../.venv/bin/python -W ignore overturn/robustrun/X4/run_x4.py "$1" "$2" "$3" >> overturn/robustrun/X4/out_$2.txt 2>&1
