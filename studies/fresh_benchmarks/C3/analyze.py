"""C3 frozen analysis ($0). Spec: EVAL.md C3 + section 5, PORTFOLIO.md section 2. Run from ROOT:
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/analyze.py          # real reads -> out/results.json, out/frame.csv
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/analyze.py --fake   # synthetic reads, shows the verdict is computed
Definitions (frozen before any judge read):
  open conf   CONF-CAL (credited, Janys and Ingrid): per judge x benchmark, K.fit_thr(g, gold) on the 30 cal rows, conf = |a + b g|,
              0 if b <= 0 (G05 rule). g = -margin = log P(accept or A) - log P(reject or B). Open score = mean of oss20, oss120, q36;
              gpt-oss score = mean of oss20, oss120; Qwen score = q36. An item needs all three open margins and a frontier g.
  frontier    |g| of the gpt-5.4-mini gut (G05 gut_parse). Gut verdict = g > 0 (cut 0). Reasoned verdict = parsed class; unparsed
              takes the gut verdict (G05 rule).
  rho         Spearman with ties broken by sha256("BRIEF35:C3:tie:<id>"), within benchmark, Fisher z (clip +-0.99), weights n - 3,
              benchmarks with n >= 20 scored items. Interval: question clusters resampled within benchmark, B 2,000, seed 0.
              Beside it: benchmark-resampled interval (benchmarks, then clusters within), not a gate.
  verdict     CONFIRMED: rho >= 0.40, lower > 0.20, gpt-oss rho >= 0.40, q36 rho >= 0.40, equal-weight rho > 0 (PORTFOLIO 2).
              NOT_CONFIRMED: upper < 0.20. Otherwise UNRESOLVED ("holds pooled, not in X" when only a family or weight check misses).
Secondaries (frozen): agreement split with open-to-open rho on the same items; rho partialled on both sides' gut correctness; frontier
gain (reasoned - gut, cut 0) for CHECK vs HOL metadata classes; AUROC of low open conf vs low frontier |g| for "frontier reasoning
changes the frontier verdict" with a paired difference; routing the frontier's reasoning to the lowest 25% / 50% within benchmark by
open conf vs frontier |g| vs RANDOM (expected value). Controls: permutation null (frontier |g| shuffled within benchmark, 2,000 draws);
noise floor from 20 items x 2 extra frontier gut samples; HTTP temperature log."""
import hashlib, json, os, sys
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
C3 = "overturn/gutpaper/promote/C3"; B, SEED, NMIN = 2000, 0, 20
J3 = ["oss20", "oss120", "q36"]
hh = lambda s: int(hashlib.sha256(s.encode()).hexdigest()[:15], 16)  # noqa: E731
VAL = {"CORRECT": 1, "INCORRECT": 0, "A": 1, "B": 0}
CHECK_CELLS = {("verifybench", None), ("felm", "math"), ("felm", "reasoning"), ("rmbench", "math"), ("rmbench", "code"), ("summedits", None)}
HOL_CELLS = {("felm", "writing_rec"), ("rmbench", "chat"), ("sciarena", None)}


def mclass(b, s):
    if (b, None) in CHECK_CELLS or (b, s) in CHECK_CELLS: return "CHECK"
    if (b, None) in HOL_CELLS or (b, s) in HOL_CELLS: return "HOL"
    return "OTHER"


def jl(p):
    out = []
    if os.path.exists(p):
        for l in open(p):
            if l.strip():
                try: out.append(json.loads(l))
                except json.JSONDecodeError: pass
    return out


# ------------------------------------------------------------------ frame
def load_items():
    I = pd.read_json(f"{C3}/data/items.jsonl", lines=True)
    I["mcls"] = [mclass(b, s) for b, s in zip(I.bench, I.raw_subset)]
    return I[["id", "qid", "bench", "raw_subset", "mcls", "format", "label", "role"]].rename(columns={"label": "gold"})


def real_reads(I):
    for j in J3:
        R = pd.DataFrame(jl(f"{C3}/raw/{j}__gut.jsonl"))
        R = R.drop_duplicates("item_id", keep="last").set_index("item_id") if len(R) else pd.DataFrame(columns=["margin"])
        I[f"g_{j}"] = I.id.map(-pd.to_numeric(R["margin"], errors="coerce")) if len(R) else np.nan
    G = pd.DataFrame(jl(f"{C3}/raw/gut.jsonl")); Rr = pd.DataFrame(jl(f"{C3}/raw/rsn.jsonl"))
    for X in (G, Rr):
        if len(X) and "error" in X: X.drop(X.index[X.error.notna()], inplace=True)
    G = G.drop_duplicates("item_key", keep="last").set_index("item_key") if len(G) else pd.DataFrame(columns=["g", "cls", "text"])
    Rr = Rr.drop_duplicates("item_key", keep="last").set_index("item_key") if len(Rr) else pd.DataFrame(columns=["cls", "usage", "finish"])
    I["fg"] = I.id.map(G.g); I["f_has_gut"] = I.id.isin(G.index); I["f_has_rsn"] = I.id.isin(Rr.index)
    I["frcls"] = I.id.map(Rr.cls); I["f_out"] = I.id.map(Rr.usage.map(lambda u: (u or {}).get("completion_tokens"))) if len(Rr) else np.nan
    I["f_finish"] = I.id.map(Rr.finish) if len(Rr) else None
    noise = {}
    for k in (1, 2):
        N = pd.DataFrame(jl(f"{C3}/raw/gut_s{k}.jsonl"))
        if len(N) and "error" in N: N = N[N.error.isna()]
        noise[k] = N.drop_duplicates("item_key", keep="last").set_index("item_key") if len(N) else None
    return I, G, noise


def fake_reads(I, seed=7):
    """Synthetic reads: a shared item difficulty drives every judge's |g| (true rho near 0.5), plus judge noise."""
    rng = np.random.default_rng(seed); n = len(I); d = rng.normal(0, 1, n); s = np.where(rng.random(n) < 0.8, 2 * I.gold - 1, 1 - 2 * I.gold)
    for j in J3: I[f"g_{j}"] = s * np.abs(2 + 2 * d + rng.normal(0, 1.5, n)) + rng.normal(0, 0.3, n)
    I["fg"] = s * np.abs(np.round(2 + 3 * d + rng.normal(0, 2, n), 1)); I.loc[I.role == "cal", "fg"] = np.nan
    I["f_has_gut"] = I.role != "cal"; I["f_has_rsn"] = I.role != "cal"
    flip = rng.random(n) < 1 / (1 + np.exp(np.abs(I.fg.fillna(0)) - 1))
    rv = np.where(flip, 1 - (I.fg > 0), (I.fg > 0)).astype(int)
    I["frcls"] = np.where(I.format == "pairwise", np.where(rv == 1, "A", "B"), np.where(rv == 1, "CORRECT", "INCORRECT"))
    I["f_out"] = rng.integers(50, 800, n); I["f_finish"] = "stop"
    return I, None, {1: None, 2: None}


def add_conf(I):
    fits = {}
    for j in J3:
        conf = np.full(len(I), np.nan); tuned = np.full(len(I), np.nan)
        for b, s in I.groupby("bench"):
            c = s[s.role == "cal"]; a, bb, thr, ok = K.fit_thr(c[f"g_{j}"].values, c.gold.values); fits[f"{j}|{b}"] = dict(a=a, b=bb, thr=thr, ok=ok)
            g = s[f"g_{j}"].values
            conf[s.index] = np.where(np.isfinite(g), np.abs(a + bb * g) if (ok and np.isfinite(bb)) else 0.0, np.nan)
            tuned[s.index] = np.where(np.isfinite(g), (g > thr).astype(float), np.nan)
        I[f"c_{j}"] = conf; I[f"t_{j}"] = tuned
    I["open"] = I[[f"c_{j}" for j in J3]].mean(1, skipna=False)
    I["open_oss"] = I[["c_oss20", "c_oss120"]].mean(1, skipna=False); I["open_q36"] = I["c_q36"]
    I["fabs"] = I.fg.abs(); I["tie"] = [hh(f"BRIEF35:C3:tie:{i}") for i in I.id]
    I["f_gut"] = (I.fg > 0).astype(float).where(I.fg.notna())
    I["f_rsn"] = I.frcls.map(VAL); I["f_rsn_unparsed"] = I.f_rsn.isna() & I.f_has_rsn; I["f_rsn"] = I.f_rsn.fillna(I.f_gut)
    I["open_vote"] = ((I[[f"g_{j}" for j in J3]] > 0).sum(1) >= 2).astype(float)
    I["f_ok"] = (I.f_gut == I.gold).astype(float); I["open_ok"] = (I.open_vote == I.gold).astype(float)
    I["agree"] = (I.open_vote == I.f_gut).astype(int)
    I["changed"] = (I.f_rsn != I.f_gut).astype(int)
    return I, fits


# ------------------------------------------------------------------ statistics
def rk(x, tie):
    o = np.lexsort((tie, x)); r = np.empty(len(x)); r[o] = np.arange(len(x)); return r


def sp(x, y, tie):
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0: return np.nan
    return float(np.corrcoef(rk(x, tie), rk(y, tie))[0, 1])


def fisher(S, a, b="fabs", eq=False, nmin=NMIN):
    zs, ws, per = [], [], {}
    for bn, s in S.groupby("bench"):
        if len(s) < nmin: continue
        r = sp(s[a].values, s[b].values, s.tie.values)
        if not np.isfinite(r): continue
        per[bn] = (len(s), r); zs.append(np.arctanh(np.clip(r, -0.99, 0.99))); ws.append(1.0 if eq else len(s) - 3)
    if not ws: return np.nan, per
    return float(np.tanh(np.average(zs, weights=ws))), per


def draws(S, rng, by_bench=False):
    """Indices of one bootstrap draw: question clusters resampled within benchmark (and benchmarks first if by_bench)."""
    groups = {bn: [s.index.values[s.qid.values == q] for q in pd.unique(s.qid.values)] for bn, s in S.groupby("bench")}
    names = sorted(groups)
    while True:
        pick = [names[i] for i in rng.integers(0, len(names), len(names))] if by_bench else names
        out = []
        for k, bn in enumerate(pick):
            cl = groups[bn]; idx = np.concatenate([cl[i] for i in rng.integers(0, len(cl), len(cl))])
            out.append((f"{bn}#{k}" if by_bench else bn, idx))
        yield out


def boot_stat(S, fn, by_bench=False, nb=B):
    rng = np.random.default_rng(SEED); g = draws(S, rng, by_bench); vals = []
    for _ in range(nb):
        parts = next(g); X = pd.concat([S.loc[idx].assign(bench=bn) for bn, idx in parts], ignore_index=True); vals.append(fn(X))
    v = np.array(vals, float); v = v[np.isfinite(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else [np.nan, np.nan]


def rho_block(S, a, b="fabs", nmin=NMIN, bench_ci=False):
    r, per = fisher(S, a, b, nmin=nmin)
    out = dict(rho=r, ci=boot_stat(S, lambda X: fisher(X, a, b, nmin=nmin)[0]), n=int(len(S)),
               per_bench={k: dict(n=v[0], rho=round(v[1], 3)) for k, v in per.items()})
    if bench_ci: out["ci_bench_resampled"] = boot_stat(S, lambda X: fisher(X, a, b, nmin=nmin)[0], by_bench=True)
    return out


def resid(S, a, covs):
    from scipy.stats import rankdata
    out = pd.Series(np.nan, index=S.index)
    for _, s in S.groupby("bench"):
        y = rankdata(s[a]); X = np.column_stack([np.ones(len(s))] + [s[c].values.astype(float) for c in covs])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]; out.loc[s.index] = y - X @ beta
    return out


def partial_rho(X):
    X = X.assign(ra=resid(X, "open", ["f_ok", "open_ok"]), rb=resid(X, "fabs", ["f_ok", "open_ok"]))
    return fisher(X, "ra", "rb")[0]


def auc_pair(X):
    y = X.changed.values
    if y.min() == y.max(): return np.nan, np.nan
    return roc_auc_score(y, -X.open.values), roc_auc_score(y, -X.fabs.values)


def route_acc(X, score, share):
    """Within benchmark, send the lowest-`score` share of items to frontier reasoning (ties by hash); the rest keep the frontier gut."""
    acc = []
    for _, s in X.groupby("bench"):
        k = int(round(share * len(s))); o = np.lexsort((s.tie.values, s[score].values)); use = np.zeros(len(s), bool); use[o[:k]] = True
        acc.append(np.where(use, s.f_rsn.values == s.gold.values, s.f_gut.values == s.gold.values).astype(float))
    return float(np.concatenate(acc).mean())


def route_random(X, share):
    acc = []
    for _, s in X.groupby("bench"):
        k = int(round(share * len(s))); p = k / len(s)
        acc.append(p * (s.f_rsn == s.gold).astype(float).values + (1 - p) * (s.f_gut == s.gold).astype(float).values)
    return float(np.concatenate(acc).mean())


def analyze(I, G=None, noise=None, fake=False):
    I, fits = add_conf(I)
    T = I[I.role == "scored"].copy()
    res = dict(fake=fake, n_scored_items=int(len(T)))
    # parse and coverage
    res["parse"] = {j: dict(all=float(I[f"g_{j}"].notna().mean()), by_bench=I.groupby("bench")[f"g_{j}"].apply(lambda v: round(float(v.notna().mean()), 3)).to_dict()) for j in J3}
    res["parse"]["frontier_gut_g"] = float(T.fg.notna().mean()); res["parse"]["frontier_rsn_unparsed"] = int(T.f_rsn_unparsed.sum())
    res["parse"]["frontier_rsn_missing"] = int((~T.f_has_rsn).sum())
    res["slope_bad"] = [k for k, v in fits.items() if not v["ok"]]
    S = T[T.open.notna() & T.fg.notna()].copy().reset_index(drop=True)
    res["n_primary"] = int(len(S)); res["n_dropped"] = int(len(T) - len(S))
    res["bench_in"] = {b: int(n) for b, n in S.bench.value_counts().items() if n >= NMIN}
    # primary and families
    res["primary"] = rho_block(S, "open", bench_ci=True)
    res["oss"] = rho_block(S, "open_oss"); res["q36"] = rho_block(S, "open_q36")
    eqf = lambda X: fisher(X, "open", eq=True)[0]  # noqa: E731
    res["equal_weight"] = dict(rho=eqf(S), ci=boot_stat(S, eqf))
    res["pooled_rho"] = sp(S.open.values, S.fabs.values, S.tie.values)
    res["per_judge"] = {j: rho_block(S, f"c_{j}") for j in J3}
    res["open_to_open"] = rho_block(S, "open_oss", "open_q36")
    # permutation null
    rng = np.random.default_rng(SEED); obs = res["primary"]["rho"]; null = []
    for _ in range(B):
        X = S.copy(); X["fabs"] = X.groupby("bench").fabs.transform(lambda v: rng.permutation(v.values)); null.append(fisher(X, "open")[0])
    null = np.array(null)
    res["perm_null"] = dict(mean=float(null.mean()), q=[float(np.percentile(null, 2.5)), float(np.percentile(null, 97.5))],
                            p_one_sided=float((np.sum(null >= obs) + 1) / (B + 1)))
    res["ties"] = dict(fabs_tied_share=float(S.fabs.duplicated(keep=False).mean()), fabs_at_cap=float((S.fabs > 27.6).mean()),
                       open_tied_share=float(S.open.duplicated(keep=False).mean()))
    # verdict
    p = res["primary"]; misses = []
    if res["oss"]["rho"] < 0.40: misses.append("gpt-oss")
    if res["q36"]["rho"] < 0.40: misses.append("Qwen")
    if not res["equal_weight"]["rho"] > 0: misses.append("equal benchmark weights")
    if p["rho"] >= 0.40 and p["ci"][0] > 0.20 and not misses: v = "CONFIRMED"
    elif p["ci"][1] < 0.20: v = "NOT_CONFIRMED"
    else: v = "UNRESOLVED"
    res["verdict"] = v; res["family_misses"] = misses
    res["pooled_bar_met"] = bool(p["rho"] >= 0.40 and p["ci"][0] > 0.20)
    # secondaries: agreement split
    ag = {}
    for nm, m in (("agree", S.agree == 1), ("disagree", S.agree == 0)):
        X = S[m]
        ag[nm] = dict(n=int(len(X)), within=rho_block(X, "open", nmin=5), pooled=sp(X.open.values, X.fabs.values, X.tie.values),
                      pooled_ci=boot_stat(X, lambda Y: sp(Y.open.values, Y.fabs.values, Y.tie.values)),
                      open_to_open_within=rho_block(X, "open_oss", "open_q36", nmin=5),
                      open_to_open_pooled=sp(X.open_oss.values, X.open_q36.values, X.tie.values),
                      open_to_open_pooled_ci=boot_stat(X, lambda Y: sp(Y.open_oss.values, Y.open_q36.values, Y.tie.values)))
    res["agreement_split"] = ag
    # correctness partial
    res["partial_correctness"] = dict(rho=partial_rho(S), ci=boot_stat(S, partial_rho))
    # frontier gain by metadata class
    q = S.qid.values; gain = {}
    d = ((S.f_rsn == S.gold).astype(float) - (S.f_gut == S.gold).astype(float)).values
    for c in ("CHECK", "HOL", "OTHER", None):
        m = (S.mcls == c).values if c else np.ones(len(S), bool)
        if m.sum() == 0: continue
        gain[c or "all"] = dict(n=int(m.sum()), gut=float((S.f_gut == S.gold)[m].mean()), rsn=float((S.f_rsn == S.gold)[m].mean()),
                                gain=[float(x) for x in K.boot(d[m], q[m], 0, B)])
    a, h = (S.mcls == "CHECK").values, (S.mcls == "HOL").values
    if a.sum() and h.sum():
        ci, _, _ = K.contrast(d, q, a, h, B); gain["CHECK_minus_HOL"] = [float(x) for x in ci]
    gain["by_bench"] = {b: dict(n=int(len(s)), gain=round(float(((s.f_rsn == s.gold).astype(float) - (s.f_gut == s.gold).astype(float)).mean()), 4))
                        for b, s in S.groupby("bench")}
    res["frontier_gain"] = gain
    # open judges' own gut accuracy (tuned) for reference
    res["acc"] = dict(frontier_gut=float(S.f_ok.mean()), frontier_rsn=float((S.f_rsn == S.gold).mean()),
                      open_tuned={j: float((S[f"t_{j}"] == S.gold).mean()) for j in J3}, open_vote_cut0=float(S.open_ok.mean()))
    # AUROC for "frontier reasoning changes the verdict"
    res["changed"] = dict(n=int(S.changed.sum()), share=float(S.changed.mean()))
    ao, af = auc_pair(S)
    res["auroc_change"] = dict(open=ao, frontier=af, diff=ao - af if np.isfinite(ao) else np.nan,
                               ci_open=boot_stat(S, lambda X: auc_pair(X)[0]), ci_frontier=boot_stat(S, lambda X: auc_pair(X)[1]),
                               ci_diff=boot_stat(S, lambda X: (lambda u: u[0] - u[1])(auc_pair(X))))
    # routing (credited cascade, exploratory in G05, frozen secondary here)
    rt = dict(always_gut=float(S.f_ok.mean()), always_rsn=float((S.f_rsn == S.gold).mean()))
    for share in (0.25, 0.50):
        k = f"{int(share * 100)}%"
        rt[k] = dict(open=route_acc(S, "open", share), frontier=route_acc(S, "fabs", share), random=route_random(S, share),
                     open_minus_frontier_ci=boot_stat(S, lambda X: route_acc(X, "open", share) - route_acc(X, "fabs", share)),
                     open_minus_random_ci=boot_stat(S, lambda X: route_acc(X, "open", share) - route_random(X, share)))
    res["routing"] = rt
    # frontier tokens
    res["frontier_out_tokens"] = dict(mean=float(pd.to_numeric(S.f_out, errors="coerce").mean()),
                                      by_class=S.groupby("mcls").f_out.apply(lambda v: round(float(pd.to_numeric(v, errors="coerce").mean()), 1)).to_dict())
    # noise floor (frontier gut, 20 items x 2 extra samples)
    nf = {}
    if G is not None and noise and all(noise.get(k) is not None for k in (1, 2)):
        for k in (1, 2):
            N = noise[k]; ids = [i for i in N.index if i in G.index]
            g0 = G.loc[ids, "g"].astype(float); g1 = N.loc[ids, "g"].astype(float)
            ok = g0.notna() & g1.notna()
            nf[f"s{k}"] = dict(n=len(ids), text_identical=float((G.loc[ids, "text"].values == N.loc[ids, "text"].values).mean()),
                               g_identical=float((g0[ok] == g1[ok]).mean()), verdict_flip=float(((g0[ok] > 0) != (g1[ok] > 0)).mean()),
                               abs_dg_median=float((g0[ok].abs() - g1[ok].abs()).abs().median()),
                               spearman_abs=float(pd.Series(g0[ok].abs().values).corr(pd.Series(g1[ok].abs().values), method="spearman")))
        ids = [i for i in noise[1].index if i in noise[2].index]
        a1, a2 = noise[1].loc[ids, "g"].astype(float), noise[2].loc[ids, "g"].astype(float)
        nf["s1_vs_s2_g_identical"] = float((a1 == a2).mean())
    res["noise_floor"] = nf
    hl = jl(f"{C3}/raw/http_log.jsonl")
    if hl:
        H = pd.DataFrame(hl); H["temperature"] = H.temperature.astype(str)
        res["http"] = H.groupby(["effort", "temperature", "status"]).size().reset_index(name="n").to_dict("records")
    return res, S


def main(fake):
    I = load_items()
    if fake: I, G, noise = fake_reads(I)
    else: I, G, noise = real_reads(I)
    res, S = analyze(I, G, noise, fake)
    os.makedirs(f"{C3}/out", exist_ok=True); tag = "_fake" if fake else ""
    S.to_csv(f"{C3}/out/frame{tag}.csv", index=False)
    js = json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    open(f"{C3}/out/results{tag}.json", "w").write(js); print(js)


if __name__ == "__main__":
    main("--fake" in sys.argv)
