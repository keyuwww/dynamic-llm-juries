"""C1 audit, part 2 (agent C1A, $0): recompute CONF.md's deciding numbers from the raw read files with my own parser, fits, fill and
cluster bootstrap. Does not import analyze.py or kit.py. Run from ROOT:
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/audit_work/a2_metrics.py"""
import hashlib, json, math, os, re
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C1"; RAW = f"{W}/data/raw"; OUT = f"{W}/audit_work"
B, SEED = 2000, 0
J = ("oss20", "oss120")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
rd = lambda p: [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []  # noqa: E731
res = {}

# ------------------------------------------------------------------ parse raw outputs myself
ACC = {" COR": 1, " INC": 0, " A": 1, " B": 0}
VRE = re.compile(r"VERDICT:\s*\**\s*(CORRECT|INCORRECT|A|B)\b")


def final_of(text):
    """gpt-oss harmony: the last final-channel message."""
    k = text.rfind("<|channel|>final<|message|>")
    if k < 0: return None
    s = text[k + len("<|channel|>final<|message|>"):]
    for e in ("<|return|>", "<|end|>"): s = s.split(e)[0]
    return s


def verdict(text, fmt):
    f = final_of(text or "")
    if f is None: return -1
    m = VRE.findall(f)
    if not m: return -1
    v = m[-1]
    if fmt == "absolute": return {"CORRECT": 1, "INCORRECT": 0}.get(v, -1)
    return {"A": 1, "B": 0}.get(v, -1)


T = pd.read_parquet(f"{W}/data/item_table.parquet")
rows, chk = [], dict(gut_margin_maxdiff=0.0, gut_verdict_mismatch=0, rsn_verdict_mismatch={}, gut_tokens={})
for j in J:
    G = {r["item_id"]: r for r in rd(f"{RAW}/{j}__gut.jsonl")}
    FR = {r["src_key"]: r["margin"] for r in rd(f"{RAW}/{j}__forced.jsonl")}
    A = {a: {r["item_id"]: r for r in rd(f"{RAW}/{j}__{a}.jsonl")} for a in ("low", "med", "low_t07")}
    toks = {}
    for x in T.itertuples():
        g = G[x.id]; tok = g["text"]; toks[tok] = toks.get(tok, 0) + 1
        lp = g["logprobs"][0]; p = math.exp(lp)
        L = math.log(p) - math.log1p(-p) if p < 1 else 30.0                 # chosen token vs everything else
        gm = (L if ACC[tok] == 1 else -L) if tok in ACC else np.nan           # g = log P(accept) - log P(reject)
        if np.isfinite(gm): chk["gut_margin_maxdiff"] = max(chk["gut_margin_maxdiff"], abs(gm - (-g["margin"])))
        chk["gut_verdict_mismatch"] += int(tok in ACC and ACC[tok] != g["v"])
        d = dict(judge=j, id=x.id, bench=x.bench, klass=x.klass, q=x.qid, gold=x.gold, split=x.split, dup=x.dup, fmt=x.format, g=gm,
                 hfill=sha(f"BRIEF35:fill:{x.id}"))
        for a in ("low", "med", "low_t07"):
            r = A[a].get(x.id)
            if r is None: continue
            v = verdict(r.get("text"), x.format)
            chk["rsn_verdict_mismatch"][f"{j}|{a}"] = chk["rsn_verdict_mismatch"].get(f"{j}|{a}", 0) + int(v != r["v"])
            fm = FR.get(r["key"])
            d[f"{a}_parsed"] = int(v in (0, 1)); d[f"{a}_forced"] = fm
            d[f"{a}_v"] = v if v in (0, 1) else (int(fm < 0) if fm is not None and np.isfinite(fm) else 0)
            d[f"{a}_tok"] = r["n_out"]; d[f"{a}_fin"] = r["finish"]; d[f"{a}_nin"] = r["n_in"]
        d["gut_nin"] = g["n_in"]; rows.append(d)
    chk["gut_tokens"][j] = toks
R = pd.DataFrame(rows); res["parse_checks"] = chk
res["unparsed_test"] = {f"{j}|{a}": int(((R.judge == j) & (R.split == "test") & (R[f"{a}_parsed"] == 0)).sum()) for j in J for a in ("low", "med")}
res["unparsed_without_forced_test"] = int(sum(((R.split == "test") & (R[f"{a}_parsed"] == 0) & R[f"{a}_forced"].isna()).sum() for a in ("low", "med")))
res["med_length_stops_test"] = {j: int(((R.judge == j) & (R.split == "test") & (R.med_fin == "length")).sum()) for j in J}
res["nonfinite_g"] = int((~np.isfinite(R.g)).sum())

# ------------------------------------------------------------------ fits per judge x bench on the 30 cal rows (logistic of gold on g)
def fit(x, y, C=1.0):
    if len(set(y)) < 2: return np.nan, np.nan, 0.0
    m = LogisticRegression(C=C).fit(np.asarray(x)[:, None], y); a, b = m.intercept_[0], m.coef_[0, 0]
    return a, b, (-a / b if b > 0 else 0.0)


def add_fits(R, C=1.0, tag=""):
    R = R.copy(); F = {}
    for (j, b), s in R[R.split == "cal"].groupby(["judge", "bench"]):
        F[(j, b)] = fit(s.g.values, s.gold.values, C)
    a = np.array([F[(j, b)][0] for j, b in zip(R.judge, R.bench)]); bb = np.array([F[(j, b)][1] for j, b in zip(R.judge, R.bench)])
    thr = np.array([F[(j, b)][2] for j, b in zip(R.judge, R.bench)])
    R["tuned"] = (R.g > thr).astype(int); ok = np.isfinite(bb) & (bb > 0)
    R["conf"] = np.where(ok, np.abs(a + bb * R.g), 0.0)
    return R, F


R, FITS = add_fits(R)
res["fits"] = {f"{j}|{b}": [round(float(v), 4) for v in f] for (j, b), f in FITS.items()}
for c in ("tuned", "low_v", "med_v"): R[f"ok_{c}"] = (R[c] == R.gold).astype(float)
R["raw"] = (R.g > 0).astype(int); R["ok_raw"] = (R.raw == R.gold).astype(float)
S = R[R.split == "test"].reset_index(drop=True); CH = S[S.klass == "CHECK"].reset_index(drop=True); HO = S[S.klass == "HOL"].reset_index(drop=True)


# ------------------------------------------------------------------ my own cluster bootstrap (multinomial over clusters, percentile)
def W_(q, seed=SEED):
    u, inv = np.unique(np.asarray(q), return_inverse=True); rng = np.random.default_rng(seed)
    cnt = rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)        # B x clusters
    return cnt[:, inv]                                                         # B x rows


def bmean(x, q):
    x = np.asarray(x, float); Wt = W_(q); v = (Wt * x).sum(1) / Wt.sum(1)
    return [round(100 * float(x.mean()), 2), round(100 * float(np.percentile(v, 2.5)), 2), round(100 * float(np.percentile(v, 97.5)), 2)]


def bratio(n, d, q):
    n, d = np.asarray(n, float), np.asarray(d, float); Wt = W_(q); v = (Wt * n).sum(1) / (Wt * d).sum(1)
    return [round(float(n.sum() / d.sum()), 3), round(float(np.nanpercentile(v, 2.5)), 3), round(float(np.nanpercentile(v, 97.5)), 3)]


def rho(D):
    g, l, m = D.ok_tuned.values, D.ok_low_v.values, D.ok_med_v.values
    return dict(n=len(D), acc=dict(gut=bmean(g, D.q), low=bmean(l, D.q), med=bmean(m, D.q)), gain_med=bmean(m - g, D.q),
                rho=bratio(l - g, m - g, D.q), tok=bratio(D.low_tok, D.med_tok, D.q), tok_means=[round(D.low_tok.mean(), 1), round(D.med_tok.mean(), 1)])


# ------------------------------------------------------------------ P1
P1 = rho(CH); P1["oss120"] = rho(CH[CH.judge == "oss120"]); P1["oss20"] = rho(CH[CH.judge == "oss20"])
P1["rho_bench_resampled"] = bratio(CH.ok_low_v - CH.ok_tuned, CH.ok_med_v - CH.ok_tuned, CH.bench)
P1["rho_raw_gut"] = bratio(CH.ok_low_v - CH.ok_raw, CH.ok_med_v - CH.ok_raw, CH.q)
P1["holds"] = bool(P1["gain_med"][1] > 0 and P1["rho"][0] >= .75 and P1["rho"][1] >= .5 and P1["tok"][0] <= .5 and P1["oss120"]["rho"][0] >= .5 and P1["oss120"]["tok"][0] <= .5)
res["P1"] = P1


# ------------------------------------------------------------------ P2: two fill rules
def fill_strict(G, s, score="conf"):
    """Skip in strict score order (ties by fill hash) and stop at the prefix whose skipped share is closest to s."""
    o = G.sort_values([score, "hfill"], ascending=[False, True]); t = o.med_tok.values.astype(float); c = np.cumsum(t) / t.sum()
    k = int(np.argmin(np.abs(c - s))) + 1; sk = np.zeros(len(o), bool); sk[:k] = True
    return pd.Series(sk, index=o.index).reindex(G.index).values, float(c[k - 1])


def fill_greedy(G, s, score="conf"):
    """The frozen analysis's fill (skip an item if it still fits under s + 0.001, stop once >= s - 0.001), rewritten."""
    o = G.sort_values([score, "hfill"], ascending=[False, True]); t = o.med_tok.values.astype(float); tot = t.sum(); cum = 0; sk = np.zeros(len(o), bool)
    for i, v in enumerate(t):
        if cum >= (s - .001) * tot: break
        if cum + v <= (s + .001) * tot: sk[i] = True; cum += v
    return pd.Series(sk, index=o.index).reindex(G.index).values, cum / tot


def gate(S, s, fill, score="conf", gutcol="ok_tuned"):
    ok = np.zeros(len(S)); got = {}; skip = np.zeros(len(S), bool)
    for j, G in S.groupby("judge"):
        sk, gs = fill(G, s[j] if isinstance(s, dict) else s, score); ok[G.index] = np.where(sk, G[gutcol], G.ok_med_v); skip[G.index] = sk; got[j] = round(gs, 4)
    return ok, skip, got


s = {j: float(1 - G.low_tok.mean() / G.med_tok.mean()) for j, G in S.groupby("judge")}
P2 = dict(s={j: round(v, 4) for j, v in s.items()})
for nm, f in (("greedy_frozen_rule", fill_greedy), ("strict_prefix", fill_strict)):
    ok, sk, got = gate(S, s, f); d = S.ok_low_v.values - ok
    P2[nm] = dict(saved=got, skipped=int(sk.sum()), conf_cal=bmean(ok, S.q), diff=bmean(d, S.q), diff_bench_resampled=bmean(d, S.bench),
                  per_judge={j: bmean(d[S.judge == j], S.q[S.judge == j]) for j in J})
P2["always_low"] = bmean(S.ok_low_v, S.q); P2["always_med"] = bmean(S.ok_med_v, S.q); P2["tuned_gut"] = bmean(S.ok_tuned, S.q)
g = P2["greedy_frozen_rule"]; P2["holds"] = bool(g["diff"][1] > 0 and all(v[0] > 0 for v in g["per_judge"].values()))
# equal benchmark weights
def eqw(D, x):
    pts, dr = [], []
    for _, G in D.assign(_x=x).groupby("bench"):
        Wt = W_(G.q.values); pts.append(G._x.mean()); dr.append((Wt * G._x.values).sum(1) / Wt.sum(1))
    v = np.mean(dr, 0); return [round(100 * np.mean(pts), 2), round(100 * np.percentile(v, 2.5), 2), round(100 * np.percentile(v, 97.5), 2)]
okg, skg, _ = gate(S, s, fill_greedy); P2["diff_eqw"] = eqw(S, S.ok_low_v.values - okg)
res["P2"] = P2

# ------------------------------------------------------------------ sensitivity checks (exploratory, mine)
sens = {}
# (a) skipped rows take the raw gut (cut 0) instead of the 30-label tuned gut; score unchanged
ok, _, _ = gate(S, s, fill_greedy, gutcol="ok_raw"); sens["P2_skip_to_raw_gut"] = bmean(S.ok_low_v - ok, S.q)
# (b) label-free score |g| and raw gut
S2 = S.assign(absg=S.g.abs()); ok, _, _ = gate(S2, s, fill_greedy, score="absg", gutcol="ok_raw"); sens["P2_absg_raw_gut"] = bmean(S.ok_low_v - ok, S.q)
# (c) near-unregularised logistic fits (C = 1e4)
Ru, _ = add_fits(R.drop(columns=["tuned", "conf"]), C=1e4); Ru["ok_tuned"] = (Ru.tuned == Ru.gold).astype(float)
Su = Ru[Ru.split == "test"].reset_index(drop=True); ok, _, _ = gate(Su, s, fill_greedy); sens["P2_unregularised_fit"] = bmean(Su.ok_low_v - ok, Su.q)
CHu = Su[Su.klass == "CHECK"]; sens["P1_unregularised_fit_rho"] = bratio(CHu.ok_low_v - CHu.ok_tuned, CHu.ok_med_v - CHu.ok_tuned, CHu.q)
# (d) oracle-ish upper bound for the gate: CONF-CAL at s but skipped rows take the better of tuned gut and medium? no: use the best
#     possible single-threshold gate on test rows (cut chosen on test) to bound how good any confidence gate could be at s
best = {}
for j, G in S.groupby("judge"):
    o = G.sort_values(["conf", "hfill"], ascending=[False, True]); t = o.med_tok.values; c = np.cumsum(t) / t.sum(); k = int(np.argmin(np.abs(c - s[j]))) + 1
    best[j] = round(100 * float(np.r_[o.ok_tuned.values[:k], o.ok_med_v.values[k:]].mean()), 2)
sens["conf_cal_acc_per_judge_strict"] = best
# (e) drop the 3 VerifyBench test items whose question sits inside a saved BBEH question, and the 10 BBEH prefix hits
leak3 = {"vb|1072", "vb|135", "vb|1833"}; leak10 = leak3 | {"vb|44", "vb|37", "vb|67", "vb|593", "vb|912", "vb|96", "vb|23"}
for nm, L in (("drop3", leak3), ("drop10", leak10)):
    C2 = CH[~CH.id.isin(L)]; S3 = S[~S.id.isin(L)].reset_index(drop=True); ok, _, _ = gate(S3, s, fill_greedy)
    sens[f"P1_rho_{nm}"] = bratio(C2.ok_low_v - C2.ok_tuned, C2.ok_med_v - C2.ok_tuned, C2.q); sens[f"P2_{nm}"] = bmean(S3.ok_low_v - ok, S3.q)
# (f) leave one benchmark out, P1 and P2
for b in S.bench.unique():
    C2 = CH[CH.bench != b]
    if len(C2): sens[f"P1_rho_without_{b}"] = bratio(C2.ok_low_v - C2.ok_tuned, C2.ok_med_v - C2.ok_tuned, C2.q)
    S3 = S[S.bench != b].reset_index(drop=True); s3 = {j: float(1 - G.low_tok.mean() / G.med_tok.mean()) for j, G in S3.groupby("judge")}
    ok, _, _ = gate(S3, s3, fill_greedy); sens[f"P2_without_{b}"] = bmean(S3.ok_low_v - ok, S3.q)
# (g) P1 with length-stopped medium rows counted as wrong rather than forced (worst case for medium) and as dropped
C2 = CH[CH.med_fin != "length"]; sens["P1_rho_drop_med_length"] = bratio(C2.ok_low_v - C2.ok_tuned, C2.ok_med_v - C2.ok_tuned, C2.q)
# (h) per-bench accuracy table
sens["acc_by_bench_judge"] = {f"{j}|{b}": dict(n=len(G), gut=round(100 * G.ok_tuned.mean(), 1), raw=round(100 * G.ok_raw.mean(), 1), low=round(100 * G.ok_low_v.mean(), 1),
                                               med=round(100 * G.ok_med_v.mean(), 1), tok_low=round(G.low_tok.mean()), tok_med=round(G.med_tok.mean()))
                              for (j, b), G in S.groupby(["judge", "bench"])}
res["sensitivity_exploratory"] = sens

# ------------------------------------------------------------------ controls
HOLc = dict(n=len(HO), low_minus_gut=bmean(HO.ok_low_v - HO.ok_tuned, HO.q), med_minus_gut=bmean(HO.ok_med_v - HO.ok_tuned, HO.q), low_minus_med=bmean(HO.ok_low_v - HO.ok_med_v, HO.q))
Du = S[S.dup & S.low_t07_v.notna()]; fl = (Du.low_v != Du.low_t07_v).astype(float)
res["controls"] = dict(HOL=HOLc, dup=dict(n=len(Du), flip=bmean(fl, Du.q), per_judge={j: round(100 * fl[Du.judge == j].mean(), 1) for j in J}))
res["low_minus_med"] = dict(all=bmean(S.ok_low_v - S.ok_med_v, S.q), **{k: bmean(G.ok_low_v - G.ok_med_v, G.q) for k, G in S.groupby("klass")})

# ------------------------------------------------------------------ row-level agreement with the frozen analysis output
F = pd.read_csv(f"{W}/out/rows.csv"); M = S.merge(F, on=["judge", "id"], suffixes=("", "_f"))
res["rows_vs_frozen"] = dict(n=len(M), tuned=int((M.tuned != M.tuned_f).sum()), low_v=int((M.low_v != M.low_v_f).sum()), med_v=int((M.med_v != M.med_v_f).sum()),
                             g_maxdiff=float((M.g - M.g_f).abs().max()), conf_maxdiff=float((M.conf - M.conf_f).abs().max()))
json.dump(res, open(f"{OUT}/a2_metrics.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
