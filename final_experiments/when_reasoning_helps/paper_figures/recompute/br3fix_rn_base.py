"""BR3RN own recompute, $0, saved data only. Run from interp_oct17:
   ../.venv/bin/python -W ignore ../paper/v2/recompute/br3fix_rn_base.py
Independent of frozen.py, kit.py, analyze.py and earlier reviewer scripts: own label reader, own cut-off fit
(sklearn LogisticRegression, same model as the protocols), own joint cluster bootstrap (seed 4747, B 2000; contrasts resample
both classes together, unlike K.contrast), own escalation fill (stop before the share is exceeded, ties by row order)."""
import glob, json, re, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score
RNG_SEED, B = 4747, 2000

def labels(pattern):
    L = {}
    for f in sorted(glob.glob(pattern)):
        for line in open(f):
            line = line.strip()
            if not line: continue
            d = json.loads(line)
            if d.get("label") in ("REASONING", "HOLISTIC", "MIXED"): L[d["uid"]] = d["label"]
    return L

def cut(g, y):
    g = np.asarray(g, float); y = np.asarray(y, int); ok = np.isfinite(g); g, y = g[ok], y[ok]
    if len(set(y)) < 2: return 0.0, np.nan, np.nan
    m = LogisticRegression().fit(g[:, None], y); a, b = m.intercept_[0], m.coef_[0, 0]
    return (-a / b if b > 0 else 0.0), a, b

def wboot(cl):
    """multinomial cluster weights, B x n rows"""
    codes, uniq = pd.factorize(pd.Series(cl)); k = len(uniq); rng = np.random.default_rng(RNG_SEED)
    Wc = rng.multinomial(k, np.ones(k) / k, size=B).astype(float)
    return Wc[:, codes]

def ci(v, pt):
    lo, hi = np.percentile(v, [2.5, 97.5]); return f"{pt:+.2f} [{lo:+.2f}, {hi:+.2f}]"

def mean_ci(x, cl, W=None):
    x = np.asarray(x, float); W = wboot(cl) if W is None else W
    return ci((W * x).sum(1) / W.sum(1), x.mean())

def contrast(x, a, h, cl):
    x = np.asarray(x, float); W = wboot(cl)
    va = (W * x * a).sum(1) / np.maximum((W * a).sum(1), 1e-9); vh = (W * x * h).sum(1) / np.maximum((W * h).sum(1), 1e-9)
    return ci(va - vh, x[a].mean() - x[h].mean()), ci(va, x[a].mean()), ci(vh, x[h].mean())

out = []
def P(*s): out.append(" ".join(str(t) for t in s)); print(*s)

# ---------------------------------------------------------------- A. development split and label routing
R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); R = R[R.in_primary].copy()
LD = labels("overturn/checkroute/labels/B*.jsonl")
R["skey"] = R.source + ":" + R.subset
thr = {k: cut(s.g, s.gold)[0] for k, s in R[R.split == "cal"].groupby(["juror", "skey"])}
T = R[R.split == "test"].copy()
T["thr"] = [thr.get((j, k), 0.0) for j, k in zip(T.juror, T.skey)]
T["tuned"] = np.where(np.isfinite(T.g), (T.g > T.thr).astype(int), 0)
T["lab"] = T.uid.map(LD).fillna("UNLAB")
T["gain"] = 100 * ((T.r == T.gold).astype(float) - (T.tuned == T.gold).astype(float))
a = (T.lab.isin(["REASONING", "MIXED"])).values; h = (T.lab == "HOLISTIC").values
P("A dev test rows", len(T), "unlabelled", int((T.lab == "UNLAB").sum()), "checkable", int(a.sum()), "holistic", int(h.sum()))
d, ga, gh = contrast(T.gain.values, a, h, T.qcluster.values)
P("A dev gain checkable", ga, "holistic", gh, "difference", d, "| paper +10.5 [9.4, 11.7], +1.8 [0.5, 3.2], +8.7 [6.9, 10.5]")
route_ok = np.where(h, T.tuned == T.gold, T.r == T.gold).astype(float); alw = (T.r == T.gold).astype(float)
P("A dev CLAUDE-ROUTE - ALWAYS-R", mean_ci(100 * (route_ok - alw), T.qcluster.values), "| paper -0.3 [-0.6, -0.1]")
tok = T.rsn_tokens.fillna(0).values; W = wboot(T.qcluster.values)
sv = (W * tok * h).sum(1) / (W * tok).sum(1); P("A dev tokens saved", ci(100 * sv, 100 * tok[h].sum() / tok.sum()), "| paper 13.2% [11.9, 14.6]")
P("A dev holistic share of calls", f"{100*h.mean():.1f}%", "| paper 18%")
TnoLB = T.bench != "legalbench"
d2, _, _ = contrast(T.gain.values[TnoLB], a[TnoLB], h[TnoLB], T.qcluster.values[TnoLB]); P("A dev without LegalBench difference", d2, "| Table B1 +5.7 [3.9, 7.6]")

# ---------------------------------------------------------------- B. new split (Track R calls), surface cue
N = pd.read_parquet("overturn/freshroute/R/reads.parquet"); I = pd.read_parquet("overturn/freshroute/R/items.parquet")
LN = labels("overturn/freshroute/R/labels/B*.jsonl")
fits = {}
for k, s in N[(N.split == "cal") & N.in_primary].groupby(["source", "juror", "bench"]):
    fits[k] = cut(s.g, s.gold)
S = N[N.in_primary & (N.split == "test")].copy()
def tuned_row(src, j, b, g, g01):
    if src == "C3": return g01
    t = fits[(src, j, b)][0]; return int(np.isfinite(g) and g > t)
S["tuned"] = [tuned_row(*z) for z in zip(S.source, S.juror, S.bench, S.g, S.gut01)]
S["lab"] = S.uid.map(LN).fillna("UNLAB")
S["gain"] = 100 * ((S.r == S.gold).astype(float) - (S.tuned == S.gold).astype(float))
a = S.lab.isin(["REASONING", "MIXED"]).values; h = (S.lab == "HOLISTIC").values
P("B new test rows", len(S), "unlabelled", int((S.lab == "UNLAB").sum()), "checkable", int(a.sum()), "holistic", int(h.sum()))
d, ga, gh = contrast(S.gain.values, a, h, S.qcluster.values)
P("B new gain checkable", ga, "holistic", gh, "difference", d, "| paper +12.7 [9.9, 15.7], -0.2 [-4.1, 3.8], +12.9 [8.1, 18.0]")
for j in ["oss20", "oss120", "gpt-5.4-mini"]:
    m = (S.juror == j).values; dj, aj, hj = contrast(S.gain.values[m], a[m], h[m], S.qcluster.values[m]); P("B  judge", j, aj, hj, dj)
noSA = (S.bench != "sciarena").values if "sciarena" in set(S.bench) else (~S.bench.str.contains("sci")).values
dn, _, _ = contrast(S.gain.values[noSA], a[noSA], h[noSA], S.qcluster.values[noSA]); P("B without SciArena difference", dn, "| Table B1 +14.0 [7.1, 20.9]")
q = S.item_key.map(I.set_index("item_key").question)
eq = q.str.contains("=", regex=False).values; dig = q.str.contains(r"\d", regex=True).values
for nm, rule in [("'=' only", eq), ("'=' or digit", eq | dig)]:
    dr, ar, hr = contrast(S.gain.values, rule, ~rule, S.qcluster.values)
    P("B cue", nm, "share", f"{100*rule.mean():.1f}%", "with", ar, "without", hr, "diff", dr,
      "| paper", "+14.0 [6.7, 21.5]" if nm == "'=' only" else "+14.6 [10.1, 19.8]")
    lab2 = np.where(a, 1, 0); P("B   kappa with Claude two-way", round(cohen_kappa_score(lab2, rule.astype(int)), 3))

# ---------------------------------------------------------------- C. C1 co-primary and low effort per class
C = S[S.source == "C1"].copy()
C["conf"] = [abs(fits[("C1", j, b)][1] + fits[("C1", j, b)][2] * (g if np.isfinite(g) else 0.0)) if fits[("C1", j, b)][2] > 0 else 0.0
             for j, b, g in zip(C.juror, C.bench, C.g)]
C["ok_med"] = (C.r == C.gold).astype(float); C["ok_low"] = (C.r_low == C.gold).astype(float); C["ok_gut"] = (C.tuned == C.gold).astype(float)
esc = np.zeros(len(C)); C = C.reset_index(drop=True)
for j, G in C.groupby("juror"):
    s = 1 - G.low_tokens.sum() / G.rsn_tokens.sum()
    o = G.sort_values("conf", ascending=False, kind="stable"); tot = o.rsn_tokens.sum(); cum = 0; skip = set()
    for i, t in zip(o.index, o.rsn_tokens):
        if cum + t > s * tot: break
        cum += t; skip.add(i)
    P(f"C {j} s={s:.3f} realised {cum/tot:.4f} skipped {len(skip)}")
    for i in G.index: esc[i] = C.ok_gut[i] if i in skip else C.ok_med[i]
P("C ALWAYS-LOW - escalation@s", mean_ci(100 * (C.ok_low - esc), C.qcluster.values), "| paper +7.2 [4.6, 9.7] (CONF +7.22 [4.64, 9.70])")
P("C accuracies low/esc/med/gut", *(round(100 * float(v), 1) for v in (C.ok_low.mean(), esc.mean(), C.ok_med.mean(), C.ok_gut.mean())), "| CONF 77.9 / 70.7 / 78.3 / 68.8")
P("C low - med all", mean_ci(100 * (C.ok_low - C.ok_med), C.qcluster.values), "| paper -0.3 [-2.1, 1.5]")
for k in ["CHECK", "HOL"]:
    m = (C.meta_class == k).values
    P("C low - med", k, int(m.sum()), mean_ci(100 * (C.ok_low - C.ok_med)[m], C.qcluster.values[m]), "| paper", "-2.7 [-5.2, -0.2]" if k == "CHECK" else "+0.8 [-2.1, 3.7]")
m = (C.meta_class == "CHECK").values; Wc = wboot(C.qcluster.values[m])
lo_, md_, gu_ = (C.ok_low.values[m], C.ok_med.values[m], C.ok_gut.values[m])
rho = ((Wc * (lo_ - gu_)).sum(1)) / ((Wc * (md_ - gu_)).sum(1))
P("C rho CHECK", ci(rho, (lo_ - gu_).sum() / (md_ - gu_).sum()), "| paper 85% [71, 99]")
tk = (Wc * C.low_tokens.values[m]).sum(1) / (Wc * C.rsn_tokens.values[m]).sum(1)
P("C token ratio CHECK", ci(tk, C.low_tokens.values[m].sum() / C.rsn_tokens.values[m].sum()), "| CONF 0.255")
P("C low token share all rows by judge", {j: round(G.low_tokens.sum() / G.rsn_tokens.sum(), 3) for j, G in C.groupby("juror")}, "| paper 20% to 27%")

# ---------------------------------------------------------------- D. JC: Claude M2 under JC's estimator, and the partial cache
LDj = {**LD}
T["b"] = T.bench
keep = [b for b, G in T.groupby("b") if (G.lab.isin(["REASONING", "MIXED"]).sum() >= 50) and ((G.lab == "HOLISTIC").sum() >= 50)]
P("D dev benchmarks with >= 50 rows per class (Claude)", sorted(keep))
def m2(df, ks, seed_cl):
    W = wboot(df.qcluster.values); vals = []; pts = []
    for bnm in ks:
        m = (df.b == bnm).values; aa = m & df.lab.isin(["REASONING", "MIXED"]).values; hh = m & (df.lab == "HOLISTIC").values
        x = df.gain.values
        va = (W * x * aa).sum(1) / np.maximum((W * aa).sum(1), 1e-9); vh = (W * x * hh).sum(1) / np.maximum((W * hh).sum(1), 1e-9)
        vals.append(va - vh); pts.append(x[aa].mean() - x[hh].mean())
    return ci(np.mean(vals, 0), np.mean(pts))
P("D Claude M2 dev, equal weights", m2(T, keep, 0), "| placeholder Claude +4.2 [1.4, 7.0] (mechanism.csv 4.17 [1.41, 6.99])")
S["b"] = S.bench
keepN = [b for b, G in S.groupby("b") if (G.lab.isin(["REASONING", "MIXED"]).sum() >= 50) and ((G.lab == "HOLISTIC").sum() >= 50)]
P("D new benchmarks with >= 50 rows per class (Claude)", sorted(keepN), m2(S, keepN, 0), "| mechanism.csv 14.81 [6.82, 22.21]")
ch = [json.loads(l) for l in open("overturn/freshroute/JC/jev/choice.jsonl")]
P("D JC choice cache lines", len(ch), "unique qkeys", len({c.get("qkey") for c in ch}), "keys", sorted(ch[0].keys())[:12])
open("../paper/v2/recompute/br3fix_rn_base.txt", "w").write("\n".join(out) + "\n")
