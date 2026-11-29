#!/usr/bin/env python
"""Exploratory (NOT pre-registered): Experiment 1 + one round of plain debate (B4).

  python score_plain.py --plain traces/round1 [--exp1 ../traces/full] [--out EXP1_PLAIN_DEBATE.md]

Conditions on Experiment 1's 1,049 MMLU-Pro pairs (3 judges): MV (round-0 majority), D1 (Exp 1 evidence debate, existing
traces), B4 (plain debate, this run), S (Exp 1 self-revision, for context). Scoring exactly as score_exp1.py (no verdict = no
vote; tie -> Qwen3.5-9B -> seeded coin; single judge with no verdict = wrong). Tests: exact two-sided McNemar; paired
bootstrap 95% CI of the accuracy difference (2,000 resamples of pairs, one pair per question, percentile, seed 0).
"""
import argparse
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import score_exp1 as S1  # noqa: E402

J = S1.JUDGES
N_BOOT = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plain", default=os.path.join(HERE, "traces", "round1"))
    ap.add_argument("--exp1", default=os.path.join(HERE, "..", "traces", "full"))
    ap.add_argument("--out")
    a = ap.parse_args()
    rd = S1.read_rows
    r0 = {j: rd(os.path.join(a.exp1, "round0", f"{j}__round0.jsonl")) for j in J}
    r1 = {c: {j: rd(os.path.join(a.exp1, "round1", f"{c}_r1__{j}.jsonl")) for j in J} for c in ("evidence", "self")}
    r1["plain"] = {j: rd(os.path.join(a.plain, f"plain_r1__{j}.jsonl")) for j in J}
    pids = sorted(set.intersection(*[set(r0[j]) for j in J]))
    assert len(pids) == 1049
    gold = np.array([r0[J[0]][p]["gold"] for p in pids])
    v0 = {p: [r0[j][p]["verdict"] for j in J] for p in pids}
    sol = {p: [bool(r0[j][p]["solved"]) for j in J] for p in pids}
    split = [p for p in pids if {v for v in v0[p] if v is not None} == {0, 1}]
    ss = set(split)
    missing = Counter()
    v1 = {}
    for c in ("evidence", "self", "plain"):
        v1[c] = {}
        for p in pids:
            vs = list(v0[p])
            if p in ss:
                for k, j in enumerate(J):
                    row = r1[c][j].get(p)
                    if row is None:
                        missing[(c, j)] += 1
                    else:
                        vs[k] = row["verdict_after"]
            v1[c][p] = vs
    pred = {"MV (round-0 majority vote)": np.array([S1.finalize(v0[p], p) for p in pids]),
            "D1 evidence debate, 1 round (Exp 1)": np.array([S1.finalize(v1["evidence"][p], p) for p in pids]),
            "B4 plain debate, 1 round (this run)": np.array([S1.finalize(v1["plain"][p], p) for p in pids]),
            "S self-revision, 1 round (Exp 1)": np.array([S1.finalize(v1["self"][p], p) for p in pids])}
    ok = {k: v == gold for k, v in pred.items()}
    n = len(pids)
    sp = np.array([p in ss for p in pids])
    rng = np.random.default_rng(0)
    idx = rng.integers(0, n, size=(N_BOOT, n))
    L = []
    P = L.append
    P("# Experiment 1 + plain debate (B4): exploratory, NOT pre-registered\n")
    P(f"Experiment 1's 1,049 MMLU-Pro LABEL_OK pairs and 3-judge panel (Qwen3.5-4B, Qwen3.5-9B, gpt-oss-20b), Experiment 1's "
      f"round-0 answers reused. B4 = one round of plain debate on the {len(split)} split pairs (JudgeBench `debate.py` PLAIN_INSTR: "
      "each judge sees the other judges' verdicts and reasoning and may change its verdict freely; no evidence rule), run with "
      "Experiment 1's round-1 code and settings (greedy, cap 1,536, forced verdict on cut-off or unparsed). D1 and S are "
      "Experiment 1's existing traces. Scored as Experiment 1. Requested after Experiments 1–3 were complete; "
      "the tests below are exploratory and carry no pre-registered α.\n")
    if missing:
        P("**WARNING: round-1 rows missing:** " + ", ".join(f"{c}/{j}: {k}" for (c, j), k in sorted(missing.items())) + "\n")
    P("## Accuracy\n")
    P("| condition | acc % [95% CI] | acc on split pairs % |\n|---|---|---|")
    for k, o in ok.items():
        ci = np.percentile(o[idx].mean(1), [2.5, 97.5])
        P(f"| {k} | {100 * o.mean():.1f} [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}] | {100 * o[sp].mean():.1f} |")
    P("\n## Paired comparisons (exact two-sided McNemar; b = first right & second wrong, c = first wrong & second right; "
      "paired bootstrap 95% CI)\n")
    P("| comparison | Δ acc, pp [95% CI] | b / c | p |\n|---|---|---|---|")
    keys = list(ok)
    for x, y, lab in ((2, 0, "B4 − MV"), (2, 1, "B4 − D1"), (1, 0, "D1 − MV (Exp 1 primary, for reference)"),
                      (2, 3, "B4 − S (context)")):
        X, Y = ok[keys[x]], ok[keys[y]]
        b, c, pv = S1.mcnemar(X, Y)
        d = X.astype(float) - Y.astype(float)
        ci = np.percentile(d[idx].mean(1), [2.5, 97.5])
        P(f"| {lab} | {100 * d.mean():+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}] | {b} / {c} | {pv:.3g} |")

    P("\n## Verdict changes on split pairs, round 0 → round 1 (judge × pair; solved = own answer = gold)\n")
    P("| condition | units | changes | wrong→right (solved / unsolved) | right→wrong (solved / unsolved) | to/from no verdict |")
    P("|---|---|---|---|---|---|")
    for c, lab in (("plain", "B4 plain debate"), ("evidence", "D1 evidence debate")):
        f = Counter()
        for p in split:
            g = r0[J[0]][p]["gold"]
            for k in range(3):
                b_, e_ = v0[p][k], v1[c][p][k]
                if b_ == e_:
                    continue
                f["n"] += 1
                s = "s" if sol[p][k] else "u"
                if b_ is not None and e_ is not None and b_ != g and e_ == g:
                    f["w2r_" + s] += 1
                elif b_ is not None and e_ is not None and b_ == g and e_ != g:
                    f["r2w_" + s] += 1
                else:
                    f["other"] += 1
        P(f"| {lab} | {3 * len(split)} | {f['n']} | {f['w2r_s'] + f['w2r_u']} ({f['w2r_s']} / {f['w2r_u']}) | "
          f"{f['r2w_s'] + f['r2w_u']} ({f['r2w_s']} / {f['r2w_u']}) | {f['other']} |")

    P("\n## Per-judge cave and correction rates on split pairs\n")
    P("Cave = right at round 0 → wrong after round 1, over the judge's right round-0 verdicts. Correction = wrong or missing at "
      "round 0 → right after round 1, over its wrong-or-missing round-0 verdicts. Split by whether the judge solved the question "
      "itself (own answer = gold).\n")
    P("| condition | judge | cave | cave, solved | cave, unsolved | correction | correction, solved | correction, unsolved |")
    P("|---|---|---|---|---|---|---|---|")
    for c, lab in (("plain", "B4"), ("evidence", "D1")):
        for k, j in enumerate(J):
            cv, cr = Counter(), Counter()
            for p in split:
                g = r0[J[0]][p]["gold"]
                s = "s" if sol[p][k] else "u"
                C_ = cv if v0[p][k] == g else cr
                C_["n"] += 1
                C_["n" + s] += 1
                if (C_ is cv and v1[c][p][k] != g) or (C_ is cr and v1[c][p][k] == g):
                    C_["k"] += 1
                    C_["k" + s] += 1

            def f(cn, suf=""):
                return f"{cn['k' + suf]} / {cn['n' + suf]}" + (f" ({100 * cn['k' + suf] / cn['n' + suf]:.1f})" if cn['n' + suf] else "")
            P(f"| {lab} | {j} | {f(cv)} | {f(cv, 's')} | {f(cv, 'u')} | {f(cr)} | {f(cr, 's')} | {f(cr, 'u')} |")

    P("\n## Round-1 health (B4 plain debate)\n")
    P("| judge | rows | cut off % | finished but unparsed % | forced % | no verdict after forcing (kept previous) % | "
      "median out tokens |\n|---|---|---|---|---|---|---|")
    for j in J:
        rows = list(r1["plain"][j].values())
        P(f"| {j} | {len(rows)} | {100 * np.mean([r['finish_reason'] == 'length' for r in rows]):.1f} | "
          f"{100 * np.mean([r['unparsed_finished'] for r in rows]):.1f} | {100 * np.mean([r['forced'] for r in rows]):.1f} | "
          f"{100 * np.mean([r['kept_previous'] for r in rows]):.1f} | {int(np.median([r['n_tokens'] for r in rows]))} |")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
