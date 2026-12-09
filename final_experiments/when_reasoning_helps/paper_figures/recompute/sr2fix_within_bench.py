"""SR2FIX (Nov 30, 2026). Post hoc, $0, saved data only. The 14's inside-benchmark split (R4 P2, Table B1) at B = 2,000, seed 0,
replacing the auditor's B = 300 interval (SR2RN 2). Same estimator as checkroute/audit_work/extra_within.json: row-weighted
per-benchmark checkable minus holistic gain over the 7 benchmarks with >= 50 holistic items, question clusters resampled.
Reuses recompute/sr2fix_rn_recompute.py (a byte copy of SR2RN's script) for the frame and bootstrap. Run from interp_oct17."""
import sys
sys.argv = ['x']
src = open('../paper/v2/recompute/sr2fix_rn_recompute.py').read()
head = src.split("# ======================================================================= new calls")[0]
ns = {}; exec(head, ns)
import numpy as np, pandas as pd
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
cutsD = {k: ns['thr_fit'](s.g, s.gold) for k, s in D[D.split == "cal"].groupby(["juror", "cell"])}
E = D[D.split == "test"].copy().reset_index(drop=True)
E["thr"] = [cutsD.get(k, 0.0) for k in zip(E.juror, E.cell)]
E["gut"] = np.where(np.isfinite(E.g), (E.g > E.thr).astype(int), 0)
E["okg"] = (E.gut == E.gold).astype(float); E["okr"] = (E.r.astype(int) == E.gold).astype(float)
lab = ns['first_labels']("overturn/checkroute/labels/B*.jsonl"); E["ch"] = E.uid.map(lab).fillna("REASONING") != "HOLISTIC"
big = [b for b, G in E.groupby("bench") if G[~G.ch].item_key.nunique() >= 50]
W = E[E.bench.isin(big)]
print("benchmarks", len(big), "rows", len(W))
for s in (0, 1, 2, 3, 4, 5):
    ns['SEED'] = s
    print("seed", s, ns['fmt'](*ns['strat_split']((W.okr - W.okg).values, W.ch, W.bench, W.qcluster)))
