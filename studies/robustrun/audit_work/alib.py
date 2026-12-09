"""AUD shared helpers. Written from the protocol text (PROTOCOL_A/B, PLAN section 5), not imported from the frozen scripts or the kit.
Bootstrap: question clusters, sorted unique ids, replicate b draws rng.choice(n, n) from default_rng(seed) (the documented scheme,
so intervals can be matched exactly); a second seed is run to show Monte Carlo spread."""
import hashlib, json, math, re
import numpy as np, pandas as pd
from scipy.optimize import minimize

ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
P = f"{ROOT}/overturn/robustrun"
B = 2000


def sha_int(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def cw(clusters, seed=0, Bn=B):
    cl = np.asarray(clusters); u, inv = np.unique(cl, return_inverse=True)
    rng = np.random.default_rng(seed); W = np.zeros((Bn + 1, len(u))); W[0] = 1.0
    for b in range(1, Bn + 1):
        idx = rng.choice(len(u), len(u)); W[b] += np.bincount(idx, minlength=len(u))
    return W[:, inv]


def wmean(x, q, seed=0, w=None):
    x = np.asarray(x, float); W = cw(q, seed)
    if w is not None: W = W * np.asarray(w, float)[None, :]
    return (W * x).sum(1) / np.maximum(W.sum(1), 1e-12)


def summ(v, k=100.0):
    v = np.asarray(v, float); bs = v[1:][np.isfinite(v[1:])]
    if not len(bs) or not np.isfinite(v[0]): return dict(pt=np.nan, lo=np.nan, hi=np.nan, lo90=np.nan, hi90=np.nan, p=np.nan)
    return dict(pt=k * v[0], lo=k * np.percentile(bs, 2.5), hi=k * np.percentile(bs, 97.5), lo90=k * np.percentile(bs, 5),
                hi90=k * np.percentile(bs, 95), p=(1 + (bs <= 0).sum()) / (len(bs) + 1))


def contrast(x, q, a, h, w=None, seeds=(0, 1)):
    x = np.asarray(x, float); q = np.asarray(q); w = np.ones_like(x) if w is None else np.asarray(w, float)
    va = wmean(x[a], q[a], seeds[0], w[a]); vh = wmean(x[h], q[h], seeds[1], w[h]); return va - vh, va, vh


def Sblock(D, col="gain", w=None, seeds=(0, 1)):
    a = (D.klass == "CHECK").values; h = (D.klass == "HOL").values
    if not (a.any() and h.any()): return dict(S=summ([np.nan]), chk=summ([np.nan]), hol=summ([np.nan]), na=int(a.sum()), nh=int(h.sum()))
    s, va, vh = contrast(D[col].values, D.qcluster.values, a, h, w, seeds)
    return dict(S=summ(s), chk=summ(va), hol=summ(vh), na=int(a.sum()), nh=int(h.sum()),
                ia=int(D[a].uid.nunique()), ih=int(D[h].uid.nunique()))


def logit_thr(x, y, C=1.0):
    """Own L2 logistic regression (intercept unpenalised, penalty 0.5 w^2 / C, as sklearn's default). Threshold -a/b if b > 0 else 0."""
    x = np.asarray(x, float); y = np.asarray(y, float); ok = np.isfinite(x); x, y = x[ok], y[ok]
    if len(np.unique(y)) < 2: return 0.0
    def f(t):
        a, b = t; z = a + b * x
        ll = np.sum(np.logaddexp(0, z) - y * z) * C + 0.5 * b * b
        p = 1 / (1 + np.exp(-z)); g = p - y
        return ll, np.array([C * g.sum(), C * (g * x).sum() + b])
    r = minimize(f, np.zeros(2), jac=True, method="L-BFGS-B", options=dict(gtol=1e-10, ftol=1e-14, maxiter=2000))
    a, b = r.x
    return float(-a / b) if b > 0 else 0.0


VPAIR = re.compile(r"VERDICT:\s*\**\s*(A|B)\b")


def gut_margin_m(row):
    """m > 0 leans the shown A. From the sampled token and its logprob, rest of the mass to the other class."""
    t = (row.get("text") or "").strip().strip("*").strip().upper()
    lp = row.get("logprobs")
    if not lp: return np.nan
    l = float(lp[0]); p = min(math.exp(l), 1 - 1e-12); lo = l - math.log1p(-p)
    if t.startswith("A"): return lo
    if t.startswith("B"): return -lo
    return np.nan


def rsn_verdict(row, family):
    if family == "oss":
        txt = row.get("final") or (row.get("text") or "")[-300:]
    else:
        t = row.get("text") or ""
        if "</think>" not in t: return -1
        txt = t.rsplit("</think>", 1)[1]
    m = VPAIR.findall(txt)
    return -1 if not m else (1 if m[-1] == "A" else 0)


def jl(path):
    out = []
    for l in open(path):
        if l.strip():
            try: out.append(json.loads(l))
            except json.JSONDecodeError: pass
    return out


def fmt(d, nd=2):
    return f"{d['pt']:+.{nd}f} [{d['lo']:+.{nd}f}, {d['hi']:+.{nd}f}]"
