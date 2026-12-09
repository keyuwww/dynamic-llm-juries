"""FRZA $0 check on saved reads: how much does the tuned gut's test accuracy move when its 30 cal labels are redrawn?
Per saved judge x cell (checkroute reads_all, in_primary, open judges), 200 draws of 30 items from the cell's own rows (cal + test),
K.fit_thr on the draw, accuracy on the other rows. Reports the sd across draws (points), per cell and by format."""
import os, sys, hashlib, numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K
R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); R = R[R.in_primary & R.juror.isin(["oss20", "oss120", "q36"])].copy()
R["cell"] = R.source + ":" + R.subset; out = []
for (j, c), g in R.groupby(["juror", "cell"]):
    g = g[np.isfinite(g.g)].reset_index(drop=True)
    if len(g) < 120: continue
    accs, cut0 = [], float(((g.g > 0).astype(int) == g.gold).mean())
    for k in range(200):
        idx = sorted(range(len(g)), key=lambda i: hashlib.sha256(f"frza:{k}|{g.item_key[i]}".encode()).hexdigest())[:30]
        mask = np.zeros(len(g), bool); mask[idx] = True; t = K.fit_thr(g.g[mask], g.gold[mask])[2]
        accs.append(float(((g.g[~mask] > t).astype(int) == g.gold[~mask]).mean()))
    out.append(dict(judge=j, cell=c, format=g.format.iloc[0], n=len(g), sd=100 * np.std(accs), mean=100 * np.mean(accs), cut0=100 * cut0))
O = pd.DataFrame(out); O.to_csv("overturn/robustrun/freeze/work/cutoff_noise_saved.csv", index=False)
print(f"cells {len(O)}; sd of tuned-gut test accuracy across 30-label draws, points: median {O.sd.median():.2f}, p90 {O.sd.quantile(.9):.2f}, max {O.sd.max():.2f}")
print(O.groupby("format").sd.describe().round(2).to_string())
print(f"pairwise cells: mean tuned {O[O.format=='pairwise']['mean'].mean():.1f} vs cut 0 {O[O.format=='pairwise'].cut0.mean():.1f}")
