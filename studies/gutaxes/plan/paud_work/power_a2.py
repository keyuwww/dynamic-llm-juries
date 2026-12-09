# PAUD $0: A2b/A2c paired half-widths at 30% tokens on the frozen split, with placebo (hash) difficulty. No difficulty label exists.
import sys, os, hashlib, numpy as np, pandas as pd
os.chdir(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
K = F.K; T = F.frame(F.read_labels()); T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
T["tok"] = T.rsn_tokens.fillna(0).astype(float)
h = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)
dev = ["writingprefbench","mtbench","mtbench_math_verdicts","rewardbench2","bbeh","bff","processbench","judgebench"]
D, H = T[T.bench.isin(dev)].copy(), T[~T.bench.isin(dev)].copy()
T["fill"] = [h("BRIEF34:fill:" + u) for u in T.uid]; H["fill"] = T.loc[H.index, "fill"]
def order(Dv, col):
    g = Dv.groupby(col).agg(gain=("d", "mean"), tok=("tok", "mean"), n=("d", "size"))
    g["ratio"] = g.gain / g.tok; return g.sort_values(["ratio"]).index.tolist()
def route(Hh, col, ordr, target=0.30):
    tot = Hh.tok.sum(); skip = np.zeros(len(Hh), bool); used = 0.0
    for c in ordr:
        m = (Hh[col] == c).values; t = Hh.tok.values[m].sum()
        if used + t <= target * tot: skip |= m; used += t; continue
        sub = Hh[m]; uo = sub.groupby("uid").agg(t=("tok", "sum"), f=("fill", "first")).sort_values("f")
        cum = used + uo.t.cumsum(); keep = set(uo.index[cum <= target * tot]); skip |= (m & Hh.uid.isin(keep).values); break
    return np.where(skip, Hh["ok_TUNED-GUT"], Hh["ok_ALWAYS-R"]), Hh.tok.values[skip].sum() / tot
res = []
for k in range(5):
    for X in (D, H): X["fd"] = [h(f"PAUD{k}:" + u) % 3 for u in X.uid]; X["cd"] = X.label + "|" + X.fd.astype(str)
    okC, sC = route(H, "label", order(D, "label")); okD, sD = route(H, "fd", order(D, "fd")); okCD, sCD = route(H, "cd", order(D, "cd"))
    q = H.qcluster.values
    for nm, x in [("D-C", okD - okC), ("CD-C", okCD - okC), ("CD-ALWAYS", okCD - H["ok_ALWAYS-R"].values), ("C-ALWAYS", okC - H["ok_ALWAYS-R"].values)]:
        c = K.boot(x, q, 0, 1000); res.append((k, nm, round(100*c[0],2), round(100*c[1],2), round(100*c[2],2), round(50*(c[2]-c[1]),2), round((x!=0).mean(),3)))
    print(k, "saved", round(sC,3), round(sD,3), round(sCD,3), flush=True)
print(pd.DataFrame(res, columns=["draw","contrast","pt","lo","hi","hw","discord"]).to_string())
