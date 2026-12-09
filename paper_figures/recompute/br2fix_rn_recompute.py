# BR2FIX copy (Nov 30, 2026), post hoc, saved data only, $0. Run from interp_oct17 with ../.venv/bin/python -W ignore. Output: same name .txt, identical to the reviewer original in review/audit_work/.
"""BR2RN own recompute (round B2 numbers audit). $0, saved data only, no model or API calls. Run from interp_oct17:
    ../.venv/bin/python -W ignore ../paper/v2/review/audit_work/br2rn/br2_recompute.py > ../paper/v2/review/audit_work/br2rn/br2_recompute.txt
Independent of every frozen analysis module and of recompute/br1fix_checks.py: own label readers, own genre floor, own kappa
(sklearn cohen_kappa_score), own gut cut-off (sklearn LogisticRegression C=1, cut = -a/b), own quintiles, own escalation and random
policies, own question-cluster bootstrap (multinomial over clusters, seed 9090, B = 2,000, not used by any earlier round).
Targets are the numbers BR1FIX newly printed:
  A  G06 open-labeller agreement (R4 Setup, App B Labels): 0.754 [0.685, 0.818], floor 0.669 [0.601, 0.735], oss20 0.289, 0.38 in cells
  B  C1 escalation ranked within judge x benchmark vs random at matched tokens: 1.20 [-0.03, 2.46] at 20%, 1.74 [0.37, 3.07] at 50%
  C  C1 low effort minus within-cell escalation: oss20 6.1 [2.9, 9.3], oss120 5.0 [2.2, 7.8]
  D  C1 net gain by gut-confidence quintile 14.6 -> 2.8; gpt-5.4-mini tokens 3.3x, per call ~2, matched tokens 0.0 to 0.9
  E  Stage A difficulty: quadratic kappa 0.76 [0.72, 0.79]; validity rho dev 0.27, held 0.23, pooled 0.25 (point)
"""
import glob, json, hashlib, os, re
import numpy as np, pandas as pd
from sklearn.metrics import cohen_kappa_score
from sklearn.linear_model import LogisticRegression
from scipy.stats import spearmanr
B, SEED = 2000, 9090
rng = np.random.default_rng(SEED)

def first_labels(paths, key="label", ok=("REASONING", "HOLISTIC", "MIXED")):
    lab = {}
    for f in sorted(paths):
        for l in open(f):
            l = l.strip()
            if not l: continue
            try: x = json.loads(l)
            except Exception: continue
            v = str(x.get(key, "")).strip().upper()
            if v in ok and x.get("uid") and x["uid"] not in lab: lab[x["uid"]] = v
    return lab

def ci(v): v = np.asarray(v, float); v = v[np.isfinite(v)]; return np.percentile(v, 2.5), np.percentile(v, 97.5)

# ============================================================== A. G06
print("A. G06 open labeller vs Claude labeller 1 (two-way, HOLISTIC vs rest)")
CR = "overturn/checkroute"
c1 = first_labels([p for p in glob.glob(f"{CR}/labels/B*.jsonl")])
c2 = first_labels([f"{CR}/labels/QA.jsonl"])
I = pd.read_parquet(f"{CR}/data/items_all.parquet").drop_duplicates("uid")[["uid", "bench", "subset"]]
I["c1"] = I.uid.map(c1); I = I[I.c1.notna()].copy(); I["h1"] = (I.c1 == "HOLISTIC").astype(int)
qa = [json.loads(l)["uid"] for l in open(f"{CR}/data/qa_sample.jsonl")]
dev = {u: int(hashlib.sha256(f"BRIEF35:G06:{u}".encode()).hexdigest(), 16) % 10 == 0 for u in qa}
out = I[~I.uid.isin(dev)]
print(f"  labelled units {len(I)}, QA {len(qa)}, outside QA {len(out)}")
cell = out.groupby(["bench", "subset"]).h1.mean(); bench = out.groupby("bench").h1.mean()
S = I[I.uid.isin(dev) & ~I.uid.map(dev).fillna(True)].copy()
S["genre"] = [int(cell[(b, s)] > 0.5) if (b, s) in cell.index else int(bench[b] > 0.5) if b in bench.index else 0 for b, s in zip(S.bench, S.subset)]
S["h2"] = (S.uid.map(c2) == "HOLISTIC").astype(int)
for m in ("q36", "oss20"):
    D = pd.read_parquet(f"overturn/gutpaper/tests/G06/out/{m}_scored.parquet").set_index("uid")
    lab = np.array(["REASONING", "HOLISTIC", "MIXED"])[D[["lp_REASONING", "lp_HOLISTIC", "lp_MIXED"]].values.argmax(1)]
    S[m] = S.uid.map(pd.Series((lab == "HOLISTIC").astype(int), index=D.index))
S = S[S.q36.notna()].reset_index(drop=True); n = len(S)
print(f"  scored units {n}")
idx = rng.integers(0, n, (B, n))
k = lambda a, b: cohen_kappa_score(a, b)
for nm, a in [("Claude 2", S.h2.values), ("genre floor", S.genre.values), ("q36", S.q36.values.astype(int)), ("oss20", S.oss20.values.astype(int))]:
    bs = [k(a[i], S.h1.values[i]) for i in idx]; lo, hi = ci(bs)
    print(f"  {nm:12s} kappa {k(a, S.h1.values):.3f} [{lo:.3f}, {hi:.3f}]")
dq = [k(S.q36.values[i].astype(int), S.h1.values[i]) - k(S.genre.values[i], S.h1.values[i]) for i in idx]
print(f"  q36 minus floor {k(S.q36.values.astype(int), S.h1.values) - k(S.genre.values, S.h1.values):+.3f} [{ci(dq)[0]:+.3f}, {ci(dq)[1]:+.3f}]")
st = [(len(G), np.nan_to_num(cohen_kappa_score(G.q36.astype(int), G.h1)) if G.q36.nunique() > 1 else 0.0)
      for _, G in S.groupby(["bench", "subset"]) if G.h1.nunique() == 2]
print(f"  within bench x subset strata: {len(st)} strata, {sum(s[0] for s in st)} units, n-weighted kappa {np.average([s[1] for s in st], weights=[s[0] for s in st]):.3f}")

# ============================================================== Track R frame (new calls) with own gut
P = "overturn/freshroute/R"
R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary]
def cut(g, y):
    g = np.asarray(g, float); y = np.asarray(y, int); ok = np.isfinite(g); g, y = g[ok], y[ok]
    if len(set(y)) < 2: return 0.0
    m = LogisticRegression(C=1.0).fit(g[:, None], y); a, b = m.intercept_[0], m.coef_[0, 0]
    return -a / b if b > 0 else 0.0
cuts = {kk: cut(s.g, s.gold) for kk, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
T["c"] = [cuts.get(kk, 0.0) for kk in zip(T.source, T.juror, T.bench)]
T["gv"] = np.where(np.isfinite(T.g), (T.g > T.c).astype(int), 0)
T["okG"] = (T.gv == T.gold).astype(float); T["okR"] = (T.r.astype(int) == T.gold).astype(float)
T["tk"] = T.rsn_tokens.fillna(0).astype(float); T["cellk"] = T.source + "|" + T.juror + "|" + T.bench
T["m"] = (T.g - T.c).abs()
lab = first_labels(glob.glob(f"{P}/labels/B*.jsonl")); T["ch"] = T.uid.map(lab).fillna("REASONING") != "HOLISTIC"

def boot_mean(x, q):
    u, inv = np.unique(q, return_inverse=True); sums = np.bincount(inv, weights=x); cnt = np.bincount(inv)
    bs = []
    for _ in range(B):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)); bs.append((w * sums).sum() / (w * cnt).sum())
    return 100 * x.mean(), 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)

def esc_policy(Z, share):
    """Think on the least-confident calls of the cell (ties by uid) until the next call would pass `share` of the cell's tokens.
    Returns think mask and realised share. A different stopping rule from br1fix (stop BEFORE overshoot, not first to reach)."""
    Z = Z.sort_values(["m", "uid"]); tok = Z.tk.values; tot = tok.sum()
    cum = np.cumsum(tok) / tot if tot > 0 else np.zeros(len(Z))
    th = (cum <= share + 1e-12).astype(float)
    return Z.index.values, th, (tok * th).sum() / tot if tot > 0 else 0.0

print("\nB. C1 escalation ranked within judge x benchmark minus random at the same realised token share (expected value)")
C1 = T[(T.source == "C1") & np.isfinite(T.g)].copy()
for share in (0.20, 0.27, 0.50):
    d = np.zeros(len(C1)); calls = 0
    for _, Z in C1.groupby("cellk"):
        ix, th, s = esc_policy(Z, share)
        okE = np.where(th == 1, C1.loc[ix, "okR"], C1.loc[ix, "okG"]); okRand = s * C1.loc[ix, "okR"] + (1 - s) * C1.loc[ix, "okG"]
        d[C1.index.get_indexer(ix)] = okE - okRand; calls += th.sum()
    m_, lo, hi = boot_mean(d, C1.qcluster.values)
    print(f"  share {share:.2f}: {m_:+.2f} [{lo:+.2f}, {hi:+.2f}], calls thought on {100*calls/len(C1):.1f}%")

print("\nC. C1 low effort minus within-cell escalation at each judge's low-effort token share")
L = C1[C1.r_low.notna()].copy(); L["okL"] = (L.r_low.astype(int) == L.gold).astype(float)
for j, G in L.groupby("juror"):
    share = G.low_tokens.sum() / G.tk.sum(); d = pd.Series(0.0, index=G.index)
    for _, Z in G.groupby("cellk"):
        ix, th, s = esc_policy(Z, share)
        d.loc[ix] = G.loc[ix, "okL"].values - np.where(th == 1, G.loc[ix, "okR"], G.loc[ix, "okG"])
    m_, lo, hi = boot_mean(d.values, G.qcluster.values)
    print(f"  {j}: low token share {share:.3f}; low minus escalation {m_:+.2f} [{lo:+.2f}, {hi:+.2f}]")

print("\nD. net gain of thinking by gut-confidence quintile (within judge x benchmark cell)")
for nm, Sx in [("C1 gpt-oss", C1), ("C3 gpt-5.4-mini", T[(T.source == "C3") & np.isfinite(T.g)].copy())]:
    Sx = Sx.copy(); Sx["qq"] = Sx.groupby("cellk").m.transform(lambda s: np.floor(5 * (s.rank(method="first") - 1) / len(s)).astype(int))
    Sx["net"] = Sx.okR - Sx.okG
    g = Sx.groupby("qq").agg(n=("net", "size"), net=("net", "mean"), tok=("tk", "mean"))
    print(f"  {nm}: n {len(Sx)}; net gain % by quintile (0 = least confident) {(100*g.net).round(1).tolist()}; mean tokens {g.tok.round(0).tolist()}; ratio q0/q4 {g.tok.iloc[0]/g.tok.iloc[4]:.2f}")
    if nm.startswith("C3"):
        for share in (0.20, 0.27, 0.50):
            d = np.zeros(len(Sx)); Sx = Sx.reset_index(drop=True)
            for _, Z in Sx.groupby("cellk"):
                ix, th, s = esc_policy(Z, share)
                d[ix] = np.where(th == 1, Sx.loc[ix, "okR"], Sx.loc[ix, "okG"]) - (s * Sx.loc[ix, "okR"] + (1 - s) * Sx.loc[ix, "okG"])
            m_, lo, hi = boot_mean(d, Sx.qcluster.values); print(f"    matched tokens {share:.2f}: {m_:+.2f} [{lo:+.2f}, {hi:+.2f}]")
        for share in (0.20, 0.50):
            d = []
            for _, Z in Sx.groupby("cellk"):
                Z = Z.sort_values(["m", "uid"]); kk = int(round(share * len(Z))); th = np.r_[np.ones(kk), np.zeros(len(Z) - kk)]
                d.append(np.where(th == 1, Z.okR, Z.okG) - (kk / len(Z) * Z.okR.values + (1 - kk / len(Z)) * Z.okG.values))
            print(f"    matched calls {share:.2f}: {100*np.concatenate(d).mean():+.2f}")

# ============================================================== E. Stage A difficulty
print("\nE. Stage A difficulty labels")
GL = "overturn/gutaxes/labels"; sc = {"EASY": 0, "MEDIUM": 1, "HARD": 2}
p1 = [p for p in glob.glob(f"{GL}/D*.jsonl") + glob.glob(f"{GL}/diff/B*.jsonl") if re.search(r"/(D\d{3}|B\d{3})\.jsonl$", p)]
p2 = [p for p in glob.glob(f"{GL}/Q*.jsonl") + glob.glob(f"{GL}/diff/QA.jsonl") if re.search(r"/(Q\d{2}|QA)\.jsonl$", p)]
def dread(paths):
    out = {}
    for f in sorted(paths):
        for l in open(f):
            l = l.strip()
            if not l: continue
            try: x = json.loads(l)
            except Exception: continue
            v = str(x.get("diff", x.get("difficulty", ""))).strip().upper()
            if v in sc and x.get("uid") and x["uid"] not in out: out[x["uid"]] = sc[v]
    return out
d1, d2 = dread(p1), dread(p2); sh = sorted(set(d1) & set(d2))
a = np.array([d1[u] for u in sh]); b = np.array([d2[u] for u in sh])
ii = rng.integers(0, len(a), (B, len(a))); bs = [cohen_kappa_score(a[i], b[i], weights="quadratic") for i in ii]
print(f"  primary {len(d1)}, QA {len(d2)}, shared {len(sh)}; quadratic kappa {cohen_kappa_score(a, b, weights='quadratic'):.3f} "
      f"[{ci(bs)[0]:.3f}, {ci(bs)[1]:.3f}], plain {cohen_kappa_score(a, b):.3f}, exact {100*(a==b).mean():.1f}%")
O = pd.read_parquet("overturn/gutaxes/A/data/objective.parquet"); O["score"] = O.uid.map(d1)
def brho(G):
    vals, ws = [], []
    for _, Sg in G.groupby("solve_stratum"):
        if (Sg.format == "absolute").all():
            r = [spearmanr(Z.score, Z.solve_diff).correlation for _, Z in Sg.groupby("gold") if len(Z) >= 5 and Z.score.std() > 0 and Z.solve_diff.std() > 0]
            v = np.mean(r) if r else np.nan
        else: v = spearmanr(Sg.score, Sg.solve_diff).correlation if len(Sg) >= 5 else np.nan
        if np.isfinite(v): vals.append(v); ws.append(len(Sg))
    return np.average(vals, weights=ws), len(G)
res = {}
for b_ in ["mtbench_math_verdicts", "bbeh", "bff", "processbench", "ppe", "financebench"]:
    G = O[(O.bench == b_) & O.solve_diff.notna() & O.score.notna()]; res[b_] = brho(G)
for nm, bl in [("dev", ["mtbench_math_verdicts", "bbeh", "bff", "processbench"]), ("held", ["ppe", "financebench"]), ("both", list(res))]:
    print(f"  validity rho {nm}: {np.average([res[x][0] for x in bl], weights=[res[x][1] for x in bl]):.3f}  per bench {[(x, round(res[x][0], 2)) for x in bl]}")
