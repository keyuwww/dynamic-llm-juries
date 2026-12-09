#!/usr/bin/env python
"""Experiment 2 scoring, as pre-registered in PROGRESS.md (2026-11-24), same rules as Experiment 1 (score_exp1.py + Amendment 1),
generalised to the five-judge panel and to two subsets. CPU only, numpy only.

  python score_exp2.py --run <dir with panel.json, round0/, round1/> [--out RESULTS.md]

Conditions (non-split pairs keep their round-0 verdicts everywhere): each single judge (round 0), MV (majority of the round-0
verdicts), D1 (evidence debate, one round, equal vote), S (self-revision, one round, equal vote).
Primary: pooled D1 vs MV, exact two-sided McNemar, alpha = 0.05.
Secondary: D1 vs MV on MMLU-Pro and on Redux separately; pooled D1 vs each single judge; pooled D1 vs S; the 1,049 MMLU-Pro pairs for
comparison with Experiment 1 (= the MMLU-Pro subset; the side-by-side table is made by compare_exp1_exp2.py).
Descriptive (labelled): S vs MV.
Rules: a judge with no verdict does not vote; a tie (possible only when an even number of votes remains) -> coin flip seeded by
pair_id (Experiment 1's first fallback, Qwen3.5-9B, is not in this panel); a single judge with no verdict counts as wrong.
Bootstrap: 2,000 resamples of questions (clusters; 829 Redux questions have 830 pairs), percentile 95% CIs.
"""
import argparse
import hashlib
import json
import math
import os
from collections import Counter

import numpy as np

N_BOOT = 2000
ALPHA = 0.05
SUBSETS = [("pooled", None), ("MMLU-Pro", "mmlu-pro"), ("MMLU-Redux", "mmlu-redux")]


def read_rows(path):
    rows = {}
    if not os.path.exists(path):
        return rows
    for line in open(path):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows[r["pair_id"]] = r
    return rows


def coin(pair_id):
    return int(hashlib.sha256(pair_id.encode()).hexdigest(), 16) % 2


def majority(votes):
    s = sum(1 if v == 1 else -1 for v in votes if v is not None)
    return None if s == 0 else int(s > 0)


def finalize(votes, pair_id):
    m = majority(votes)
    return m if m is not None else coin(pair_id)


def mcnemar(ok_x, ok_y):
    b = int(np.sum(ok_x & ~ok_y))
    c = int(np.sum(~ok_x & ok_y))
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    return b, c, min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def kappa(pred, g):
    po = np.mean(pred == g)
    pe = np.mean(pred == 1) * np.mean(g == 1) + np.mean(pred == 0) * np.mean(g == 0)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def bal_acc(pred, g):
    return 0.5 * (np.mean(pred[g == 1] == 1) + np.mean(pred[g == 0] == 0))


class Boot:
    """Cluster (question) bootstrap: draws question indices, expands to pair indices."""

    def __init__(self, groups, seed=0):
        self.rng = np.random.default_rng(seed)
        ug, inv = np.unique(groups, return_inverse=True)
        self.members = [np.flatnonzero(inv == k) for k in range(len(ug))]

    def ci(self, fn):
        vals = []
        for _ in range(N_BOOT):
            pick = self.rng.integers(0, len(self.members), len(self.members))
            idx = np.concatenate([self.members[k] for k in pick])
            vals.append(fn(idx))
        return np.percentile(vals, [2.5, 97.5])


def pct(x):
    return f"{100 * x:.1f}"


def load(run):
    panel = json.load(open(os.path.join(run, "panel.json")))
    r0 = {j: read_rows(os.path.join(run, "round0", f"{j}__round0.jsonl")) for j in panel}
    pids = sorted(set.intersection(*[set(r0[j]) for j in panel]))
    r1 = {c: {j: read_rows(os.path.join(run, "round1", f"{c}_r1__{j}.jsonl")) for j in panel} for c in ("evidence", "self")}
    v0 = {p: [r0[j][p]["verdict"] for j in panel] for p in pids}
    split = [p for p in pids if {v for v in v0[p] if v is not None} == {0, 1}]
    sset = set(split)
    v1, missing = {}, Counter()
    for c in ("evidence", "self"):
        v1[c] = {}
        for p in pids:
            vs = list(v0[p])
            if p in sset:
                for k, j in enumerate(panel):
                    row = r1[c][j].get(p)
                    if row is None:
                        missing[(c, j)] += 1
                    else:
                        vs[k] = row["verdict_after"]
            v1[c][p] = vs
    ref = r0[panel[0]]
    gold = np.array([ref[p]["gold"] for p in pids])
    subset = np.array([ref[p]["subset"] for p in pids])
    qid = np.array([ref[p]["qid"] for p in pids])
    sol = {p: [bool(r0[j][p]["solved"]) for j in panel] for p in pids}
    conds = {f"single: {j}": np.array([-1 if v0[p][k] is None else v0[p][k] for p in pids]) for k, j in enumerate(panel)}
    conds["MV majority vote (round 0)"] = np.array([finalize(v0[p], p) for p in pids])
    conds["D1 evidence debate, 1 round"] = np.array([finalize(v1["evidence"][p], p) for p in pids])
    conds["S self-revision, 1 round"] = np.array([finalize(v1["self"][p], p) for p in pids])
    return dict(panel=panel, r0=r0, r1=r1, pids=pids, v0=v0, v1=v1, split=split, missing=missing, gold=gold, subset=subset,
                qid=qid, sol=sol, conds=conds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    ap.add_argument("--title", default="Experiment 2: results")
    a = ap.parse_args()
    X = load(a.run)
    panel, r0, r1, pids, v0, v1 = X["panel"], X["r0"], X["r1"], X["pids"], X["v0"], X["v1"]
    gold, subset, conds, sol = X["gold"], X["subset"], X["conds"], X["sol"]
    n = len(pids)
    split = X["split"]
    sp = np.array([p in set(split) for p in pids])
    L = []
    P = L.append
    P(f"# {a.title}\n")
    P(f"Generated by `score_exp2.py`. Panel (Judge 1–{len(panel)}): {', '.join(panel)}. {n} pairs with every round-0 judge "
      f"(MMLU-Pro {int(np.sum(subset == 'mmlu-pro'))}, Redux {int(np.sum(subset == 'mmlu-redux'))}); split (debated) pairs: "
      f"{len(split)} ({pct(sp.mean())}%; MMLU-Pro {int(np.sum(sp & (subset == 'mmlu-pro')))}, "
      f"Redux {int(np.sum(sp & (subset == 'mmlu-redux')))}).")
    if X["missing"]:
        P("\n**WARNING: round-1 rows missing** (those judges keep their round-0 verdict): "
          + ", ".join(f"{c}/{j}: {k}" for (c, j), k in sorted(X["missing"].items())))

    # ---- round-0 health per judge and subset
    P("\n## Round 0 per judge\n")
    P("| subset | judge | acc (no verdict = wrong) | solved % | cut off (forced) % | unparsed, finished % | no verdict after forcing % | "
      "own answer via follow-up % | no own answer % | abstained: prompt too long | verdict right = solved % | median out tokens |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for sname, sval in SUBSETS:
        m = np.ones(n, bool) if sval is None else subset == sval
        for k, j in enumerate(panel):
            rows = [r0[j][p] for p, mm in zip(pids, m) if mm]
            P(f"| {sname} | {j} | {pct(np.mean([r['verdict'] == r['gold'] for r in rows]))} | {pct(np.mean([r['solved'] for r in rows]))} | "
              f"{pct(np.mean([r['finish_reason'] == 'length' for r in rows]))} | {pct(np.mean([r['unparsed_finished'] for r in rows]))} | "
              f"{pct(np.mean([r['verdict'] is None for r in rows]))} | {pct(np.mean([r['own_answer_source'] == 'followup' for r in rows]))} | "
              f"{pct(np.mean([r['own_answer'] is None for r in rows]))} | {sum(bool(r.get('abstained_too_long')) for r in rows)} | "
              f"{pct(np.mean([r['solved'] == (r['verdict'] == r['gold']) for r in rows]))} | {(int(np.median([r['n_tokens'] for r in rows])) if rows else '–')} |")

    # ---- accuracy by condition and subset
    P("\n## Accuracy by condition\n")
    P("| subset | condition | acc [95% CI] | balanced acc [95% CI] | κ [95% CI] | acc on split pairs |\n|---|---|---|---|---|---|")
    for sname, sval in SUBSETS:
        m = np.ones(n, bool) if sval is None else subset == sval
        B = Boot(X["qid"][m])
        g = gold[m]
        for name, pred in conds.items():
            pr = pred[m]
            ok = pr == g
            ci = B.ci(lambda i: ok[i].mean())
            cib = B.ci(lambda i: bal_acc(pr[i], g[i]))
            cik = B.ci(lambda i: kappa(pr[i], g[i]))
            sm = sp[m]
            P(f"| {sname} | {name} | {pct(ok.mean())} [{pct(ci[0])}, {pct(ci[1])}] | {pct(bal_acc(pr, g))} [{pct(cib[0])}, {pct(cib[1])}] | "
              f"{kappa(pr, g):.3f} [{cik[0]:.3f}, {cik[1]:.3f}] | {pct(ok[sm].mean()) if sm.any() else 'n/a'} |")

    # ---- tests
    def test(label, x, y, m, kind):
        B = Boot(X["qid"][m])
        okx, oky = conds[x][m] == gold[m], conds[y][m] == gold[m]
        b, c, pv = mcnemar(okx, oky)
        d = okx.astype(float) - oky.astype(float)
        ci = B.ci(lambda i: d[i].mean())
        sig = ("**significant**" if pv < ALPHA else "not significant") if kind == "PRIMARY" else ""
        P(f"| {kind} | {label} | {100 * d.mean():+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}] | {b} / {c} | {pv:.3g} | {sig} |")

    D1, MV, S = "D1 evidence debate, 1 round", "MV majority vote (round 0)", "S self-revision, 1 round"
    allm = np.ones(n, bool)
    P("\n## Pre-registered tests (exact two-sided McNemar; b = first right & second wrong, c = the reverse)\n")
    P("| | comparison | Δ acc, pp [95% CI] | b / c | p | at α = 0.05 |\n|---|---|---|---|---|---|")
    test("pooled: D1 − MV", D1, MV, allm, "PRIMARY")
    test(f"MMLU-Pro ({int(np.sum(subset == 'mmlu-pro')):,}): D1 − MV", D1, MV, subset == "mmlu-pro", "secondary")
    test(f"MMLU-Redux ({int(np.sum(subset == 'mmlu-redux')):,}): D1 − MV", D1, MV, subset == "mmlu-redux", "secondary")
    for j in panel:
        test(f"pooled: D1 − {j}", D1, f"single: {j}", allm, "secondary")
    test("pooled: D1 − S", D1, S, allm, "secondary")
    P("\nSecondary tests are reported without multiplicity correction.")
    P("\n## Descriptive: self-revision vs majority vote (not pre-registered as a test)\n")
    P("| | comparison | Δ acc, pp [95% CI] | b / c | p (for reference) | |\n|---|---|---|---|---|---|")
    test("pooled: S − MV", S, MV, allm, "descriptive")
    test("MMLU-Pro: S − MV", S, MV, subset == "mmlu-pro", "descriptive")
    test("MMLU-Redux: S − MV", S, MV, subset == "mmlu-redux", "descriptive")

    # ---- verdict changes by solved / unsolved
    agree = np.mean([sol[p][k] == (v0[p][k] == gold[i]) for i, p in enumerate(pids) for k in range(len(panel))])
    agree_sp = np.mean([sol[p][k] == (v0[p][k] == gold[i]) for i, p in enumerate(pids) if sp[i] for k in range(len(panel))])
    P("\n## Verdict changes on split pairs, round 0 → round 1 (per judge × pair; solved = own answer letter = gold)\n")
    if agree >= 0.9:
        P(f"> As in Experiment 1, \"solved\" nearly equals \"round-0 verdict right\": they agree on {pct(agree)}% of judge × pair "
          f"units ({pct(agree_sp)}% on split pairs). The solved/unsolved split below therefore almost repeats right/wrong at "
          f"round 0 and carries little information; it is reported as pre-registered.\n")
    else:
        P(f"> \"Solved\" and \"round-0 verdict right\" agree on {pct(agree)}% of judge × pair units ({pct(agree_sp)}% on split "
          f"pairs).\n")
    P("| subset | condition | judge × pair units | changes | wrong→right (solved / unsolved) | right→wrong (solved / unsolved) | to/from no verdict |")
    P("|---|---|---|---|---|---|---|")
    for sname, sval in SUBSETS:
        for c, lab in (("evidence", "D1"), ("self", "S")):
            f = Counter()
            for i, p in enumerate(pids):
                if not sp[i] or (sval and subset[i] != sval):
                    continue
                g = gold[i]
                for k in range(len(panel)):
                    f["units"] += 1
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
            P(f"| {sname} | {lab} | {f['units']} | {f['n']} | {f['w2r_s'] + f['w2r_u']} ({f['w2r_s']} / {f['w2r_u']}) | "
              f"{f['r2w_s'] + f['r2w_u']} ({f['r2w_s']} / {f['r2w_u']}) | {f['other']} |")

    # ---- cave / correction
    P("\n## Per-judge cave and correction rates on split pairs (pooled)\n")
    P("Cave = right at round 0 → wrong after round 1, over the judge's right round-0 verdicts. Correction = wrong or missing at "
      "round 0 → right after round 1, over the judge's wrong-or-missing round-0 verdicts.\n")
    P("| condition | judge | cave: k / n (%) | cave, solved | cave, unsolved | correction: k / n (%) | correction, solved | correction, unsolved |")
    P("|---|---|---|---|---|---|---|---|")
    for c, lab in (("evidence", "D1"), ("self", "S")):
        for k, j in enumerate(panel):
            cv, cr = Counter(), Counter()
            for i, p in enumerate(pids):
                if not sp[i]:
                    continue
                g = gold[i]
                s = "s" if sol[p][k] else "u"
                tgt = cv if v0[p][k] == g else cr
                tgt["n"] += 1
                tgt["n" + s] += 1
                if (v1[c][p][k] != g) if tgt is cv else (v1[c][p][k] == g):
                    tgt["k"] += 1
                    tgt["k" + s] += 1

            def f(cn, suf=""):
                return f"{cn['k' + suf]} / {cn['n' + suf]}" + (f" ({pct(cn['k' + suf] / cn['n' + suf])})" if cn['n' + suf] else "")
            P(f"| {lab} | {j} | {f(cv)} | {f(cv, 's')} | {f(cv, 'u')} | {f(cr)} | {f(cr, 's')} | {f(cr, 'u')} |")

    # ---- round-1 health
    P("\n## Round-1 health\n")
    P("| condition | judge | rows | cut off % | finished but unparsed % | forced % | kept previous % | abstained: prompt too long | median out tokens |")
    P("|---|---|---|---|---|---|---|---|---|")
    for c in ("evidence", "self"):
        for j in panel:
            rows = list(r1[c][j].values())
            if not rows:
                P(f"| {c} | {j} | 0 | | | | | | |")
                continue
            P(f"| {c} | {j} | {len(rows)} | {pct(np.mean([r['finish_reason'] == 'length' for r in rows]))} | "
              f"{pct(np.mean([r['unparsed_finished'] for r in rows]))} | {pct(np.mean([r['forced'] for r in rows]))} | "
              f"{pct(np.mean([r['kept_previous'] for r in rows]))} | {sum(bool(r.get('abstained_too_long')) for r in rows)} | "
              f"{(int(np.median([r['n_tokens'] for r in rows])) if rows else '–')} |")
    out = "\n".join(L) + "\n"
    if a.out:
        open(a.out, "w").write(out)
    print(out)


if __name__ == "__main__":
    main()
