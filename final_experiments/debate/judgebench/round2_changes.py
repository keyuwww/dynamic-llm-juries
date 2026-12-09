#!/usr/bin/env python
"""Exploratory (CPU only): what do round-2 verdict changes do? Uses the existing debate transcripts.

  python round2_changes.py [--r0 runs/full] [--debate runs/debate]

Per judge-pair on split pairs, a round-2 change = verdict after r2 != verdict after r1 (both A/B).
- Reverting: a right->wrong change in r2 by a judge whose r1 step was wrong->right (r0 wrong, r1 right, r2 wrong).
- Toward the current majority: the new verdict is held by BOTH other judges after round 1.
- Toward a solved judge: at least one other judge holding the new verdict after round 1 solved the question.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402
import score  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--r0", default=os.path.join(HERE, "runs", "full"))
ap.add_argument("--debate", default=os.path.join(HERE, "runs", "debate"))
a = ap.parse_args()
pids, R, pmap = score.load_round0(a.r0)
J = list(C.MODELS)
split = json.load(open(os.path.join(a.debate, "split_pairs.json")))


def load(cond, rnd):
    out = {}
    for j in J:
        for r in score.jl(os.path.join(a.debate, f"{cond}_r{rnd}__{j}.jsonl")):
            out.setdefault(r["pair_id"], {})[j] = r["verdict_after"]
    return out


def pct(x, n):
    return f"{x} ({100 * x / n:.0f}%)" if n else "0"


print("| condition | round-2 changes | wrong→right | right→wrong | right→wrong that revert a round-1 wrong→right | "
      "toward current majority (both others) | toward a solved judge | toward both a majority and a solved judge | "
      "toward neither |\n|---|---|---|---|---|---|---|---|---|")
for cond, label in [("evidence", "D1 evidence"), ("plain", "B4 plain (comparison)")]:
    v1, v2 = load(cond, 1), load(cond, 2)
    n = w2r = r2w = rev = tmaj = tsol = both = neither = 0
    for p in split:
        g = pmap[p]["gold"]
        for k, j in enumerate(J):
            b, e = v1[p][j], v2[p][j]
            if b is None or e is None or b == e:
                continue
            n += 1
            if e == g:
                w2r += 1
            else:
                r2w += 1
                if R[p][j]["verdict"] is not None and R[p][j]["verdict"] != g:
                    rev += 1
            holders = [jj for jj in J if jj != j and v1[p][jj] == e]
            m = len(holders) == 2
            s = any(R[p][jj]["certified"] for jj in holders)
            tmaj += m
            tsol += s
            both += m and s
            neither += (not m) and (not s)
    print(f"| {label} | {n} | {pct(w2r, n)} | {pct(r2w, n)} | {rev} of {r2w} ({100 * rev / max(1, r2w):.0f}%) | "
          f"{pct(tmaj, n)} | {pct(tsol, n)} | {pct(both, n)} | {pct(neither, n)} |")
