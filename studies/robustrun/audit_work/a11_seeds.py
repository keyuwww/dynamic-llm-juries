"""AUD: bar-relevant bounds of the four primaries across bootstrap seeds (pairs of seeds for contrasts)."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from alib import *  # noqa
D = pd.read_parquet(f"{P}/audit_work/x2_mine.parquet"); T = D[D.role == "test"]; SEt = T[T.source == "se"]
X4 = pd.read_parquet(f"{P}/audit_work/x4_mine.parquet"); X5 = pd.read_parquet(f"{P}/audit_work/x5_mine.parquet")
for s in range(0, 12, 2):
    a = Sblock(T, seeds=(s, s + 1)); b = Sblock(SEt, seeds=(s, s + 1)); c = Sblock(X4, seeds=(s, s + 1))
    W = cw(X5.qcluster.values, s); x = X5.gain.values; tw = (X5.arm == "twin").values
    d = (W[:, tw] * x[tw]).sum(1) / W[:, tw].sum(1) - (W[:, ~tw] * x[~tw]).sum(1) / W[:, ~tw].sum(1)
    print(f"seeds {s},{s+1}: P1a lower {a['S']['lo']:+.2f} | P1b gate lower {b['chk']['lo']:+.2f}, S upper {b['S']['hi']:+.2f} | X4 lower {c['S']['lo']:+.2f} | X5 lower90 {summ(d)['lo90']:+.2f}")
