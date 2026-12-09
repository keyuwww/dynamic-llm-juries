#!/usr/bin/env python3
"""
Step 15 of Trust / Read / Think: escalate to a bigger judge inside the cascade.

  1. small judge (Qwen3.5-4B), free read                                  sure? stop
  2. big judge (gpt-oss-20b), free read; evidence added to step 1's        sure? stop
  3. big judge thinks (1,024 tokens) on the least sure items              final verdict
Free read ("base") is either
  read       the calibrated probe alone
  gut+read   calibrated gut or probe, whichever is more confident (cascade v3)
Evidence is combined by adding calibrated log-odds (both judges calibrated on the same ~100 labelled items per
benchmark). All items of the 5 benchmarks are ranked together (one cutoff per stage).
Cost per item: forward passes (1 = one judge's free read; gpt-oss activates ~3.6B parameters per token, about the
same as Qwen3.5-4B) and thinking calls. Escalation share e = share of items that reach step 2 (passes = 1 + e);
thinking share = share of items that reach step 3.
Baselines: gpt-oss alone (cascade, one cutoff), Qwen alone, the escalation with "replace" (step 2 ignores step 1),
and the dynamic jury of three (Step 14). Pre-set main comparison: e = 0.5, thinking 20%, base gut+read, against
gpt-oss alone at thinking 20%. 95% CIs from paired bootstrap over questions.

  .venv/bin/python experiments/trust_read_think/step15_escalate.py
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
SMALL, BIG = "qwen3.5-4b", "gpt-oss-20b"
N_LAB, DRAWS, B_BOOT = 100, 10, 2000
ES = (0.0, 0.25, 0.5, 0.75, 1.0)
TS = (0.1, 0.2, 0.3)
conf = lambda p: np.abs(2 * p - 1)
lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
sig = lambda z: 1 / (1 + np.exp(-z))


def free_reads(J, y, g, lab, te):
    hs, gut = J["hs"], J["gut"]
    L = pick_layer(hs[lab], y[lab], g[lab])
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    platt = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    pr = platt.predict_proba(probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])[:, None])[:, 1]
    gc = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab]).predict_proba(lg(gut[te])[:, None])[:, 1]
    return dict(read=pr, gutread=np.where(conf(gc) >= conf(pr), gc, pr)), J["think"][te]


def ladder(p1, p2, t2, e, tshare, accumulate=True):
    n = len(p1)
    ke, kt = int(round(e * n)), int(round(tshare * n))
    final = p1.copy()
    esc = np.argsort(conf(p1), kind="stable")[:ke]                      # step 2 for the least sure small-judge items
    z = lg(p1[esc]) + lg(p2[esc]) if accumulate else lg(p2[esc])
    final[esc] = sig(z)
    # step 3: thinking on the least sure items overall (among escalated items when e > 0, else among all)
    pool = esc if ke > 0 else np.arange(n)
    th = pool[np.argsort(conf(final[pool]), kind="stable")[:min(kt, len(pool))]]
    final[th] = t2[th]
    return final, len(th) / n


def main():
    D = load([SMALL, BIG])
    names, C = None, {b: {} for b in BENCHES}
    cnt = {b: np.zeros(len(D[b]["y"])) for b in BENCHES}
    for seed in range(DRAWS):
        P1, P2, T1, T2, Y, BN, IX = {"read": [], "gutread": []}, {"read": [], "gutread": []}, [], [], [], [], []
        for b in BENCHES:
            d = D[b]
            lab = draw_labels(d["g"], np.random.default_rng(seed), N_LAB)
            te = np.setdiff1d(np.arange(len(d["y"])), lab)
            f1, t1 = free_reads(d["J"][SMALL], d["y"], d["g"], lab, te)
            f2, t2 = free_reads(d["J"][BIG], d["y"], d["g"], lab, te)
            for k in P1:
                P1[k].append(f1[k]); P2[k].append(f2[k])
            T1.append(t1); T2.append(t2); Y.append(d["y"][te]); BN += [b] * len(te); IX.append(te)
            cnt[b][te] += 1
        P1 = {k: np.concatenate(v) for k, v in P1.items()}
        P2 = {k: np.concatenate(v) for k, v in P2.items()}
        T1, T2, Y, IX, BN = np.concatenate(T1), np.concatenate(T2), np.concatenate(Y), np.concatenate(IX), np.array(BN)
        out = {}
        for base in ("read", "gutread"):
            for e in ES:
                for ts in TS:
                    out[f"escalate {base} e={e} t={ts}"] = ladder(P1[base], P2[base], T2, e, ts)[0]
            out[f"escalate-replace {base} e=0.5 t=0.2"] = ladder(P1[base], P2[base], T2, 0.5, 0.2, False)[0]
            for ts in TS:                                                     # single judges, one cutoff
                for nm, P, T in (("gptoss", P2, T2), ("qwen", P1, T1)):
                    s = P[base].copy()
                    o = np.argsort(conf(s), kind="stable")[:int(round(ts * len(s)))]
                    s[o] = T[o]
                    out[f"{nm} alone {base} t={ts}"] = s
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
    acc_all = {p: round(float(np.mean([np.nanmean(A[bb][p]) for bb in BENCHES])), 3) for p in names}
    res = dict(small=SMALL, big=BIG, acc_all=acc_all,
               acc_bench={b: {p: round(float(np.nanmean(A[b][p])), 3) for p in names} for b in BENCHES})
    comps = [("escalate gutread e=0.5 t=0.2", "gptoss alone gutread t=0.2"),
             ("escalate read e=0.5 t=0.2", "gptoss alone read t=0.2"),
             ("escalate gutread e=0.5 t=0.2", "escalate read e=0.5 t=0.2"),
             ("escalate gutread e=0.5 t=0.2", "escalate-replace gutread e=0.5 t=0.2"),
             ("escalate gutread e=0.25 t=0.2", "gptoss alone gutread t=0.2"),
             ("escalate gutread e=1.0 t=0.2", "gptoss alone gutread t=0.2")]
    res["comparisons"] = {f"{a} vs {c}": dict(d=round(acc_all[a] - acc_all[c], 3), ci=ci(get(a) - get(c)))
                          for a, c in comps}
    for k, v in res["comparisons"].items():
        print(k, v, flush=True)
    print("\naccuracy (mean of 5), thinking 20%:")
    for base in ("read", "gutread"):
        print(f"  {base:8s} qwen alone {acc_all[f'qwen alone {base} t=0.2']}  gptoss alone {acc_all[f'gptoss alone {base} t=0.2']}  "
              + "  ".join(f"e={e}: {acc_all[f'escalate {base} e={e} t=0.2']}" for e in ES))
    out = HERE / "results" / "jury"
    out.mkdir(exist_ok=True)
    (out / "step15_escalate.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
