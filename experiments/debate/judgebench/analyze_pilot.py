#!/usr/bin/env python
"""Pilot analysis: solve labels, certification, round-0 verdicts (saved vs rerun), headroom, timings.

  python analyze_pilot.py --runs runs/pilot [--questions pilot|all]

Solve correctness is graded against the official answer key (answer_key.jsonl, from verify_reference.py).
Questions whose key is a symbolic LaTeX expression (LiveBench math, non-letter, non-numeric) cannot be
graded by string match; they are reported and excluded from certification.
Certified = >=3 of 4 samples correct (n=4) or the one greedy sample correct (n=1). Abstentions count as not correct.
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
JUDGES = list(C.MODELS)
SAVED = os.path.join(C.ROOT, "data", "JudgeBench", "judgments.jsonl")


def load_jsonl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def is_symbolic(k):
    return (C.family(k["source"]) == "livebench-math" and len(k["key"]) > 1
            and not k["key"].lstrip("-").replace(".", "").isdigit())


def categorize(votes, gold):
    """votes: list of 1/0/None. Pairwise: no majority (tie / all abstain) counts as a wrong final verdict."""
    right = [v is not None and v == gold for v in votes]
    ones = sum(v == 1 for v in votes)
    zeros = sum(v == 0 for v in votes)
    maj = 1 if ones > zeros else 0 if zeros > ones else None
    n = sum(right)
    if n == len(votes):
        return "unanimous_correct", right, maj
    if maj == gold:
        return "majority_correct", right, maj
    if n == 0:
        return "all_wrong", right, maj
    return ("minority_correct" if maj is not None else "tie_some_right"), right, maj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=os.path.join(HERE, "runs", "pilot"))
    a = ap.parse_args()
    keys = {k["qid"]: k for k in load_jsonl(os.path.join(HERE, "answer_key.jsonl"))}
    pairs, questions = C.load_items()
    pmap = {p["pair_id"]: p for p in pairs}
    report = []
    P = report.append

    # ---- solve labels
    cert, solve_stats = {}, []
    for j in JUDGES:
        rows = load_jsonl(os.path.join(a.runs, f"{j}__solve.jsonl"))
        if not rows:
            continue
        nc_all, abst, ntr, toks = [], 0, 0, []
        for r in rows:
            k = keys[r["qid"]]
            s = r["samples"]
            nc = sum(x["answer"] == k["key"] for x in s)
            abst += sum(x["abstain"] for x in s)
            ntr += sum(x["finish_reason"] == "length" for x in s)
            toks += [x["n_tokens"] for x in s]
            n = len(s)
            c = None if is_symbolic(k) else (nc >= 3 if n == 4 else nc >= 1 if n == 1 else nc / n >= 0.75)
            cert[(j, r["qid"])] = c
            nc_all.append(nc / n)
        n_s = sum(len(r["samples"]) for r in rows)
        solve_stats.append(dict(judge=j, questions=len(rows), samples=n_s, sample_acc=round(float(np.mean(nc_all)), 3),
                                certified=sum(1 for r in rows if cert[(j, r["qid"])]),
                                symbolic_excluded=sum(1 for r in rows if cert[(j, r["qid"])] is None),
                                pct_abstain=round(100 * abst / n_s, 1), pct_truncated=round(100 * ntr / n_s, 1),
                                median_tokens=int(np.median(toks)), max_tokens=int(max(toks))))
    P("## Solve labels (graded against the official key)\n")
    P("| judge | questions | samples | sample acc | certified (>=3/4) | symbolic, excluded | abstain % | truncated % | median tokens | max tokens |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for s in solve_stats:
        P("| " + " | ".join(str(s[k]) for k in s) + " |")

    # ---- round-0 verdicts: rerun vs saved
    new = defaultdict(dict)
    for j in JUDGES:
        for r in load_jsonl(os.path.join(a.runs, f"{j}__judge.jsonl")):
            new[r["pair_id"]][j] = r
    pids = sorted(new)
    saved = defaultdict(dict)
    for line in open(SAVED):
        r = json.loads(line)
        if r["item_id"] in new and r["judge"] in JUDGES:
            v = r["votes"][0] if isinstance(r["votes"], list) else json.loads(r["votes"])[0]
            saved[r["item_id"]][r["judge"]] = v
    P("\n## Round-0 verdicts on the pilot pairs\n")
    P("| judge | pairs | saved acc | saved unparsed | rerun acc | rerun abstain | rerun truncated | rerun median tokens |")
    P("|---|---|---|---|---|---|---|---|")
    for j in JUDGES:
        rr = [new[p][j] for p in pids if j in new[p]]
        if not rr:
            continue
        g = [pmap[r["pair_id"]]["gold"] for r in rr]
        sv = [saved[r["pair_id"]].get(j) for r in rr]
        P(f"| {j} | {len(rr)} | {np.mean([v == gg for v, gg in zip(sv, g)]):.3f} | {sum(v is None for v in sv)} | "
          f"{np.mean([r['verdict'] == gg for r, gg in zip(rr, g)]):.3f} | {sum(r['verdict'] is None for r in rr)} | "
          f"{sum(r['finish_reason'] == 'length' for r in rr)} | {int(np.median([r['n_tokens'] for r in rr]))} |")

    # ---- headroom, saved vs rerun, with competence backing from the new solve labels
    full = [p for p in pids if all(j in new[p] for j in JUDGES)]
    P(f"\n## Headroom on the {len(full)} pilot pairs (3 GPU judges)\n")
    P("| verdicts | unanimous ✓ | majority ✓ | minority ✓ | tie, some right | all ✗ | majority acc | competence-backed (maj. wrong & a right judge certified) |")
    P("|---|---|---|---|---|---|---|---|")
    for name, getv in [("saved (8,192-token cap, thinking on)", lambda p, j: saved[p].get(j)),
                       ("rerun (2,048 cap, thinking off/low)", lambda p, j: new[p][j]["verdict"])]:
        cats, cb, macc = Counter(), 0, 0
        for p in full:
            gold = pmap[p]["gold"]
            votes = [getv(p, j) for j in JUDGES]
            c, right, maj = categorize(votes, gold)
            cats[c] += 1
            macc += int(maj == gold)
            if maj != gold and any(rt and cert.get((j, pmap[p]["qid"])) for j, rt in zip(JUDGES, right)):
                cb += 1
        n = len(full)
        P(f"| {name} | " + " | ".join(f"{cats[c]} ({100 * cats[c] / n:.0f}%)" for c in
                                      ["unanimous_correct", "majority_correct", "minority_correct", "tie_some_right", "all_wrong"])
          + f" | {100 * macc / n:.0f}% | {cb} ({100 * cb / n:.0f}%) |")

    # ---- timings
    P("\n## Timing (L4) and extrapolation to 459 questions / 547 pairs\n")
    P("| judge | stage | units | load s | gen s | out tokens | tok/s | est. full gen min | est. full total min |")
    P("|---|---|---|---|---|---|---|---|---|")
    tot = 0.0
    for t in load_jsonl(os.path.join(a.runs, "timings.jsonl")):
        full_units = 459 if t["stage"] == "solve" else 547
        est = t["gen_s"] * full_units / max(t["n_units"], 1) / 60
        tot += est + t["load_s"] / 60
        P(f"| {t['model']} | {t['stage']} | {t['n_units']} | {t['load_s']} | {t['gen_s']} | {t['out_tokens']} | {t['tok_per_s']} | "
          f"{est:.0f} | {est + t['load_s'] / 60:.0f} |")
    P(f"\nEstimated full run: about **{tot / 60:.1f} GPU-hours** (sum over rows, generation scales linearly; "
      "small pilot batches underuse the GPU, so this is probably an overestimate).")
    out = "\n".join(report)
    open(os.path.join(a.runs, "PILOT_REPORT.md"), "w").write("# JudgeBench pilot report\n\n" + out + "\n")
    print(out)


if __name__ == "__main__":
    main()
