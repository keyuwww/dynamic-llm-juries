"""SAUD independent recompute of Stage A (BRIEF34). Own code: does not import frozen_a.py, checkroute frozen.py or the kit.
Run from interp_oct17/: ../.venv/bin/python -W ignore overturn/gutaxes/audit_work/a_core.py"""
import glob, hashlib, json, os, re, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
CR = "overturn/checkroute"; GX = "overturn/gutaxes"; W = f"{GX}/audit_work"
DEV = ["writingprefbench", "mtbench", "mtbench_math_verdicts", "rewardbench2", "bbeh", "bff", "processbench", "judgebench"]
HELD = ["xstest", "helpsteer3", "ppe", "healthbench", "financebench", "legalbench"]
H = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
NB = 2000; RNG_SEED = 20261124  # my own seed, different from the team's seed 0


def jsonl_labels(paths, keys):
    out = {}
    bad = 0
    for p in sorted(paths):
        for ln in open(p, encoding="utf-8"):
            if not ln.strip(): continue
            try: o = json.loads(ln)
            except Exception: bad += 1; continue
            v = None
            for k in keys:
                if k in o: v = str(o[k]).strip().upper(); break
            if not o.get("uid") or v is None: bad += 1; continue
            out.setdefault(o["uid"], v)
    return out, bad


def load():
    R = pd.read_parquet(f"{CR}/data/reads_all.parquet")
    R = R[R.in_primary].copy(); R["cell"] = R.source + ":" + R.subset
    thr = {}
    for (j, c), s in R[R.split == "cal"].groupby(["juror", "cell"]):
        x = s.g.values.astype(float); y = s.gold.values.astype(int); ok = np.isfinite(x); x, y = x[ok], y[ok]
        if len(np.unique(y)) < 2: thr[(j, c)] = 0.0; continue
        f = LogisticRegression().fit(x[:, None], y); a, b = f.intercept_[0], f.coef_[0, 0]
        thr[(j, c)] = -a / b if b > 0 else 0.0
    T = R[R.split == "test"].copy().reset_index(drop=True)
    th = np.array([thr.get((j, c), 0.0) for j, c in zip(T.juror, T.cell)])
    T["tuned"] = np.where(np.isfinite(T.g), (T.g.values > th).astype(int), 0)
    T["okR"] = (T.r == T.gold).astype(float); T["okG"] = (T.tuned == T.gold).astype(float)
    T["d"] = T.okR - T.okG; T["tok"] = T.rsn_tokens.fillna(0).astype(float)
    chk, badc = jsonl_labels(glob.glob(f"{CR}/labels/B*.jsonl"), ["label"])
    chk = {k: v for k, v in chk.items() if v in ("REASONING", "HOLISTIC", "MIXED")}
    dif, badd = jsonl_labels([p for p in glob.glob(f"{GX}/labels/D*.jsonl") if re.search(r"/D\d{3}\.jsonl$", p)], ["diff", "difficulty"])
    dif = {k: v for k, v in dif.items() if v in ("EASY", "MEDIUM", "HARD")}
    T["C"] = T.uid.map(chk).fillna("REASONING"); T["c_missing"] = ~T.uid.isin(chk)
    T["D"] = T.uid.map(dif); T["d_missing"] = T.D.isna(); T["D"] = T.D.fillna("MEDIUM")
    T["chk"] = T.C != "HOLISTIC"; T["CD"] = T.C + "|" + T.D
    Fe = pd.read_parquet(f"{GX}/A/data/features.parquet")[["item_key", "cell", "len_chars", "feat_score", "len_t", "feat_t"]]
    # my own length terciles within subset key over all items (rank-based thirds), compared with theirs
    Fe["my_len_t"] = Fe.groupby("cell").len_chars.transform(lambda s: np.floor(3 * (s.rank(method="first") - 1) / len(s)).astype(int))
    T = T.merge(Fe.drop(columns="cell"), on="item_key", how="left", validate="many_to_one")
    T["L"] = "L" + T.len_t.astype(int).astype(str); T["CL"] = T.C + "|" + T.L
    T["CF"] = T.C + "|F" + T.feat_t.astype(int).astype(str); T["RANDOM"] = "ALL"
    T["fillh"] = T.uid.map(lambda u: H("BRIEF34:fill:" + u))
    T["half"] = np.where(T.bench.isin(DEV), "dev", np.where(T.bench.isin(HELD), "held", "none"))
    info = dict(test_rows=len(T), c_missing=int(T.c_missing.sum()), d_missing=int(T.d_missing.sum()), d_labels=len(dif), bad_d_lines=badd,
                len_t_agree=float((T.len_t == T.my_len_t).mean()))
    return T, info, dif


def order(Dv, col):
    g = Dv.groupby(col).agg(gain=("d", "mean"), tok=("tok", "mean"), n=("d", "size"))
    cg = Dv.groupby("C").agg(gain=("d", "mean"), tok=("tok", "mean")); cr = (cg.gain / cg.tok).to_dict()
    pooled = Dv.d.mean() / Dv.tok.mean()
    rat = {}
    for c, r in g.iterrows():
        if r.n >= 100: rat[c] = r.gain / r.tok
        elif "|" in c: rat[c] = cr.get(c.split("|")[0], pooled)
        else: rat[c] = pooled
    return rat, cr, pooled


def route(S, col, rat_t, unit="tok"):
    rat, cr, pooled = rat_t
    w = S.tok.values if unit == "tok" else np.ones(len(S)); cap = 0.30 * w.sum()
    def val(c):
        if c in rat: return rat[c]
        return cr.get(c.split("|")[0], pooled) if "|" in c else pooled
    cells = sorted(set(S[col]), key=lambda c: (val(c), c))
    skip = np.zeros(len(S), bool); used = 0.0; colv = S[col].values
    for c in cells:
        m = colv == c; t = w[m].sum()
        if used + t <= cap + 1e-9: skip |= m; used += t; continue
        sub = pd.DataFrame(dict(i=np.where(m)[0], h=S.fillh.values[m], w=w[m]))
        per = sub.groupby("h").w.sum().sort_index()          # uid order by fill hash
        keep = per.index[(used + per.cumsum()) <= cap + 1e-9]
        skip[sub.i[sub.h.isin(keep)].values] = True
        break
    ok = np.where(skip, S.okG.values, S.okR.values)
    return ok, skip, w[skip].sum() / w.sum()


def cw(cl, rng):
    u, inv = np.unique(cl, return_inverse=True)
    Wq = rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=NB).astype(float)
    return Wq[:, inv]


def bmean(x, cl, seed=RNG_SEED):
    x = np.asarray(x, float); Wt = cw(cl, np.random.default_rng(seed))
    v = (Wt * x).sum(1) / Wt.sum(1); return x.mean(), np.percentile(v, 2.5), np.percentile(v, 97.5), v


def a1(S, boot=True, seed=RNG_SEED, hi="HARD", lo="EASY", col="D"):
    num, den, rows = 0.0, 0.0, []; drw = None; rng = np.random.default_rng(seed)
    for b, G in S.groupby("bench"):
        h = (G[col] == hi).values; e = (G[col] == lo).values
        if h.sum() < 50 or e.sum() < 50: rows.append((b, int(h.sum()), int(e.sum()), None)); continue
        x = G.d.values; w = min(h.sum(), e.sum()); pt = x[h].mean() - x[e].mean()
        num += w * pt; den += w; rows.append((b, int(h.sum()), int(e.sum()), pt))
        if boot:
            Wt = cw(G.qcluster.values, rng)
            v = (Wt[:, h] * x[h]).sum(1) / np.maximum(Wt[:, h].sum(1), 1e-12) - (Wt[:, e] * x[e]).sum(1) / np.maximum(Wt[:, e].sum(1), 1e-12)
            drw = w * v if drw is None else drw + w * v
    if den == 0: return np.nan, np.nan, np.nan, None, rows
    if not boot: return num / den, np.nan, np.nan, None, rows
    v = drw / den; return num / den, np.percentile(v, 2.5), np.percentile(v, 97.5), v, rows


def pv(v): return (1 + (v <= 0).sum()) / (len(v) + 1)


def routers(Dv, S, parts=("C", "D", "CD", "CL", "CF", "L", "RANDOM"), unit="tok"):
    return {p: route(S, p, order(Dv, p), unit) for p in parts}
