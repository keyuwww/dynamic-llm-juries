"""SR4FIX copy (Nov 30, 2026) of review/audit_work/sr4rr1/sr4rr1_checks.py, frame source pointed at recompute/sr3fix_rr1_checks.py
(identical code to review/audit_work/sr3rr1/sr3rr1_checks.py). SR4RR1 post hoc checks (Nov 30, 2026). Saved data only, $0, exploratory. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/sr4fix_rr1_checks.py > ../paper/v2/recompute/sr4fix_rr1_checks.txt
Reuses SR3RR1's frames (asserts +12.9 new and +8.7 on the 14), then asks:
  1. Label leakage through the answer: on single answers (Claude saw the answer), does P(holistic) depend on gold?
     Unique items, so each item counts once.
  2. Headroom: gut accuracy by class, pooled, on both sets.
  3. Split on single answers only vs pairs only (pairs: labeller saw no answer quality signal tied to gold order).
"""
import numpy as np, pandas as pd
exec(open("../paper/v2/recompute/sr3fix_rr1_checks.py").read().split("uE, invE")[0])
pr = lambda *a: print(*a)

def leak(F, name):
    S = F[F.format == "absolute"].drop_duplicates("uid")
    pr(f"\n1. [{name}] single answers, unique items {len(S)}")
    for b, g in S.groupby("bench" if "bench" in S else "source"):
        if g.hol.sum() == 0 or (~g.hol).sum() == 0: continue
        a = g[g.gold.astype(int) == 1].hol.mean(); c = g[g.gold.astype(int) == 0].hol.mean()
        pr(f"   {b:14s} n {len(g):5d}  holistic share: gold right {100*a:5.1f}%  gold wrong {100*c:5.1f}%  diff {100*(a-c):+5.1f}")
    a = S[S.gold.astype(int) == 1].hol.mean(); c = S[S.gold.astype(int) == 0].hol.mean()
    # within-bench pooled difference (weights = items)
    rows = []
    for b, g in S.groupby("bench" if "bench" in S else "source"):
        if g.gold.nunique() < 2: continue
        rows.append((len(g), g[g.gold.astype(int) == 1].hol.mean() - g[g.gold.astype(int) == 0].hol.mean()))
    wb = sum(n * d for n, d in rows) / sum(n for n, _ in rows)
    pr(f"   pooled: right {100*a:.1f}% vs wrong {100*c:.1f}% ({100*(a-c):+.1f}); inside benchmarks, item-weighted {100*wb:+.1f}")

leak(T, "new"); leak(E.assign(bench=E.source), "the 14")

pr("\n2. Headroom: gut accuracy by class (rows)")
for name, F in [("new", T), ("the 14", E)]:
    pr(f"   [{name}] checkable gut {100*F.okT[~F.hol].mean():.1f}%  holistic gut {100*F.okT[F.hol].mean():.1f}%"
       f"  | after thinking {100*F.okR[~F.hol].mean():.1f}% vs {100*F.okR[F.hol].mean():.1f}%")
    if name == "new":
        G = F[F.bench != "sciarena"]
        pr(f"   [new, no SciArena] checkable gut {100*G.okT[~G.hol].mean():.1f}%  holistic gut {100*G.okT[G.hol].mean():.1f}%")

pr("\n3. Split by format (points, rows)")
for name, F in [("new", T), ("the 14", E)]:
    d = F.okR - F.okT
    for fm in ["absolute", "pairwise"]:
        m = (F.format == fm).values
        c = d[m & ~F.hol.values]; h = d[m & F.hol.values]
        if len(c) and len(h):
            pr(f"   [{name}] {fm:9s} checkable {100*c.mean():+5.1f} (n {len(c)})  holistic {100*h.mean():+5.1f} (n {len(h)})  split {100*(c.mean()-h.mean()):+5.1f}")

pr("\n4. FELM: does the answer-driven label skew move the split?")
from scipy.stats import fisher_exact
F = T[T.bench == "felm"].copy(); U = F.drop_duplicates("uid")
tab = [[int((U.hol & (U.gold.astype(int) == 1)).sum()), int((~U.hol & (U.gold.astype(int) == 1)).sum())],
       [int((U.hol & (U.gold.astype(int) == 0)).sum()), int((~U.hol & (U.gold.astype(int) == 0)).sum())]]
pr(f"   unique items [hol, chk] gold right {tab[0]}, gold wrong {tab[1]}; Fisher p = {fisher_exact(tab)[1]:.4f}")
for gv, nm in [(1, "gold right"), (0, "gold wrong")]:
    g = F[F.gold.astype(int) == gv]
    for h, cn in [(False, "checkable"), (True, "holistic")]:
        x = g[g.hol == h]
        pr(f"   {nm:10s} {cn:9s} rows {len(x):4d}  gut {100*x.okT.mean():5.1f}%  think {100*x.okR.mean():5.1f}%  gain {100*x.d.mean():+6.1f}")
# gold-reweighted FELM split: give holistic rows the checkable rows' gold mix
c = F[~F.hol]; h = F[F.hol]
pc = (c.gold.astype(int) == 1).mean()
hg = {gv: h[h.gold.astype(int) == gv].d.mean() for gv in (0, 1)}
cg = {gv: c[c.gold.astype(int) == gv].d.mean() for gv in (0, 1)}
hol_rw = pc * hg[1] + (1 - pc) * hg[0]
pr(f"   raw FELM split {100*(c.d.mean()-h.d.mean()):+.1f}; holistic gain reweighted to checkable's gold mix ({100*pc:.0f}% right): {100*hol_rw:+.1f},"
   f" split {100*(c.d.mean()-hol_rw):+.1f}  (holistic gold-wrong rows: {(h.gold.astype(int)==0).sum()})")
# within gold class split
for gv, nm in [(1, "right"), (0, "wrong")]:
    pr(f"   inside gold {nm}: checkable {100*cg[gv]:+.1f} vs holistic {100*hg[gv]:+.1f}, split {100*(cg[gv]-hg[gv]):+.1f}")

pr("\n5. New sets: pooled split without FELM, and inside-benchmark split without FELM (SR2RR1's estimator)")
m = (T.bench != "felm").values
pr(f"   pooled without FELM {100*((T.d[m & ~T.hol.values]).mean() - (T.d[m & T.hol.values]).mean()):+.1f}")
try:
    r = split(T.bench != "felm", strata="bench")
    pr("   inside benchmarks without FELM:", r)
except Exception as e:
    pr("   split() call failed:", repr(e))

pr("\n6. gpt-oss rows only: Claude-label split vs metadata-class split, same rows and Track R cut-offs (MM-Eval has no metadata)")
m = T.juror.str.contains("oss").values; d = T.d.values; h = T.hol.values; mh = T.metahol.values; mm = m & (T.bench != "mmeval").values
pr(f"   Claude labels {100*(d[m & ~h].mean() - d[m & h].mean()):+.1f}   metadata classes {100*(d[mm & ~mh].mean() - d[mm & mh].mean()):+.1f}")
