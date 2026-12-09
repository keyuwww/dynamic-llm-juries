"""RAUD independent recompute of R/RESULTS.md (BRIEF43 Track R). Own code: does not import frozen.py or kit.py.
Run from interp_oct17: ../.venv/bin/python -W ignore overturn/freshroute/R/audit_work/recompute.py
Writes R/audit_work/recompute.json and prints every number."""
import glob, json, os, sys, hashlib
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

P = "overturn/freshroute/R"; AW = f"{P}/audit_work"
B = 2000
SEED = int(os.environ.get("SEED", 0)); B = int(os.environ.get("BOOT", B))

# ---------------------------------------------------------------- bootstrap (own implementation of the stated procedure)
_WC = {}
def W_of(cl, seed=SEED):
    key = (tuple(cl), seed, B)
    if key in _WC: return _WC[key]
    qs, inv = np.unique(np.asarray(cl), return_inverse=True)
    rng = np.random.default_rng(seed); Wq = np.zeros((B + 1, len(qs))); Wq[0] = 1
    for b in range(1, B + 1):
        idx = rng.choice(len(qs), len(qs)); Wq[b] += np.bincount(idx, minlength=len(qs))
    W = Wq[:, inv]; _WC[key] = W; return W

def ci(v):
    v = np.asarray(v, float); bs = v[1:][np.isfinite(v[1:])]
    return [round(100 * float(v[0]), 2), round(100 * float(np.percentile(bs, 2.5)), 2), round(100 * float(np.percentile(bs, 97.5)), 2)]

def bmean(x, cl, seed=SEED):
    W = W_of(cl, seed); x = np.asarray(x, float); return ci((W * x).sum(1) / np.maximum(W.sum(1), 1e-12))

def bratio(num, den, cl):
    W = W_of(cl); return ci((W * num).sum(1) / np.maximum((W * den).sum(1), 1))

def bcontrast(x, cl, a, h):
    Wa = W_of(cl[a], 0); Wh = W_of(cl[h], 1)
    va = (Wa * x[a]).sum(1) / Wa.sum(1); vh = (Wh * x[h]).sum(1) / Wh.sum(1); return ci(va - vh)

# ---------------------------------------------------------------- labels
def labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            if not l.strip(): continue
            d = json.loads(l); lab = d["label"].strip().upper()
            assert lab in ("REASONING", "HOLISTIC", "MIXED"), (f, d)
            if d["uid"] not in out: out[d["uid"]] = lab
    return out

def build(rcol="r", tcol="rsn_tokens"):
    R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary]
    thr = {}
    for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"]):
        x = s.g.values.astype(float); y = s.gold.values.astype(int); m = np.isfinite(x)
        f = LogisticRegression().fit(x[m, None], y[m]); a, b = f.intercept_[0], f.coef_[0, 0]
        thr[k] = -a / b if b > 0 else 0.0
    T = R[(R.split == "test") & R[rcol].notna()].copy().reset_index(drop=True)
    T["thr"] = [thr.get(k, 0.0) for k in zip(T.source, T.juror, T.bench)]
    T["tg"] = np.where(np.isfinite(T.g), (T.g > T.thr).astype(int), 0)
    T["rv"] = T[rcol].astype(int); T["tok"] = T[tcol].fillna(0.0)
    L = labels(f"{P}/labels/B*.jsonl")
    T["label"] = T.uid.map(L); T["unl"] = T.label.isna(); T["label"] = T.label.fillna("REASONING")
    T["hol"] = (T.label == "HOLISTIC")
    T["claude"] = np.where(T.hol, T.tg, T.rv); T["meta"] = np.where(T.meta_class == "HOL", T.tg, T.rv)
    # matched-savings random, per source x judge x bench
    T["cellk"] = T.source + "|" + T.juror + "|" + T.bench
    p = {}
    for k, s in T.groupby("cellk"):
        p[k] = (s.tok * s.hol).sum() / s.tok.sum() if s.tok.sum() > 0 else s.hol.mean()
    T["p"] = T.cellk.map(p)
    # oracle subset
    T["sk"] = T.source + ":" + T.bench + ":" + T.subset.astype(str)
    o = T.assign(a=(T.rv == T.gold), t=(T.tg == T.gold)).groupby("sk")[["a", "t"]].mean()
    gc = set(o.index[o.t > o.a]); T["orc"] = T.sk.isin(gc); T["oracle"] = np.where(T.orc, T.tg, T.rv)
    for c in ("rv", "tg", "gut01", "claude", "meta", "oracle"): T["ok_" + c] = (T[c] == T.gold).astype(float)
    T["ok_rand"] = (1 - T.p) * T.ok_rv + T.p * T.ok_tg
    return T, thr

def routing(S):
    cl = S.qcluster.values; d = {}
    d["rows"] = len(S); d["items"] = S.item_key.nunique(); d["clusters"] = S.qcluster.nunique()
    for c in ("rv", "tg", "gut01", "claude", "meta", "rand", "oracle"): d["acc_" + c] = bmean(S["ok_" + c], cl)
    for c in ("claude", "meta", "rand", "tg", "oracle"): d[c + "-R"] = bmean(S["ok_" + c] - S.ok_rv, cl)
    d["claude-rand"] = bmean(S.ok_claude - S.ok_rand, cl); d["claude-meta"] = bmean(S.ok_claude - S.ok_meta, cl)
    tok = S.tok.values
    d["sav_claude"] = bratio(tok * S.hol.values, tok, cl); d["sav_meta"] = bratio(tok * (S.meta_class == "HOL").values, tok, cl)
    d["sav_rand"] = bratio(tok * S.p.values, tok, cl); d["sav_oracle"] = bratio(tok * S.orc.values, tok, cl)
    d["calls_claude"] = round(100 * S.hol.mean(), 1); d["calls_meta"] = round(100 * (S.meta_class == "HOL").mean(), 1)
    it = S.drop_duplicates("item_key"); d["share_hol_items"] = round(100 * it.hol.mean(), 1)
    d["share_mixed_items"] = round(100 * (it.label == "MIXED").mean(), 1)
    # s*: uniform random router at CLAUDE accuracy
    W = W_of(cl); wm = lambda x: (W * x).sum(1) / W.sum(1)
    r, c, g = wm(S.ok_rv.values), wm(S.ok_claude.values), wm(S.ok_tg.values); dd = r - g
    s = np.where(dd > 0, np.clip((r - c) / np.where(dd > 0, dd, 1), 0, 1), 1.0); d["s_star"] = ci(s)
    return d

def split(S):
    cl = S.qcluster.values; out = {}
    for k, m in (("HOLISTIC", S.hol.values), ("REASONING", ~S.hol.values), ("MIXED", (S.label == "MIXED").values)):
        G = S[m]
        if not len(G): out[k] = dict(rows=0); continue
        c = G.qcluster.values
        out[k] = dict(rows=len(G), items=G.item_key.nunique(), raw=bmean(G.ok_gut01, c), tuned=bmean(G.ok_tg, c),
                      rsn=bmean(G.ok_rv, c), gain=bmean(G.ok_rv - G.ok_tg, c))
    h = S.hol.values
    if h.any() and (~h).any(): out["contrast"] = bcontrast((S.ok_rv - S.ok_tg).values, cl, ~h, h)
    it = S.drop_duplicates("item_key")
    out["share_hol_items"] = round(100 * it.hol.mean(), 1); out["share_hol_rows"] = round(100 * S.hol.mean(), 1)
    out["share_mixed_items"] = round(100 * (it.label == "MIXED").mean(), 1)
    return out

def equal_w(T, a, b):
    pts, dr = [], []
    for _, G in T.groupby("bench"):
        x = (G[a] - G[b]).values; W = W_of(G.qcluster.values); pts.append(x.mean()); dr.append((W * x).sum(1) / W.sum(1))
    v = np.mean(dr, 0); v[0] = np.mean(pts); return ci(v)

def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); po = (a == b).mean(); cats = set(a) | set(b)
    pe = sum((a == c).mean() * (b == c).mean() for c in cats); return round(po, 4), round((po - pe) / (1 - pe), 4)

if __name__ == "__main__":
    T, thr = build(); res = {}
    res["n_rows"] = len(T); res["unlabelled_rows"] = int(T.unl.sum()); res["items"] = T.item_key.nunique()
    res["clusters"] = T.qcluster.nunique(); res["units"] = T.uid.nunique()
    res["rows_by_bench"] = T.bench.value_counts().to_dict(); res["rows_by_juror"] = T.juror.value_counts().to_dict()
    res["tok_mean_by_juror"] = T.groupby("juror").tok.mean().round(0).to_dict()
    res["c1c3_shared_units"] = len(set(T[T.source == "C1"].uid) & set(T[T.source == "C3"].uid))
    res["pooled_split"] = split(T)
    res["routing"] = {"pooled": routing(T), "mixed_type": routing(T[T.bench.isin(["felm", "rmbench"])])}
    for s, G in T.groupby("source"): res["routing"]["source:" + s] = routing(G)
    for b, G in T.groupby("bench"): res["routing"]["bench:" + b] = routing(G); res["split_bench:" + b] = split(G)
    for j, G in T.groupby("juror"): res["routing"]["juror:" + j] = routing(G); res["split_juror:" + j] = split(G)
    U = pd.read_parquet(f"{P}/build/units.parquet"); tr = set(U[U.q_trunc | U.a_trunc].uid)
    res["sens_notrunc"] = routing(T[~T.uid.isin(tr)])
    TL, _ = build("r_low", "low_tokens"); res["sens_low"] = routing(TL)
    res["sens_eq"] = {k: equal_w(T, "ok_claude", "ok_" + b) for k, b in (("claude-R", "rv"), ("claude-rand", "rand"), ("claude-meta", "meta"))}
    # reliability
    L1 = labels(f"{P}/labels/B*.jsonl"); LQ = labels(f"{P}/labels/QA.jsonl")
    sh = [u for u in LQ if u in L1]; a = np.array([L1[u] for u in sh]); q = np.array([LQ[u] for u in sh])
    two = lambda z: np.where(z == "HOLISTIC", "H", "R")
    res["rel"] = dict(n=len(sh), two=kappa(two(a), two(q)), three=kappa(a, q),
                      confusion=pd.crosstab(pd.Series(a, name="first"), pd.Series(q, name="qa")).to_dict("index"))
    # coverage
    allu = [json.loads(l)["uid"] for f in sorted(glob.glob(f"{P}/batches/B*.jsonl")) for l in open(f)]
    labl = [json.loads(l)["uid"] for f in sorted(glob.glob(f"{P}/labels/B*.jsonl")) for l in open(f) if l.strip()]
    res["coverage"] = dict(batch_units=len(allu), unique_batch=len(set(allu)), label_lines=len(labl), unique_labels=len(set(labl)),
                           missing=len(set(allu) - set(labl)), extra=len(set(labl) - set(allu)))
    # exploratory: share of CLAUDE's saved tokens on SciArena
    sv = T.tok * T.hol; svm = T.tok * (T.meta_class == "HOL")
    res["sci_share_saved"] = dict(claude=round(100 * sv[T.bench == "sciarena"].sum() / sv.sum(), 1),
                                  meta=round(100 * svm[T.bench == "sciarena"].sum() / svm.sum(), 1))
    json.dump(res, open(f"{AW}/recompute{'' if SEED == 0 and B == 2000 else f'_s{SEED}_b{B}'}.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=None, default=str)[:200])
