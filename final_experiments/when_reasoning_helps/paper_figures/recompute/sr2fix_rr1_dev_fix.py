"""SR2RR1: on the 14 benchmarks, holistic fix and break rates by source (is low holistic fixing a gold-noise effect?). Post hoc, $0."""
import glob, json
import numpy as np, pandas as pd
exec(open("../paper/v2/review/audit_work/sr2rr1/sr2rr1_checks.py").read().split("R = pd.read_parquet")[0])  # helpers only
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
cutd = {k: fit_cut(s.g, s.gold) for k, s in D[D.split == "cal"].groupby(["juror", "cell"])}
E = D[D.split == "test"].copy().reset_index(drop=True); E["cut"] = [cutd.get(k, 0.0) for k in zip(E.juror, E.cell)]
E["tg"] = np.where(np.isfinite(E.g), (E.g > E.cut).astype(int), 0)
E["okT"] = (E.tg == E.gold.astype(int)).astype(float); E["okR"] = (E.r.astype(int) == E.gold.astype(int)).astype(float)
E["hol"] = E.uid.map(labels("overturn/checkroute/labels/B*.jsonl")).fillna("REASONING") == "HOLISTIC"
d = (E.okR - E.okT); a = ~E.hol
sp = 100 * (d[a].mean() - d[~a].mean()); print(f"dev split {sp:+.2f} (must be +8.7)"); assert abs(sp - 8.7) < 0.06
print("holistic rows by source: n, gut acc, fix rate (of gut wrong), break rate (of gut right), gain")
for (src), g in E[E.hol].groupby("source"):
    if len(g) < 100: continue
    w = g[g.okT == 0]; r = g[g.okT == 1]
    print(f"  {src:28s} n {len(g):5d} gut {100*g.okT.mean():5.1f} fix {100*w.okR.mean():5.1f} ({len(w):4d}) break {100*(1-r.okR.mean()):5.1f} ({len(r):4d}) gain {100*(g.okR-g.okT).mean():+5.1f}")
print("checkable rows by source (n >= 300)")
for (src), g in E[~E.hol].groupby("source"):
    if len(g) < 300: continue
    w = g[g.okT == 0]; r = g[g.okT == 1]
    print(f"  {src:28s} n {len(g):5d} gut {100*g.okT.mean():5.1f} fix {100*w.okR.mean():5.1f} ({len(w):4d}) break {100*(1-r.okR.mean()):5.1f} ({len(r):4d}) gain {100*(g.okR-g.okT).mean():+5.1f}")
print("subsets with holistic rows, by subset (n>=150)")
for (cell), g in E[E.hol].groupby("cell"):
    if len(g) < 150: continue
    w = g[g.okT == 0]; r = g[g.okT == 1]
    print(f"  {cell:40s} n {len(g):5d} gut {100*g.okT.mean():5.1f} fix {100*w.okR.mean():5.1f} break {100*(1-r.okR.mean()):5.1f} gain {100*(g.okR-g.okT).mean():+5.1f}")
