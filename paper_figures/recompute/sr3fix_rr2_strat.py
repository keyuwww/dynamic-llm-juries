"""SR3RR2 (Nov 30, 2026). Post hoc, $0, saved data only. Is R4's mechanism gap (fix 61% vs 34% on the 14) a within-benchmark
fact or partly benchmark mix (as the split's 8.7 falls to 5.6 inside benchmarks)? Stratified fix and break gaps inside
benchmark, benchmark x judge, format, and gut-confidence fifths. Reuses recompute/sr1fix_checks.py's frame builder. Run from interp_oct17."""
import numpy as np, pandas as pd
src = open("../paper/v2/recompute/sr1fix_checks.py").read().split('print("\\nPer-opportunity')[0]
exec(src)
def strat(S, key, minn=30):
    W = weights(S.qcluster.values); one = np.ones((1, len(S)))
    h = S.hol.values; fx = ((S.okT==0)&(S.okR==1)).values.astype(float); br = ((S.okT==1)&(S.okR==0)).values.astype(float)
    err = (S.okT==0).values.astype(float); rt = (S.okT==1).values.astype(float)
    keys = S[key].astype(str).values if isinstance(key,str) else np.asarray(key).astype(str)
    res = {}
    for nm,a,b in (("fix",fx,err),("break",br,rt)):
        num = 0; den = 0; used = []
        for k in np.unique(keys):
            m = keys==k
            if (b*m*h).sum() < minn or (b*m*~h).sum() < minn: continue
            def r(w, cls): mm = m & cls; return (w*a*mm).sum(-1)/np.maximum((w*b*mm).sum(-1),1e-12)
            wt = min((b*m*h).sum(), (b*m*~h).sum())
            num = num + wt*(r(np.vstack([one,W]), ~h) - r(np.vstack([one,W]), h)); den += wt; used.append(k)
        d = 100*num/den
        res[nm] = (d[0], np.percentile(d[1:],2.5), np.percentile(d[1:],97.5), len(used))
    return res
def show(name, S, key, minn=30):
    o = strat(S, key, minn); f,b = o["fix"],o["break"]
    print(f"{name:34s} fix gap {f[0]:+5.1f} [{f[1]:+.1f}, {f[2]:+.1f}] ({f[3]} strata) | break gap {b[0]:+5.1f} [{b[1]:+.1f}, {b[2]:+.1f}] ({b[3]} strata)")
print("The 14, chk minus hol, strata weighted by the smaller class's opportunities (>= 30 each), question-cluster bootstrap")
show("pooled (one stratum)", E, np.array(["all"]*len(E)))
show("inside benchmark", E, "source")
show("inside benchmark x judge", E, E.source.astype(str)+"|"+E.juror.astype(str))
show("inside subset", E, "subset")
show("inside format", E, "format")
E = E.copy(); E["conf"] = (E.g - E.cut).abs()
E["q5"] = E.groupby("juror").conf.transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False))
show("inside gut-confidence fifths (per judge)", E, E.juror.astype(str)+"|"+E.q5.astype(str))
show("inside benchmark x confidence fifth", E, E.source.astype(str)+"|"+E.q5.astype(str))
print("\nkept wrong gut verdict (100 - fix rate), pooled: checkable %.1f, holistic %.1f" % (
    100*(1-((E.okT==0)&(E.okR==1))[~E.hol].sum()/(E.okT==0)[~E.hol].sum()), 100*(1-((E.okT==0)&(E.okR==1))[E.hol].sum()/(E.okT==0)[E.hol].sum())))
print("\nthreshold sensitivity (min opportunities per class per stratum)")
for mn in (10, 50, 100):
    show(f"inside benchmark, min {mn}", E, "source", mn)
    show(f"inside subset, min {mn}", E, "subset", mn)
print("\nnew calls, inside benchmark (min 10)")
show("new, inside benchmark", T, "bench", 10)
