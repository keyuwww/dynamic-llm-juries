"""Page card B gate (HBUILD, Nov 30, 2026). Saved data only, $0. Post hoc count on pre-registered (frozen) new calls.
Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/page_fixbreak_nosci.py > ../paper/v2/recompute/page_fixbreak_nosci.txt
What it does: rebuilds the new-call frame exactly as steer_checks.py does (same cut-off fit, same labels, same seed), asserts that it
reproduces steer_fixbreak.csv's four new-call counts (214, 57, 44, 45), then counts holistic fixed and broken verdicts without SciArena.
Writes recompute/page_fixbreak_nosci.csv. PAGE_PLAN.md 5.3 gate: if broken >= 0.8 x fixed without SciArena, card B prints unchanged.
"""
import csv, glob, json, os, sys
import numpy as np, pandas as pd
B, SEED = 2000, 5151
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page_fixbreak_nosci.csv")


def fit_cut(x, y):  # copied from steer_checks.py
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


def labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            try: x = json.loads(l)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


P = "overturn/freshroute/R"
R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary].copy()
cut = {k: fit_cut(s.g, s.gold) for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
T["cut"] = [cut.get(k, 0.0) for k in zip(T.source, T.juror, T.bench)]
T["tg"] = np.where(np.isfinite(T.g), (T.g > T.cut).astype(int), 0)
T["okT"] = (T.tg == T.gold.astype(int)).astype(float); T["okR"] = (T.r.astype(int) == T.gold.astype(int)).astype(float)
T["hol"] = T.uid.map(labels(f"{P}/labels/B*.jsonl")).fillna("REASONING") == "HOLISTIC"
T["fx"] = ((T.okT == 0) & (T.okR == 1)).astype(float); T["br"] = ((T.okT == 1) & (T.okR == 0)).astype(float)

bad = []
for klass, m, want in (("checkable", ~T.hol, (214, 57)), ("holistic", T.hol, (44, 45))):
    got = (int(T.fx[m].sum()), int(T.br[m].sum()))
    if got != want: bad.append(f"{klass}: got {got}, want {want} (steer_fixbreak.csv)")
if bad:
    print("FAIL\n" + "\n".join(bad)); sys.exit(1)

rows = []
for name, m in (("holistic, all six", T.hol), ("holistic, without SciArena", T.hol & (T.bench != "sciarena")),
                ("holistic, SciArena only", T.hol & (T.bench == "sciarena"))):
    S = T[m]; W = weights(S.qcluster.values)
    cf, cb = ci(S.fx.values, W), ci(S.br.values, W)
    err = int((S.okT == 0).sum())
    print(f"{name:28s} calls {len(S):4d}  tuned-gut errors {err:3d}  tuned gut {100 * S.okT.mean():.1f}%  fixed {int(S.fx.sum()):3d} "
          f"= {cf[0]:.1f}% [{cf[1]:.1f}, {cf[2]:.1f}]  broken {int(S.br.sum()):3d} = {cb[0]:.1f}% [{cb[1]:.1f}, {cb[2]:.1f}]")
    for what, c, k in (("fixed", cf, int(S.fx.sum())), ("broken", cb, int(S.br.sum()))):
        rows.append(dict(slice=name, what=what, n_calls=len(S), gut_errors=err, count=k, pct=round(c[0], 2), lo=round(c[1], 2), hi=round(c[2], 2),
                         status="post hoc count on pre-registered calls", source="recompute/page_fixbreak_nosci.py on overturn/freshroute/R"))

g = {(r["slice"], r["what"]): r["count"] for r in rows}
f0, b0 = g[("holistic, without SciArena", "fixed")], g[("holistic, without SciArena", "broken")]
print(f"\nGate (PAGE_PLAN 5.3): broken {b0} vs 0.8 x fixed {0.8 * f0:.1f}: {'PASS, finding unchanged' if b0 >= 0.8 * f0 else 'FAIL, add the SciArena clause'}")
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"Wrote {OUT}")
