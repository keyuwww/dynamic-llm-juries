"""SAUD: recompute Stage A held-out primaries, agreement versions, shape, routers. Writes audit_work/a_main.json."""
import json, sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_core import *  # noqa

T, info, dif = load()
print("info", info)
assert (T.half != "none").all()
Dv = T[T.half == "dev"].reset_index(drop=True); S = T[T.half == "held"].reset_index(drop=True)
out = dict(info=info, n_held=len(S), n_dev=len(Dv), n_held_q=int(S.qcluster.nunique()), n_held_chk=int(S.chk.sum()),
           n_held_hol=int((~S.chk).sum()))
# label mix over units
lab = pd.Series(dif); out["mix_units"] = lab.value_counts(normalize=True).round(4).to_dict()

R = routers(Dv, S); Rc = routers(Dv, S, unit="calls")
out["saved"] = {p: round(100 * R[p][2], 3) for p in R}; out["saved_calls"] = {p: round(100 * Rc[p][2], 3) for p in Rc}
okR = S.okR.values; q = S.qcluster.values
def ci(x, seed=RNG_SEED):
    p, lo, hi, v = bmean(x, q, seed); return [round(100 * p, 2), round(100 * lo, 2), round(100 * hi, 2)], v
res = {}
p1, l1, h1, v1, rows1 = a1(S[S.chk]); res["A1"] = dict(ci=[round(100 * p1, 2), round(100 * l1, 2), round(100 * h1, 2)], p=pv(v1))
out["A1_rows"] = [(b, nh, ne, None if v is None else round(100 * v, 2)) for b, nh, ne, v in rows1]
for k, x in dict(A2a=R["CD"][0] - okR, A2b=R["CD"][0] - R["C"][0], A2c=R["D"][0] - R["C"][0]).items():
    c, v = ci(x); res[k] = dict(ci=c, p=pv(v))
# Holm over A1, A2b, A2c at 0.025
ps = sorted([(k, res[k]["p"]) for k in ("A1", "A2b", "A2c")], key=lambda t: t[1]); sig = {}
for i, (k, p) in enumerate(ps):
    if p <= 0.025 / (3 - i): sig[k] = True
    else:
        for kk, _ in ps[i:]: sig[kk] = False
        break
res["holm"] = sig
out["primaries"] = res
# secondary contrasts and routers
con = {}
for a, b in [("CD", "C"), ("D", "C"), ("CD", "CL"), ("CF", "C"), ("CL", "C"), ("L", "C"), ("D", "RANDOM"), ("C", "RANDOM")]:
    con[f"{a}-{b}"] = ci(R[a][0] - R[b][0])[0]
for a, b in [("CD", "C"), ("D", "C")]:
    con[f"{a}-{b} calls"] = ci(Rc[a][0] - Rc[b][0])[0]
for p in R: con[f"{p}@30-ALWAYS"] = ci(R[p][0] - okR)[0]
skc = (S.C == "HOLISTIC").values; con["CLAUDE-ROUTE-ALWAYS"] = ci(np.where(skc, S.okG, S.okR) - okR)[0]
con["CLAUDE-ROUTE saved tok"] = round(100 * S.tok[skc].sum() / S.tok.sum(), 2)
con["TUNED-ALWAYS"] = ci(S.okG.values - okR)[0]
out["contrasts"] = con

# agreement versions (points)
def a2pts(mask):
    return {k: float(100 * x[mask].mean()) for k, x in dict(A2a=R["CD"][0] - okR, A2b=R["CD"][0] - R["C"][0], A2c=R["D"][0] - R["C"][0]).items()}
ver = {}
chk = S[S.chk]
g1 = a1(chk[chk.gold == 1], boot=False)[0]; g0 = a1(chk[chk.gold == 0], boot=False)[0]
pa, pb = a2pts((S.gold == 1).values), a2pts((S.gold == 0).values)
ver["gold_balanced"] = dict(A1=100 * (g1 + g0) / 2, **{k: (pa[k] + pb[k]) / 2 for k in pa})
for fam, js in (("gpt-oss", ("oss20", "oss120")), ("qwen", ("q36",))):
    m = S.juror.isin(js).values
    ver[fam] = dict(A1=100 * a1(chk[chk.juror.isin(js)], boot=False)[0], **a2pts(m))
Sx = S[S.bench != "legalbench"].reset_index(drop=True); Rx = routers(Dv, Sx, parts=("C", "D", "CD"))
p_, l_, h_, _, _ = a1(Sx[Sx.chk])
ver["without_legalbench"] = dict(A1=100 * p_, A1_ci=[100 * l_, 100 * h_], A2a=100 * (Rx["CD"][0] - Sx.okR.values).mean(),
                                 A2b=100 * (Rx["CD"][0] - Rx["C"][0]).mean(), A2c=100 * (Rx["D"][0] - Rx["C"][0]).mean())
eq = {}
for k, x in dict(A2a=R["CD"][0] - okR, A2b=R["CD"][0] - R["C"][0], A2c=R["D"][0] - R["C"][0]).items():
    eq[k] = float(np.mean([100 * x[(S.bench == b).values].mean() for b in sorted(S.bench.unique())]))
eq["A1"] = float(np.mean([100 * v for _, _, _, v in rows1 if v is not None])); ver["equal_weight"] = eq
pb_ = {}
for b in sorted(S.bench.unique()):
    m = (S.bench == b).values; pb_[b] = a2pts(m)
    r = [v for bb, _, _, v in rows1 if bb == b]; pb_[b]["A1"] = None if not r or r[0] is None else 100 * r[0]
ver["per_bench"] = pb_
out["versions"] = ver

# shape
sh = []
for k, Sk in (("checkable", S[S.chk]), ("HOLISTIC", S[~S.chk])):
    for lev in ("EASY", "MEDIUM", "HARD"):
        G = Sk[Sk.D == lev]
        g = ci(G.d.values, ) if False else None
        p, lo, hi, _ = bmean(G.d.values, G.qcluster.values)
        sh.append(dict(klass=k, lev=lev, n=len(G), tuned=round(100 * G.okG.mean(), 1), rsn=round(100 * G.okR.mean(), 1),
                       gain=[round(100 * p, 1), round(100 * lo, 1), round(100 * hi, 1)], share_err_fixed=round(G.d.mean() / (1 - G.okG.mean()), 3),
                       trunc=round(float((G.finish == "length").mean()), 4)))
out["shape"] = sh
# truncation
ntr = S[S.chk & (S.finish != "length")]; p_, l_, h_, _, _ = a1(ntr)
out["trunc"] = dict(share_all=float((S.finish == "length").mean()), share_chk_hard=float((S[S.chk & (S.D == "HARD")].finish == "length").mean()),
                    A1_without=[100 * p_, 100 * l_, 100 * h_])
# per benchmark D-C and CD-C with CIs, saved shares
pbx = {}
for b in sorted(S.bench.unique()):
    m = (S.bench == b).values
    p, lo, hi, _ = bmean((R["D"][0] - R["C"][0])[m], q[m]); p2, lo2, hi2, _ = bmean((R["CD"][0] - R["C"][0])[m], q[m])
    pbx[b] = dict(DminusC=[round(100 * p, 2), round(100 * lo, 2), round(100 * hi, 2)], CDminusC=[round(100 * p2, 2), round(100 * lo2, 2), round(100 * hi2, 2)],
                  saved_D=round(100 * S.tok.values[m & R["D"][1]].sum() / S.tok.values[m].sum(), 1),
                  saved_C=round(100 * S.tok.values[m & R["C"][1]].sum() / S.tok.values[m].sum(), 1))
out["per_bench_routes"] = pbx
# dev half (in sample)
Rd = routers(Dv, Dv, parts=("C", "D", "CD")); okd = Dv.okR.values
pd1 = a1(Dv[Dv.chk])
out["dev"] = dict(A1=[100 * v for v in pd1[:3]], A2a=100 * (Rd["CD"][0] - okd).mean(), A2b=100 * (Rd["CD"][0] - Rd["C"][0]).mean(),
                  A2c=100 * (Rd["D"][0] - Rd["C"][0]).mean(), gain_dev=100 * Dv.d.mean(), gain_held=100 * S.d.mean(),
                  order_D=sorted(order(Dv, "D")[0].items(), key=lambda t: t[1]))
dsh = []
for lev in ("EASY", "MEDIUM", "HARD"):
    G = Dv[Dv.chk & (Dv.D == lev)]; p, lo, hi, _ = bmean(G.d.values, G.qcluster.values); dsh.append((lev, round(100 * p, 1), round(100 * lo, 1), round(100 * hi, 1)))
out["dev"]["shape_chk"] = dsh
# compare with the team's frame (check only)
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F  # noqa
TF = F.frame(F.read_labels()); TF = TF[["item_key", "juror", "ok_ALWAYS-R", "ok_TUNED-GUT"]]
J = T.merge(TF, on=["item_key", "juror"], how="inner", validate="one_to_one")
out["frame_match"] = dict(rows=len(J), okG_mismatch=int((J.okG != J["ok_TUNED-GUT"]).sum()), okR_mismatch=int((J.okR != J["ok_ALWAYS-R"]).sum()))
json.dump(out, open(f"{W}/a_main.json", "w"), indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
print(json.dumps({k: out[k] for k in ("primaries", "saved", "frame_match", "info")}, indent=1, default=str))
