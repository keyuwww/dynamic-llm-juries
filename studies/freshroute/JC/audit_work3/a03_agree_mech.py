"""JAUD3 a03: agreement and kappa, AUROC, confusion, M1 to M3, length AUROC, from raw labels with own code."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *  # noqa
from sklearn.metrics import roc_auc_score

S_all, D, C, N, CL, UQ = frames()
lab = C.set_index("qkey").mylabel; pch = N.set_index("qkey").p_check
Q = pd.read_parquet(f"{JC}/data/qmap.parquet")

def wauc(score, y, W):
    out = []
    for w in W:
        m = w > 0
        out.append(roc_auc_score(y[m], score[m], sample_weight=w[m]) if len(set(y[m])) == 2 else np.nan)
    return np.array(out)

for s0, units, qa in (("checkroute", "overturn/checkroute/data/units.parquet", "overturn/checkroute/labels/QA.jsonl"),
                      ("fresh", "overturn/freshroute/R/build/units.parquet", "overturn/freshroute/R/labels/QA.jsonl")):
    q = Q[Q.set == s0].drop_duplicates("uid").set_index("uid"); U = pd.read_parquet(units).set_index("uid")
    J = pd.DataFrame(dict(claude=CL[s0])); J = J[J.index.isin(q.index)]
    J["jev"] = J.index.map(lambda u: lab.get(UQ[s0].qkey[u], None)); print(s0, "units", len(J), "jev missing", int(J.jev.isna().sum()))
    J["jev"] = J.jev.fillna("REASONING"); J["q"] = q.qcluster.reindex(J.index).astype(str).values
    J["fmt"] = np.where(U.pointwise.reindex(J.index).fillna(False), "pointwise", "pairwise")
    J["p"] = J.index.map(lambda u: pch.get(UQ[s0].qkey[u], np.nan))
    for nm, G in (("all", J), ("pairwise", J[J.fmt == "pairwise"]), ("pointwise", J[J.fmt == "pointwise"])):
        W = CB(G.q.values).roww()
        for way, a, b in (("two", two(G.jev), two(G.claude)), ("three", G.jev.values, G.claude.values)):
            po, k = kappa(a, b, W); print(f"  {nm:9s} n {len(G):5d} {way}-way agree {f(ci(po), 1, False)} kappa {f(ci(k, 1), 2, False)}")
        if nm == "all":
            y = (two(G.claude) == "HOLISTIC").astype(int); au = wauc(1 - G.p.values, y, W[:]); print(f"  AUROC 1-p_check for Claude HOLISTIC {f(ci(au, 1), 3, False)}")
            print("  confusion (rows Jev, cols Claude):\n", pd.crosstab(G.jev, G.claude).to_string())
    Q2 = claude(qa); T = J[J.index.isin(Q2.index)].copy(); T["c2"] = Q2.reindex(T.index).values; W = CB(T.q.values).roww()
    for pair, a, b in (("Jev vs Claude 1", T.jev, T.claude), ("Jev vs Claude 2", T.jev, T.c2), ("Claude 1 vs Claude 2", T.claude, T.c2)):
        for way, x, y in (("two", two(a), two(b)), ("three", a.values, b.values)):
            po, k = kappa(np.asarray(x), np.asarray(y), W); print(f"  QA {pair:20s} n {len(T)} {way}-way agree {f(ci(po), 1, False)} kappa {f(ci(k, 1), 2, False)}")

# mechanism on test rows
for k in ("checkroute", "fresh"):
    S = S_all[k]; x = (S.A - S.G).values; q = S.q.values
    for who in ("jev", "claude"):
        h = two(S[who]) == "HOLISTIC"; a = ~h
        print(f"{k} M1 {who}: HOLISTIC rows {h.sum()} gain {f(ci(CB(q[h]).mean(x[h])))}; REASONING {f(ci(CB(q[a]).mean(x[a])))}; contrast {f(ci(contrast(x, q, a, h)))}")
        pts, dr, used = [], [], []
        for b, ix in S.groupby("bench").indices.items():
            if h[ix].sum() >= 50 and a[ix].sum() >= 50:
                d = contrast(x[ix], q[ix], a[ix], h[ix]); pts.append(d[0]); dr.append(d[1:]); used.append(b)
        v = np.mean(dr, 0); print(f"   M2 {who} benches {used}: {f((100 * np.mean(pts), 100 * np.percentile(v, 2.5), 100 * np.percentile(v, 97.5)))}")
    U = S.drop_duplicates(["sub", "uid"]); r = []
    for sub, G in U.groupby("sub"):
        d = dict(sub=sub, n=len(G))
        for who in ("jev", "claude"):
            d[who + "3"] = G[who].value_counts(normalize=True).iloc[0]; d[who + "2"] = pd.Series(two(G[who])).value_counts(normalize=True).iloc[0]
        r.append(d)
    R = pd.DataFrame(r)
    print(f"   M3 {k}: subsets {len(R)}; mean majority share 3-way jev {R.jev3.mean():.3f} claude {R.claude3.mean():.3f}; 2-way jev {R.jev2.mean():.3f} claude {R.claude2.mean():.3f}")
    print(f"   M3 subsets with jev3 >= 0.95 and claude3 < 0.90: {R[(R.jev3 >= .95) & (R.claude3 < .90)]["sub"].tolist()}; 2-way version: {R[(R.jev2 >= .95) & (R.claude2 < .90)]["sub"].tolist()}")
    for who in ("jev", "claude"):
        y = (two(S[who]) == "HOLISTIC").astype(int); W = CB(q).roww()
        print(f"   length AUROC rows {who}: {f(ci(wauc(-S.nch.values.astype(float), y, W), 1), 2, False)}")
