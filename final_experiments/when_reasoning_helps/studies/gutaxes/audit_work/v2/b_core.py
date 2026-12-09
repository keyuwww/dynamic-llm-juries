"""SAUD v2: independent Stage B frame from B/raw and B/data/items.jsonl. Does not import B/code, the kit or checkroute.
Rows: juror x item x arm. Arms: 0 (G0,R0), 1 (G1,R1), pl (Gpl,Rpl), 0d (G0d,R0d), 1d (G1d,R1d).
Run from interp_oct17/ with ../.venv/bin/python -W ignore."""
import json, os, hashlib
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

GX = "overturn/gutaxes"; RAW = f"{GX}/B/raw"; W = f"{GX}/audit_work/v2"
JURORS = ["oss20", "oss120", "q36"]
ARMS = {"0": ("G0", "R0"), "1": ("G1", "R1"), "pl": ("Gpl", "Rpl"), "0d": ("G0d", "R0d"), "1d": ("G1d", "R1d")}
SEED, NB = 20261125, 2000


def H(s): return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def items():
    return [json.loads(l) for l in open(f"{GX}/B/data/items.jsonl")]


def rows(p):
    out = []
    if os.path.exists(p):
        for l in open(p):
            l = l.strip()
            if l:
                try: out.append(json.loads(l))
                except json.JSONDecodeError: pass
    return out


def shown(x, arm):
    return None if arm in ("0", "0d") else x["pl_ref"] if arm == "pl" else x["ref"]


def key_parts(x, ref):
    return json.dumps([x["format"], x.get("conv"), x.get("question"), x.get("response_a"), x.get("response_b"), x.get("instr"), ref])


def build(stats=None):
    IT = items(); out = []; stats = {} if stats is None else stats
    for j in JURORS:
        for arm, (gc, rc) in ARMS.items():
            G = {r["item_id"]: r for r in rows(f"{RAW}/{j}__{gc}.jsonl")}
            Rr = {r["item_id"]: r for r in rows(f"{RAW}/{j}__{rc}.jsonl")}
            Fm = {r["src_key"]: r.get("margin") for r in rows(f"{RAW}/{j}__{rc}_forced.jsonl") if r.get("src_key")}
            # alias: identical shown prompt parts share one stored row
            grp = {}
            for x in IT: grp.setdefault(key_parts(x, shown(x, arm)), []).append(x["id"])
            alias = {}
            for ids in grp.values():
                if len(ids) > 1:
                    for i in ids: alias[i] = ids
            def get(d, i, sw=False):
                k = i + ("-sw" if sw else "")
                if k in d: return d[k], False
                for o in alias.get(i, []):
                    if o + ("-sw" if sw else "") in d: return d[o + ("-sw" if sw else "")], True
                return None, False
            for x in IT:
                i = x["id"]; g, ga = get(G, i); r, ra = get(Rr, i)
                if g is None and r is None: continue
                stats[f"alias_{gc}"] = stats.get(f"alias_{gc}", 0) + int(ga); stats[f"alias_{rc}"] = stats.get(f"alias_{rc}", 0) + int(ra)
                d = dict(juror=j, arm=arm, item_id=i, qid=x["qid"], qc=x["qcluster"], subset=x["subset"], bench=x["bench"],
                         fmt=x["format"], gold=int(x["label"]), split=x["split"], bsplit=x["bsplit"], chk=x["chk"], dup=x["dup"],
                         pl_third=x["pl_third"], pl_same=x["pl_same"], uid=x["uid"], has_g=g is not None, has_r=r is not None)
                mg = None if g is None else g.get("margin")
                d["m"] = np.nan if mg is None else -float(mg)
                d["gv"] = None if g is None else g.get("v")
                d["g_paid"] = None if g is None else g.get("paid"); d["g_seed"] = None if g is None else g["params"].get("seed")
                d["g_T"] = None if g is None else g["params"].get("temperature")
                if r is not None:
                    v = r["v"]; fm = Fm.get(r.get("key"))
                    d["rv"] = v; d["r01"] = v if v in (0, 1) else (int(fm < 0) if fm is not None and np.isfinite(fm) else 0)
                    d["unp"] = int(v not in (0, 1)); d["lstop"] = int("length" in str(r.get("finish"))); d["n_out"] = r.get("n_out")
                    d["r_paid"] = r.get("paid"); d["r_seed"] = r["params"].get("seed"); d["r_T"] = r["params"].get("temperature")
                    d["r_maxt"] = r["params"].get("max_tokens"); d["r_text"] = r.get("text", "")
                out.append(d)
    D = pd.DataFrame(out)
    return D


def thresholds(D):
    thr = {}
    C = D[(D.bsplit == "cal") & D.has_g & D.arm.isin(["0", "1"])]
    for k, s in C.groupby(["juror", "subset", "arm"]):
        x = s.m.values.astype(float); y = s.gold.values.astype(int); ok = np.isfinite(x); x, y = x[ok], y[ok]
        if len(set(y)) < 2: thr[k] = 0.0; continue
        f = LogisticRegression().fit(x[:, None], y); a, b = f.intercept_[0], f.coef_[0, 0]
        thr[k] = float(-a / b) if b > 0 else 0.0
    return thr


def score(D):
    thr = thresholds(D); TA = {"0": "0", "0d": "0", "1": "1", "pl": "1", "1d": "1"}
    D = D.copy(); t = np.array([thr.get((j, s, TA[a]), 0.0) for j, s, a in zip(D.juror, D.subset, D.arm)])
    m = D.m.values.astype(float)
    D["tuned"] = np.where(np.isfinite(m), (m > t).astype(int), 0)
    D["g01"] = np.where(np.isfinite(m), (m > 0).astype(int), -1)
    D["okg"] = (D.tuned == D.gold).astype(float); D["okraw"] = (D.g01 == D.gold).astype(float)
    D["okr"] = np.where(D.has_r, (D.r01 == D.gold).astype(float), np.nan)
    return D, thr


def wide(D):
    keys = ["juror", "item_id", "qid", "qc", "subset", "bench", "fmt", "gold", "split", "bsplit", "chk", "dup", "pl_third", "pl_same", "uid"]
    Wd = None
    for a, G in D.groupby("arm"):
        X = G.set_index(keys)[["okg", "okraw", "okr", "tuned", "g01", "r01", "n_out", "m", "has_g", "has_r", "unp", "lstop"]]
        X.columns = [f"{c}_{a}" for c in X.columns]; Wd = X if Wd is None else Wd.join(X, how="outer")
    Wd = Wd.reset_index(); Wd["family"] = np.where(Wd.juror == "q36", "qwen", "gptoss"); return Wd


_wcache = {}
def weights(q, seed=SEED, B=NB):
    """(B+1, n) row weights; row 0 = 1. Clusters drawn with replacement by my own generator (Generator.integers)."""
    k = (tuple(q), seed)
    if k in _wcache: return _wcache[k]
    u, inv = np.unique(np.asarray(q), return_inverse=True); rng = np.random.default_rng(seed)
    Wq = np.ones((B + 1, len(u)))
    for b in range(1, B + 1): Wq[b] = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
    Wt = Wq[:, inv]; _wcache.clear(); _wcache[k] = Wt; return Wt


def bmean(x, q, seed=SEED):
    x = np.asarray(x, float); Wt = weights(q, seed); v = (Wt * x).sum(1) / Wt.sum(1)
    return [round(100 * v[0], 2), round(100 * np.percentile(v[1:], 2.5), 2), round(100 * np.percentile(v[1:], 97.5), 2)]


def core_mask(Wd, gut="okg"):
    return Wd[[f"{gut}_0", "okr_0", f"{gut}_1", "okr_1"]].notna().all(1) & Wd.has_g_0.eq(True) & Wd.has_g_1.eq(True) & \
        Wd.has_r_0.eq(True) & Wd.has_r_1.eq(True)


def core(Wd, gut="okg"):
    X = Wd[core_mask(Wd, gut)]
    if len(X) == 0: return dict(n=0)
    q = X.qc.values; g0, r0, g1, r1 = (X[c].values.astype(float) for c in (f"{gut}_0", "okr_0", f"{gut}_1", "okr_1"))
    return dict(n=len(X), nq=int(X.qc.nunique()), G0=round(100 * g0.mean(), 2), R0=round(100 * r0.mean(), 2), G1=round(100 * g1.mean(), 2),
                R1=round(100 * r1.mean(), 2), gain0=bmean(r0 - g0, q), gain1=bmean(r1 - g1, q), A=bmean((r0 - g0) - (r1 - g1), q),
                G1_R1=bmean(g1 - r1, q))
