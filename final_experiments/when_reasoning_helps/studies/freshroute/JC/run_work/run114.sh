#!/bin/bash
# BRIEF45 JRUN3: jev-1.14.0 via Shopify. Full, retest, paraphrase. Cached answers are skipped. Run from interp_oct17.
cd ~/Downloads/llm-juries-research/interp_oct17
PY=../.venv/bin/python; C=overturn/freshroute/JC/code; W=overturn/freshroute/JC/run_work
$PY -W ignore $C/run_jev_classify.py --via shopify          > $W/full114.json   2> $W/full114.err;   echo "full exit $?"   >> $W/run114.status
$PY -W ignore $C/run_jev_classify.py --via shopify --retest > $W/retest114.json 2> $W/retest114.err; echo "retest exit $?" >> $W/run114.status
$PY -W ignore $C/run_jev_classify.py --via shopify --para   > $W/para114.json   2> $W/para114.err;   echo "para exit $?"   >> $W/run114.status
echo "done $(date)" >> $W/run114.status
