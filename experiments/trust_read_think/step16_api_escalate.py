#!/usr/bin/env python3
"""
Step 16 of Trust / Read / Think: cheap open judge with a probe, escalating to an expensive API-only judge.

Simulation: gpt-oss-20b plays an expensive judge behind an API (no hidden states): it can only give its verdict
probability (gut, calibrated on the ~100 labelled items) and a thinking verdict. Qwen3.5-4B is the cheap open judge
with a probe. Costs, in units of one cheap forward pass:
  cheap free read (Qwen probe)      1
  expensive verdict call            R      (R = 5, 10, 20: the expensive judge's price relative to the cheap one)
  expensive thinking call           5R     (thinking ~5x a verdict call of the same model; an assumption)
Policies (one cutoff over all items of the 5 benchmarks):
  expensive alone       expensive verdict on every item; thinks on the least confident tau        cost R + tau*5R
  expensive thinks all  every item                                                                 cost 5R
  cheap -> expensive    Qwen probe on every item; the least sure share e go to the expensive verdict (calibrated
                        log-odds added); the least sure tau of all items (among escalated) get expensive thinking
                                                                                                   cost 1 + e*R + tau*5R
For each R, the cheapest cheap->expensive setting that matches the expensive-alone accuracy, and the accuracy at equal
cost. Main pre-set comparison: e = 0.5, tau = 0.2 vs expensive alone at tau = 0.2 (95% CIs, paired bootstrap).

  .venv/bin/python experiments/trust_read_think/step16_api_escalate.py
"""
import json
import warnings
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
from step2 import probe
from step6 import draw_labels
from step10_jury import load, pick_layer, BENCHES

HERE = Path(__file__).resolve().parent
CHEAP, EXP = "qwen3.5-4b", "gpt-oss-20b"
N_LAB, DRAWS, B_BOOT = 100, 10, 2000
ES = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0)
TS = (0.0, 0.05, 0.1, 0.15, 0.2, 0.3)
RS = (5, 10, 20)
THINK_X = 5
conf = lambda p: np.abs(2 * p - 1)
lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
sig = lambda z: 1 / (1 + np.exp(-z))


def cheap_probe(J, y, g, lab, te):
    hs = J["hs"]
    L = pick_layer(hs[lab], y[lab], g[lab])
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    platt = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    return platt.predict_proba(probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])[:, None])[:, 1]


def exp_gut(J, y, lab, te):
    return LogisticRegression(C=1e4).fit(lg(J["gut"][lab])[:, None], y[lab]).predict_proba(lg(J["gut"][te])[:, None])[:, 1]


def main():
    D = load([CHEAP, EXP])
    names, C = None, {b: {} for b in BENCHES}
    cnt = {b: np.zeros(len(D[b]["y"])) for b in BENCHES}
    for seed in range(DRAWS):
        PC, PE, TE, Y, BN, IX = [], [], [], [], [], []
        for b in BENCHES:
            d = D[b]
            lab = draw_labels(d["g"], np.random.default_rng(seed), N_LAB)
            te = np.setdiff1d(np.arange(len(d["y"])), lab)
            PC.append(cheap_probe(d["J"][CHEAP], d["y"], d["g"], lab, te))
            PE.append(exp_gut(d["J"][EXP], d["y"], lab, te))
            TE.append(d["J"][EXP]["think"][te]); Y.append(d["y"][te]); BN += [b] * len(te); IX.append(te)
            cnt[b][te] += 1
        PC, PE, TE, Y, IX = (np.concatenate(x) for x in (PC, PE, TE, Y, IX)); BN = np.array(BN)
        n = len(Y)
        out = {}
        for ts in TS:
            s = PE.copy()
            o = np.argsort(conf(PE), kind="stable")[:int(round(ts * n))]
            s[o] = TE[o]
            out[f"exp alone t={ts}"] = s
            for e in ES:
                f = PC.copy()
                esc = np.argsort(conf(PC), kind="stable")[:int(round(e * n))]
                f[esc] = sig(lg(PC[esc]) + lg(PE[esc]))
                pool = esc if len(esc) else np.arange(n)
                th = pool[np.argsort(conf(f[pool]), kind="stable")[:min(int(round(ts * n)), len(pool))]]
                f[th] = TE[th]
                out[f"cheap->exp e={e} t={ts}"] = f
        out["exp thinks all"] = TE
        if names is None:
            names = list(out)
            for b in BENCHES:
                C[b] = {p: np.zeros(len(D[b]["y"])) for p in names}
        for p, s in out.items():
            corr = ((s > 0.5) == Y).astype(float)
            for b in BENCHES:
                m = BN == b
                C[b][p][IX[m]] += corr[m]
    A = {b: {p: C[b][p] / np.where(cnt[b] == 0, np.nan, cnt[b]) for p in names} for b in BENCHES}
    acc = {p: float(np.mean([np.nanmean(A[b][p]) for b in BENCHES])) for p in names}

    def cost(p, R):
        if p == "exp thinks all":
            return THINK_X * R
        t = float(p.split("t=")[1])
        if p.startswith("exp alone"):
            return R + t * THINK_X * R
        e = float(p.split("e=")[1].split()[0])
        return 1 + e * R + min(t, e if e > 0 else t) * THINK_X * R

    frontier = {}
    for R in RS:
        pts = sorted(((cost(p, R), acc[p], p) for p in names), key=lambda x: x[0])
        exp_pts = [(cost(p, R), acc[p], p) for p in names if p.startswith("exp alone") or p == "exp thinks all"]
        casc_pts = [(cost(p, R), acc[p], p) for p in names if p.startswith("cheap->exp")]
        rows = []
        for c0, a0, p0 in sorted(exp_pts):
            match = [x for x in casc_pts if x[1] >= a0 - 1e-9]
            best_same = max((x for x in casc_pts if x[0] <= c0 + 1e-9), key=lambda x: x[1], default=None)
            cheapest = min(match, key=lambda x: x[0]) if match else None
            rows.append(dict(expensive=p0, exp_cost=round(c0, 2), exp_acc=round(a0, 3),
                             cheapest_match=None if cheapest is None else dict(policy=cheapest[2], cost=round(cheapest[0], 2),
                                                                                acc=round(cheapest[1], 3),
                                                                                saving=round(1 - cheapest[0] / c0, 2)),
                             best_at_same_cost=None if best_same is None else dict(policy=best_same[2],
                                                                                    cost=round(best_same[0], 2),
                                                                                    acc=round(best_same[1], 3))))
        frontier[R] = rows
    rng = np.random.default_rng(0)
    boots = {}
    for b in BENCHES:
        g = D[b]["g"]
        ug = np.unique(g)
        ix = {q: np.where(g == q)[0] for q in ug}
        boots[b] = [{p: np.nanmean(A[b][p][ii]) for p in names}
                    for ii in (np.concatenate([ix[q] for q in rng.choice(ug, len(ug))]) for _ in range(B_BOOT))]
    ci = lambda x: [round(float(np.percentile(x, 2.5)), 3), round(float(np.percentile(x, 97.5)), 3)]
    get = lambda p: np.mean([[x[p] for x in boots[bb]] for bb in BENCHES], 0)
    comps = {}
    for a_, c_ in (("cheap->exp e=0.5 t=0.2", "exp alone t=0.2"), ("cheap->exp e=0.3 t=0.15", "exp alone t=0.2"),
                   ("cheap->exp e=0.5 t=0.2", "exp thinks all")):
        comps[f"{a_} vs {c_}"] = dict(d=round(acc[a_] - acc[c_], 3), ci=ci(get(a_) - get(c_)))
    res = dict(cheap=CHEAP, expensive=EXP, think_x=THINK_X, acc={p: round(v, 3) for p, v in acc.items()},
               acc_bench={b: {p: round(float(np.nanmean(A[b][p])), 3) for p in names} for b in BENCHES},
               frontier=frontier, comparisons=comps)
    print(json.dumps(comps, indent=1))
    for R in RS:
        print(f"\n== expensive judge costs {R}x the cheap one")
        for r in frontier[R]:
            print(f"  {r['expensive']:18s} cost {r['exp_cost']:6.1f} acc {r['exp_acc']}  | cheapest match: "
                  f"{r['cheapest_match']}  | best at same cost: {r['best_at_same_cost']}")
    out = HERE / "results" / "jury"
    out.mkdir(exist_ok=True)
    (out / "step16_api_escalate.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
