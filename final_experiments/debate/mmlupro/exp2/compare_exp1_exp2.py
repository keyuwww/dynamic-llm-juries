#!/usr/bin/env python
"""Experiment 1 vs Experiment 2 on the same 1,049 MMLU-Pro LABEL_OK pairs (descriptive), and judge error correlations.

  python compare_exp1_exp2.py --exp1 ../traces/full --exp2 traces/full [--out COMPARE.md]

Each experiment is scored with its own pre-registered rules (score_exp1.py: tie -> Qwen3.5-9B, then coin; score_exp2.py: tie ->
coin). Error correlation: Pearson correlation between two judges' "round-0 verdict wrong" indicators (no verdict = wrong) over the
1,049 pairs; mean over all judge pairs of the panel. Descriptive only, no tests.
"""
import argparse
import itertools
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import score_exp1 as S1  # noqa: E402
import score_exp2 as S2  # noqa: E402


def exp1(run):
    J = S1.JUDGES
    r0 = {j: S1.read_rows(os.path.join(run, "round0", f"{j}__round0.jsonl")) for j in J}
    pids = sorted(set.intersection(*[set(r0[j]) for j in J]))
    gold = np.array([r0[J[0]][p]["gold"] for p in pids])
    v0 = {p: [r0[j][p]["verdict"] for j in J] for p in pids}
    split = {p for p in pids if {v for v in v0[p] if v is not None} == {0, 1}}
    v1 = {}
    for c in ("evidence", "self"):
        r1 = {j: S1.read_rows(os.path.join(run, "round1", f"{c}_r1__{j}.jsonl")) for j in J}
        v1[c] = {p: ([r1[j][p]["verdict_after"] if p in r1[j] else v0[p][k] for k, j in enumerate(J)] if p in split else v0[p])
                 for p in pids}
    conds = {f"single: {j}": np.array([-1 if v0[p][k] is None else v0[p][k] for p in pids]) for k, j in enumerate(J)}
    conds["MV"] = np.array([S1.finalize(v0[p], p) for p in pids])
    conds["D1"] = np.array([S1.finalize(v1["evidence"][p], p) for p in pids])
    conds["S"] = np.array([S1.finalize(v1["self"][p], p) for p in pids])
    err = {j: np.array([v0[p][k] != gold[i] for i, p in enumerate(pids)]) for k, j in enumerate(J)}
    return dict(panel=J, pids=pids, gold=gold, conds=conds, err=err, split=len(split))


def exp2(run):
    X = S2.load(run)
    m = X["subset"] == "mmlu-pro"
    pids = [p for p, mm in zip(X["pids"], m) if mm]
    gold = X["gold"][m]
    conds = {(k if k.startswith("single") else k.split()[0]): v[m] for k, v in X["conds"].items()}
    err = {j: np.array([X["v0"][p][k] != gold[i] for i, p in enumerate(pids)]) for k, j in enumerate(X["panel"])}
    sp = set(X["split"])
    return dict(panel=X["panel"], pids=pids, gold=gold, conds=conds, err=err, split=sum(p in sp for p in pids))


def corr_table(E, P, label):
    P(f"\n### {label}\n")
    P("| judge pair | error correlation | both wrong % | either wrong % |\n|---|---|---|---|")
    cs = []
    for a, b in itertools.combinations(E["panel"], 2):
        x, y = E["err"][a].astype(float), E["err"][b].astype(float)
        c = np.corrcoef(x, y)[0, 1]
        cs.append(c)
        P(f"| {a} – {b} | {c:.3f} | {100 * np.mean(x * y):.1f} | {100 * np.mean(np.maximum(x, y)):.1f} |")
    P(f"| **mean over {len(cs)} pairs** | **{np.mean(cs):.3f}** | | |")
    return float(np.mean(cs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp1", required=True)
    ap.add_argument("--exp2", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    E1, E2 = exp1(a.exp1), exp2(a.exp2)
    assert E1["pids"] == E2["pids"], "the two experiments do not cover the same MMLU-Pro pairs"
    assert (E1["gold"] == E2["gold"]).all()
    L = []
    P = L.append
    P("## Experiment 1 vs Experiment 2 on the same 1,049 MMLU-Pro pairs (descriptive)\n")
    P(f"Exp 1 panel: {', '.join(E1['panel'])} (split pairs {E1['split']}). "
      f"Exp 2 panel: {', '.join(E2['panel'])} (split MMLU-Pro pairs {E2['split']}).\n")
    rng = np.random.default_rng(0)
    n = len(E1["pids"])

    def ci(ok):
        idx = rng.integers(0, n, size=(S2.N_BOOT, n))
        return np.percentile(ok[idx].mean(1), [2.5, 97.5])
    P("| condition | Exp 1 acc [95% CI] | Exp 2 acc [95% CI] |\n|---|---|---|")
    for c in ("MV", "D1", "S"):
        o1, o2 = E1["conds"][c] == E1["gold"], E2["conds"][c] == E2["gold"]
        c1, c2 = ci(o1), ci(o2)
        P(f"| {c} | {100 * o1.mean():.1f} [{100 * c1[0]:.1f}, {100 * c1[1]:.1f}] | {100 * o2.mean():.1f} [{100 * c2[0]:.1f}, {100 * c2[1]:.1f}] |")
    P("\n| | Exp 1 | Exp 2 |\n|---|---|---|")
    for lab, fn in [("D1 − MV, pp (McNemar b / c, p)", lambda E: S2.mcnemar(E["conds"]["D1"] == E["gold"], E["conds"]["MV"] == E["gold"])),
                    ("D1 − S, pp (McNemar b / c, p)", lambda E: S2.mcnemar(E["conds"]["D1"] == E["gold"], E["conds"]["S"] == E["gold"])),
                    ("S − MV, pp (McNemar b / c, p)", lambda E: S2.mcnemar(E["conds"]["S"] == E["gold"], E["conds"]["MV"] == E["gold"]))]:
        cells = []
        for E in (E1, E2):
            b, c, pv = fn(E)
            cells.append(f"{100 * (b - c) / n:+.1f} ({b} / {c}, p = {pv:.3g})")
        P(f"| {lab} | {cells[0]} | {cells[1]} |")
    P("\n| single judge | experiment | acc |\n|---|---|---|")
    for E, lab in ((E1, "Exp 1"), (E2, "Exp 2")):
        for j in E["panel"]:
            P(f"| {j} | {lab} | {100 * np.mean(E['conds'][f'single: {j}'] == E['gold']):.1f} |")
    P("\n## Judge error correlation on the 1,049 MMLU-Pro pairs (descriptive)\n")
    P("Pearson correlation of the judges' round-0 error indicators (no verdict = wrong). Higher = the judges tend to be wrong "
      "on the same pairs, which leaves fewer pairs where a minority of right judges can win the debate.")
    m1 = corr_table(E1, P, "Experiment 1 panel")
    m2 = corr_table(E2, P, "Experiment 2 panel")
    P(f"\nMean pairwise error correlation: **Exp 1 {m1:.3f}**, **Exp 2 {m2:.3f}**.")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
