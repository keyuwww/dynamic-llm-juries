"""SAUD permutation floor: difficulty shuffled within benchmark x C over uids, my own RNG, full pipeline (dev order included)."""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_core import *  # noqa
n = int(sys.argv[1]) if len(sys.argv) > 1 else 500
T, info, dif = load()
U = T.drop_duplicates("uid")[["uid", "bench", "C", "D"]].reset_index(drop=True)
rng = np.random.default_rng(777); rows = []
for k in range(n):
    Up = U.copy(); Up["D"] = Up.groupby(["bench", "C"])["D"].transform(lambda s: rng.permutation(s.values))
    Tp = T.copy(); Tp["D"] = Tp.uid.map(Up.set_index("uid").D); Tp["CD"] = Tp.C + "|" + Tp.D
    Dv = Tp[Tp.half == "dev"].reset_index(drop=True); S = Tp[Tp.half == "held"].reset_index(drop=True)
    R = routers(Dv, S, parts=("C", "D", "CD"))
    rows.append(dict(A1=100 * a1(S[S.chk], boot=False)[0], A2b=100 * (R["CD"][0] - R["C"][0]).mean(), A2c=100 * (R["D"][0] - R["C"][0]).mean()))
    if k % 50 == 0: print(k, rows[-1], flush=True)
P = pd.DataFrame(rows); P.to_csv(f"{W}/a_perm_mine.csv", index=False)
print(P.quantile([0.025, 0.5, 0.975]).round(3))
