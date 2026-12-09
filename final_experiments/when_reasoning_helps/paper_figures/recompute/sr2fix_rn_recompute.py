"""SR2RN own recompute of the 5 most important numbers in Isaac's regions after SR1FIX ($0, saved data only).
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/review/audit_work/sr2rn/sr2_recompute.py
Independent of recompute/*.py and of earlier reviewers' scripts: own label reader, own cut-off fit (logistic, the same model
the frozen kit uses, since the threshold is part of the protocol), own question-cluster bootstrap (B = 2,000, seed 2602,
clusters drawn with replacement, chunked), own fix/break rates, own matched-random router for Jev."""
import glob, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

B, SEED, CH = 2000, 2602, 250


def thr_fit(g, y):
    g = np.asarray(g, float); y = np.asarray(y, int); k = np.isfinite(g); g, y = g[k], y[k]
    if len(np.unique(y)) < 2: return 0.0
    m = LogisticRegression().fit(g[:, None], y); a, b = m.intercept_[0], m.coef_[0, 0]
    return -a / b if b > 0 else 0.0


def first_labels(pat):
    out = {}
    for f in sorted(glob.glob(pat)):
        for line in open(f):
            line = line.strip()
            if not line: continue
            try: x = json.loads(line)
            except ValueError: continue
            lab = str(x.get("label", "")).strip().upper(); u = x.get("uid")
            if u and lab in ("REASONING", "HOLISTIC", "MIXED") and u not in out: out[u] = lab
    return out


class Boot:
    """Cluster bootstrap. stat(w) gets a (chunk, n) weight matrix and returns a (chunk,) vector."""
    def __init__(self, clusters):
        self.u, self.inv = np.unique(np.asarray(clusters).astype(str), return_inverse=True)
    def run(self, stat):
        rng = np.random.default_rng(SEED); res = []
        for s in range(0, B, CH):
            k = min(CH, B - s)
            cnt = np.stack([np.bincount(rng.integers(0, len(self.u), len(self.u)), minlength=len(self.u)) for _ in range(k)])
            res.append(stat(cnt[:, self.inv].astype(float)))
        r = np.concatenate(res); return np.percentile(r, 2.5), np.percentile(r, 97.5)


def fmt(p, lo, hi, k=100): return f"{k*p:+.2f} [{k*lo:.2f}, {k*hi:.2f}]"


def mean_ci(x, cl):
    x = np.asarray(x, float); b = Boot(cl)
    return (x.mean(),) + b.run(lambda w: (w * x).sum(1) / w.sum(1))


def split_ci(x, ch, cl):
    x = np.asarray(x, float); ch = np.asarray(ch, bool); b = Boot(cl)
    f = lambda w: (w * x * ch).sum(-1) / (w * ch).sum(-1) - (w * x * ~ch).sum(-1) / (w * ~ch).sum(-1)
    return (float(f(np.ones((1, len(x))))[0]),) + b.run(f)


def rate_ci(num, den, cl):
    num = np.asarray(num, float); den = np.asarray(den, float); b = Boot(cl)
    return (num.sum() / den.sum(),) + b.run(lambda w: (w * num).sum(1) / (w * den).sum(1))


def strat_split(x, ch, strata, cl):
    """Row-weighted mean over strata of (checkable mean - holistic mean), strata with both classes."""
    x = np.asarray(x, float); ch = np.asarray(ch, bool); s_u, s_i = np.unique(np.asarray(strata).astype(str), return_inverse=True)
    S = np.eye(len(s_u))[s_i].astype(bool)  # n x strata
    b = Boot(cl)
    def f(w):
        tot = 0; den = 0
        for j in range(S.shape[1]):
            m = S[:, j]; c = m & ch; h = m & ~ch
            wc = (w[:, c]).sum(1); wh = (w[:, h]).sum(1)
            ok = (wc > 0) & (wh > 0)
            d = np.where(ok, (w[:, c] * x[c]).sum(1) / np.where(wc > 0, wc, 1) - (w[:, h] * x[h]).sum(1) / np.where(wh > 0, wh, 1), 0)
            nn = np.where(ok, w[:, m].sum(1), 0); tot = tot + nn * d; den = den + nn
        return tot / den
    return (float(f(np.ones((1, len(x))))[0]),) + b.run(f)


out = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)

# ======================================================================= new calls (Track R)
R = pd.read_parquet("overturn/freshroute/R/reads.parquet"); R = R[R.in_primary]
cuts = {k: thr_fit(s.g, s.gold) for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
N = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
N["thr"] = [cuts.get(k, 0.0) for k in zip(N.source, N.juror, N.bench)]
N["gut"] = np.where(np.isfinite(N.g), (N.g > N.thr).astype(int), 0)
N["okg"] = (N.gut == N.gold).astype(float); N["okr"] = (N.r.astype(int) == N.gold).astype(float)
labN = first_labels("overturn/freshroute/R/labels/B*.jsonl")
N["lab"] = N.uid.map(labN); P(f"new: rows {len(N)}, items {N.item_key.nunique()}, unlabelled {N.lab.isna().sum()}, untuned-cut rows {(~N.set_index(['source','juror','bench']).index.isin(list(cuts))).sum()}")
N["lab"] = N.lab.fillna("REASONING"); N["ch"] = N.lab != "HOLISTIC"
dN = (N.okr - N.okg).values

P("\n[1] HEADLINE new split (R4 P2, Fig 2a, Table B1): printed +12.7 [9.9, 15.7], -0.2 [-4.1, 3.8], diff +12.9 [8.1, 18.0]")
P("    checkable", fmt(*mean_ci(dN[N.ch], N.qcluster[N.ch])), " holistic", fmt(*mean_ci(dN[~N.ch], N.qcluster[~N.ch])),
  " diff", fmt(*split_ci(dN, N.ch, N.qcluster)), f" n {N.ch.sum()}/{(~N.ch).sum()}")
for j, S in N.groupby("juror"):
    d = (S.okr - S.okg).values
    P(f"    {j:13s} ch {fmt(*mean_ci(d[S.ch], S.qcluster[S.ch]))} hol {fmt(*mean_ci(d[~S.ch], S.qcluster[~S.ch]))} diff {fmt(*split_ci(d, S.ch, S.qcluster))} benches {S.bench.nunique()}")
ns = N[N.bench != "sciarena"]; d = (ns.okr - ns.okg).values
P("    without SciArena: ch", fmt(*mean_ci(d[ns.ch], ns.qcluster[ns.ch])), "hol", fmt(*mean_ci(d[~ns.ch], ns.qcluster[~ns.ch])), "diff", fmt(*split_ci(d, ns.ch, ns.qcluster)))
P(f"    SciArena share of holistic calls {100*(N[~N.ch].bench=='sciarena').mean():.1f}%, holistic gut right without it {100*ns[~ns.ch].okg.mean():.1f}%")

P("\n[2] FIX/BREAK per opportunity (R4 P4, Fig 2b, App B Ceilings): printed new 60% / 24%, 44 fixes 45 breaks; 14: 61% / 34%; noSci breaks 8.0% hol, 5.8% ch")
def fixbreak(T, tag):
    for name, m in (("checkable", T.ch.values), ("holistic", ~T.ch.values)):
        S = T[m]; wrong = (S.okg == 0).values; right = ~wrong
        fx = (wrong & (S.okr == 1).values); br = (right & (S.okr == 0).values)
        P(f"    {tag} {name:9s}: fixes {fx.sum()}/{wrong.sum()} = {fmt(*rate_ci(fx, wrong, S.qcluster))}%  breaks {br.sum()}/{right.sum()} = {fmt(*rate_ci(br, right, S.qcluster))}%")
fixbreak(N, "new      ")
fixbreak(ns, "new noSci")

# ======================================================================= the 14 (checkroute)
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
cutsD = {k: thr_fit(s.g, s.gold) for k, s in D[D.split == "cal"].groupby(["juror", "cell"])}
E = D[D.split == "test"].copy().reset_index(drop=True)
E["thr"] = [cutsD.get(k, 0.0) for k in zip(E.juror, E.cell)]
E["gut"] = np.where(np.isfinite(E.g), (E.g > E.thr).astype(int), 0)
E["okg"] = (E.gut == E.gold).astype(float); E["okr"] = (E.r.astype(int) == E.gold).astype(float)
labE = first_labels("overturn/checkroute/labels/B*.jsonl"); E["lab"] = E.uid.map(labE).fillna("REASONING"); E["ch"] = E.lab != "HOLISTIC"
dE = (E.okr - E.okg).values
fixbreak(E, "the 14   ")

P("\n[3] THE 14 (Fig 2a rows, R4 P2 'shrinks from 8.7 to 5.6 points [3.2, 8.4] inside benchmarks')")
P(f"    rows {len(E)} items {E.item_key.nunique()}")
P("    pooled ch", fmt(*mean_ci(dE[E.ch], E.qcluster[E.ch])), "hol", fmt(*mean_ci(dE[~E.ch], E.qcluster[~E.ch])), "diff", fmt(*split_ci(dE, E.ch, E.qcluster)))
for j, S in E.groupby("juror"):
    d = (S.okr - S.okg).values
    P(f"    {j:7s} n {len(S)} ch {fmt(*mean_ci(d[S.ch], S.qcluster[S.ch]))} hol {fmt(*mean_ci(d[~S.ch], S.qcluster[~S.ch])) if (~S.ch).sum() else 'none'} nhol {(~S.ch).sum()}")
big = [b for b, G in E.groupby("bench") if G[~G.ch].item_key.nunique() >= 50 and G.ch.any()]
W = E[E.bench.isin(big)]
P(f"    within benchmark, {len(big)} benchmarks with >= 50 holistic items {big}:", fmt(*strat_split((W.okr - W.okg).values, W.ch, W.bench, W.qcluster)))
tok = E.rsn_tokens.fillna(0).values.astype(float); sk = (~E.ch).values.astype(float)
route = np.where(~E.ch, E.okg, E.okr)
P("    routing on the 14: label route - always", fmt(*mean_ci(route - E.okr.values, E.qcluster)), " tokens saved", fmt(*rate_ci(tok * sk, tok, E.qcluster)), "%")
tN = N.rsn_tokens.fillna(0).values.astype(float); rN = np.where(~N.ch, N.okg, N.okr)
P("    routing on new: label route - always", fmt(*mean_ci(rN - N.okr.values, N.qcluster)), " tokens saved", fmt(*rate_ci(tN * (~N.ch).values, tN, N.qcluster)), "%")

P("\n[4] SPLIT WITHIN FIFTHS of the gut's confidence |g - cut| per judge x benchmark cell (R4 P2, Table B1 +12.8 [7.8, 17.5], App B 14.2 [6.6, 22.1] without SciArena)")
for tag, T in (("all new", N), ("no SciArena", ns)):
    T = T.copy(); T["cellk"] = T.source + "|" + T.juror + "|" + T.bench; T["m"] = (T.g - T.thr).abs()
    T["q5"] = T.groupby("cellk").m.transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False))
    T["stratum"] = T.cellk + "#" + T.q5.astype(str)
    P(f"    {tag:11s}", fmt(*strat_split((T.okr - T.okg).values, T.ch, T.stratum, T.qcluster)))
    T["stratum2"] = T.q5.astype(str)
    P(f"    {tag:11s} (fifths pooled over cells)", fmt(*strat_split((T.okr - T.okg).values, T.ch, T.stratum2, T.qcluster)))

P("\n[5] JEV in App A: printed 'on the 14 its labels save 9.2% of tokens with an unresolved edge over random, +0.13 [-0.08, 0.32]'")
Q = pd.read_parquet("overturn/freshroute/JC/data/qmap.parquet")
jev = {}
for line in open("overturn/freshroute/JC/jev/choice.jsonl"):
    x = json.loads(line)
    if x.get("jev_model") == "jev-1.14.0": jev[x["qkey"]] = max(x["probs"], key=x["probs"].get)
P(f"    Jev choice answers (1.14.0): {len(jev)}")
def jev_route(T, set_):
    q = Q[Q.set == set_].drop_duplicates("uid").set_index("uid").qkey
    lab = T.uid.map(q).map(jev).fillna("REASONING"); hol = (lab == "HOLISTIC").values
    tk = T.rsn_tokens.fillna(0).values.astype(float) if "rsn_tokens" in T else None
    cell = (T.source + "|" + T.juror + "|" + T.bench).values
    pr = np.zeros(len(T))
    for c in np.unique(cell):
        m = cell == c; tt = tk[m].sum(); pr[m] = (tk[m] * hol[m]).sum() / tt if tt > 0 else hol[m].mean()
    A = T.okr.values; G = T.okg.values; jv = np.where(hol, G, A); rnd = (1 - pr) * A + pr * G
    P(f"    {set_}: JEV holistic share {100*hol.mean():.1f}% of rows; tokens saved {fmt(*rate_ci(tk*hol, tk, T.qcluster))}%")
    P(f"    {set_}: JEV - ALWAYS {fmt(*mean_ci(jv - A, T.qcluster))}   JEV - RANDOM@JEV {fmt(*mean_ci(jv - rnd, T.qcluster))}")
jev_route(E, "checkroute"); jev_route(N, "fresh")

open("../paper/v2/review/audit_work/sr2rn/sr2_recompute.txt", "w").write("\n".join(out) + "\n")
