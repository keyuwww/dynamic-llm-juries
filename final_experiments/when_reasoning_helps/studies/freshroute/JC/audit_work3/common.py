"""JAUD3 independent recompute of BRIEF45 (JC/PROTOCOL.md). Own loaders, labels, threshold, policies, matching and bootstrap.
Only the frozen upstream verdict frames (tuned gut, r, gold, qcluster, topic_route, meta_class) are taken from
checkroute/analysis/frozen.py and R/analysis/frozen.py, as PROTOCOL section 2 requires. Nothing from JC/code/analyze.py is imported."""
import glob, hashlib, importlib.util, json, os
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
JC = "overturn/freshroute/JC"; B = 2000
PRICE = {"oss20": 0.45, "oss120": 0.84, "q36": 1.335, "nemoS": 1.44, "gpt-5.4-mini": 4.50}
PJEV = 0.042e-6
DCR = ["bff", "financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "rewardbench2"]
MIXED = ["felm", "rmbench"]
CLS = ["REASONING", "HOLISTIC", "MIXED"]


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    os.chdir(ROOT); return m


# ------------------------------------------------------------------ bootstrap (own code, same draw convention as the kit)
class CB:
    def __init__(self, clusters, seed=0):
        cl = np.asarray(clusters).astype(str); self.u, self.ix = np.unique(cl, return_inverse=True); n = len(self.u)
        rng = np.random.default_rng(seed); W = np.zeros((B + 1, n)); W[0] = 1
        for b in range(1, B + 1): W[b] = np.bincount(rng.choice(n, n), minlength=n)
        self.W = W; self.n = n; self.cnt = np.bincount(self.ix, minlength=n).astype(float)

    def sums(self, x):
        return self.W @ np.bincount(self.ix, weights=np.asarray(x, float), minlength=self.n)

    def mean(self, x): return self.sums(x) / self.sums(np.ones(len(self.ix)))
    def ratio(self, num, den): return self.sums(num) / np.maximum(self.sums(den), 1)
    def roww(self): return self.W[:, self.ix]


def ci(v, k=100):
    v = np.asarray(v, float); b = v[1:][np.isfinite(v[1:])]
    return (k * v[0], k * np.percentile(b, 2.5), k * np.percentile(b, 97.5))


def f(t, d=2, sign=True):
    s = lambda x: (f"{x:+.{d}f}" if sign else f"{x:.{d}f}").replace("-", "−")
    return f"{s(t[0])} [{s(t[1])}, {s(t[2])}]"


def contrast(x, q, a, h):
    return CB(q[a], 0).mean(x[a]) - CB(q[h], 1).mean(x[h])


# ------------------------------------------------------------------ Jev answers and labels
def jsonl(p):
    return [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []


def jev(tag=""):
    C = pd.DataFrame(jsonl(f"{JC}/jev/choice{tag}.jsonl")); N = pd.DataFrame(jsonl(f"{JC}/jev/noul{tag}.jsonl"))
    P = pd.DataFrame(list(C.probs))[CLS]
    # label = argmax, ties to REASONING (first in CLS order)
    C["mylabel"] = [CLS[int(np.argmax(r))] for r in P.values]
    for c in CLS: C["p_" + c] = P[c].values
    return C, N


def claude(pattern):
    """first labeller: files sorted, a uid keeps its first valid line (own reader, same rule as frozen read_labels)."""
    seen = {}
    for fn in sorted(glob.glob(pattern)):
        for l in open(fn):
            if not l.strip(): continue
            try: x = json.loads(l)
            except json.JSONDecodeError: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in CLS and x.get("uid") and x["uid"] not in seen: seen[x["uid"]] = lab
    return pd.Series(seen, name="label")


def cut(s, cap=4000, head=1500):
    if s is None or len(s) <= cap: return s, False
    tail = cap - head; return f"{s[:head]}\n\n[... {len(s) - cap:,} characters omitted ...]\n\n{s[-tail:]}", True


def uid_qkey():
    """rebuild uid -> qkey and shown length from the items tables (own code)."""
    out = {}
    for set_, p in (("checkroute", "overturn/checkroute/data/items_all.parquet"), ("fresh", "overturn/freshroute/R/items.parquet")):
        I = pd.read_parquet(p).drop_duplicates("uid")
        t = [cut(q)[0] for q in I.question]
        out[set_] = pd.DataFrame(dict(uid=I.uid.values, qkey=["q" + hashlib.sha256(x.encode()).hexdigest()[:12] for x in t],
                                      nch=[len(x) for x in t], trunc=[cut(q)[1] for q in I.question])).set_index("uid")
    return out


# ------------------------------------------------------------------ frames
def frames():
    FC = _mod("fc", "overturn/checkroute/analysis/frozen.py"); FR = _mod("fr", "overturn/freshroute/R/analysis/frozen.py")
    E = pd.DataFrame(columns=["uid", "label"])
    Tc = FC.frame(E); Tf = FR.frame(E); Tfl = FR.frame(E, rcol="r_low", tokcol="low_tokens")
    UQ = uid_qkey(); C, N = jev()
    lab = C.set_index("qkey").mylabel; pch = N.set_index("qkey").p_check
    cl = {"checkroute": claude("overturn/checkroute/labels/B*.jsonl"), "fresh": claude("overturn/freshroute/R/labels/B*.jsonl")}
    out = {}
    for set_, T, rc, tok, meta, mok in (("checkroute", Tc, "r", Tc.rsn_tokens.fillna(0).values, Tc.topic_route.values, None),
                                         ("fresh", Tf, "r_", Tf.tok.values, (Tf.meta_class == "HOL").values, None),
                                         ("fresh_low", Tfl, "r_", Tfl.tok.values, (Tfl.meta_class == "HOL").values, None)):
        s0 = "fresh" if set_.startswith("fresh") else set_
        S = pd.DataFrame(dict(source=T.source.values, juror=T.juror.values, bench=T.bench.values, uid=T.uid.values,
                              item_key=T.item_key.values, q=T.qcluster.astype(str).values, format=T.format.values,
                              sub=(T.cell.values if s0 == "checkroute" else (T.cell + ":" + T.subset.astype(str)).values)))
        S["tok"] = np.asarray(tok, float); S["A"] = (T[rc].values == T.gold.values).astype(float)
        S["G"] = (T.tuned.values == T.gold.values).astype(float); S["meta"] = np.asarray(meta, float)
        S["qkey"] = S.uid.map(UQ[s0].qkey); S["nch"] = S.uid.map(UQ[s0].nch); S["trunc"] = S.uid.map(UQ[s0].trunc)
        S["jev"] = S.qkey.map(lab); S["jev_missing"] = S.jev.isna(); S["jev"] = S.jev.fillna("REASONING")
        S["p_check"] = S.qkey.map(pch)
        S["claude"] = S.uid.map(cl[s0]); S["claude_missing"] = S.claude.isna(); S["claude"] = S.claude.fillna("REASONING")
        S["x_jev"] = (S.jev == "HOLISTIC").astype(float); S["x_claude"] = (S.claude == "HOLISTIC").astype(float)
        S["cell"] = S.source + "|" + S.juror + "|" + S.bench
        S["pw"] = np.where(S.format == "pairwise", "pairwise", "pointwise")
        out[set_] = S
    # dev rows for the threshold: checkroute cal rows, p_check and tokens only
    R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); R = R[R.in_primary & (R.split == "cal")]
    D = pd.DataFrame(dict(uid=R.uid.values, tok=R.rsn_tokens.fillna(0).values)); D["qkey"] = D.uid.map(UQ["checkroute"].qkey)
    D["p_check"] = D.qkey.map(pch)
    return out, D, C, N, cl, UQ


def thr(D, s, col="p_check"):
    o = D.dropna(subset=[col]).sort_values([col, "qkey"], kind="stable"); c = np.cumsum(o.tok.values) / D.tok.sum()
    return float(o[col].values[np.argmax(c >= s - 1e-12)])


def matched(S, x):
    """RANDOM@X, META-MATCHED@X probabilities and LENGTH@X selection per source x judge x benchmark cell."""
    pr = np.zeros(len(S)); pm = np.zeros(len(S)); pl = np.zeros(len(S))
    for _, ix in S.groupby("cell").indices.items():
        t = S.tok.values[ix]; xx = x[ix]; mm = S.meta.values[ix]; tt = t.sum()
        sx = (t * xx).sum() / tt if tt > 0 else xx.mean(); sm = (t * mm).sum() / tt if tt > 0 else mm.mean()
        pr[ix] = sx
        if sm == 0: pm[ix] = sx
        elif sx <= sm: pm[ix] = mm * sx / sm
        else: pm[ix] = np.where(mm == 1, 1.0, (sx - sm) / (1 - sm))
        sub = S.iloc[ix]; o = np.lexsort((sub[os.environ.get("JAUD3_TIE", "item_key")].values, sub.qkey.values, sub.nch.values))   # within-qkey tie: unspecified by PROTOCOL
        w = t[o] if tt > 0 else np.ones(len(ix)); before = np.concatenate([[0], np.cumsum(w)[:-1]]) / w.sum()
        sel = np.zeros(len(ix)); sel[o] = ((before < sx - 1e-12) & (sx > 0)).astype(float); pl[ix] = sel
    return pr, pm, pl


def policies(S, t30):
    A, G = S.A.values, S.G.values; ev = lambda p: (1 - p) * A + p * G
    noul = np.where(S.p_check.notna(), (S.p_check.fillna(9) <= t30).astype(float), 0.0)
    P = {"ALWAYS-R": (A, 0 * A), "TUNED-GUT": (G, 1 + 0 * A), "JEV-ROUTE": (ev(S.x_jev.values), S.x_jev.values),
         "NOUL-30": (ev(noul), noul), "CLAUDE-ROUTE": (ev(S.x_claude.values), S.x_claude.values), "METADATA": (ev(S.meta.values), S.meta.values)}
    for X, t in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL"), ("CLAUDE-ROUTE", "CLAUDE")):
        pr, pm, pl = matched(S, P[X][1])
        P[f"RANDOM@{t}"] = (ev(pr), pr); P[f"META-MATCHED@{t}"] = (ev(pm), pm); P[f"LENGTH@{t}"] = (ev(pl), pl)
    return P


def kappa(a, b, W):
    a = np.asarray(a); b = np.asarray(b); cats = sorted(set(a) | set(b)); tot = W.sum(1)
    po = (W * (a == b)).sum(1) / tot; pe = sum(((W * (a == c)).sum(1) / tot) * ((W * (b == c)).sum(1) / tot) for c in cats)
    return po, (po - pe) / (1 - pe)


two = lambda s: np.where(np.asarray(s) == "HOLISTIC", "HOLISTIC", "REASONING")
