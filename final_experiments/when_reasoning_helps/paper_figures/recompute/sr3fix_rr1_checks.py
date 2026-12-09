"""SR3RR1 post hoc checks (Nov 30, 2026). Saved data only, $0, exploratory. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/review/audit_work/sr3rr1/sr3rr1_checks.py > ../paper/v2/review/audit_work/sr3rr1/sr3rr1_checks.txt
Reuses SR2RR1's frames (asserts the frozen +12.9 and the 14's +8.7 first), then asks:
  1. The 14: fix and break rates per judge and class (is the ~10% break rate a decoding-noise floor? Qwen3.6 reruns were byte-identical
     in OV07, gpt-oss reruns differ on 6% to 11%).
  2. New calls: benchmark-cluster bootstrap of the pooled split (resample benchmarks, then question clusters within each).
  3. New calls: per-benchmark gain by class, and the pooled split's between vs within decomposition.
  4. The 14: benchmark-cluster bootstrap of the pooled 8.7.
"""
import numpy as np, pandas as pd
src = open("../paper/v2/review/audit_work/sr2rr1/sr2rr1_checks.py").read()
exec(src.split('print("\\n1. Claude HOLISTIC')[0])  # builds T (new calls), split(), asserts +12.9
fmtp = lambda x, lo, hi: f"{x:+.1f} [{lo:.1f}, {hi:.1f}]"

# ---------- 1. the 14, per judge ----------
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
cutd = {k: fit_cut(s.g, s.gold) for k, s in D[D.split == "cal"].groupby(["juror", "cell"])}
E = D[D.split == "test"].copy().reset_index(drop=True); E["cut"] = [cutd.get(k, 0.0) for k in zip(E.juror, E.cell)]
E["tg"] = np.where(np.isfinite(E.g), (E.g > E.cut).astype(int), 0)
E["okT"] = (E.tg == E.gold.astype(int)).astype(float); E["okR"] = (E.r.astype(int) == E.gold.astype(int)).astype(float)
E["hol"] = E.uid.map(labels("overturn/checkroute/labels/B*.jsonl")).fillna("REASONING") == "HOLISTIC"
dE = E.okR - E.okT
sp = 100 * (dE[~E.hol].mean() - dE[E.hol].mean()); print(f"\n[14] pooled split {sp:+.2f} (must be +8.7)"); assert abs(sp - 8.7) < 0.06

uE, invE = np.unique(E.qcluster.values, return_inverse=True)
WE = np.random.default_rng(11).multinomial(len(uE), np.full(len(uE), 1 / len(uE)), size=1000)[:, invE].astype(float)
def rate(mask):
    m = mask.astype(float); pt = m.mean() if False else None
    return m
print("\n1. The 14: per judge and class. fix = share of wrong gut verdicts thinking fixes, break = share of right ones it breaks")
print("   (95% question-cluster intervals, B = 1,000)")
for j in ["oss20", "oss120", "q36", "nemoS"]:
    for h, name in [(False, "checkable"), (True, "holistic")]:
        sel = ((E.juror == j) & (E.hol == h)).values
        w = sel & (E.okT.values == 0); r = sel & (E.okT.values == 1)
        fix = (WE * w * E.okR.values).sum(1) / np.maximum((WE * w).sum(1), 1e-9)
        brk = (WE * r * (1 - E.okR.values)).sum(1) / np.maximum((WE * r).sum(1), 1e-9)
        fpt = E.okR.values[w].mean() * 100 if w.sum() else np.nan; bpt = (1 - E.okR.values[r]).mean() * 100 if r.sum() else np.nan
        print(f"   {j:7s} {name:9s} n {sel.sum():5d}  gut {100*E.okT.values[sel].mean():5.1f}  fix {fmtp(fpt, *np.percentile(fix*100,[2.5,97.5]))} ({w.sum()})"
              f"  break {fmtp(bpt, *np.percentile(brk*100,[2.5,97.5]))} ({r.sum()})")

# ---------- 2. new calls: benchmark-cluster bootstrap ----------
print("\n2. New calls: pooled split under a two-stage bootstrap (benchmarks, then question clusters within)")
rng = np.random.default_rng(47)
benches = sorted(T.bench.unique()); print("   benchmarks:", benches)
idx_by_b = {b: np.where(T.bench.values == b)[0] for b in benches}
hol = T.hol.values; d = T.d.values; q = T.qcluster.values
def pooled(ix):
    h = hol[ix]; dd = d[ix]
    if h.sum() == 0 or (~h).sum() == 0: return np.nan
    return 100 * (dd[~h].mean() - dd[h].mean())
out = []
for _ in range(4000):
    pick = rng.choice(benches, size=len(benches), replace=True); ix = []
    for b in pick:
        ib = idx_by_b[b]; qs = np.unique(q[ib]); qq = rng.choice(qs, size=len(qs), replace=True)
        pos = {k: np.where(q[ib] == k)[0] for k in qs}
        ix.append(np.concatenate([ib[pos[k]] for k in qq]))
    out.append(pooled(np.concatenate(ix)))
out = np.array(out); ok = np.isfinite(out)
print(f"   point {pooled(np.arange(len(T))):+.1f}, two-stage 95% [{np.percentile(out[ok],2.5):.1f}, {np.percentile(out[ok],97.5):.1f}],"
      f" share of draws <= 0: {100*(out[ok]<=0).mean():.1f}%, draws with one class missing: {100*(~ok).mean():.1f}%")
print("   leave one benchmark out:")
for b in benches:
    ix = np.where(T.bench.values != b)[0]; print(f"     without {b:12s} {pooled(ix):+.1f}")

# ---------- 3. per-benchmark gains ----------
print("\n3. New calls by benchmark: rows, holistic share, gain by class (points)")
for b in benches:
    g = T[T.bench == b]; c = g[~g.hol]; h = g[g.hol]
    print(f"   {b:12s} n {len(g):4d}  holistic {100*g.hol.mean():5.1f}%  checkable gain {100*c.d.mean() if len(c) else np.nan:+6.1f} (n {len(c)})"
          f"  holistic gain {100*h.d.mean() if len(h) else np.nan:+6.1f} (n {len(h)})")
# between vs within: replace each row's gain by its benchmark x class mean, then by its benchmark mean
bm = T.groupby("bench").d.transform("mean").values
between = 100 * (bm[~hol].mean() - bm[hol].mean())
print(f"   split from benchmark means alone (each row gets its benchmark's mean gain): {between:+.1f} of {pooled(np.arange(len(T))):+.1f}")

# ---------- 4. the 14: benchmark-cluster bootstrap ----------
print("\n4. The 14: pooled split under the same two-stage bootstrap (benchmark = source)")
hE = E.hol.values; dEv = dE.values; qE = E.qcluster.values
bE = sorted(E.source.unique()); ibE = {b: np.where(E.source.values == b)[0] for b in bE}
posE = {b: pd.Series(np.arange(len(ibE[b]))).groupby(qE[ibE[b]]).apply(lambda s: s.values).to_dict() for b in bE}
def pooledE(ix):
    h = hE[ix]; dd = dEv[ix]
    if h.sum() == 0 or (~h).sum() == 0: return np.nan
    return 100 * (dd[~h].mean() - dd[h].mean())
rng = np.random.default_rng(48); o4 = []
for _ in range(1000):
    pick = rng.choice(bE, size=len(bE), replace=True); ix = []
    for b in pick:
        keys = list(posE[b].keys()); qq = rng.choice(len(keys), size=len(keys), replace=True)
        ix.append(np.concatenate([ibE[b][posE[b][keys[k]]] for k in qq]))
    o4.append(pooledE(np.concatenate(ix)))
o4 = np.array(o4); ok4 = np.isfinite(o4)
print(f"   {len(bE)} sources. point {sp:+.1f}, two-stage 95% [{np.percentile(o4[ok4],2.5):.1f}, {np.percentile(o4[ok4],97.5):.1f}],"
      f" draws <= 0: {100*(o4[ok4]<=0).mean():.1f}%")
