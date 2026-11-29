#!/usr/bin/env python
"""Automatic stop rule (pre-registered). Run after round 0 and grading.

  python gate.py --r0 runs/full --results RESULTS.md

1. Completeness: every judge has all 456 round-0 rows and every grader graded every other judge's own answer.
2. Headroom = share of items where the majority vote is wrong or tied and at least one right judge solved the item.
3. headroom >= 5%: write <r0>/split_items.json and <r0>/GATE.md, exit 0 (the chain continues).
   headroom < 5% or incomplete: write the reason to RESULTS.md and exit 1 (dependent jobs are cancelled).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score_bff as S  # noqa: E402
from progress_log import log  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--r0", default=os.path.join(HERE, "runs", "full"))
ap.add_argument("--results", default=os.path.join(HERE, "RESULTS.md"))
ap.add_argument("--threshold", type=float, default=0.05)
a = ap.parse_args()
items, R, G, solved = S.load_round0(a.r0)
probs = S.check_complete(items, R, G)
stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
if probs:
    open(a.results, "w").write(f"# BFF-Bench confirmation test: STOPPED (error)\n\n{stamp}, `gate.py`: round 0 or grading is incomplete, "
                               f"so the stop rule could not be applied and no debate was run.\n\n" + "\n".join(f"- {p}" for p in probs) + "\n")
    log("gate STOPPED: round 0 or grading incomplete (" + "; ".join(probs) + "). See bff/RESULTS.md.")
    print("INCOMPLETE:", probs)
    sys.exit(1)
hr = S.headroom(items, R, solved)
N = hr["n"]
share = hr["competence_backed"] / N
split = sorted(i for i in items if all(R[j][i]["verdict"] is not None for j in S.J) and len({R[j][i]["verdict"] for j in S.J}) == 2)
summary = (f"- Items: {N}; split items (verdicts disagree): {len(split)} ({100 * len(split) / N:.1f}%)\n"
           f"- **Headroom (majority wrong or tied, and at least one right judge solved the item): {hr['competence_backed']} ({100 * share:.1f}%)**, "
           f"threshold {100 * a.threshold:.0f}%\n"
           f"- Majority wrong with at least one right judge: {hr['mv_wrong_some_right']} ({100 * hr['mv_wrong_some_right'] / N:.1f}%)\n"
           f"- Exactly one judge right (all three verdicts present): {hr['minority_correct']} ({100 * hr['minority_correct'] / N:.1f}%)\n"
           + "".join(f"- {j}: accuracy {100 * sum(R[j][i]['verdict'] == items[i]['gold'] for i in items) / N:.1f}%, solved "
                     f"{sum(solved[(i, j)] for i in items)} ({100 * sum(solved[(i, j)] for i in items) / N:.0f}%)\n" for j in S.J))
if share < a.threshold:
    open(a.results, "w").write(f"# BFF-Bench confirmation test: STOPPED (stop rule)\n\n{stamp}, `gate.py`: the pre-registered stop rule failed "
                               f"(headroom under {100 * a.threshold:.0f}%), so no debate was run.\n\n{summary}")
    log(f"stop rule FAILED: headroom {100 * share:.1f}% < 5%; no debate. See bff/RESULTS.md.")
    print("STOP RULE FAILED\n" + summary)
    sys.exit(1)
json.dump(split, open(os.path.join(a.r0, "split_items.json"), "w"), indent=1)
open(os.path.join(a.r0, "GATE.md"), "w").write(f"# Stop rule: PASSED ({stamp})\n\n{summary}")
log(f"stop rule PASSED: headroom {100 * share:.1f}%; {len(split)} split items; debate rounds start. Details: bff/runs/full/GATE.md.")
print("STOP RULE PASSED\n" + summary)
