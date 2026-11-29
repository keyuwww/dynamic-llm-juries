#!/usr/bin/env python
"""Pilot report: round-0 health (cut off, unparsed, forced, own answers), grader agreement, timing, and a seeded sample of
20 grader decisions for the hand check.   python pilot_report.py [--out runs/pilot] [--spot 20]"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bff_common as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(HERE, "runs", "pilot"))
ap.add_argument("--spot", type=int, default=20)
a = ap.parse_args()
items = B.load_items()
J = list(B.MODELS)


def jl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


R = {j: {r["item_id"]: r for r in jl(os.path.join(a.out, f"{j}__round0.jsonl"))} for j in J}
print("## Round 0\n\n| judge | items | cut off | finished, no verdict | forced | verdict still missing | own answer from line / follow-up / none "
      "| accuracy vs human | median tokens |\n|---|---|---|---|---|---|---|---|---|")
for j in J:
    rr = list(R[j].values())
    n = len(rr)
    if not n:
        print(f"| {j} | 0 | | | | | | | |")
        continue
    cut = sum(r["finish_reason"] == "length" for r in rr)
    unp = sum(r["finish_reason"] != "length" and r["verdict_parsed"] is None for r in rr)
    frc = sum(r["forced"] for r in rr)
    miss = sum(r["verdict"] is None for r in rr)
    src = [r.get("own_answer_source") for r in rr]
    acc = sum(r["verdict"] == r["gold"] for r in rr)
    med = sorted(r["n_tokens"] for r in rr)[n // 2]
    print(f"| {j} | {n} | {cut} ({100 * cut / n:.0f}%) | {unp} ({100 * unp / n:.0f}%) | {frc} | {miss} | "
          f"{src.count('line')} / {src.count('followup')} / {src.count(None)} | {acc}/{n} | {med} |")

G = {}
for g in J:
    for r in jl(os.path.join(a.out, f"grades__by_{g}.jsonl")):
        G.setdefault((r["item_id"], r["judge"]), {})[g] = r
print("\n## Grading (cross-grading: the two other judges)\n")
if G:
    both = [v for v in G.values() if len(v) == 2]
    agree = sum(len({r["verdict"] for r in v.values()}) == 1 for v in both)
    print(f"- answers graded by both graders: {len(both)}; graders agree on {agree} ({100 * agree / max(1, len(both)):.0f}%)")
    for g in J:
        rr = [v[g] for v in G.values() if g in v]
        if rr:
            print(f"- {g} as grader: {len(rr)} grades, {sum(r['verdict'] == 1 for r in rr)} CORRECT, "
                  f"cut off {sum(r['finish_reason'] == 'length' for r in rr)}, forced {sum(r['forced'] for r in rr)}")
    print("\n| judge | own answers | solved (both graders CORRECT) | one grader CORRECT | neither |\n|---|---|---|---|---|")
    for j in J:
        vs = [v for (i, jj), v in G.items() if jj == j and len(v) == 2]
        s = [sum(r["verdict"] == 1 for r in v.values()) for v in vs]
        print(f"| {j} | {len(vs)} | {s.count(2)} | {s.count(1)} | {s.count(0)} |")

print("\n## Timing\n")
for t in jl(os.path.join(a.out, "timings.jsonl")):
    print(f"- {t['model']} {t['stage']}: {t['n_units']} units, load {t['load_s']} s, generation {t['gen_s']} s, {t['out_tokens']} tokens")

if G and a.spot:
    keys = sorted(k for k, v in G.items() if len(v) == 2)
    pick = random.Random(0).sample(keys, min(a.spot, len(keys)))
    with open(os.path.join(a.out, "SPOTCHECK_grader.md"), "w") as f:
        for n, (i, j) in enumerate(pick, 1):
            x = items[i]
            v = G[(i, j)]
            f.write(f"\n{'=' * 100}\n### {n}. item {i} (turn {x['turn']}), answer by {j}; grades: "
                    + ", ".join(f"{g}={'CORRECT' if r['verdict'] == 1 else 'INCORRECT' if r['verdict'] == 0 else 'none'}"
                                for g, r in v.items()) + "\n")
            f.write(f"\n**Final question:** {x['question'][:2500]}\n\n**Expert reference:** {x['ref'][:3000]}\n\n"
                    f"**Judge's MY ANSWER:** {next(iter(v.values()))['own_answer']}\n")
            for g, r in v.items():
                f.write(f"\n**{g} grader reasoning (end):** {B.final_text(r['text'])[-600:]}\n")
    print(f"\nSpot-check sample written to {os.path.join(a.out, 'SPOTCHECK_grader.md')}")
