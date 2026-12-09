"""HC1HN (Nov 30, 2026, $0, post hoc): independent check of the HFILL page numbers.
Own estimator: per-row gain columns from the frozen frames (x2_test.parquet 'gain' = ok_r - bagged ok_t; X4 rows from the frozen
x4_rows), means by class, question-cluster bootstrap with my own seed (B = 2,000). Points must match hfill_robust.csv exactly,
bounds to within bootstrap noise. Also counts contest dates for the SmallMath items in each panel."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
IP = Path(__file__).resolve().parents[4] / "interp_oct17"
FZ = IP / "overturn/robustrun/freeze"; sys.path.insert(0, str(FZ))
import analyze_a as A  # only x4_rows is used
T = pd.read_parquet(FZ / "out_a/x2_test.parquet"); F = pd.read_parquet(FZ / "out_a/x4_frame.parquet")
H = pd.read_csv(IP / "../paper/v2/recompute/hfill_robust.csv")
rng = np.random.default_rng(20261130)

def boot(d, B=2000):
    d = d.assign(chk=(d["klass"] == "CHECK").astype(int))
    cl = d["qcluster"].astype("category").cat.codes.to_numpy(); nC = cl.max() + 1
    g = d["gain"].to_numpy(float); c = d["chk"].to_numpy()
    def est(w):
        wc, wh = w * c, w * (1 - c)
        a, b = (wc * g).sum() / wc.sum(), (wh * g).sum() / wh.sum()
        return np.array([a, b, a - b]) * 100
    pt = est(np.ones(len(d)))
    bs = np.array([est(np.bincount(rng.integers(0, nC, nC), minlength=nC)[cl].astype(float)) for _ in range(B)])
    lo, hi = np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0)
    return {k: (pt[i], lo[i], hi[i]) for i, k in enumerate(["checkable", "holistic", "split"])}

Tt, _ = A.x4_rows(F, "terra"); Ts, _ = A.x4_rows(F, "sonnet"); Tk = Tt[Tt.uid.isin(set(Ts.uid))]
for X in (Tt, Ts):
    if "gain" not in X: print("x4 cols", X.columns.tolist()); raise SystemExit
blocks = {("after_training", "open"): T, ("after_training", "open_se"): T[T.source == "se"],
          ("frontier", "both"): pd.concat([Tt, Ts]), ("frontier", "terra"): Tt, ("frontier", "sonnet"): Ts,
          ("frontier", "both_matched"): pd.concat([Tk, Ts])}
print("set judge klass | mine pt lo hi | hfill pt lo hi | n_calls")
for (st, j), d in blocks.items():
    r = boot(d)
    for k, v in r.items():
        h = H[(H.set == st) & (H.judge == j) & (H.klass == k)].iloc[0]
        assert abs(v[0] - h.gain) < 1e-4, (st, j, k, v[0], h.gain)
        n = len(d) if k == "split" else int((d.klass == ("CHECK" if k == "checkable" else "HOL")).sum())
        assert n == h.n_calls
        print(f"{st:14s} {j:12s} {k:9s} | {v[0]:+7.3f} [{v[1]:+7.3f}, {v[2]:+7.3f}] | {h.gain:+7.3f} [{h.lo:+7.3f}, {h.hi:+7.3f}] | {n}")
# SmallMath contest dates against each judge's weights or cutoff
D = pd.read_csv(IP / "overturn/robustrun/X2/sm_contest_dates.csv")
I = pd.read_parquet(IP / "overturn/robustrun/X2/sm_items.parquet")
sm = I[I.split == "test"][["uid", "problem_idx", "x4"]].merge(D[["problem_idx", "vs_qwen36", "vs_frontier"]], on="problem_idx")
print("SmallMath test problems vs Qwen3.6 weights (Apr 15, 2026):", sm.vs_qwen36.value_counts().to_dict())
x4u = set(Tt.uid)
smx = sm[sm.uid.isin(x4u)]
print("X4 SmallMath items read by Terra:", len(smx), "vs frontier cutoffs (Jun 30, 2026):", smx.vs_frontier.value_counts().to_dict())
print("SmallMath share of X2 test checkable rows:", round((T[T.klass == 'CHECK'].source == 'sm').mean(), 4) if 'sm' in set(T.source) else T.source.unique())
# terra split inside SE only (RESULTS: +0.33)
print("Terra within SE split:", {k: round(v[0], 3) for k, v in boot(Tt[Tt.source == 'se']).items()})
# KPI arithmetic
print("after-training calls:", len(T) + len(Tt) + len(Ts), "items:", T.uid.nunique())

# Post hoc: the open-judge split on items whose question text is also after every open judge's weights
# (all SE, plus SmallMath problems from contests after Qwen3.6's weights, Apr 15, 2026). gpt-oss predates every 2026 contest.
print("T vs_qwen36 on SmallMath rows:", T[T.source == "sm"].vs_qwen36.value_counts(dropna=False).to_dict())
fresh = T[(T.source == "se") | (T.vs_qwen36 == "after")]
r = boot(fresh)
print("open judges, strictly fresh questions:", {k: tuple(round(x, 2) for x in v) for k, v in r.items()},
      "rows", len(fresh), "SmallMath rows", int((fresh.source == "sm").sum()))
q = T[(T.judge == "q36") & (T.source == "sm")]
print("q36 SmallMath gain by contest side (frozen gain column):", (100 * q.groupby("vs_qwen36").gain.mean()).round(2).to_dict())
