#!/usr/bin/env python
"""Health check of one debate round before running the next.

  python check_round.py --round 1 [--debate runs/debate] [--show 5]

Per (condition, judge): rows, verdicts that did not parse (even after forcing), cut off (token cap),
forced, verdict changes (wrong->right / right->wrong / to-from none). Then prints --show transcripts
(seeded random mix of changed and unchanged rows) for reading.
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--round", type=int, required=True)
ap.add_argument("--debate", default=os.path.join(HERE, "runs", "debate"))
ap.add_argument("--show", type=int, default=5)
a = ap.parse_args()
split = json.load(open(os.path.join(a.debate, "split_pairs.json")))
print(f"split pairs: {len(split)}\n")
print("| cond | judge | rows | unparsed (raw) | cut off | forced | still no verdict | changes | wrong→right | right→wrong | "
      "median tokens |\n|---|---|---|---|---|---|---|---|---|---|---|")
allrows = []
tot = dict(n=0, raw=0, cut=0, forced=0, none=0, ch=0)
for cond in ["evidence", "plain", "self"]:
    for j in C.MODELS:
        p = os.path.join(a.debate, f"{cond}_r{a.round}__{j}.jsonl")
        if not os.path.exists(p):
            print(f"| {cond} | {j} | missing | | | | | | | | |")
            continue
        rr = [json.loads(l) for l in open(p)]
        allrows += rr
        n = len(rr)
        raw = sum(r["finish_reason"] != "length" and C.parse_verdict(C.final_text(r["text"])) is None for r in rr)
        cut = sum(r["finish_reason"] == "length" for r in rr)
        frc = sum(bool(r.get("forced")) for r in rr)
        none = sum(r["verdict_parsed"] is None for r in rr)
        ch = [r for r in rr if r["verdict_after"] != r["verdict_before"]]
        w2r = sum(r["verdict_before"] is not None and r["verdict_before"] != r["gold"] and r["verdict_after"] == r["gold"] for r in ch)
        r2w = sum(r["verdict_before"] == r["gold"] and r["verdict_after"] is not None and r["verdict_after"] != r["gold"] for r in ch)
        med = sorted(r["n_tokens"] for r in rr)[n // 2]
        miss = len(set(split) - {r["pair_id"] for r in rr})
        for k, v in dict(n=n, raw=raw, cut=cut, forced=frc, none=none, ch=len(ch)).items():
            tot[k] += v
        print(f"| {cond} | {j} | {n}{' (missing ' + str(miss) + ')' if miss else ''} | {raw} ({100 * raw / n:.0f}%) | "
              f"{cut} ({100 * cut / n:.0f}%) | {frc} | {none} | {len(ch)} ({100 * len(ch) / n:.0f}%) | {w2r} | {r2w} | {med} |")
if tot["n"]:
    print(f"\nTotal: {tot['n']} rows; unparsed {100 * tot['raw'] / tot['n']:.1f}%, cut off {100 * tot['cut'] / tot['n']:.1f}%, "
          f"still no verdict {100 * tot['none'] / tot['n']:.1f}%, changes {tot['ch']}")

rng = random.Random(a.round)
chg = [r for r in allrows if r["verdict_after"] != r["verdict_before"]]
same = [r for r in allrows if r["verdict_after"] == r["verdict_before"]]
pick = rng.sample(chg, min(len(chg), (a.show + 1) // 2)) + rng.sample(same, min(len(same), a.show // 2))
for r in pick[:a.show]:
    print(f"\n{'=' * 100}\n{r['cond']} r{r['round']} {r['model']} pair {r['pair_id']}  before={r['verdict_before']} "
          f"after={r['verdict_after']} gold(1=A)={r['gold']} forced={r.get('forced')} finish={r['finish_reason']} "
          f"tokens={r['n_tokens']}\n{'-' * 100}\n{r['text'][-2500:]}")
