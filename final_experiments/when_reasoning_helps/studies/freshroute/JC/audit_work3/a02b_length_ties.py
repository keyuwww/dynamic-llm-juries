"""JAUD3 a02b: LENGTH@X tie-break inside a qkey (item_key in a02, uid in analyze.py). Raw values, no rounding."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, common as c
S_all, D, *_ = c.frames(); t30 = c.thr(D, .30)
for k in ("checkroute", "fresh"):
    S = S_all[k]; P = c.policies(S, t30); bt = c.CB(S.q.values)
    for alt in ("item_key", "uid"):
        S2 = S.copy(); S2["item_key"] = S[alt]; pr, pm, pl = c.matched(S2, P["NOUL-30"][1]); ev = (1 - pl) * S.A.values + pl * S.G.values
        print(k, "tie-break", alt, "NOUL-LENGTH", [round(v, 4) for v in c.ci(bt.mean(P["NOUL-30"][0] - ev))],
              "LENGTH@NOUL acc", [round(v, 4) for v in c.ci(bt.mean(ev))], "rows differing from item_key choice", int((pl != P["LENGTH@NOUL"][1]).sum()))
