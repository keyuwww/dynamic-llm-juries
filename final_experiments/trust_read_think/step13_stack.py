#!/usr/bin/env python3
"""
Step 13 of Trust / Read / Think: learn how much to trust the gut vs the probe, per benchmark.

The cascade ("take the more confident of calibrated gut / probe") loses to probe -> think on recognize tasks, where an
overconfident gut overrides a better probe, and wins on solve tasks. Here the same ~100 labelled items fit a small
logistic combiner (stacking) on [gut log-odds, probe score]:
  probe score    cross-fitted on the labelled items (so the combiner sees honest probe scores), full-fit on test items
  combiner       standardize + logistic regression (C = 1) on the two features
  stack -> think the combiner's verdict; think (1,024 tokens) on the least confident items
Compared with probe -> think, the cascade and gut -> think (calibrated gut, same allocation), with the thinking budget either 20% per benchmark (uniform) or the
least confident 20% of all items (pooled, Step 12). Same 100-label draws; 95% CIs by paired bootstrap over questions.
Also reported: the combiner's standardized weights on gut and probe, per benchmark.

  JUDGE=<judge> .venv/bin/python experiments/trust_read_think/step13_stack.py
"""
import json
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
from paths import RES, JUDGE  # noqa: E402
from step2 import probe
from step5 import pick_layer
from step6 import load, draw_labels

BENCHES = ("safety", "focus", "math", "bff", "factuality")
N_LAB, DRAWS, Q, B_BOOT = 100, 10, 0.2, 2000
POLS = ("stack_uniform", "probe_uniform", "cascade_uniform", "gut_uniform", "stack_pooled", "probe_pooled",
        "cascade_pooled", "gut_pooled")
conf = lambda p: np.abs(2 * p - 1)
lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))


def reads(d, seed):
    y, g, hs, gut = d["y"], d["g"], d["hs"], d["gut"]
    lab = draw_labels(g, np.random.default_rng(seed), N_LAB)
    te = np.setdiff1d(np.arange(len(y)), lab)
    L = pick_layer(hs[lab], y[lab], g[lab], 20)
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    dte = probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])
    platt = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    pr = platt.predict_proba(dte[:, None])[:, 1]
    gc = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab]).predict_proba(lg(gut[te])[:, None])[:, 1]
    stk = make_pipeline(StandardScaler(), LogisticRegression(C=1.0)).fit(np.c_[lg(gut[lab]), oof], y[lab])
    st = stk.predict_proba(np.c_[lg(gut[te]), dte])[:, 1]
    w = stk[-1].coef_[0]
    return te, pr, gc, st, w


def main():
    D = load()
    C = {b: {p: np.zeros(len(D[b]["y"])) for p in POLS} for b in BENCHES}
    cnt = {b: np.zeros(len(D[b]["y"])) for b in BENCHES}
    W = {b: [] for b in BENCHES}
    for seed in range(DRAWS):
        R = {b: reads(D[b], seed) for b in BENCHES}
        for b in BENCHES:
            W[b].append(R[b][4])
        bench = np.concatenate([[b] * len(R[b][0]) for b in BENCHES])
        idx = np.concatenate([R[b][0] for b in BENCHES])
        y = np.concatenate([D[b]["y"][R[b][0]] for b in BENCHES])
        pr, gc, st = (np.concatenate([R[b][i] for b in BENCHES]) for i in (1, 2, 3))
        tt = np.concatenate([D[b]["think"][R[b][0]] for b in BENCHES])
        casc, casc_c = np.where(conf(gc) >= conf(pr), gc, pr), np.maximum(conf(gc), conf(pr))
        bases = dict(stack=(st, conf(st)), probe=(pr, conf(pr)), cascade=(casc, casc_c), gut=(gc, conf(gc)))
        out = {}
        for name, (base, bc) in bases.items():
            s = base.copy()
            for b in BENCHES:                                   # uniform: 20% within each benchmark
                m = np.where(bench == b)[0]
                o = m[np.argsort(bc[m], kind="stable")[:int(round(Q * len(m)))]]
                s[o] = tt[o]
            out[f"{name}_uniform"] = s
            s = base.copy()                                     # pooled: least confident 20% of all items
            o = np.argsort(bc, kind="stable")[:int(round(Q * len(y)))]
            s[o] = tt[o]
            out[f"{name}_pooled"] = s
        for p, s in out.items():
            corr = ((s > 0.5) == y).astype(float)
            for b in BENCHES:
                m = bench == b
                C[b][p][idx[m]] += corr[m]
        for b in BENCHES:
            cnt[b][R[b][0]] += 1
    A = {b: {p: C[b][p] / np.where(cnt[b] == 0, np.nan, cnt[b]) for p in POLS} for b in BENCHES}
    rng = np.random.default_rng(0)
    boots = {}
    for b in BENCHES:
        g = D[b]["g"]
        ug = np.unique(g)
        ix = {q: np.where(g == q)[0] for q in ug}
        boots[b] = [{p: np.nanmean(A[b][p][ii]) for p in POLS}
                    for ii in (np.concatenate([ix[q] for q in rng.choice(ug, len(ug))]) for _ in range(B_BOOT))]
    ci = lambda x: [round(float(np.percentile(x, 2.5)), 3), round(float(np.percentile(x, 97.5)), 3)]
    pairs = [("stack_uniform", "probe_uniform"), ("stack_uniform", "cascade_uniform"),
             ("stack_pooled", "probe_pooled"), ("stack_pooled", "cascade_pooled"),
             ("probe_pooled", "gut_pooled"), ("cascade_pooled", "gut_pooled"), ("cascade_pooled", "probe_pooled"),
             ("probe_uniform", "gut_uniform")]
    res = dict(judge=JUDGE, benches={})
    for b in list(BENCHES) + ["all"]:
        if b == "all":
            get = lambda p: np.mean([[x[p] for x in boots[bb]] for bb in BENCHES], 0)
            acc = {p: round(float(np.mean([np.nanmean(A[bb][p]) for bb in BENCHES])), 3) for p in POLS}
            w = None
        else:
            get = lambda p, b=b: np.array([x[p] for x in boots[b]])
            acc = {p: round(float(np.nanmean(A[b][p])), 3) for p in POLS}
            w = dict(zip(("gut", "probe"), np.round(np.mean(W[b], 0), 2).tolist()))
        diffs = {f"{a} - {c}": dict(d=round(acc[a] - acc[c], 3), ci=ci(get(a) - get(c))) for a, c in pairs}
        res["benches"][b] = dict(acc=acc, weights=w, diffs=diffs)
        print(f"{b:10s} weights {w}  acc {acc}", flush=True)
    print("diffs (all):", json.dumps(res["benches"]["all"]["diffs"]))
    (RES / "step13_stack.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
