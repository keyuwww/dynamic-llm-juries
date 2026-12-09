"""Bootstrap-noise check on bar A and bar B: pooled CLAUDE - ALWAYS-R and CLAUDE - RANDOM lower bounds under other seeds and B."""
import os, sys, json, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import recompute as RC
T, _ = RC.build(); cl = T.qcluster.values
xa = (T.ok_claude - T.ok_rv).values; xb = (T.ok_claude - T.ok_rand).values
out = []
for B in (2000, 10000):
    RC.B = B
    for s in range(6):
        RC._WC.clear(); a = RC.bmean(xa, cl, s); b = RC.bmean(xb, cl, s); out.append((B, s, a, b)); print(B, s, a, b, flush=True)
lo = [o[2][1] for o in out]; print("bar A lower bounds: min", min(lo), "max", max(lo), "any >= -1.0:", any(l >= -1.0 for l in lo))
# analytic check: paired SE of the row-cluster mean
import pandas as pd
g = pd.DataFrame(dict(c=cl, x=xa)).groupby("c").x.agg(["sum", "count"]); n = len(g); m = xa.mean()
se = np.sqrt(n / (n - 1) * (((g["sum"] - m * g["count"]) ** 2).sum()) / g["count"].sum() ** 2)
print("normal approx CI:", round(100 * m, 2), round(100 * (m - 1.96 * se), 2), round(100 * (m + 1.96 * se), 2))
json.dump(out, open(os.path.join(os.path.dirname(__file__), "seeds.json"), "w"))
