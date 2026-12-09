"""SR2RR1 post hoc checks (Nov 30, 2026). Saved data only, $0, exploratory. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/review/audit_work/sr2rr1/sr2rr1_checks.py > ../paper/v2/review/audit_work/sr2rr1/sr2rr1_checks.txt
Rebuilds the Track R new-call frame exactly as recompute/sr1fix_checks.py does (asserts the frozen +12.9), then asks:
  1. How far do Claude's labels agree with the benchmarks' metadata classes on these calls?
  2. Per benchmark: class counts and gain by class.
  3. Within-benchmark split (each benchmark x judge cell's checkable minus holistic gain, pooled with weights), and within subset.
  4. Split among items where Claude's label and metadata disagree (the only items that carry per-item information).
  5. Fix and break rates against a no-information benchmark: for binary verdicts a coin flip fixes 50% and breaks 50%.
"""
import glob, json
import numpy as np, pandas as pd
B, SEED = 2000, 7
P = "overturn/freshroute/R"

def fit_cut(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); ok = np.isfinite(x); x, y = x[ok], y[ok]
    if len(np.unique(y)) < 2: return 0.0
    w = np.zeros(2); X = np.c_[np.ones_like(x), x]
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + np.array([0, w[1]])
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag([0, 1.0]); step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-10: break
    a, b = w; return -a / b if b > 0 else 0.0

def labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            try: x = json.loads(l)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out

R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary].copy()
cut = {k: fit_cut(s.g, s.gold) for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
T["cut"] = [cut.get(k, 0.0) for k in zip(T.source, T.juror, T.bench)]
T["tg"] = np.where(np.isfinite(T.g), (T.g > T.cut).astype(int), 0)
T["okT"] = (T.tg == T.gold.astype(int)).astype(float); T["okR"] = (T.r.astype(int) == T.gold.astype(int)).astype(float)
T["lab"] = T.uid.map(labels(f"{P}/labels/B*.jsonl")).fillna("REASONING")
T["hol"] = T.lab == "HOLISTIC"; T["metahol"] = T.meta_class == "HOL"
T["d"] = T.okR - T.okT
u, inv = np.unique(T.qcluster.values, return_inverse=True)
W = np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, inv].astype(float)
ONE = np.ones((1, len(T)))

def split(mask_rows, strata=None, weight="harm"):
    """checkable minus holistic gain. strata: column name; pooled over strata with both classes, weight min-class (harm) or rows."""
    m = mask_rows.values if hasattr(mask_rows, "values") else mask_rows
    def f(Wm):
        if strata is None:
            a = Wm * m * ~T.hol.values; b = Wm * m * T.hol.values
            return (a * T.d.values).sum(1) / np.maximum(a.sum(1), 1e-12) - (b * T.d.values).sum(1) / np.maximum(b.sum(1), 1e-12)
        num = np.zeros(Wm.shape[0]); den = np.zeros(Wm.shape[0]); used = []
        for s, idx in T[m].groupby(strata).groups.items():
            idx = np.asarray(list(idx)); h = T.hol.values[idx]
            if h.sum() < 10 or (~h).sum() < 10: continue
            used.append(s)
            Ws = Wm[:, idx]; a = Ws * ~h; b = Ws * h; dd = T.d.values[idx]
            diff = (a * dd).sum(1) / np.maximum(a.sum(1), 1e-12) - (b * dd).sum(1) / np.maximum(b.sum(1), 1e-12)
            na, nb = a.sum(1), b.sum(1)
            w = na * nb / np.maximum(na + nb, 1e-12) if weight == "harm" else na + nb
            num += w * diff; den += w
        f.used = used
        return num / np.maximum(den, 1e-12)
    pt = f(ONE)[0]; bs = f(W)
    return pt * 100, np.percentile(bs, 2.5) * 100, np.percentile(bs, 97.5) * 100, getattr(f, "used", None)

fmt = lambda t: f"{t[0]:+.1f} [{t[1]:.1f}, {t[2]:.1f}]"
allm = pd.Series(True, index=T.index)
s0 = split(allm); print("pooled split (must be +12.9):", fmt(s0)); assert abs(s0[0] - 12.9) < 0.06

print("\n1. Claude HOLISTIC vs metadata HOL (rows; MM-Eval has no metadata class)")
print(pd.crosstab([T.bench], [T.metahol, T.hol], margins=True))
hasmeta = T.bench != "mmeval"
agree = (T.hol == T.metahol)[hasmeta].mean()
print(f"row agreement where metadata exists: {100*agree:.1f}%  (holistic rows: Claude {T.hol.sum()}, metadata {T.metahol.sum()})")
items = T.drop_duplicates("uid")
print(f"item agreement where metadata exists: {100*(items.hol == items.metahol)[items.bench != 'mmeval'].mean():.1f}% of {int((items.bench != 'mmeval').sum())} items")

print("\n2. Per benchmark: rows by class and gain (thinking minus tuned gut), points")
for b, g in T.groupby("bench"):
    c = g[~g.hol]; h = g[g.hol]
    print(f"  {b:12s} checkable n {len(c):4d} gain {100*c.d.mean():+5.1f} gut {100*c.okT.mean():5.1f} | holistic n {len(h):4d} gain {100*h.d.mean() if len(h) else float('nan'):+5.1f} gut {100*h.okT.mean() if len(h) else float('nan'):5.1f}")

print("\n3. Within-benchmark and within-subset splits (cells with >= 10 rows per class; weights n_c n_h/(n_c+n_h))")
T["bj"] = T.bench + ":" + T.juror; T["sub"] = T.bench + ":" + T.subset.astype(str); T["sj"] = T["sub"] + ":" + T.juror
for st in ["bench", "bj", "sub", "sj"]:
    r = split(allm, st); print(f"  within {st:5s}: {fmt(r)}  strata used: {r[3]}")
r = split(allm, "bj", weight="rows"); print(f"  within bj, row weights: {fmt(r)}")
nosci = T.bench != "sciarena"
r = split(nosci, "bj"); print(f"  within bj, without SciArena: {fmt(r)}  strata {r[3]}")

print("\n4. Items where Claude and metadata disagree (benchmarks with metadata)")
dis = hasmeta & (T.hol != T.metahol)
print(f"  rows {int(dis.sum())}: Claude holistic & meta not {int((dis & T.hol).sum())}, Claude checkable & meta HOL {int((dis & ~T.hol).sum())}")
for name, m in [("Claude hol, meta check", dis & T.hol), ("Claude check, meta hol", dis & ~T.hol), ("agree hol", hasmeta & T.hol & T.metahol), ("agree check", hasmeta & ~T.hol & ~T.metahol)]:
    g = T[m]; print(f"  {name:24s} n {len(g):4d} gain {100*g.d.mean():+5.1f}")
# Contrast among disagreeing rows: Claude-checkable minus Claude-holistic
r = split(dis); print(f"  split among disagreeing rows (Claude checkable minus Claude holistic): {fmt(r)}")
r = split(dis, "bj"); print(f"  same, within benchmark x judge: {fmt(r)}  strata {r[3]}")

print("\n5. Fix and break rates by format (binary verdicts: a verdict-independent coin flip fixes 50% and breaks 50%)")
for cls, m in [("checkable", ~T.hol), ("holistic", T.hol)]:
    for fm, g in T[m].groupby("format"):
        w = g[g.okT == 0]; rr = g[g.okT == 1]
        print(f"  {cls:9s} {fm:9s} n {len(g):4d} fix {100*w.okR.mean():5.1f} ({len(w)}) break {100*(1-rr.okR).mean():5.1f} ({len(rr)}) thinking-gut agreement {100*(g.tg == g.r.astype(int)).mean():5.1f}")

print("\n6. Format is confounded with class on new calls: split within format")
print(pd.crosstab(T.format, T.hol, margins=True))
for fm in ["pairwise", "absolute"]:
    r = split(T.format == fm); print(f"  within {fm}: {fmt(r)}")
r = split(allm, "format"); print(f"  pooled within format: {fmt(r)}")
r = split((T.format == "pairwise") & (T.bench != "sciarena")); print(f"  pairwise without SciArena: {fmt(r)}  (holistic rows {int(((T.format=='pairwise')&(T.bench!='sciarena')&T.hol).sum())})")
print("\n7. Holistic rows by judge and benchmark")
print(pd.crosstab(T.juror, [T.hol, T.bench]))

print("\n8. Surface cues vs Claude labels, pooled and within benchmark x judge (cue 'checkable' = has the cue)")
import re
I = pd.read_parquet(f"{P}/items.parquet")[["item_key", "question"]].drop_duplicates("item_key")
T["question"] = T.item_key.map(dict(zip(I.item_key, I.question)))
claude_hol = T.hol.copy()
for name, f in [("eq_only", lambda q: "=" in (q or "")), ("eq_or_digit", lambda q: bool(re.search(r"[=0-9]", q or "")))]:
    T["hol"] = ~T.question.map(f).astype(bool)
    print(f"  {name:12s} pooled {fmt(split(allm))}  within bj {fmt(split(allm, 'bj'))}  strata {len(split(allm,'bj')[3])}")
T["hol"] = claude_hol
print(f"  {'Claude':12s} pooled {fmt(split(allm))}  within bj {fmt(split(allm, 'bj'))}")

print("\n9. Same estimator as the 14's +5.6 (recompute.py stratified: row-weighted per benchmark, judges pooled, >= k items per class)")
for k in (50, 20, 10):
    keep = [b for b, G in T.groupby("bench") if G[~G.hol].item_key.nunique() >= k and G[G.hol].item_key.nunique() >= k]
    if not keep: print(f"  k {k}: no benchmark qualifies"); continue
    def f(Wm):
        num = np.zeros(Wm.shape[0]); den = 0.0
        for b in keep:
            mb = (T.bench == b).values; nb = mb.sum()
            a = Wm * (mb & ~T.hol.values); h = Wm * (mb & T.hol.values)
            num += nb * ((a * T.d.values).sum(1) / a.sum(1) - (h * T.d.values).sum(1) / h.sum(1)); den += nb
        return num / den
    print(f"  k {k}: {100*f(ONE)[0]:+.1f} [{100*np.percentile(f(W),2.5):.1f}, {100*np.percentile(f(W),97.5):.1f}]  benchmarks {keep}")
