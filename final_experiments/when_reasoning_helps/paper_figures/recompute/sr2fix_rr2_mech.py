"""SR2RR2 (Nov 30, 2026). Post hoc, $0, saved data only. Is the mechanism 'thinking breaks right gut verdicts at a similar rate
on both classes but fixes far fewer holistic errors' stable on the 14 benchmarks (by benchmark, without LegalBench, by judge)?
Reuses recompute/sr1fix_checks.py's frame builder verbatim (exec of its first part). Run from interp_oct17."""
import numpy as np, pandas as pd, os
src = open("../paper/v2/recompute/sr1fix_checks.py").read().split('print("\\nPer-opportunity')[0]
exec(src)
def diffci(S):
    W = weights(S.qcluster.values); h = S.hol.values
    fx = ((S.okT==0)&(S.okR==1)).astype(float).values; br = ((S.okT==1)&(S.okR==0)).astype(float).values
    err = (S.okT==0).astype(float).values; rt = (S.okT==1).astype(float).values
    def r(a,b,m,w): return (w*a*m).sum(-1)/np.maximum((w*b*m).sum(-1),1e-12)
    one = np.ones(len(S)); out = {}
    for nm,a,b in (("fix",fx,err),("break",br,rt)):
        pt = 100*(r(a,b,~h,one)-r(a,b,h,one)); d = 100*(r(a,b,~h,W)-r(a,b,h,W))
        out[nm] = (pt, np.percentile(d,2.5), np.percentile(d,97.5), 100*r(a,b,~h,one), 100*r(a,b,h,one))
    return out
def show(name,S):
    o = diffci(S)
    f, b = o["fix"], o["break"]
    print(f"{name:28s} n {len(S):6d} hol {int(S.hol.sum()):5d} | fix chk {f[3]:5.1f} hol {f[4]:5.1f} diff {f[0]:+5.1f} [{f[1]:+.1f}, {f[2]:+.1f}] | break chk {b[3]:5.1f} hol {b[4]:5.1f} diff {b[0]:+5.1f} [{b[1]:+.1f}, {b[2]:+.1f}]")
print("\nchk minus hol, per-opportunity rates, question-cluster bootstrap")
show("dev all", E)
show("dev without LegalBench", E[~E.source.astype(str).str.contains("legal", case=False)])
show("new all", T)
show("new without SciArena", T[~T.bench.astype(str).str.contains("sciarena", case=False)])
print("\ndev by judge"); [show("  "+str(j), S) for j,S in E.groupby("juror")]
print("\ndev holistic calls by benchmark (share of holistic calls)")
H = E[E.hol]; print((H.source.value_counts(normalize=True)*100).round(1).to_string())
print("\ndev by benchmark with >= 100 holistic calls"); [show("  "+str(b), S) for b,S in E.groupby("source") if S.hol.sum()>=100 and (~S.hol).sum()>=100]
print("\nnew by benchmark with >= 30 holistic calls"); [show("  "+str(b), S) for b,S in T.groupby("bench") if S.hol.sum()>=30 and (~S.hol).sum()>=30]
