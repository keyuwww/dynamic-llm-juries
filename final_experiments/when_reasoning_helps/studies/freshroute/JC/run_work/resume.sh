#!/bin/bash
# BRIEF45 JRUN resume, once the OpenRouter key limit is raised. Run from interp_oct17. Paid calls only; cached answers are skipped.
set -e
cd ~/Downloads/llm-juries-research/interp_oct17
PY=../.venv/bin/python; C=overturn/freshroute/JC/code; W=overturn/freshroute/JC/run_work
$PY -W ignore $W/key_status.py                                   # free: must show limit_remaining above about 0.5
$PY -W ignore $C/run_jev_classify.py --via openrouter            > $W/full.json   2> $W/full.err
$PY -W ignore $C/run_jev_classify.py --via openrouter --retest   > $W/retest.json 2> $W/retest.err
$PY -W ignore $C/run_jev_classify.py --via openrouter --para     > $W/para.json   2> $W/para.err
$PY -W ignore $W/key_status.py
# then, once, after checking full.json shows 7908 answered for both classifiers:
#   $PY -W ignore $C/analyze.py --model typesafe/jev-1.13-20260917
