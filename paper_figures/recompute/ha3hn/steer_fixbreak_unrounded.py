# HA3HN copy of steer_checks.py (post hoc, $0): only change is round(..., 2) -> round(..., 6); writes to ha3hn/.
"""STEER checks (Nov 30, 2026). Saved data only, $0. Post hoc (exploratory) unless a row says frozen.
Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/steer_checks.py > ../paper/v2/recompute/steer_checks.txt
What it does:
  1. Rebuilds the new-call frame (Track R) and the development frame (checkroute) with AR5RN's own reader, cut-off and bootstrap
     (review/audit_work/ar5_recompute.py sections A and C, copied, not imported), and asserts the frozen splits it must reproduce.
  2. Counts, per class, the gut verdicts thinking fixes (gut wrong, thinking right) and breaks (gut right, thinking wrong), as a
     share of calls with a 95% question-cluster bootstrap interval, and the paired difference fixed minus broken.
     This is the mechanism sentence in R4 and Figure 2b. Writes recompute/steer_fixbreak.csv.
"""
import csv, glob, json, os, sys
import numpy as np, pandas as pd
B, SEED = 2000, 5151
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "steer_fixbreak.csv")
bad = []


def fit_cut(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); ok = np.isfinite(x); x, y = x[ok], y[ok]
    if len(np.unique(y)) < 2: return 0.0
    w = np.zeros(2); X = np.c_[np.ones_like(x), x]
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + np.array([0, w[1]])
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag([0, 1.0]); step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-10: break
    a, b = w; return -a / b if b > 0 else 0.0


def weights(q):
    u, inv = np.unique(np.asarray(q), return_inverse=True); rng = np.random.default_rng(SEED)
    return rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, inv].astype(float)


def ci(x, W):
    x = np.asarray(x, float); d = (W * x).sum(1) / W.sum(1)
    return [100 * x.mean(), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)]


def contrast(x, q, a):
    x = np.asarray(x, float); a = np.asarray(a, bool); W = weights(q)
    f = lambda w: (w * x * a).sum(-1) / np.maximum((w * a).sum(-1), 1e-12) - (w * x * ~a).sum(-1) / np.maximum((w * ~a).sum(-1), 1e-12)  # noqa: E731
    d = f(W); return [100 * f(np.ones(len(x))), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)]


def labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            try: x = json.loads(l)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


def chk(name, got, want, tol=0.01):
    if abs(got - want) > tol + 1e-9: bad.append(f"{name}: got {got:.3f}, want {want}")


fmt = lambda t: f"{t[0]:+.1f} [{t[1]:.1f}, {t[2]:.1f}]"  # noqa: E731

# ---------------------------------------------------------------- new calls (Track R, six new benchmarks)
P = "overturn/freshroute/R"
R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary].copy()
cut = {k: fit_cut(s.g, s.gold) for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
T["cut"] = [cut.get(k, 0.0) for k in zip(T.source, T.juror, T.bench)]
T["tg"] = np.where(np.isfinite(T.g), (T.g > T.cut).astype(int), 0)
T["okT"] = (T.tg == T.gold.astype(int)).astype(float); T["okR"] = (T.r.astype(int) == T.gold.astype(int)).astype(float)
T["hol"] = T.uid.map(labels(f"{P}/labels/B*.jsonl")).fillna("REASONING") == "HOLISTIC"
sp = contrast((T.okR - T.okT).values, T.qcluster.values, ~T.hol.values)
print(f"new calls: rows {len(T)}, split {fmt(sp)} (frozen Track R: +12.9 [8.1, 18.0])")
chk("new split", round(sp[0], 1), 12.9, 0.06)

# ---------------------------------------------------------------- development (checkroute, the 14 benchmarks we built on)
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
cutd = {k: fit_cut(s.g, s.gold) for k, s in D[D.split == "cal"].groupby(["juror", "cell"])}
E = D[D.split == "test"].copy().reset_index(drop=True); E["cut"] = [cutd.get(k, 0.0) for k in zip(E.juror, E.cell)]
E["tg"] = np.where(np.isfinite(E.g), (E.g > E.cut).astype(int), 0)
E["okT"] = (E.tg == E.gold.astype(int)).astype(float); E["okR"] = (E.r.astype(int) == E.gold.astype(int)).astype(float)
E["hol"] = E.uid.map(labels("overturn/checkroute/labels/B*.jsonl")).fillna("REASONING") == "HOLISTIC"
sd = contrast((E.okR - E.okT).values, E.qcluster.values, ~E.hol.values)
print(f"development: rows {len(E)}, split {fmt(sd)} (frozen: +8.7 [6.9, 10.5])")
chk("dev split", round(sd[0], 1), 8.7, 0.06)

# ---------------------------------------------------------------- fixed vs broken, per class
rows = []
print("\nfixed = gut wrong, thinking right; broken = gut right, thinking wrong. Share of calls, 95% question-cluster bootstrap.")
for setname, F in (("new", T), ("development", E)):
    for klass, m in (("checkable", ~F.hol.values), ("holistic", F.hol.values)):
        S = F[m]; W = weights(S.qcluster.values)
        fx = ((S.okT == 0) & (S.okR == 1)).astype(float).values; br = ((S.okT == 1) & (S.okR == 0)).astype(float).values
        cf, cb, cd = ci(fx, W), ci(br, W), ci(fx - br, W)
        print(f"  {setname:11s} {klass:9s} n {len(S):5d}  fixed {int(fx.sum()):4d} = {cf[0]:.1f}% [{cf[1]:.1f}, {cf[2]:.1f}]"
              f"  broken {int(br.sum()):4d} = {cb[0]:.1f}% [{cb[1]:.1f}, {cb[2]:.1f}]  fixed minus broken {fmt(cd)}")
        for what, c, k in (("fixed", cf, int(fx.sum())), ("broken", cb, int(br.sum()))):
            rows.append(dict(set=setname, klass=klass, what=what, n_calls=len(S), count=k, pct=round(c[0], 6), lo=round(c[1], 6),
                             hi=round(c[2], 6), status="exploratory (post hoc count on frozen outputs)",
                             source="recompute/steer_checks.py on " + (P if setname == "new" else "overturn/checkroute")))
        rows.append(dict(set=setname, klass=klass, what="fixed_minus_broken", n_calls=len(S), count=int(fx.sum() - br.sum()),
                         pct=round(cd[0], 6), lo=round(cd[1], 6), hi=round(cd[2], 6), status="exploratory", source="same"))

# AR5RN section F printed these counts; they must reproduce exactly
g = {(r["set"], r["klass"], r["what"]): r for r in rows}
for key, want in ((("new", "holistic", "fixed"), 44), (("new", "holistic", "broken"), 45), (("new", "checkable", "fixed"), 214),
                  (("new", "checkable", "broken"), 57)):
    if g[key]["count"] != want: bad.append(f"{key}: count {g[key]['count']}, want {want} (review/audit_work/ar5_recompute.txt F)")
for key, want in ((("development", "holistic", "fixed"), 9.0), (("development", "holistic", "broken"), 7.2),
                  (("development", "checkable", "fixed"), 18.2), (("development", "checkable", "broken"), 7.7)):
    chk(str(key), round(g[key]["pct"], 1), want, 0.06)

if bad:
    print("FAIL\n" + "\n".join(bad)); sys.exit(1)
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"\nOK: frozen splits and AR5RN's counts reproduce. Wrote {OUT}")
