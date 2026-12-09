"""BRIEF45 JBUILD: frozen analysis of Jev as the question classifier (JC/PROTOCOL.md sections 2 to 4). Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/freshroute/JC/code/analyze.py --mock        # mock Jev output (JC/jev/*_mock.jsonl) -> JC/out_mock/
    ../.venv/bin/python -W ignore overturn/freshroute/JC/code/analyze.py --selftest    # self-tests 1 to 10 -> JC/code/selftest.txt
    ../.venv/bin/python -W ignore overturn/freshroute/JC/code/analyze.py               # real Jev output (JC/jev/*.jsonl) -> JC/out/
The tuned gut, r, gold, qcluster, TOPIC and meta_class come from the frozen frames (checkroute/analysis/frozen.py, R/analysis/frozen.py,
sha256 checked against their FREEZE files). Jev's labels enter those frames as the uid-to-label table. Kit bootstrap draws (B = 2,000,
seed 0) are computed on question-cluster sums, which gives K.boot / K.ratio / K.contrast exactly (self-test 1 checks against them).
Outputs: routing.csv, dollars.csv, agreement.csv, agreement.json, mechanism.csv, curve.csv, figs/curve.png, stability.json,
handcheck_blind.csv, handcheck_key.csv, handcheck.csv (once JC/data/handcheck_reader.csv exists), cost.json, exposure.json,
para_flips.csv, sens.csv, explore.csv, summary.json."""
import hashlib, importlib.util, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
JC = "overturn/freshroute/JC"; B = 2000; SEED = 0
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731


def _load(name, path, freeze, key):
    want = json.load(open(freeze))["sha256"][key]; got = sha(path)
    assert got == want, f"{path} sha256 {got} != frozen {want}"
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    os.chdir(ROOT); return m


FC = _load("frozen_cr", "overturn/checkroute/analysis/frozen.py", "overturn/checkroute/data/FREEZE.json", "analysis/frozen.py")
FR = _load("frozen_fr", "overturn/freshroute/R/analysis/frozen.py", "overturn/freshroute/R/FREEZE.json", "overturn/freshroute/R/analysis/frozen.py")
K = FC.K; M = K.M
assert sha("overturn/sweep/kit/kit.py") == "e7876b71e7752ce9d73ebfe34eb5ff1a6e12850556c721e92399a671b27339fd"

PRICE_OUT = {"oss20": 0.45, "oss120": 0.84, "q36": 1.335, "nemoS": 1.44, "gpt-5.4-mini": 4.50}   # USD per 1M output tokens
PRICE_JEV = 0.042 / 1e6
MODEL = "jev-1.13.0"   # protocol pin; --model <served string> only for a logged deviation (e.g. the OpenRouter route)
DCR = ["bff", "financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "rewardbench2"]
MIXED_TYPE = ["felm", "rmbench"]
CURVE = [10, 20, 30, 40, 50, 60, 70, 80, 90]
CLASSES = ("REASONING", "HOLISTIC", "MIXED")
pt = lambda t, k=100: [round(k * v, 2) if np.isfinite(v) else None for v in t]  # noqa: E731
two = lambda s: np.where(np.asarray(s) == "HOLISTIC", "HOLISTIC", "REASONING")  # noqa: E731


# ============================================================================================== bootstrap on cluster sums
class Boot:
    """Question-cluster bootstrap with the kit's draws: M.cluster_weights on the sorted unique clusters gives the same (B+1, n_q)
    counts K.boot uses, so W @ (cluster sums) equals (W_rows * x).sum(1)."""
    def __init__(self, q, seed=SEED):
        self.qs, self.col = np.unique(np.asarray(q).astype(str), return_inverse=True)
        self.W = M.cluster_weights(self.qs, B, seed); self.nq = len(self.qs)
        self.den = self.W @ np.bincount(self.col, minlength=self.nq).astype(float)

    def csum(self, X):
        X = np.asarray(X, float); X = X[:, None] if X.ndim == 1 else X
        Z = np.zeros((self.nq, X.shape[1])); np.add.at(Z, self.col, X); return Z

    def mean(self, X):
        return (self.W @ self.csum(X)) / np.maximum(self.den, 1e-12)[:, None]

    def ratio(self, num, den):
        return ((self.W @ self.csum(num))[:, 0]) / np.maximum((self.W @ self.csum(den))[:, 0], 1)


def ci(v): return pt(M.ci(v))
def ci_raw(v): return [round(x, 4) if np.isfinite(x) else None for x in M.ci(v)]


def contrast_draws(x, q, a, h):
    """K.contrast: mean(x | a) - mean(x | h), clusters resampled within each group (seeds 0 and 1)."""
    va = Boot(q[a], 0).mean(x[a])[:, 0]; vb = Boot(q[h], 1).mean(x[h])[:, 0]; return va - vb


def auroc_draws(score, y, q):
    """AUROC of score for y = 1 (ties count half), under the cluster bootstrap. Exact weighted Mann-Whitney on unique scores."""
    score = np.asarray(score, float); y = np.asarray(y, int); bt = Boot(q)
    us, g = np.unique(score, return_inverse=True)
    from scipy import sparse
    C = lambda m: sparse.csr_matrix((np.ones(m.sum()), (bt.col[m], g[m])), shape=(bt.nq, len(us)))  # noqa: E731
    Pm = np.asarray((C(y == 1).T @ bt.W.T).T)
    Nm = np.asarray((C(y == 0).T @ bt.W.T).T)
    before = np.cumsum(Nm, 1) - Nm
    num = (Pm * (before + 0.5 * Nm)).sum(1); den = Pm.sum(1) * Nm.sum(1)
    return num / np.where(den > 0, den, np.nan)


def kappa_w(a, b, w):
    """Cohen's kappa and agreement under row weights w (B+1, n)."""
    cats = sorted(set(a) | set(b)); W = np.atleast_2d(w); tot = W.sum(1)
    po = (W * (a == b)).sum(1) / tot
    pe = sum(((W * (a == c)).sum(1) / tot) * ((W * (b == c)).sum(1) / tot) for c in cats)
    return po, (po - pe) / np.where(pe < 1, 1 - pe, np.nan)


def verdict(c, lo_bar=None):
    if lo_bar is not None: return "holds" if c[1] >= lo_bar else ("fails" if c[2] < lo_bar else "unresolved")
    return "beats" if c[1] > 0 else ("worse" if c[2] < 0 else "unresolved")


# ============================================================================================== inputs
def read_jsonl(p):
    if not os.path.exists(p): return pd.DataFrame()
    rows = [json.loads(l) for l in open(p) if l.strip()]
    return pd.DataFrame(rows).drop_duplicates("qkey", keep="first") if rows else pd.DataFrame()


def load_jev(mock, tag=""):
    """Choice and Noul answers per qkey from JC/jev/{choice,noul}{tag}[_mock].jsonl. Real mode refuses mock lines and checks the pin."""
    m = "_mock" if mock else ""
    C = read_jsonl(f"{JC}/jev/choice{tag}{m}.jsonl"); N = read_jsonl(f"{JC}/jev/noul{tag}{m}.jsonl")
    for D in (C, N):
        if len(D) and not mock:
            bad = D[D.jev_model != MODEL]
            assert not len(bad), f"{len(bad)} answers report a model other than {MODEL}: {sorted(set(bad.jev_model))}"
    if len(C):
        P = pd.DataFrame(list(C.probs)); C = pd.concat([C.drop(columns="probs").reset_index(drop=True), P.add_prefix("p_")], axis=1)
    return C, N


def qmap():
    return pd.read_parquet(f"{JC}/data/qmap.parquet")


def uid_tables(Q, C, N, set_):
    """uid -> Jev label and uid -> p_check for one set (every item with a shown text takes that text's answers)."""
    U = Q[Q.set == set_].drop_duplicates("uid")[["uid", "qkey"]]
    L = U.merge(C[["qkey", "label"]], on="qkey", how="inner")[["uid", "label"]] if len(C) else pd.DataFrame(columns=["uid", "label"])
    P = U.merge(N[["qkey", "p_check"]], on="qkey", how="inner")[["uid", "p_check"]] if len(N) else pd.DataFrame(columns=["uid", "p_check"])
    return L, P


# ============================================================================================== frames and policies
def base(set_, Lj, Lc, Pj, variant=None):
    """Test rows of one set: frozen verdicts, Claude's routing and Jev's routing (both via the frozen frame), p_check, length."""
    Q = qmap(); Qs = Q[Q.set == set_].drop_duplicates("uid").set_index("uid")
    if set_ == "checkroute":
        Tc, Tj = FC.frame(Lc), FC.frame(Lj)
        tok = Tc.rsn_tokens.fillna(0).astype(float).values; meta_ok, meta_skip = Tc.ok_TOPIC, Tc.skip_topic
        rcell = (Tc.source + "|" + Tc.juror + "|" + Tc.bench).values; sub = Tc.cell.values
    else:
        kw = dict(rcol="r_low", tokcol="low_tokens") if variant == "low" else {}
        Tc, Tj = FR.frame(Lc, **kw), FR.frame(Lj, **kw)
        tok = Tc.tok.values; meta_ok, meta_skip = Tc.ok_METADATA, Tc.skip_meta; rcell = Tc.rcell.values; sub = Tc.scell.values
    assert len(Tc) == len(Tj) and (Tc.item_key.values == Tj.item_key.values).all() and (Tc.juror.values == Tj.juror.values).all()
    S = pd.DataFrame(dict(set=set_, source=Tc.source.values, juror=Tc.juror.values, bench=Tc.bench.values, sub=sub, rcell=rcell,
                          uid=Tc.uid.values, item_key=Tc.item_key.values, qcluster=Tc.qcluster.values.astype(str), format=Tc.format.values,
                          tok=tok, ok_A=Tc["ok_ALWAYS-R"].values, ok_G=Tc["ok_TUNED-GUT"].values, ok_ORACLE=Tc["ok_ORACLE-SUBSET"].values,
                          ok_META=meta_ok.values, skip_meta=meta_skip.values.astype(float),
                          ok_CLAUDE=Tc["ok_CLAUDE-ROUTE"].values, skip_claude=Tc.skip_claude.values, claude_label=Tc.label.values,
                          claude_unl=Tc.unlabelled.values, ok_JEV=Tj["ok_CLAUDE-ROUTE"].values, skip_jev=Tj.skip_claude.values,
                          jev_label=Tj.label.values, jev_unl=Tj.unlabelled.values))
    if set_ == "fresh": S["ok_RANDOM_frozen_claude"] = Tc.ok_RANDOM.values
    S["qkey"] = S.uid.map(Qs.qkey).values; S["n_chars"] = S.uid.map(Qs.n_chars).values; S["q_trunc"] = S.uid.map(Qs.q_trunc).values
    assert S.qkey.notna().all()
    S["p_check"] = S.uid.map(Pj.set_index("uid").p_check) if len(Pj) else np.nan
    return S


def dev_rows(Pj):
    R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); R = R[R.in_primary & (R.split == "cal")]
    Q = qmap(); Qs = Q[Q.set == "checkroute"].drop_duplicates("uid").set_index("uid")
    D = pd.DataFrame(dict(uid=R.uid.values, tok=R.rsn_tokens.fillna(0).astype(float).values)); D["qkey"] = D.uid.map(Qs.qkey)
    D["p_check"] = D.uid.map(Pj.set_index("uid").p_check) if len(Pj) else np.nan
    return D


def threshold(D, s, col="p_check"):
    """t_s: sort rows by score ascending (ties by qkey); the score of the first row at which the cumulative share of all rows'
    reasoning tokens reaches s. Rows with no score never go to the gut but stay in the denominator."""
    o = D[D[col].notna()].sort_values([col, "qkey"], kind="mergesort"); cs = o.tok.cumsum().values / D.tok.sum()
    hit = np.nonzero(cs >= s - 1e-12)[0]
    return float(o[col].values[hit[0]]) if len(hit) else float(o[col].max()) if len(o) else -np.inf


def match(S, x):
    """Per rcell, from policy X's skip vector x (fixed on the full test set): RANDOM@X probability, META-MATCHED@X probability and
    LENGTH@X selection (shortest shown question first, ties by qkey, until the cell's token share first reaches X's)."""
    n = len(S); pr, pm, pl = np.zeros(n), np.zeros(n), np.zeros(n)
    tok = S.tok.values; meta = S.skip_meta.values; nch = S.n_chars.values; qk = S.qkey.values; uid = S.uid.values
    for _, idx in S.groupby("rcell", sort=True).indices.items():
        t, xx, mm = tok[idx], x[idx], meta[idx]; tt = t.sum()
        sx, sm = ((t * xx).sum() / tt, (t * mm).sum() / tt) if tt > 0 else (xx.mean(), mm.mean())
        pr[idx] = sx
        if sm == 0: pm[idx] = sx
        elif sx <= sm: pm[idx] = mm * sx / sm
        else: pm[idx] = np.where(mm == 1, 1.0, (sx - sm) / (1 - sm))
        o = np.lexsort((uid[idx], qk[idx], nch[idx])); w = t[o] if tt > 0 else np.ones(len(idx))
        cs = np.cumsum(w) / w.sum(); before = np.concatenate([[0.0], cs[:-1]])
        sel = (before < sx - 1e-12) & (sx > 0); out = np.zeros(len(idx)); out[o] = sel; pl[idx] = out
    return pr, pm, pl


def policies(S, t30, extra=None):
    """Every policy's per-row expected accuracy and expected skip (reasoning replaced by the gut). Matching fixed on S."""
    A, G = S.ok_A.values, S.ok_G.values; ev = lambda p: (1 - p) * A + p * G  # noqa: E731
    pc = S.p_check.values; noul = np.where(np.isfinite(pc), (pc <= t30).astype(float), 0.0)
    P = {"ALWAYS-R": (A, np.zeros(len(S))), "TUNED-GUT": (G, np.ones(len(S))), "JEV-ROUTE": (S.ok_JEV.values, S.skip_jev.values),
         "NOUL-30": (ev(noul), noul), "CLAUDE-ROUTE": (S.ok_CLAUDE.values, S.skip_claude.values),
         "METADATA": (S.ok_META.values, S.skip_meta.values), "ORACLE-SUBSET": (S.ok_ORACLE.values, np.full(len(S), np.nan))}
    for X, tag in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL"), ("CLAUDE-ROUTE", "CLAUDE")):
        pr, pm, pl = match(S, P[X][1])
        P[f"RANDOM@{tag}"] = (ev(pr), pr); P[f"META-MATCHED@{tag}"] = (ev(pm), pm); P[f"LENGTH@{tag}"] = (ev(pl), pl)
    for k, v in (extra or {}).items(): P[k] = (ev(v), v)
    return P


# ============================================================================================== tables
CONTRASTS = [("{X}", "ALWAYS-R"), ("{X}", "RANDOM@{t}"), ("{X}", "CLAUDE-ROUTE"), ("{X}", "METADATA"), ("{X}", "META-MATCHED@{t}"),
             ("{X}", "LENGTH@{t}")]


def routing_row(S, P, m, name):
    """One group of rows (mask m): accuracy of every policy, the contrasts, tokens and calls saved."""
    Sm = S[m]; bt = Boot(Sm.qcluster.values); names = list(P)
    D = bt.mean(np.column_stack([P[k][0][m] for k in names])); ix = {k: i for i, k in enumerate(names)}
    r = dict(group=name, n_rows=int(m.sum()), n_items=Sm.item_key.nunique(), n_q=bt.nq)
    for k in names: r[f"acc_{k}"] = ci(D[:, ix[k]])
    for X, t in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL"), ("CLAUDE-ROUTE", "CLAUDE")):
        for a, b in CONTRASTS:
            a_, b_ = a.format(X=X), b.format(t=t)
            if a_ == b_: continue
            r[f"{a_}_minus_{b_}"] = ci(D[:, ix[a_]] - D[:, ix[b_]])
        r[f"LENGTH@{t}_minus_ALWAYS-R"] = ci(D[:, ix[f"LENGTH@{t}"]] - D[:, ix["ALWAYS-R"]])
        r[f"META-MATCHED@{t}_minus_RANDOM@{t}"] = ci(D[:, ix[f"META-MATCHED@{t}"]] - D[:, ix[f"RANDOM@{t}"]])
    r["TUNED-GUT_minus_ALWAYS-R"] = ci(D[:, ix["TUNED-GUT"]] - D[:, ix["ALWAYS-R"]])
    tok = Sm.tok.values
    for k in names:
        if k == "ORACLE-SUBSET": continue
        r[f"tokens_saved_{k}"] = ci(bt.ratio(tok * P[k][1][m], tok)); r[f"calls_saved_{k}"] = round(100 * float(np.mean(P[k][1][m])), 2)
    r["unclassified_rows_jev"] = int(Sm.jev_unl.sum()); r["no_p_check_rows"] = int(Sm.p_check.isna().sum())
    return r


def groups(S):
    g = [("pooled", np.ones(len(S), bool))]
    if S.set.iloc[0] == "checkroute":
        g += [("D-cr (9 metadata-split benchmarks)", S.bench.isin(DCR).values), ("D-cr without bff", S.bench.isin([b for b in DCR if b != "bff"]).values),
              ("without bff (seen by Jev's maker)", (S.bench != "bff").values)]
    else:
        g += [("mixed_type (felm, rmbench)", S.bench.isin(MIXED_TYPE).values)]
        g += [(f"source:{s}", (S.source == s).values) for s in sorted(S.source.unique())]
    g += [(f"bench:{b}" + (" (seen by Jev's maker)" if b == "bff" else ""), (S.bench == b).values) for b in sorted(S.bench.unique())]
    g += [(f"juror:{j}", (S.juror == j).values) for j in sorted(S.juror.unique())]
    g += [(f"format:{'pairwise' if f == 'pairwise' else 'pointwise'}", (S.format == f).values) for f in sorted(S.format.unique())]
    return g


def routing_table(S, P):
    return pd.DataFrame([dict(set=S.set.iloc[0], **routing_row(S, P, m, n)) for n, m in groups(S)])


def bars(rt, set_):
    g = rt.set_index("group"); p = g.loc["pooled"]; out = {}
    for X, t in (("JEV-ROUTE", "JEV"), ("NOUL-30", "NOUL")):
        A = p[f"{X}_minus_ALWAYS-R"]; Bv = p[f"{X}_minus_RANDOM@{t}"]; tok = p[f"tokens_saved_{X}"]
        o = dict(A=verdict(A, -1.0), A_ci=A, B=verdict(Bv), B_ci=Bv, tokens_saved=tok, C_saves_30pct=bool(tok[0] >= 30.0),
                 routing_works=bool(verdict(A, -1.0) == "holds" and verdict(Bv) == "beats"),
                 LENGTH=verdict(p[f"{X}_minus_LENGTH@{t}"]), LENGTH_ci=p[f"{X}_minus_LENGTH@{t}"],
                 minus_CLAUDE=p[f"{X}_minus_CLAUDE-ROUTE"], minus_METADATA=p[f"{X}_minus_METADATA"])
        if set_ == "fresh":
            d = g.loc["mixed_type (felm, rmbench)"]
            o.update(D=verdict(d[f"{X}_minus_META-MATCHED@{t}"]), D_ci=d[f"{X}_minus_META-MATCHED@{t}"], D_raw_minus_METADATA=d[f"{X}_minus_METADATA"],
                     D_n_rows=int(d.n_rows))
        else:
            for key, grp in (("D_cr", "D-cr (9 metadata-split benchmarks)"), ("D_cr_without_bff", "D-cr without bff")):
                d = g.loc[grp]; c = d[f"{X}_minus_META-MATCHED@{t}"]; v = verdict(c)
                if v == "unresolved" and c[1] >= -0.5 and c[2] <= 0.5: v = "bounded null"
                o.update({key: v, f"{key}_ci": c, f"{key}_n_rows": int(d.n_rows)})
            nb = g.loc["without bff (seen by Jev's maker)"]
            o.update(without_bff_A_ci=nb[f"{X}_minus_ALWAYS-R"], without_bff_B_ci=nb[f"{X}_minus_RANDOM@{t}"])
        # E: Jev replaces Claude
        dc = p[f"{X}_minus_CLAUDE-ROUTE"]; gap = abs(tok[0] - p["tokens_saved_CLAUDE-ROUTE"][0])
        o.update(E=bool(verdict(Bv) == "beats" and dc[1] >= -0.15 and gap <= 3.0), E_minus_CLAUDE=dc, E_token_gap_points=round(gap, 2),
                 E_descriptive_margin_0_5=bool(verdict(Bv) == "beats" and dc[1] >= -0.5 and gap <= 3.0))
        out[X] = o
    out["CLAUDE-ROUTE (positive control)"] = dict(minus_ALWAYS=p["CLAUDE-ROUTE_minus_ALWAYS-R"], minus_RANDOM=p["CLAUDE-ROUTE_minus_RANDOM@CLAUDE"],
                                                  tokens_saved=p["tokens_saved_CLAUDE-ROUTE"])
    return out


def dollars(S, P, cost_in):
    """Reasoning dollars saved (output price x rsn_tokens of rows routed to the gut), Jev's cost once per test row, net."""
    price = S.juror.map(PRICE_OUT).values / 1e6; assert np.isfinite(price).all(), sorted(S.juror.unique())
    always = price * S.tok.values; rows = []
    jc = {k: S.qkey.map(v).astype(float).fillna(np.nanmean(v.values) if len(v) else 0.0).values * PRICE_JEV for k, v in cost_in.items()}
    for gname, m in [("pooled", np.ones(len(S), bool))] + [(f"juror:{j}", (S.juror == j).values) for j in sorted(S.juror.unique())]:
        bt = Boot(S.qcluster.values[m]); n = int(m.sum())
        for pol, clf in (("JEV-ROUTE", "choice"), ("NOUL-30", "noul"), ("CLAUDE-ROUTE", None), ("METADATA", None)):
            gross = always[m] * P[pol][1][m]; cost = jc[clf][m] if clf else np.zeros(n); net = gross - cost
            D = bt.mean(np.column_stack([gross, cost, net, always[m]])) * n   # totals under each draw
            rows.append(dict(set=S.set.iloc[0], group=gname, policy=pol, n_rows=n,
                             always_usd=round(float(always[m].sum()), 4), gross_saved_usd=ci_raw(D[:, 0]), jev_cost_usd=ci_raw(D[:, 1]),
                             net_saved_usd=ci_raw(D[:, 2]), net_share_of_always_pct=ci(D[:, 2] / D[:, 3]),
                             gross_per_1k_rows_usd=ci_raw(D[:, 0] / n * 1000), net_per_1k_rows_usd=ci_raw(D[:, 2] / n * 1000),
                             breakeven_labeller_usd_per_1k_items=ci_raw(D[:, 0] / n * 1000),
                             labeller_cost_note="measured Jev input tokens" if clf else ("never measured" if pol == "CLAUDE-ROUTE" else "none")))
    return rows


def agreement(set_, Lj, Lc, Pj, qa_path, units_path):
    """On Claude's units: Jev vs Claude 1 (two-way and three-way, kappa with a cluster interval, confusion), by format; QA triad; AUROC."""
    Q = qmap(); Qs = Q[Q.set == set_].drop_duplicates("uid").set_index("uid")
    U = pd.read_parquet(units_path).set_index("uid")
    J = Lc[["uid", "label"]].rename(columns=dict(label="claude")).merge(Lj[["uid", "label"]].rename(columns=dict(label="jev")), on="uid", how="left")
    J = J[J.uid.isin(Qs.index)].copy(); J["jev_missing"] = J.jev.isna(); J["jev"] = J.jev.fillna("REASONING")
    J["q"] = J.uid.map(Qs.qcluster).astype(str); J["fmt"] = np.where(J.uid.map(U.pointwise).fillna(False), "pointwise", "pairwise")
    J["p_check"] = J.uid.map(Pj.set_index("uid").p_check) if len(Pj) else np.nan
    rows, conf = [], {}
    for fname, G in [("all", J)] + [(f, J[J.fmt == f]) for f in ("pairwise", "pointwise")]:
        if not len(G): continue
        bt = Boot(G.q.values); w = bt.W[:, bt.col]
        for way, a, b in (("two-way", two(G.jev), two(G.claude)), ("three-way", G.jev.values, G.claude.values)):
            po, k = kappa_w(a, b, w)
            rows.append(dict(set=set_, pair="Jev vs Claude 1", units=fname, way=way, n=len(G), agree=ci(po), kappa=ci_raw(k)))
        conf[f"{fname}"] = pd.crosstab(G.jev, G.claude).to_dict()
        ok = G.p_check.notna().values
        if ok.sum() and len(set(two(G.claude[ok]))) == 2:
            au = auroc_draws(1 - G.p_check.values[ok], (two(G.claude.values[ok]) == "HOLISTIC").astype(int), G.q.values[ok])
            rows.append(dict(set=set_, pair="1 - p_check for Claude 1 HOLISTIC (AUROC)", units=fname, way="two-way", n=int(ok.sum()), auroc=ci_raw(au)))
    if os.path.exists(qa_path):
        L2 = FC.read_labels(qa_path)[["uid", "label"]].rename(columns=dict(label="claude2"))
        T = J.merge(L2, on="uid")
        bt = Boot(T.q.values); w = bt.W[:, bt.col]
        for pair, a, b in (("Jev vs Claude 1", T.jev, T.claude), ("Jev vs Claude 2", T.jev, T.claude2), ("Claude 1 vs Claude 2", T.claude, T.claude2)):
            for way, x, y in (("two-way", two(a), two(b)), ("three-way", a.values, b.values)):
                po, k = kappa_w(np.asarray(x), np.asarray(y), w)
                rows.append(dict(set=set_, pair=pair, units="QA", way=way, n=len(T), agree=ci(po), kappa=ci_raw(k)))
    return rows, dict(confusion_jev_rows_claude_cols=conf, jev_missing_units=int(J.jev_missing.sum()), n_units=len(J))


def mechanism(S):
    """M1 pooled gain contrast by Jev class (and Claude's for reference); M2 within-benchmark contrast, benchmarks weighted equally;
    M3 benchmark recognition per subset."""
    set_ = S.set.iloc[0]; x = (S.ok_A - S.ok_G).values; q = S.qcluster.values; rows = []
    for who, lab in (("jev", S.jev_label.values), ("claude", S.claude_label.values)):
        h = two(lab) == "HOLISTIC"; a = ~h
        for key, mm in (("HOLISTIC", h), ("REASONING", a)):
            if mm.sum(): rows.append(dict(set=set_, test="M1", who=who, group="pooled", klass=key, n_rows=int(mm.sum()), gain=ci(Boot(q[mm]).mean(x[mm])[:, 0])))
        if h.any() and a.any(): rows.append(dict(set=set_, test="M1", who=who, group="pooled", klass="REASONING-minus-HOLISTIC gain", gain=ci(contrast_draws(x, q, a, h))))
        pts, draws, used = [], [], []
        for b, idx in S.groupby("bench").indices.items():
            hb, ab = h[idx], a[idx]
            if hb.sum() >= 50 and ab.sum() >= 50:
                d = contrast_draws(x[idx], q[idx], ab, hb); pts.append(d[0]); draws.append(d[1:]); used.append(b)
        if used:
            v = np.mean(draws, 0); rows.append(dict(set=set_, test="M2", who=who, group="within benchmark, equal weights", klass="REASONING-minus-HOLISTIC gain",
                                                    benches=",".join(used), gain=pt((float(np.mean(pts)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))))))
        else:
            rows.append(dict(set=set_, test="M2", who=who, group="within benchmark, equal weights", klass="no benchmark with 50 rows in each class", benches=""))
    U = S.drop_duplicates(["sub", "uid"])
    for sub, G in U.groupby("sub"):
        r = dict(set=set_, test="M3", group=sub, bench=G.bench.iloc[0], n_units=len(G))
        for who, col in (("jev", "jev_label"), ("claude", "claude_label")):
            for way, lab in (("3", G[col].values), ("2", two(G[col].values))):
                vc = pd.Series(lab).value_counts(); r[f"{who}_major{way}"] = vc.index[0]; r[f"{who}_share{way}"] = round(float(vc.iloc[0] / len(G)), 4)
        rows.append(r)
    return rows


def curve(S, P, D, set_, extra_pts=("JEV-ROUTE", "CLAUDE-ROUTE", "METADATA")):
    rows = []; A, G = S.ok_A.values, S.ok_G.values; ev = lambda p: (1 - p) * A + p * G; bt = Boot(S.qcluster.values); tok = S.tok.values  # noqa: E731
    pc = S.p_check.values
    for s in CURVE:
        t = threshold(D, s / 100); x = np.where(np.isfinite(pc), (pc <= t).astype(float), 0.0); pr, _, pl = match(S, x)
        Dr = bt.mean(np.column_stack([ev(x), ev(pr), ev(pl), A]))
        rows.append(dict(set=set_, point=f"NOUL t{s}", threshold=round(t, 6), tokens_saved=ci(bt.ratio(tok * x, tok)),
                         acc_minus_ALWAYS=ci(Dr[:, 0] - Dr[:, 3]), random_minus_ALWAYS=ci(Dr[:, 1] - Dr[:, 3]), length_minus_ALWAYS=ci(Dr[:, 2] - Dr[:, 3]),
                         length_tokens_saved=ci(bt.ratio(tok * pl, tok))))
    for k in extra_pts:
        Dr = bt.mean(np.column_stack([P[k][0], A]))
        rows.append(dict(set=set_, point=k, tokens_saved=ci(bt.ratio(tok * P[k][1], tok)), acc_minus_ALWAYS=ci(Dr[:, 0] - Dr[:, 1])))
    return rows


def plot_curve(C, path):
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    except ImportError: return False
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, (set_, G) in zip(axes, C.groupby("set")):
        N = G[G.point.str.startswith("NOUL t")]
        xs = [v[0] for v in N.tokens_saved]
        for col, lab, c in (("acc_minus_ALWAYS", "NOUL (Jev p_check)", "C0"), ("random_minus_ALWAYS", "random at same savings", "C7"),
                            ("length_minus_ALWAYS", "length at same savings", "C1")):
            y = np.array([v[0] for v in N[col]]); lo = np.array([v[1] for v in N[col]]); hi = np.array([v[2] for v in N[col]])
            ax.plot(xs, y, "-o", ms=3, color=c, label=lab); ax.fill_between(xs, lo, hi, color=c, alpha=0.15)
        for _, r in G[~G.point.str.startswith("NOUL t")].iterrows():
            ax.errorbar([r.tokens_saved[0]], [r.acc_minus_ALWAYS[0]], yerr=[[r.acc_minus_ALWAYS[0] - r.acc_minus_ALWAYS[1]], [r.acc_minus_ALWAYS[2] - r.acc_minus_ALWAYS[0]]],
                        fmt="s", ms=5, capsize=2, label=r.point)
        ax.axhline(0, color="k", lw=0.6); ax.axhline(-1, color="r", lw=0.6, ls="--")
        ax.set_title(f"{set_} test"); ax.set_xlabel("reasoning tokens saved, realized (%)"); ax.set_ylabel("accuracy minus always reasoning (points)")
    axes[0].legend(fontsize=7); fig.tight_layout(); os.makedirs(os.path.dirname(path), exist_ok=True); fig.savefig(path, dpi=130); plt.close(fig)
    return True


def stab(C0, N0, C1, N1, keys):
    """Agreement and kappa of Choice labels, and the correlation of p_check, between two runs on `keys`."""
    a = C0.set_index("qkey").label.reindex(keys); b = C1.set_index("qkey").label.reindex(keys) if len(C1) else pd.Series(index=keys, dtype=object)
    ok = a.notna() & b.notna(); out = dict(n=len(keys), both_answered=int(ok.sum()))
    if ok.sum():
        w = np.ones((1, int(ok.sum())))
        for way, x, y in (("three_way", a[ok].values, b[ok].values), ("two_way", two(a[ok]), two(b[ok]))):
            po, k = kappa_w(np.asarray(x), np.asarray(y), w); out[f"agree_{way}"] = round(float(po[0]), 4); out[f"kappa_{way}"] = round(float(k[0]), 4)
    pa = N0.set_index("qkey").p_check.reindex(keys); pb = N1.set_index("qkey").p_check.reindex(keys) if len(N1) else pd.Series(index=keys, dtype=float)
    okp = pa.notna() & pb.notna(); out["p_check_n"] = int(okp.sum())
    if okp.sum() > 2:
        from scipy.stats import pearsonr, spearmanr
        out["p_check_pearson"] = round(float(pearsonr(pa[okp], pb[okp])[0]), 4); out["p_check_spearman"] = round(float(spearmanr(pa[okp], pb[okp])[0]), 4)
        out["p_check_mean_abs_diff"] = round(float((pa[okp] - pb[okp]).abs().mean()), 4)
    return out


def handcheck(S_all, out):
    """Blind hand-check packet: per set and benchmark, the 5 units with the smallest sha256("BRIEF45:HC:<uid>") among test units where
    Jev and Claude disagree two-way. The packet holds only an id and the shown question; the key file holds the rest."""
    Q = pd.read_parquet(f"{JC}/data/questions.parquet").set_index("qkey").text; rows = []
    for S in S_all:
        U = S.drop_duplicates(["bench", "uid"]); U = U[two(U.jev_label) != two(U.claude_label)].copy()
        U["h"] = [hashlib.sha256(f"BRIEF45:HC:{u}".encode()).hexdigest() for u in U.uid]
        rows.append(U.sort_values("h").groupby("bench").head(5)[["set", "bench", "uid", "qkey", "h", "jev_label", "claude_label"]])
    H = pd.concat(rows).sort_values("h"); H["hc_id"] = "hc" + H.h.str[:10]
    H.drop(columns="h").to_csv(f"{out}/handcheck_key.csv", index=False)
    H.assign(question=H.qkey.map(Q))[["hc_id", "question"]].to_csv(f"{out}/handcheck_blind.csv", index=False)
    rp = f"{out}/handcheck_reader.csv"
    if os.path.exists(rp):
        Rd = pd.read_csv(rp)[["hc_id", "label"]].rename(columns=dict(label="reader"))
        Hs = H.drop(columns="h").merge(Rd, on="hc_id", how="left"); Hs["reader2"] = two(Hs.reader.fillna("").str.upper())
        Hs["reader_matches_jev"] = Hs.reader2 == two(Hs.jev_label); Hs["reader_matches_claude"] = Hs.reader2 == two(Hs.claude_label)
        Hs.to_csv(f"{out}/handcheck.csv", index=False)
        return dict(n=len(Hs), read=int(Hs.reader.notna().sum()), matches_jev=int(Hs.reader_matches_jev.sum()), matches_claude=int(Hs.reader_matches_claude.sum()))
    return dict(n=len(H), read=0, note=f"blind packet written; reader labels go in {rp} (hc_id, label), then rerun analyze.py unchanged")


def equal_weight(S, a, b, bench_col="bench"):
    pts, draws = [], []
    for _, idx in S.groupby(bench_col).indices.items():
        x = a[idx] - b[idx]; d = Boot(S.qcluster.values[idx]).mean(x)[:, 0]; pts.append(d[0]); draws.append(d[1:])
    v = np.mean(draws, 0); return pt((float(np.mean(pts)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))))


def sens_rows(S, P, name, m=None):
    m = np.ones(len(S), bool) if m is None else m; Sm = S[m]; bt = Boot(Sm.qcluster.values); tok = Sm.tok.values
    ks = ["JEV-ROUTE", "ALWAYS-R", "RANDOM@JEV", "CLAUDE-ROUTE", "NOUL-30", "RANDOM@NOUL"]; D = bt.mean(np.column_stack([P[k][0][m] for k in ks]))
    return dict(set=S.set.iloc[0], check=name, n_rows=int(m.sum()), JEV_minus_ALWAYS=ci(D[:, 0] - D[:, 1]), JEV_minus_RANDOM=ci(D[:, 0] - D[:, 2]),
                JEV_minus_CLAUDE=ci(D[:, 0] - D[:, 3]), NOUL_minus_ALWAYS=ci(D[:, 4] - D[:, 1]), NOUL_minus_RANDOM=ci(D[:, 4] - D[:, 5]),
                tokens_saved_JEV=ci(bt.ratio(tok * P["JEV-ROUTE"][1][m], tok)), tokens_saved_NOUL=ci(bt.ratio(tok * P["NOUL-30"][1][m], tok)))


# ============================================================================================== driver
def build(Lj_cr, Lj_fr, P_cr, P_fr, t_override=None, variant=None):
    """Both sets' test frames and policies. Returns dict set -> (S, P), the dev rows and the thresholds."""
    Lc_cr, Lc_fr = FC.read_labels()[["uid", "label"]], FR.read_labels()[["uid", "label"]]
    D = dev_rows(P_cr); th = {s: threshold(D, s / 100) for s in CURVE}; t30 = th[30] if t_override is None else t_override
    out = {}
    for set_, Lj, Lc, Pj in (("checkroute", Lj_cr, Lc_cr, P_cr), ("fresh", Lj_fr, Lc_fr, P_fr)):
        S = base(set_, Lj, Lc, Pj); out[set_] = (S, policies(S, t30))
    return out, D, th, t30, (Lc_cr, Lc_fr)


def run(mock=False, outdir=None, inject=None, write=True):
    Q = qmap()
    if inject is None:
        C, N = load_jev(mock); Lj_cr, P_cr = uid_tables(Q, C, N, "checkroute"); Lj_fr, P_fr = uid_tables(Q, C, N, "fresh")
    else:
        C, N = pd.DataFrame(), pd.DataFrame(); Lj_cr, Lj_fr, P_cr, P_fr = inject
    sets, D, th, t30, (Lc_cr, Lc_fr) = build(Lj_cr, Lj_fr, P_cr, P_fr)
    res = dict(thresholds={f"t{s}": th[s] for s in CURVE}, t30=t30)
    rt = pd.concat([routing_table(S, P) for S, P in sets.values()], ignore_index=True); res["routing"] = rt
    summ = dict(mock=mock, thresholds=res["thresholds"], dev_rows=len(D), dev_rows_without_p_check=int(D.p_check.isna().sum()))
    for set_, (S, P) in sets.items():
        unl = float(S.jev_unl.mean()); summ[set_] = dict(n_test_rows=len(S), unclassified_rows=int(S.jev_unl.sum()), unclassified_share=round(unl, 4),
                                                       rerun_needed=bool(unl > 0.01), no_p_check_rows=int(S.p_check.isna().sum()),
                                                       bars=bars(rt[rt.set == set_], set_))
    res["summary"] = summ
    if not write: return res, sets
    out = outdir or (f"{JC}/out_mock" if mock else f"{JC}/out"); os.makedirs(f"{out}/figs", exist_ok=True)
    rt.to_csv(f"{out}/routing.csv", index=False)
    # dollars
    cost_in = {"choice": C.set_index("qkey").in_tok if len(C) else pd.Series(dtype=float), "noul": N.set_index("qkey").in_tok if len(N) else pd.Series(dtype=float)}
    pd.DataFrame([r for S, P in sets.values() for r in dollars(S, P, cost_in)]).to_csv(f"{out}/dollars.csv", index=False)
    # agreement
    ag, agj = [], {}
    for set_, Lj, Lc, Pj, qa, un in (("checkroute", Lj_cr, Lc_cr, P_cr, "overturn/checkroute/labels/QA.jsonl", "overturn/checkroute/data/units.parquet"),
                                      ("fresh", Lj_fr, Lc_fr, P_fr, "overturn/freshroute/R/labels/QA.jsonl", "overturn/freshroute/R/build/units.parquet")):
        r, j = agreement(set_, Lj, Lc, Pj, qa, un); ag += r; agj[set_] = j
    pd.DataFrame(ag).to_csv(f"{out}/agreement.csv", index=False); json.dump(dict(rows=ag, **agj), open(f"{out}/agreement.json", "w"), indent=1, default=str)
    # mechanism, curve
    pd.DataFrame([r for S, _ in sets.values() for r in mechanism(S)]).to_csv(f"{out}/mechanism.csv", index=False)
    cv = pd.DataFrame([r for set_, (S, P) in sets.items() for r in curve(S, P, D, set_)]); cv.to_csv(f"{out}/curve.csv", index=False)
    plot_curve(cv, f"{out}/figs/curve.png")
    # stability, exposure
    tagm = "_mock" if mock else ""
    Qq = pd.read_parquet(f"{JC}/data/questions.parquet"); rk = Qq[Qq.retest].qkey.tolist(); pk = Qq[Qq.para].qkey.tolist()
    Cr, Nr = (read_jsonl(f"{JC}/jev/choice_retest{tagm}.jsonl"), read_jsonl(f"{JC}/jev/noul_retest{tagm}.jsonl")) if inject is None else (pd.DataFrame(), pd.DataFrame())
    stability = dict(retest=stab(C, N, Cr, Nr, rk) if len(C) else dict(note="no Jev output"))
    if stability["retest"].get("agree_three_way") is not None and stability["retest"]["agree_three_way"] < 0.90:
        stability["flag"] = "Choice retest agreement below 90%: RESULTS.md says so first"
    json.dump(stability, open(f"{out}/stability.json", "w"), indent=1)
    exposure = exposure_checks(sets, C, N, Cr, Nr, pk, mock, inject, out)
    json.dump(exposure, open(f"{out}/exposure.json", "w"), indent=1, default=str)
    # cost
    json.dump(cost_table(Q, C, N, Cr, Nr, mock), open(f"{out}/cost.json", "w"), indent=1)
    # hand check
    summ["handcheck"] = handcheck([S for S, _ in sets.values()], out)
    # sensitivity
    Scr, Pcr = sets["checkroute"]; Sfr, Pfr = sets["fresh"]; sens = []
    for S, P in sets.values():
        sens.append(sens_rows(S, P, "without truncated questions", ~S.q_trunc.astype(bool).values))
        sens.append(dict(set=S.set.iloc[0], check="benchmarks weighted equally", JEV_minus_ALWAYS=equal_weight(S, P["JEV-ROUTE"][0], P["ALWAYS-R"][0]),
                         JEV_minus_RANDOM=equal_weight(S, P["JEV-ROUTE"][0], P["RANDOM@JEV"][0]), JEV_minus_CLAUDE=equal_weight(S, P["JEV-ROUTE"][0], P["CLAUDE-ROUTE"][0]),
                         NOUL_minus_ALWAYS=equal_weight(S, P["NOUL-30"][0], P["ALWAYS-R"][0]), NOUL_minus_RANDOM=equal_weight(S, P["NOUL-30"][0], P["RANDOM@NOUL"][0])))
    sens.append(sens_rows(Scr, Pcr, "without legalbench", (Scr.bench != "legalbench").values))
    sens.append(sens_rows(Scr, Pcr, "without bff", (Scr.bench != "bff").values))
    SL = base("fresh", Lj_fr, Lc_fr, P_fr, variant="low"); PL = policies(SL, t30); sens.append(sens_rows(SL, PL, "C1 only, low effort as the reasoning arm"))
    pd.DataFrame(sens).to_csv(f"{out}/sens.csv", index=False)
    # exploratory
    pd.DataFrame(explore(sets, D, C)).to_csv(f"{out}/explore.csv", index=False)
    json.dump(summ, open(f"{out}/summary.json", "w"), indent=1, default=str)
    return res, sets


def exposure_checks(sets, C, N, Cr, Nr, pk, mock, inject, out):
    S, P = sets["checkroute"]; e = dict(note="none of these is a bar")
    e["bff"] = dict(label="seen by Jev's maker", without_bff=sens_rows(S, P, "without bff", (S.bench != "bff").values),
                    bff_only=sens_rows(S, P, "bff only", (S.bench == "bff").values))
    # paraphrase stability: answers on paraphrases are read here only, never in a routing table (self-test 10)
    tagm = "_mock" if mock else ""
    Cp, Np = (read_jsonl(f"{JC}/jev/choice_para{tagm}.jsonl"), read_jsonl(f"{JC}/jev/noul_para{tagm}.jsonl")) if inject is None else (pd.DataFrame(), pd.DataFrame())
    if len(C) and len(Cp):
        po = stab(C, N, Cp, Np, pk); pr = stab(C, N, Cr, Nr, pk)
        gap = (pr.get("agree_three_way") or 0) - (po.get("agree_three_way") or 0)
        e["paraphrase"] = dict(original_vs_paraphrase=po, original_vs_retest_same_100=pr, gap_points=round(100 * gap, 1), flag=bool(gap > 0.10))
        Qq = pd.read_parquet(f"{JC}/data/questions.parquet").set_index("qkey").text; PP = pd.read_parquet(f"{JC}/data/paraphrase.parquet").set_index("qkey").text
        a = C.set_index("qkey").label; b = Cp.set_index("qkey").label
        fl = [k for k in pk if k in a.index and k in b.index and a[k] != b[k]]
        fl = sorted(fl, key=lambda k: hashlib.sha256(f"BRIEF45:para:{k}".encode()).hexdigest())[:10]
        pd.DataFrame([dict(qkey=k, original_label=a[k], paraphrase_label=b[k], original=Qq[k][:800], paraphrase=PP[k][:800]) for k in fl]).to_csv(f"{out}/para_flips.csv", index=False)
    else:
        e["paraphrase"] = dict(note="no paraphrase answers yet")
    # length AUROC: shorter shown question predicts HOLISTIC, rows and units, Jev beside Claude
    e["length_auroc"] = {}
    for set_, (S_, _) in sets.items():
        r = {}
        for who, col in (("jev", "jev_label"), ("claude", "claude_label")):
            y = (two(S_[col]) == "HOLISTIC").astype(int)
            r[f"{who}_rows"] = ci_raw(auroc_draws(-S_.n_chars.values, y, S_.qcluster.values)) if 0 < y.sum() < len(y) else None
            U = S_.drop_duplicates("uid"); yu = (two(U[col]) == "HOLISTIC").astype(int)
            r[f"{who}_units"] = ci_raw(auroc_draws(-U.n_chars.values, yu, U.qcluster.values)) if 0 < yu.sum() < len(yu) else None
        e["length_auroc"][set_] = r
    e["training_data_ask"] = "to be recorded by JRUN in RESULTS.md: whether Keyu or TypeSafe can say if jev-1.13.0 saw any of the 20 benchmarks ('unknown' is valid)"
    return e


def cost_table(Q, C, N, Cr, Nr, mock):
    sets = Q.drop_duplicates("qkey").set_index("qkey").set; out = dict(mock=mock, price_per_1M_input=0.042)
    for clf, D0, Dr in (("choice", C, Cr), ("noul", N, Nr)):
        for tag, D in (("main", D0), ("retest", Dr)):
            if not len(D): continue
            D = D.assign(set=D.qkey.map(sets))
            for set_, G in [("all", D)] + list(D.groupby("set")):
                lat = G.latency.astype(float)
                out[f"{clf}|{tag}|{set_}"] = dict(calls=len(G), input_tokens=int(G.in_tok.fillna(0).sum()), usd=round(float(G.in_tok.fillna(0).sum()) * PRICE_JEV, 5),
                                                  in_tok_mean=round(float(G.in_tok.mean()), 1), lat_p50=round(float(lat.quantile(0.5)), 3), lat_p95=round(float(lat.quantile(0.95)), 3),
                                                  usd_per_1k_questions=round(float(G.in_tok.mean()) * PRICE_JEV * 1000, 4))
    return out


def explore(sets, D, C):
    """Exploratory only: NOUL at a test-matched 30% threshold (uses test rows, never a bar); MIXED also to the gut; a P(HOLISTIC)
    curve with the same dev rule (score = 1 - P(HOLISTIC))."""
    rows = []
    for set_, (S, P) in sets.items():
        A, G = S.ok_A.values, S.ok_G.values; ev = lambda p: (1 - p) * A + p * G; bt = Boot(S.qcluster.values); tok = S.tok.values  # noqa: E731
        T = S[["p_check", "qkey", "tok"]].copy(); t = threshold(T, 0.30); x = np.where(np.isfinite(S.p_check.values), (S.p_check.values <= t).astype(float), 0.0)
        mix = (S.jev_label.values != "REASONING").astype(float)
        cand = [("NOUL test-matched 30% (exploratory, uses test rows)", x), ("JEV HOLISTIC + MIXED to gut", mix)]
        if len(C) and "p_HOLISTIC" in C:
            ph = S.qkey.map(C.set_index("qkey").p_HOLISTIC).values
            Dd = D.assign(s=D.qkey.map(C.set_index("qkey").p_HOLISTIC).rsub(1))
            for s in (10, 20, 30):
                th = threshold(Dd, s / 100, col="s"); cand.append((f"P(HOLISTIC) curve t{s} (dev rule)", np.where(np.isfinite(ph), ((1 - ph) <= th).astype(float), 0.0)))
        for name, v in cand:
            pr, pm, pl = match(S, v); Dm = bt.mean(np.column_stack([ev(v), A, ev(pr), ev(pl)]))
            rows.append(dict(set=set_, policy=name, tokens_saved=ci(bt.ratio(tok * v, tok)), minus_ALWAYS=ci(Dm[:, 0] - Dm[:, 1]),
                             minus_RANDOM=ci(Dm[:, 0] - Dm[:, 2]), minus_LENGTH=ci(Dm[:, 0] - Dm[:, 3])))
    return rows


# ============================================================================================== self-tests
def selftest():
    msgs, oks = [], []
    def rep(name, ok, detail=""):
        oks.append(bool(ok)); msgs.append(f"({name}) {'PASS' if ok else 'FAIL'} {detail}"); print(msgs[-1], flush=True)
    Q = qmap(); Lc_cr, Lc_fr = FC.read_labels()[["uid", "label"]], FR.read_labels()[["uid", "label"]]
    near = lambda a, b, tol=0.0051: all(abs(x - y) <= tol for x, y in zip(a, b))  # noqa: E731
    # (1) and (9): Claude's labels as Jev's
    res, sets = run(inject=(Lc_cr, Lc_fr, pd.DataFrame(columns=["uid", "p_check"]), pd.DataFrame(columns=["uid", "p_check"])), write=False)
    rt = res["routing"].set_index(["set", "group"])
    same = all((S.ok_JEV.values == S.ok_CLAUDE.values).all() and (S.skip_jev.values == S.skip_claude.values).all() for S, _ in sets.values())
    c = rt.loc[("checkroute", "pooled")]; f = rt.loc[("fresh", "pooled")]
    # kit equivalence on one contrast
    Scr = sets["checkroute"][0]; kb = pt(K.boot((Scr.ok_JEV - Scr.ok_A).values, Scr.qcluster.values, 0, 2000))
    ok1 = (same and near(c["JEV-ROUTE_minus_ALWAYS-R"], [-0.32, -0.58, -0.09]) and abs(c["tokens_saved_JEV-ROUTE"][0] - 13.23) < 0.006
           and near(f["JEV-ROUTE_minus_ALWAYS-R"], [0.06, -1.07, 1.18]) and abs(f["tokens_saved_JEV-ROUTE"][0] - 27.94) < 0.006
           and near(f["JEV-ROUTE_minus_RANDOM@JEV"], [0.89, 0.12, 1.67]) and kb == c["JEV-ROUTE_minus_ALWAYS-R"])
    Sf = sets["fresh"][0]; Pf = sets["fresh"][1]; ok1 &= bool(np.allclose(Pf["RANDOM@JEV"][0], Sf.ok_RANDOM_frozen_claude.values))
    rep(1, ok1, f"JEV == CLAUDE every row {same}; checkroute {c['JEV-ROUTE_minus_ALWAYS-R']} at {c['tokens_saved_JEV-ROUTE'][0]}%; "
               f"fresh {f['JEV-ROUTE_minus_ALWAYS-R']} at {f['tokens_saved_JEV-ROUTE'][0]}%, minus RANDOM {f['JEV-ROUTE_minus_RANDOM@JEV']}; "
               f"K.boot gives {kb}; RANDOM@JEV equals frozen fresh RANDOM {bool(np.allclose(Pf['RANDOM@JEV'][0], Sf.ok_RANDOM_frozen_claude.values))}")
    mt = rt.loc[("fresh", "mixed_type (felm, rmbench)")]; dcr = rt.loc[("checkroute", "D-cr (9 metadata-split benchmarks)")]
    chk = [("cr X-ALWAYS", c["JEV-ROUTE_minus_ALWAYS-R"], [-0.32, -0.58, -0.09]), ("cr X-RANDOM", c["JEV-ROUTE_minus_RANDOM@JEV"], [0.29, 0.09, 0.49]),
           ("cr X-MM", c["JEV-ROUTE_minus_META-MATCHED@JEV"], [0.11, -0.07, 0.29]), ("D-cr X-MM", dcr["JEV-ROUTE_minus_META-MATCHED@JEV"], [0.09, -0.10, 0.27]),
           ("fresh mixed X-ALWAYS", mt["JEV-ROUTE_minus_ALWAYS-R"], [0.00, -1.30, 1.21]), ("fresh mixed X-RANDOM", mt["JEV-ROUTE_minus_RANDOM@JEV"], [1.23, 0.08, 2.34]),
           ("fresh mixed X-MM", mt["JEV-ROUTE_minus_META-MATCHED@JEV"], [0.56, -0.86, 1.91])]
    soft = [("cr X-LENGTH", c["JEV-ROUTE_minus_LENGTH@JEV"], [0.23, -0.06, 0.52]), ("cr LENGTH-ALWAYS", c["LENGTH@JEV_minus_ALWAYS-R"], [-0.55, -0.86, -0.27])]
    ok9 = all(near(a, b, 0.05 + 1e-9) for _, a, b in chk) and int(dcr.n_rows) == 20775 and abs(mt["tokens_saved_JEV-ROUTE"][0] - 12.0) < 0.06
    rep(9, ok9, "; ".join(f"{n} {a} vs {b}" for n, a, b in chk) + f"; D-cr rows {int(dcr.n_rows)}; fresh mixed tokens {mt['tokens_saved_JEV-ROUTE'][0]}"
        + " | LENGTH rows (shown length, may differ): " + "; ".join(f"{n} {a} vs JCRIT {b}" for n, a, b in soft))
    # (6) tuned gut and r equal both frozen frames on every row
    T0 = FC.frame(Lc_cr); T1 = FR.frame(Lc_fr)
    ok6 = bool((Scr.ok_G.values == T0["ok_TUNED-GUT"].values).all() and (Scr.ok_A.values == T0["ok_ALWAYS-R"].values).all()
               and (Sf.ok_G.values == T1["ok_TUNED-GUT"].values).all() and (Sf.ok_A.values == T1["ok_ALWAYS-R"].values).all())
    rep(6, ok6, f"checkroute {len(Scr)} rows, fresh {len(Sf)} rows")
    # (4) matching: RANDOM and META-MATCHED expected tokens equal X's per cell; LENGTH within one row per cell
    ok4, worst = True, 0.0
    for S, P in sets.values():
        for t in ("JEV", "CLAUDE"):
            X = P["JEV-ROUTE" if t == "JEV" else "CLAUDE-ROUTE"][1]
            for cell, idx in S.groupby("rcell").indices.items():
                tk = S.tok.values[idx]; sx = (tk * X[idx]).sum()
                for k in ("RANDOM", "META-MATCHED"):
                    if tk.sum() > 0: ok4 &= bool(abs((tk * P[f"{k}@{t}"][1][idx]).sum() - sx) <= 1e-6 * max(tk.sum(), 1))
                if tk.sum() > 0:
                    over = (tk * P[f"LENGTH@{t}"][1][idx]).sum() - sx; worst = max(worst, over / max(tk.max(), 1))
                    ok4 &= bool(-1e-6 <= over <= tk.max() + 1e-6)
    rep(4, ok4, f"largest LENGTH overshoot = {worst:.3f} of the cell's largest row")
    # (2) labels copying metadata
    R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); rt0 = R[R.in_primary].groupby("uid").topic_route.agg(["min", "max"])
    one = rt0[rt0["min"] == rt0["max"]]; Lm_cr = pd.DataFrame(dict(uid=one.index, label=np.where(one["max"], "HOLISTIC", "REASONING")))
    RF = pd.read_parquet("overturn/freshroute/R/reads.parquet"); mc = RF[RF.in_primary & (RF.split == "test")].groupby("uid").meta_class.agg(lambda s: set(s))
    Lm_fr = pd.DataFrame(dict(uid=mc.index, label=np.where(mc.map(lambda s: "HOL" in s), "HOLISTIC", "REASONING")))
    sets2, *_ = build(Lm_cr, Lm_fr, pd.DataFrame(columns=["uid", "p_check"]), pd.DataFrame(columns=["uid", "p_check"]))
    ok2 = True; det = []
    for set_, (S, P) in sets2.items():
        m = S.uid.isin(one.index).values if set_ == "checkroute" else np.ones(len(S), bool)
        a = bool((S.ok_JEV.values[m] == S.ok_META.values[m]).all()); b = bool(np.allclose(P["META-MATCHED@JEV"][0][m], S.ok_META.values[m]))
        ok2 &= a and b; det.append(f"{set_}: JEV == METADATA {a}, META-MATCHED@JEV == METADATA {b} ({int(m.sum())} rows)")
    rep(2, ok2, "; ".join(det))
    # (3) all REASONING / all HOLISTIC
    Uc, Uf = Q[Q.set == "checkroute"].uid.unique(), Q[Q.set == "fresh"].uid.unique(); E = pd.DataFrame(columns=["uid", "p_check"])
    s3r, *_ = build(pd.DataFrame(dict(uid=Uc, label="REASONING")), pd.DataFrame(dict(uid=Uf, label="REASONING")), E, E)
    s3h, *_ = build(pd.DataFrame(dict(uid=Uc, label="HOLISTIC")), pd.DataFrame(dict(uid=Uf, label="HOLISTIC")), E, E)
    ok3 = all((S.ok_JEV.values == S.ok_A.values).all() and S.skip_jev.sum() == 0 for S, _ in s3r.values()) and \
          all((S.ok_JEV.values == S.ok_G.values).all() for S, _ in s3h.values())
    rep(3, ok3, "all REASONING -> ALWAYS-R with 0 saved; all HOLISTIC -> TUNED-GUT")
    # (5) p_check = 1 - 1[Claude HOLISTIC], threshold 0.5 -> NOUL == CLAUDE
    Pc_cr = Lc_cr.assign(p_check=(Lc_cr.label != "HOLISTIC").astype(float))[["uid", "p_check"]]
    Pc_fr = Lc_fr.assign(p_check=(Lc_fr.label != "HOLISTIC").astype(float))[["uid", "p_check"]]
    s5, *_ = build(Lc_cr, Lc_fr, Pc_cr, Pc_fr, t_override=0.5)
    ok5 = all(np.array_equal(P["NOUL-30"][0], S.ok_CLAUDE.values) and np.array_equal(P["NOUL-30"][1], S.skip_claude.values) for S, P in s5.values())
    rep(5, ok5, "NOUL at 0.5 equals CLAUDE-ROUTE on every row of both sets")
    # (7) random labels and p_check run every table; JEV - RANDOM@JEV covers 0
    rng = np.random.default_rng(7)
    Lr_cr = pd.DataFrame(dict(uid=Uc, label=rng.choice(CLASSES, len(Uc), p=[0.5, 0.35, 0.15]))); Lr_fr = pd.DataFrame(dict(uid=Uf, label=rng.choice(CLASSES, len(Uf), p=[0.5, 0.35, 0.15])))
    Pr_cr = pd.DataFrame(dict(uid=Uc, p_check=rng.random(len(Uc)))); Pr_fr = pd.DataFrame(dict(uid=Uf, p_check=rng.random(len(Uf))))
    res7, _ = run(inject=(Lr_cr, Lr_fr, Pr_cr, Pr_fr), outdir=f"{JC}/code/selftest_out", write=True)
    r7 = res7["routing"].set_index(["set", "group"]); cov = [r7.loc[(s, "pooled")]["JEV-ROUTE_minus_RANDOM@JEV"] for s in ("checkroute", "fresh")]
    files = sorted(os.listdir(f"{JC}/code/selftest_out"))
    rep(7, all(v[1] <= 0 <= v[2] for v in cov), f"JEV - RANDOM@JEV {cov}; tables written: {files}")
    # (8) mock client output runs end to end
    try:
        res8, s8 = run(mock=True); ok8 = len(res8["routing"]) > 0 and os.path.exists(f"{JC}/out_mock/summary.json")
        n_ans = {k: int((~S.jev_unl).sum()) for k, (S, _) in s8.items()}; det8 = f"rows with a Jev label from mock output: {n_ans}"
    except Exception as e:  # pragma: no cover
        ok8, det8 = False, f"{type(e).__name__}: {e}"
    rep(8, ok8, det8)
    # (10) the client never reads qmap.parquet, and paraphrase answers never enter a routing table
    src = open(f"{JC}/code/run_jev_classify.py").read(); me = open(__file__).read()
    body_routing = me[me.index("def routing_row"):me.index("def bars")] + me[me.index("def build("):me.index("def run(")] + me[me.index("def base("):me.index("def dev_rows")]
    ok10 = ("qmap" not in src.replace("never opens qmap.parquet", "")) and ("_para" not in body_routing) and ("paraphrase" not in body_routing)
    ok10 &= src.count("paraphrase.parquet") >= 1 and "questions.parquet" in src
    rep(10, ok10, "client source has no qmap read; routing, base and build code never touch *_para files")
    msgs.append(f"SELFTEST {'PASS' if all(oks) else 'FAIL'}")
    open(f"{JC}/code/selftest.txt", "w").write("\n".join(msgs) + "\n"); print(msgs[-1]); return all(oks)


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    if "--model" in sys.argv: MODEL = sys.argv[sys.argv.index("--model") + 1]; print(f"model pin for this run: {MODEL}", file=sys.stderr)
    res, _ = run(mock="--mock" in sys.argv)
    print(json.dumps(res["summary"], indent=1, default=str))
