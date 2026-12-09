"""BRIEF34 Stage A frozen analysis (PROTOCOL.md 2.4 to 2.8). Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/frozen_a.py --selftest   # synthetic difficulty labels only
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/frozen_a.py --dev        # discovery: dev half, writes A/out/dev_*.{csv,json}
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/frozen_a.py --heldout    # once: held-out half with the frozen dev order
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/frozen_a.py --heldout --perm 1000   # same, plus the permutation floor
Imports overturn/checkroute/analysis/frozen.py::frame() and the kit unchanged."""
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F  # noqa: E402
sys.path.insert(0, "overturn/gutaxes/A/code"); import labels_io  # noqa: E402
K = F.K; M = K.M; B = 2000; SEED = 0
A = "overturn/gutaxes/A"; OUT = f"{A}/out"
DEV = ["writingprefbench", "mtbench", "mtbench_math_verdicts", "rewardbench2", "bbeh", "bff", "processbench", "judgebench"]
HELD = ["xstest", "helpsteer3", "ppe", "healthbench", "financebench", "legalbench"]
LEVELS = ("EASY", "MEDIUM", "HARD"); TARGET = 0.30; MIN_DEV = 100; MIN_A1 = 50
PARTS = ("C", "D", "CD", "CL", "L", "CF", "RANDOM")
OSS, QWEN = ("oss20", "oss120"), ("q36",)
H64 = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
pt = lambda t: [round(100 * float(v), 2) for v in t]  # noqa: E731


# ------------------------------------------------------------------------------------------------ inputs
_BASE = {}
def base():
    """BRIEF33 frame (tuned gut, checkability labels) plus features, computed once."""
    if "T" in _BASE: return _BASE["T"].copy()
    T = F.frame(F.read_labels())
    Fe = pd.read_parquet(f"{A}/data/features.parquet")[["item_key", "len_chars", "len_t", "feat_t", "feat_score"]]
    T = T.merge(Fe, on="item_key", how="left", validate="many_to_one")
    assert T.len_t.notna().all() and T.feat_t.notna().all()
    T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]; T["tok"] = T.rsn_tokens.fillna(0).astype(float)
    T["C"] = T.label; T["chk"] = T.klass == "REASONING"             # checkable = REASONING or MIXED (BRIEF33 fold)
    T["L"] = "L" + T.len_t.astype(int).astype(str); T["CL"] = T.C + "|" + T.L
    T["CF"] = T.C + "|F" + T.feat_t.astype(int).astype(str); T["RANDOM"] = "ALL"
    u = pd.Series(sorted(T.uid.unique())); h = u.map(lambda x: H64("BRIEF34:fill:" + x))
    rank = pd.Series(np.argsort(np.argsort(h.values, kind="stable"), kind="stable"), index=u.values)
    T["fill"] = T.uid.map(rank).astype(int)                          # position of the uid in sha256("BRIEF34:fill:<uid>") order
    T["half"] = np.where(T.bench.isin(DEV), "dev", np.where(T.bench.isin(HELD), "held", "none"))
    assert (T.half != "none").all()
    _BASE["T"] = T; return T.copy()

def with_diff(T, Ld):
    """Join difficulty labels (uid, diff) by uid. Missing -> MEDIUM, counted."""
    T = T.drop(columns=[c for c in ("D", "CD", "diff_missing") if c in T]).merge(Ld[["uid", "diff"]].rename(columns={"diff": "D"}),
                                                                                on="uid", how="left")
    T["diff_missing"] = T.D.isna(); T["D"] = T.D.fillna("MEDIUM"); T["CD"] = T.C + "|" + T.D
    return T


# ------------------------------------------------------------------------------------------------ routers
def ratios(Dv, col):
    """cell -> dev gain per read / dev mean rsn_tokens per read. Cells with < 100 dev reads take their C class's dev ratio
    (partitions without a C component take the pooled dev ratio)."""
    g = Dv.groupby(col).agg(gain=("d", "mean"), tok=("tok", "mean"), n=("d", "size"))
    r = (g.gain / g.tok).to_dict()
    cr = Dv.groupby("C").agg(gain=("d", "mean"), tok=("tok", "mean")); cr = (cr.gain / cr.tok).to_dict()
    pooled = float(Dv.d.mean() / Dv.tok.mean())
    for c, n in g.n.items():
        if n < MIN_DEV: r[c] = cr.get(c.split("|")[0], pooled) if col in ("CD", "CL", "CF") else pooled
    return r, cr, pooled

def order_of(cells, rat):
    r, cr, pooled = rat
    def val(c):
        if c in r: return r[c]
        return cr.get(c.split("|")[0], pooled) if "|" in c else pooled      # a cell unseen on dev
    return sorted(set(cells), key=lambda c: (val(c), c))

def route_at(H, col, rat, target=TARGET, unit="tok"):
    """Whole cells to the tuned gut in dev order until the next would pass the target share; then uids of that cell in
    sha256('BRIEF34:fill:<uid>') order. Returns (ok vector, skip mask, saved share). Reads rsn_tokens, never gold."""
    w = H.tok.values if unit == "tok" else np.ones(len(H)); tot = w.sum(); cap = target * tot
    cells = H[col].values; skip = np.zeros(len(H), bool); used = 0.0
    for c in order_of(cells, rat):
        m = cells == c; t = w[m].sum()
        if used + t <= cap + 1e-9: skip |= m; used += t; continue
        fr = H.fill.values[m]; uq, inv = np.unique(fr, return_inverse=True)
        cum = used + np.cumsum(np.bincount(inv, weights=w[m]))
        keep = uq[cum <= cap + 1e-9]; idx = np.where(m)[0]; skip[idx[np.isin(fr, keep)]] = True
        break
    ok = np.where(skip, H["ok_TUNED-GUT"].values, H["ok_ALWAYS-R"].values)
    return ok, skip, float(w[skip].sum() / tot)

def all_routers(Dv, H, unit="tok", parts=PARTS):
    out = {}
    for p in parts:
        ok, skip, s = route_at(H, p, ratios(Dv, p), unit=unit); out[p] = dict(ok=ok, skip=skip, saved=s)
    return out


# ------------------------------------------------------------------------------------------------ estimators
def boot(x, q): return K.boot(np.asarray(x, float), np.asarray(q), SEED, B)

def pval(draws):
    v = np.asarray(draws)[1:]; return float((1 + (v <= 0).sum()) / (len(v) + 1))

def a1(S, col="D", hi="HARD", lo="EASY", weights="min", boot_=True, by="bench"):
    """gain(hi) - gain(lo) per benchmark, averaged with weights = the smaller cell's reads, over benchmarks with >= 50 reads in
    both cells; each benchmark's question clusters drawn separately. Returns (point, lo, hi), p, per-benchmark rows."""
    rows, num, den = [], None, 0.0
    for b, G in S.groupby(by):
        h = (G[col] == hi).values; e = (G[col] == lo).values; nh, ne = int(h.sum()), int(e.sum())
        if nh < MIN_A1 or ne < MIN_A1:
            rows.append(dict(bench=b, n_hi=nh, n_lo=ne, used=False)); continue
        x = G.d.values
        if boot_:
            W = M.cluster_weights(G.qcluster.values, B, SEED)
            v = (W[:, h] * x[h]).sum(1) / np.maximum(W[:, h].sum(1), 1e-12) - (W[:, e] * x[e]).sum(1) / np.maximum(W[:, e].sum(1), 1e-12)
        else:
            v = np.array([x[h].mean() - x[e].mean()])
        w = min(nh, ne) if weights == "min" else 1.0
        num = w * v if num is None else num + w * v; den += w
        c = M.ci(v) if boot_ else (v[0], np.nan, np.nan)
        rows.append(dict(bench=b, n_hi=nh, n_lo=ne, used=True, weight=w, gain_hi=round(100 * x[h].mean(), 2),
                         gain_lo=round(100 * x[e].mean(), 2), diff=pt(c)))
    if num is None: return (np.nan,) * 3, np.nan, rows
    v = num / den
    return (M.ci(v) if boot_ else (float(v[0]), np.nan, np.nan)), (pval(v) if boot_ else np.nan), rows

def paired(S, oka, okb):
    x = oka - okb; c = boot(x, S.qcluster.values); W = M.cluster_weights(S.qcluster.values, B, SEED)
    v = (W * x).sum(1) / np.maximum(W.sum(1), 1e-12)
    return c, pval(v)

def holm(ps, alpha=0.025):
    """Holm step-down over a dict name -> p. Returns name -> significant."""
    items = sorted(ps.items(), key=lambda kv: kv[1]); res = {k: False for k in ps}; m = len(items)
    for i, (k, p) in enumerate(items):
        if p <= alpha / (m - i): res[k] = True
        else: break
    return res


# ------------------------------------------------------------------------------------------------ one half
def shape(S):
    rows = []
    for k, Sk in [("HOLISTIC", S[S.C == "HOLISTIC"]), ("MIXED", S[S.C == "MIXED"]), ("REASONING", S[S.C == "REASONING"]),
                  ("CHECKABLE", S[S.chk])]:
        for lev in LEVELS + ("ALL",):
            G = Sk if lev == "ALL" else Sk[Sk.D == lev]
            if not len(G): rows.append(dict(klass=k, diff=lev, n_rows=0)); continue
            q = G.qcluster.values; tuned = boot(G["ok_TUNED-GUT"], q); rsn = boot(G["ok_ALWAYS-R"], q); gain = boot(G.d, q)
            err = 1 - tuned[0]
            rows.append(dict(klass=k, diff=lev, n_rows=len(G), n_items=G.item_key.nunique(), n_q=G.qcluster.nunique(),
                             tuned=pt(tuned), reasoned=pt(rsn), gain=pt(gain), gain_share_of_gut_errors=round(gain[0] / err, 4) if err > 0 else np.nan,
                             truncated_share=round(float((G.finish == "length").mean()), 4)))
    return pd.DataFrame(rows)

def routers_table(S, R, Rc):
    q = S.qcluster.values; okR = S["ok_ALWAYS-R"].values; rows = []
    for nm, ok, saved in ([("ALWAYS-R", okR, 0.0), ("TUNED-GUT", S["ok_TUNED-GUT"].values, 1.0),
                           ("CLAUDE-ROUTE (BRIEF33, natural cut)", S["ok_CLAUDE-ROUTE"].values,
                            float((S.tok * S.skip_claude).sum() / S.tok.sum()))]
                          + [(f"{p}@30", R[p]["ok"], R[p]["saved"]) for p in PARTS]):
        rows.append(dict(router=nm, tokens_saved=round(100 * saved, 2), acc=pt(boot(ok, q)), minus_ALWAYS=pt(boot(ok - okR, q))))
    for p in PARTS:
        rows.append(dict(router=f"{p}@30calls", tokens_saved=round(100 * float((S.tok.values * Rc[p]["skip"]).sum() / S.tok.sum()), 2),
                         calls_saved=round(100 * Rc[p]["saved"], 2), acc=pt(boot(Rc[p]["ok"], q)), minus_ALWAYS=pt(boot(Rc[p]["ok"] - okR, q))))
    pairs_ = [("CD", "C"), ("D", "C"), ("CD", "CL"), ("CF", "C"), ("CL", "C"), ("L", "C"), ("D", "RANDOM"), ("C", "RANDOM")]
    con = [dict(contrast=f"{a}@30 - {b}@30", value=pt(boot(R[a]["ok"] - R[b]["ok"], q)), discordant=round(float((R[a]["ok"] != R[b]["ok"]).mean()), 4))
           for a, b in pairs_]
    con += [dict(contrast=f"{a}@30calls - {b}@30calls", value=pt(boot(Rc[a]["ok"] - Rc[b]["ok"], q))) for a, b in pairs_[:3]]
    return pd.DataFrame(rows), pd.DataFrame(con)

def estimates(Dv, S, R=None, boot_=True):
    """A1, A2a, A2b, A2c on half S (order learned on Dv). With boot_=False returns points only (permutation floor)."""
    R = R or all_routers(Dv, S, parts=("C", "D", "CD", "CF"))
    chk = S[S.chk]
    a1c, a1p, a1rows = a1(chk, boot_=boot_)
    okR = S["ok_ALWAYS-R"].values
    diffs = dict(A2a=R["CD"]["ok"] - okR, A2b=R["CD"]["ok"] - R["C"]["ok"], A2c=R["D"]["ok"] - R["C"]["ok"], CF=R["CF"]["ok"] - R["C"]["ok"])
    out = dict(A1=dict(ci=a1c, p=a1p, rows=a1rows))
    for k, x in diffs.items():
        out[k] = dict(zip(("ci", "p"), paired(S, x, 0 * x))) if boot_ else dict(ci=(float(x.mean()), np.nan, np.nan), p=np.nan)
    out["_R"] = R; out["_diffs"] = diffs
    return out

def subgroup_checks(Dv, S, est):
    """Point estimates of A1 and A2 in the versions a 'holds' must agree with (PROTOCOL 2.6)."""
    chk = S[S.chk]; diffs = est["_diffs"]; res = {}
    def a2pt(mask): return {k: (float(diffs[k][mask].mean()) if mask.any() else np.nan) for k in ("A2a", "A2b", "A2c", "CF")}
    g1, g0 = (S.gold == 1).values, (S.gold == 0).values
    a1g1 = a1(chk[chk.gold == 1], boot_=False)[0][0]; a1g0 = a1(chk[chk.gold == 0], boot_=False)[0][0]
    p1, p0 = a2pt(g1), a2pt(g0)
    res["gold_balanced"] = dict(A1=np.nanmean([a1g1, a1g0]), **{k: np.nanmean([p1[k], p0[k]]) for k in p1})
    for fam, js in (("gpt-oss", OSS), ("qwen", QWEN)):
        m = S.juror.isin(js).values
        res[fam] = dict(A1=a1(chk[chk.juror.isin(js)], boot_=False)[0][0], **a2pt(m))
    # without LegalBench: refill on the remaining held-out rows with the same dev order (matched 30% on what remains)
    Sx = S[S.bench != "legalbench"].reset_index(drop=True)
    if len(Sx) < len(S):
        Rx = all_routers(Dv, Sx, parts=("C", "D", "CD", "CF")); okR = Sx["ok_ALWAYS-R"].values
        res["without_legalbench"] = dict(A1=a1(Sx[Sx.chk], boot_=False)[0][0], A2a=float((Rx["CD"]["ok"] - okR).mean()),
                                         A2b=float((Rx["CD"]["ok"] - Rx["C"]["ok"]).mean()), A2c=float((Rx["D"]["ok"] - Rx["C"]["ok"]).mean()),
                                         CF=float((Rx["CF"]["ok"] - Rx["C"]["ok"]).mean()),
                                         saved=dict(C=Rx["C"]["saved"], D=Rx["D"]["saved"], CD=Rx["CD"]["saved"]))
    # benchmarks weighted equally
    eq = {}
    for k in ("A2a", "A2b", "A2c", "CF"):
        per = [float(diffs[k][(S.bench == b).values].mean()) for b in sorted(S.bench.unique())]; eq[k] = float(np.mean(per))
    a1rows = [r for r in est["A1"]["rows"] if r.get("used")]
    eq["A1"] = float(np.mean([r["diff"][0] / 100 for r in a1rows])) if a1rows else np.nan
    res["equal_weight"] = eq
    # per benchmark points and sign agreement
    pb = {}
    for b in sorted(S.bench.unique()):
        m = (S.bench == b).values; r1 = [r for r in est["A1"]["rows"] if r["bench"] == b]
        pb[b] = dict(A1=(r1[0]["diff"][0] / 100 if r1 and r1[0].get("used") else np.nan), **a2pt(m))
    res["per_bench"] = pb
    return res

def run_half(T, Dv, S, tag):
    """Every table for half S, order learned on Dv. Writes A/out/{tag}_*.csv and returns the summary dict."""
    t0 = time.time(); R = all_routers(Dv, S); Rc = all_routers(Dv, S, unit="calls")
    est = estimates(Dv, S, R=R); sub = subgroup_checks(Dv, S, est)
    sh = shape(S); rt, con = routers_table(S, R, Rc)
    sh.to_csv(f"{OUT}/{tag}_shape.csv", index=False); rt.to_csv(f"{OUT}/{tag}_routers.csv", index=False)
    con.to_csv(f"{OUT}/{tag}_contrasts.csv", index=False)
    pd.DataFrame(est["A1"]["rows"]).to_csv(f"{OUT}/{tag}_a1_bench.csv", index=False)
    # per benchmark: gain by level (checkable and holistic) and router contrasts on that benchmark's rows (routers fixed)
    bb = []
    for b, G in S.groupby("bench"):
        m = (S.bench == b).values; q = G.qcluster.values
        r = dict(bench=b, n_rows=len(G), share_holistic=round(float((G.C == "HOLISTIC").mean()), 4))
        for lev in LEVELS:
            for k, Gk in (("chk", G[G.chk]), ("hol", G[G.C == "HOLISTIC"])):
                Gl = Gk[Gk.D == lev]; r[f"n_{k}_{lev}"] = len(Gl)
                r[f"gain_{k}_{lev}"] = pt(boot(Gl.d, Gl.qcluster.values)) if len(Gl) >= 30 else None
            r[f"share_{lev}"] = round(float((G.D == lev).mean()), 4)
        for nm, x in (("CD-C", R["CD"]["ok"] - R["C"]["ok"]), ("D-C", R["D"]["ok"] - R["C"]["ok"]), ("CD-ALWAYS", R["CD"]["ok"] - S["ok_ALWAYS-R"].values)):
            r[nm] = pt(boot(x[m], q))
        for p in ("C", "D", "CD"): r[f"saved_{p}"] = round(100 * float((S.tok.values * R[p]["skip"])[m].sum() / G.tok.sum()), 2)
        bb.append(r)
    pd.DataFrame(bb).to_csv(f"{OUT}/{tag}_by_bench.csv", index=False)
    # truncation and the A1 rerun without truncated reasoned reads
    chk = S[S.chk]; ntr = chk[chk.finish != "length"]
    trunc = dict(share_length_all=round(float((S.finish == "length").mean()), 4), share_length_checkable=round(float((chk.finish == "length").mean()), 4),
                 A1_without_truncated=pt(a1(ntr)[0]))
    # credited control (exploratory, Ingrid's and Janys's lanes): A1 within terciles of the gut margin |g|, juror x subset
    gm = S.g.abs(); S2 = S.assign(mt=gm.groupby([S.juror, S.cell]).transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False)))
    ctrl = {f"margin_t{int(t)}": pt(a1(S2[S2.chk & (S2.mt == t)])[0]) for t in sorted(S2.mt.dropna().unique())}
    summ = dict(tag=tag, n_rows=len(S), n_checkable=int(S.chk.sum()), n_holistic=int((S.C == "HOLISTIC").sum()), n_q=int(S.qcluster.nunique()),
                diff_missing_rows=int(S.diff_missing.sum()), diff_share={lev: round(float((S.D == lev).mean()), 4) for lev in LEVELS},
                saved={p: round(100 * R[p]["saved"], 3) for p in PARTS}, saved_calls={p: round(100 * Rc[p]["saved"], 3) for p in PARTS},
                A1=dict(ci=pt(est["A1"]["ci"]), p=est["A1"]["p"]),
                **{k: dict(ci=pt(est[k]["ci"]), p=est[k]["p"]) for k in ("A2a", "A2b", "A2c", "CF")},
                checks={k: ({kk: (round(100 * vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()} if k != "per_bench" else
                            {b: {kk: round(100 * vv, 2) for kk, vv in d.items()} for b, d in v.items()}) for k, v in sub.items()},
                truncation=trunc, control_gut_margin=ctrl, seconds=round(time.time() - t0, 1))
    return summ, est, R


# ------------------------------------------------------------------------------------------------ permutation floor
def perm_floor(T, n, Ld, tag):
    """Difficulty labels shuffled within benchmark x C class over units (uids), seed BRIEF34:perm:<k>; the whole pipeline
    (dev order included) rerun per draw, point estimates only. CF gets shuffled feature terciles the same way."""
    U = T.drop_duplicates("uid")[["uid", "bench", "C"]].merge(Ld[["uid", "diff"]], on="uid", how="left")
    U["diff"] = U["diff"].fillna("MEDIUM")
    Uf = T.drop_duplicates("item_key")[["item_key", "bench", "C", "feat_t"]]
    rows = []
    for k in range(n):
        rng = np.random.default_rng(H64(f"BRIEF34:perm:{k}") % (2 ** 32))
        Up = U.copy(); Up["diff"] = Up.groupby(["bench", "C"])["diff"].transform(lambda s: rng.permutation(s.values))
        Fp = Uf.copy(); Fp["feat_t"] = Fp.groupby(["bench", "C"])["feat_t"].transform(lambda s: rng.permutation(s.values))
        Tp = with_diff(T, Up[["uid", "diff"]])
        Tp["CF"] = Tp.C + "|F" + Tp.item_key.map(Fp.set_index("item_key").feat_t).astype(int).astype(str)
        Dv = Tp[Tp.half == "dev"].reset_index(drop=True); S = Tp[Tp.half == ("held" if tag == "a" else "dev")].reset_index(drop=True)
        e = estimates(Dv, S, boot_=False)
        rows.append(dict(draw=k, **{x: e[x]["ci"][0] for x in ("A1", "A2a", "A2b", "A2c", "CF")}))
        if k % 50 == 0: print("perm", k, rows[-1], flush=True)
    P = pd.DataFrame(rows); P.to_csv(f"{OUT}/{tag}_perm.csv", index=False); return P


# ------------------------------------------------------------------------------------------------ verdicts
def verdicts(summ, perm):
    hs = holm({k: summ[k]["p"] for k in ("A1", "A2b", "A2c")})
    ch = summ["checks"]; out = {}
    q975 = {k: float(np.percentile(100 * perm[k], 97.5)) for k in ("A1", "A2a", "A2b", "A2c", "CF")} if perm is not None else {}
    for k in ("A1", "A2a", "A2b", "A2c"):
        p_, lo, hi = summ[k]["ci"]
        if k == "A1": holds_core, fails = (p_ >= 3.0 and hs["A1"]), hi < 3.0
        elif k == "A2a": holds_core, fails = lo >= -1.0, hi < -1.0
        else: holds_core, fails = (p_ >= 0.5 and hs[k]), hi < 0
        # agreement versions: same sign as the pooled point (A2a: point >= -1.0 in every version)
        ok = (lambda v: v >= -1.0) if k == "A2a" else (lambda v: v > 0)
        vers = {nm: ch[nm][k] for nm in ("gold_balanced", "gpt-oss", "qwen", "without_legalbench", "equal_weight") if nm in ch}
        bad = [nm for nm, v in vers.items() if not (np.isfinite(v) and ok(v))]
        above = (p_ > q975[k]) if (k != "A2a" and k in q975) else None
        if above is False: bad.append("permutation floor")
        nb = [b for b, d in ch["per_bench"].items() if np.isfinite(d[k])]
        agree = sum(ok(ch["per_bench"][b][k]) for b in nb)
        st = "holds" if (holds_core and not bad) else ("holds pooled, not in " + ", ".join(bad) if holds_core else ("fails" if fails else "unresolved"))
        out[k] = dict(status=st, point_ci=summ[k]["ci"], p=summ[k]["p"], holm_sig=hs.get(k), perm_q975=q975.get(k),
                      versions=vers, benches_agree=f"{agree} of {len(nb)}")
    return out


# ------------------------------------------------------------------------------------------------ self-test
def selftest():
    msgs = []; T = base(); U = T.drop_duplicates("uid")
    # (3) the frame reproduces ana_pooled.csv
    ref = pd.read_csv("overturn/checkroute/data/ana_pooled.csv"); ours = F.split_table(T)
    ok3 = all(str(ours.loc[i, c]) == str(ref.loc[i, c]) for i in range(len(ref)) for c in ("gain", "tuned", "reasoned") if isinstance(ref.loc[i, c], str))
    msgs.append(f"(3) frame reproduces ana_pooled.csv gain/tuned/reasoned: {ok3}")
    # (4) C's natural cut reproduces BRIEF33
    r = F.routing(T, "pooled"); ok4 = r["CLAUDE-ROUTE_minus_ALWAYS"][0] == -0.32 and round(r["tokens_saved_CLAUDE"][0], 1) == 13.2
    msgs.append(f"(4) CLAUDE-ROUTE - ALWAYS {r['CLAUDE-ROUTE_minus_ALWAYS']}, tokens saved {r['tokens_saved_CLAUDE']}: {ok4}")
    Dv0, H0 = T[T.half == "dev"].reset_index(drop=True), T[T.half == "held"].reset_index(drop=True)
    # (1) difficulty copied from C -> D@30 == C@30 row for row
    T1 = with_diff(T, pd.DataFrame(dict(uid=U.uid, diff=U.C))); Dv, H = T1[T1.half == "dev"].reset_index(drop=True), T1[T1.half == "held"].reset_index(drop=True)
    oD = route_at(H, "D", ratios(Dv, "D")); oC = route_at(H, "C", ratios(Dv, "C"))
    ok1 = bool((oD[1] == oC[1]).all() and (oD[0] == oC[0]).all()); msgs.append(f"(1) D copied from C gives D@30 == C@30 row for row: {ok1}")
    # (2) all EASY -> D@30 == RANDOM@30
    T2 = with_diff(T, pd.DataFrame(dict(uid=U.uid, diff="EASY"))); Dv, H = T2[T2.half == "dev"].reset_index(drop=True), T2[T2.half == "held"].reset_index(drop=True)
    oD = route_at(H, "D", ratios(Dv, "D")); oRd = route_at(H, "RANDOM", ratios(Dv, "RANDOM"))
    ok2 = bool((oD[1] == oRd[1]).all()); msgs.append(f"(2) all EASY gives D@30 == RANDOM@30: {ok2}")
    # (6) random labels run every table; (5) every router saves 30.0 +- 0.1 on both halves
    rng = np.random.default_rng(7); Lr = pd.DataFrame(dict(uid=U.uid, diff=rng.choice(LEVELS, len(U), p=[0.37, 0.49, 0.14])))
    T6 = with_diff(T, Lr); Dv, H = T6[T6.half == "dev"].reset_index(drop=True), T6[T6.half == "held"].reset_index(drop=True)
    global OUT
    keep = OUT; OUT = f"{A}/out/selftest_tables"; os.makedirs(OUT, exist_ok=True)
    s_h, _, R = run_half(T6, Dv, H, "st_held"); s_d, _, Rd = run_half(T6, Dv, Dv, "st_dev"); OUT = keep
    sv = {**{f"held:{k}": v for k, v in s_h["saved"].items()}, **{f"dev:{k}": v for k, v in s_d["saved"].items()},
          **{f"held_calls:{k}": v for k, v in s_h["saved_calls"].items()}}
    ok5 = all(29.9 <= v <= 30.1 for v in sv.values()); msgs.append(f"(5) every router saves 30.0 +- 0.1: {ok5} {sv}")
    ok6 = all(k in s_h for k in ("A1", "A2a", "A2b", "A2c")); msgs.append(f"(6) random labels run every table: {ok6} A1 {s_h['A1']} A2b {s_h['A2b']} A2c {s_h['A2c']}")
    vd = verdicts(s_h, None); msgs.append(f"    verdict smoke (no perm): { {k: v['status'] for k, v in vd.items()} }")
    # (7) FinanceBench objective measure never uses its own completion id (brute force on every primary item)
    O = pd.read_parquet(f"{A}/data/objective.parquet"); Rr = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
    fb = Rr[Rr.bench == "financebench"].drop_duplicates("item_key")[["item_key", "item_id", "qid", "gold", "in_primary"]].copy()
    fb["comp"] = fb.item_id.str.split("-").str[-1]
    comp = fb.drop_duplicates(["qid", "comp"])[["qid", "comp", "gold"]]
    bad = 0; checked = 0
    Ofb = O[O.bench == "financebench"].set_index("item_key")
    for r_ in fb.itertuples():
        others = comp[(comp.qid == r_.qid) & (comp.comp != r_.comp)]
        exp = (1 - others.gold.mean()) if len(others) >= 2 else np.nan
        got = Ofb.loc[r_.item_key, "solve_diff"]
        same = (np.isnan(exp) and pd.isna(got)) or (np.isfinite(exp) and pd.notna(got) and abs(exp - got) < 1e-9)
        bad += not same; checked += bool(r_.in_primary)
    ok7 = bad == 0; msgs.append(f"(7) FinanceBench solve_diff = leave-own-completion-out recount on all {len(fb)} items ({checked} primary): {ok7} (mismatches {bad})")
    # (8) every pairwise length >= its question length
    Fe = pd.read_parquet(f"{A}/data/features.parquet"); pw = Fe.format == "pairwise"
    ok8 = bool((Fe.len_chars[pw] >= Fe.q_chars[pw]).all()); msgs.append(f"(8) pairwise length >= question length: {ok8} (join fails {int(Fe.len_join_fail.sum())})")
    allok = ok1 and ok2 and ok3 and ok4 and ok5 and ok6 and ok7 and ok8; msgs.append(f"SELFTEST {'PASS' if allok else 'FAIL'}")
    open(f"{OUT}/selftest.txt", "w").write("\n".join(msgs) + "\n"); print("\n".join(msgs)); return allok


# ------------------------------------------------------------------------------------------------ main
def check_freeze(stage):
    import freeze
    bad = freeze.verify(stage); print("FREEZE check:", "OK" if not bad else f"MISMATCH {bad}"); return bad

def jdump(o, p): json.dump(o, open(p, "w"), indent=1, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else str(x))

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    nperm = int(sys.argv[sys.argv.index("--perm") + 1]) if "--perm" in sys.argv else 0
    stage = "dev" if "--dev" in sys.argv else "heldout"
    bad = check_freeze(stage)
    Ld, info = labels_io.read_diff("primary"); T = with_diff(base(), Ld)
    Dv = T[T.half == "dev"].reset_index(drop=True)
    if stage == "dev":
        rat = {p: ratios(Dv, p) for p in PARTS}
        order = {p: order_of(Dv[p].values, rat[p]) for p in PARTS}
        jdump(dict(order=order, ratios={p: rat[p][0] for p in PARTS}), f"{OUT}/dev_order.json")
        summ, est, R = run_half(T, Dv, Dv, "dev"); summ["labels"] = info; summ["freeze_mismatch"] = bad
        P = perm_floor(T, nperm, Ld, "dev") if nperm else None
        summ["verdicts_dev"] = verdicts(summ, P); jdump(summ, f"{OUT}/dev_summary.json")
    else:
        H = T[T.half == "held"].reset_index(drop=True)
        dj = json.load(open(f"{OUT}/dev_order.json"))
        for p in PARTS:   # the dev order used here must equal the frozen dev_order.json
            assert order_of(Dv[p].values, ratios(Dv, p)) == dj["order"][p], p
        summ, est, R = run_half(T, Dv, H, "a"); summ["labels"] = info; summ["freeze_mismatch"] = bad
        P = perm_floor(T, nperm, Ld, "a") if nperm else None
        summ["verdicts"] = verdicts(summ, P); jdump(summ, f"{OUT}/a_summary.json")
    print(json.dumps({k: v for k, v in summ.items() if k in ("A1", "A2a", "A2b", "A2c", "CF", "saved", "verdicts", "verdicts_dev")}, indent=1, default=str))
