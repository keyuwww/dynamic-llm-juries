# HA3HN copy of sr1fix_checks.py (post hoc, $0): only change is round(...,2) -> round(...,6); writes to ha3hn/.
"""SR1FIX (Nov 30, 2026): SR1RR1's post hoc checks (review/audit_work/sr1rr1/sr1rr1_checks.py), copied, plus a CSV for Figure 2b.
$0, saved data only, exploratory. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/recompute/sr1fix_checks.py > ../paper/v2/recompute/sr1fix_checks.txt
Writes recompute/sr1fix_rates.csv: per-opportunity fix rate (fixed / gut wrong) and break rate (broken / gut right), new calls."""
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
OUT0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "steer_fixbreak.csv")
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


print("\nPer-opportunity rates (post hoc, SR1RR1): fix rate = fixed / gut errors, break rate = broken / gut right")
def rates(S,W=None):
    fx=((S.okT==0)&(S.okR==1)).astype(float).values; br=((S.okT==1)&(S.okR==0)).astype(float).values
    err=(S.okT==0).astype(float).values; rt=(S.okT==1).astype(float).values
    W=weights(S.qcluster.values)
    def rat(a,b):
        pt=a.sum()/b.sum(); d=(W*a).sum(1)/(W*b).sum(1); return 100*pt,100*np.percentile(d,2.5),100*np.percentile(d,97.5)
    return int(err.sum()),int(rt.sum()),int(fx.sum()),int(br.sum()),rat(fx,err),rat(br,rt),100*S.okT.mean()
RATES=[]
for setname,F in (("new",T),("dev",E)):
    for klass,m in (("checkable",~F.hol.values),("holistic",F.hol.values)):
        for scope in ("all","noSci","Sci"):
            if setname=="dev" and scope!="all": continue
            mm=m.copy()
            if scope!="all":
                s=F.bench.astype(str).str.contains("sciarena",case=False).values if "bench" in F else F.source.astype(str).str.contains("sciarena",case=False).values
                mm=mm&(~s if scope=="noSci" else s)
            S=F[mm]
            if len(S)==0: continue
            e,r,fx,br,fr,brr,g=rates(S)
            RATES.append(dict(set=setname,klass=klass,scope=scope,n=len(S),gut_right=r,gut_wrong=e,fixed=fx,broken=br,fix_pct=round(fr[0],6),fix_lo=round(fr[1],6),fix_hi=round(fr[2],6),break_pct=round(brr[0],6),break_lo=round(brr[1],6),break_hi=round(brr[2],6)))
            print(f"  {setname} {klass:9s} {scope:5s} n {len(S):5d} gut {g:.1f}%  errors {e:5d} fixed {fx:5d} rate {fr[0]:.1f} [{fr[1]:.1f}, {fr[2]:.1f}]  right {r:5d} broken {br:5d} rate {brr[0]:.1f} [{brr[1]:.1f}, {brr[2]:.1f}]")
print("\nPer-judge split on new calls (checkable minus holistic), question-cluster bootstrap")
for j,S in T.groupby("juror"):
    c=contrast((S.okR-S.okT).values,S.qcluster.values,~S.hol.values)
    print(f"  {j}: n {len(S)} split {fmt(c)}")
print("benches", sorted(T.bench.astype(str).unique()) if "bench" in T else sorted(T.source.unique()))

OUTR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sr1fix_rates.csv")
with open(OUTR, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(RATES[0])); w.writeheader(); w.writerows(RATES)
if bad:
    print("FAIL", bad); sys.exit(1)
print("wrote", OUTR)
