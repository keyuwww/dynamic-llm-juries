#!/usr/bin/env python
"""Experiment 3 power analysis (amendment E3-2; CPU only, no model calls).

Primary test: D1 (evidence debate, round 1) vs MV (round-0 majority vote), exact two-sided McNemar, alpha = 0.05.
Model: each pair is discordant (exactly one of D1, MV correct) with probability pd; a discordant pair favours D1 with probability
q = (pd + delta) / (2 pd), so the true accuracy difference is delta. Power = P(McNemar p <= 0.05), computed exactly by summing
over the number of discordant pairs m ~ Bin(n, pd) and the number favouring D1 k ~ Bin(m, q). The p-value is the same exact
two-sided McNemar as score_exp1.mcnemar.

pd is taken from Experiment 1's traces (3 judges), on all 1,049 pairs and on the 849 test pairs. Sensitivity: Experiment 2's
MMLU-Pro discordance (5 judges, 108 / 1,049), since Experiment 3 has five judges.

  python power_exp3.py [--out POWER.md]
"""
import argparse
import math
import os
import sys
import types

import numpy as np
from scipy.stats import binom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.modules.setdefault("vllm", types.SimpleNamespace(__version__="not-needed"))
import e3_common as M3  # noqa: E402
import score_exp1 as S1  # noqa: E402

ALPHA = 0.05
EFFECTS = [1.5, 2.0, 2.7]
EXP1_RUN = os.path.join(HERE, "..", "traces", "full")


def exp1_d1_mv():
    J = S1.JUDGES
    r0 = {j: S1.read_rows(os.path.join(EXP1_RUN, "round0", f"{j}__round0.jsonl")) for j in J}
    r1 = {j: S1.read_rows(os.path.join(EXP1_RUN, "round1", f"evidence_r1__{j}.jsonl")) for j in J}
    pids = sorted(set.intersection(*[set(r0[j]) for j in J]))
    ok_d1, ok_mv = {}, {}
    for p in pids:
        g = r0[J[0]][p]["gold"]
        v0 = [r0[j][p]["verdict"] for j in J]
        split = {v for v in v0 if v is not None} == {0, 1}
        v1 = [r1[j][p]["verdict_after"] if split else v0[k] for k, j in enumerate(J)]
        ok_mv[p] = S1.finalize(v0, p) == g
        ok_d1[p] = S1.finalize(v1, p) == g
    return ok_d1, ok_mv


def reject_table(m_max):
    """rej[m] = sorted array of k in 0..m with exact two-sided McNemar p <= ALPHA."""
    rej = []
    for m in range(m_max + 1):
        if m == 0:
            rej.append(np.array([], int))
            continue
        cdf = binom.cdf(np.arange(m + 1), m, 0.5)
        ks = np.arange(m + 1)
        p = np.minimum(1.0, 2 * binom.cdf(np.minimum(ks, m - ks), m, 0.5))
        rej.append(ks[p <= ALPHA + 1e-12])
    return rej


def power(n, pd, delta, rej):
    q = (pd + delta) / (2 * pd)
    if not 0 <= q <= 1:
        return float("nan")
    pm = binom.pmf(np.arange(n + 1), n, pd)
    tot = 0.0
    for m in range(n + 1):
        if pm[m] < 1e-12 or len(rej[m]) == 0:
            continue
        tot += pm[m] * binom.pmf(rej[m], m, q).sum()
    return tot


def mde(n, pd, rej, target=0.8):
    lo, hi = 0.0, min(pd, 0.2)
    for _ in range(40):
        mid = (lo + hi) / 2
        if power(n, pd, mid, rej) < target:
            lo = mid
        else:
            hi = mid
    return hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    ok_d1, ok_mv = exp1_d1_mv()
    cal, test = M3.pro_split()
    assert set(cal) | set(test) == set(ok_d1)
    L = []
    P = L.append
    P("# Experiment 3: power of the primary test (D1 vs MV, exact two-sided McNemar, α = 0.05)\n")
    P("Computed exactly (binomial model, no simulation) from the discordance rate pd = share of pairs on which exactly one of D1 "
      "and MV is correct. A true effect Δ means that among discordant pairs a share (pd + Δ) / (2 pd) favours D1. "
      "Script: `exp3/power_exp3.py`. Not a model run; no cost.\n")
    P("## Experiment 1's observed D1 vs MV\n")
    P("| pairs | n | D1 % | MV % | Δ pp | D1 only / MV only | pd % | McNemar p |\n|---|---|---|---|---|---|---|---|")
    rows = {}
    for label, ids in (("all 1,049", sorted(ok_d1)), ("849 test pairs", test), ("200 calibration pairs", cal)):
        x = np.array([ok_d1[p] for p in ids])
        y = np.array([ok_mv[p] for p in ids])
        b, c, pv = S1.mcnemar(x, y)
        rows[label] = (len(ids), (b + c) / len(ids))
        P(f"| {label} | {len(ids)} | {100 * x.mean():.1f} | {100 * y.mean():.1f} | {100 * (x.mean() - y.mean()):+.1f} | "
          f"{b} / {c} | {100 * (b + c) / len(ids):.1f} | {pv:.3g} |")
    rej = reject_table(1049)
    pd_exp1 = rows["all 1,049"][1]
    pd_exp2 = 108 / 1049  # Exp 2 MMLU-Pro: D1 only 48 / MV only 60 (exp2/RESULTS.md)
    P("\n## Power\n")
    P("| discordance assumed | n | Δ = +1.5 | Δ = +2.0 | Δ = +2.7 | Δ for 80% power |\n|---|---|---|---|---|---|")
    out = {}
    for lab, pd in ((f"Exp 1, pd = {100 * pd_exp1:.1f}% (main)", pd_exp1),
                    (f"Exp 2 MMLU-Pro (5 judges), pd = {100 * pd_exp2:.1f}% (sensitivity)", pd_exp2)):
        for n in (849, 1049):
            pw = [power(n, pd, d / 100, rej) for d in EFFECTS]
            m80 = mde(n, pd, rej)
            out[(lab, n)] = pw
            P(f"| {lab} | {n:,} | " + " | ".join(f"{100 * x:.0f}%" for x in pw) + f" | +{100 * m80:.1f} pp |")
    P("\nNotes: (1) Exp 1 had three judges; with five judges the share of split pairs, and so pd, may differ. The higher pd is, "
      "the lower the power for a given Δ. (2) +2.7 pp is about Exp 1's observed gain (+2.6 pp on 1,049). (3) If the primary uses "
      "all 1,049 pairs, the 200 calibration pairs are in it; those pairs were used only to decide whether Llama-3.3-70B joins "
      "(and, before that, to compare other candidates), not to tune prompts or the test.")
    s = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(s)
    print(s)


if __name__ == "__main__":
    main()
