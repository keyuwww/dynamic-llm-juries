"""C1 frozen analysis (EVAL.md section C1). $0. From ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/analyze.py [--fake | --pilot]
--fake  runs every computation on synthetic reads (shows the verdict is computed; writes out/results_fake.json)
--pilot parse, tokens and cost on the cal rows only (the pilot gate; nothing is scored)
default scores the test rows once (out/results.json, out/rows.csv).
Definitions (EVAL C1, PORTFOLIO section 2, tests/G08/analyze.py):
  g          gut margin, log P(accept or A) - log P(reject or B) (= -stored margin); non-finite -> tuned verdict 0, conf 0
  TUNED-GUT  K.fit_thr(g, gold) on the 30 cal rows per judge x benchmark; accept iff g > thr (frozen.frame rule)
  CONF-CAL   (credited to Janys and Ingrid) same logistic fit, score |a + b g| (0 if slope <= 0); skip most confident first, ties by
             sha256("BRIEF35:fill:<id>"); skipped rows take TUNED-GUT, the rest medium. Fill per judge to s = 1 - low/med tokens on
             that judge's test rows, landing within +-0.1 points (G08 fill).
  reasoned   parsed verdict, else the sign of the forced margin after the full trace, else 0 (kit rule)
  CHECK      metadata class (VerifyBench; FELM math, reasoning; RM-Bench math, code). HOL: FELM writing_rec, RM-Bench chat, SciArena.
  P1         rho = (acc_low - acc_gut) / (acc_med - acc_gut), CHECK test rows, oss20 + oss120 pooled, K.ratio over question clusters.
             holds: rho >= 0.75, lower >= 0.50, low/med tokens <= 0.50, and oss120 alone rho >= 0.50 and tokens <= 0.50.
             fails: upper < 0.50. guard: lower bound of acc_med - acc_gut <= 0 -> UNRESOLVED.
  P2         ALWAYS-LOW - CONF-CAL@s, all test rows pooled. holds: lower > 0 and point > 0 in each judge. fails: upper < 0.
  verdict    CONFIRMED if P1 and P2 hold; NOT_CONFIRMED if either fails; else UNRESOLVED."""
import hashlib, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/checkroute/analysis"); sys.path.insert(0, "overturn/sweep/kit")
import frozen as F  # noqa: E402,F401  (imported unchanged, EVAL section 5)
import kit as K  # noqa: E402
W = "overturn/gutpaper/promote/C1"; D = f"{W}/data"; RAW = f"{D}/raw"; OUT = f"{W}/out"; os.makedirs(OUT, exist_ok=True)
B, SEED = 2000, 0
FAKE, PILOT = "--fake" in sys.argv, "--pilot" in sys.argv
JUDGES = ("oss20", "oss120")
PRICE = {"oss20": (0.18, 0.45), "oss120": (0.33, 0.84)}; METER = 1.65        # G04 frozen model, scenario (b)
G08_DUP_FLIP = 18.4
h = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
pt = lambda t: [round(100 * float(v), 2) for v in t]  # noqa: E731
rt = lambda t: [round(float(v), 3) for v in t]  # noqa: E731


def jrows(p):
    out = []
    if os.path.exists(p):
        for l in open(p):
            if l.strip():
                try: out.append(json.loads(l))
                except json.JSONDecodeError: pass
    return out


# ------------------------------------------------------------------------------------------- frame
def frame_real():
    It = pd.read_parquet(f"{D}/item_table.parquet")
    FORCED = {r["src_key"]: r["margin"] for j in JUDGES for r in jrows(f"{RAW}/{j}__forced.jsonl") if r.get("src_key")}
    out = []
    for j in JUDGES:
        S = It.copy(); S["judge"] = j
        G = {r["item_id"]: r for r in jrows(f"{RAW}/{j}__gut.jsonl")}
        S["have_gut"] = S.id.isin(G.keys())
        S["g"] = [(-G[i]["margin"] if G.get(i, {}).get("margin") is not None else np.nan) if i in G else np.nan for i in S.id]
        S["gut_n_in"] = [G.get(i, {}).get("n_in", np.nan) for i in S.id]
        for a in ("med", "low", "low_t07"):
            A = {r["item_id"]: r for r in jrows(f"{RAW}/{j}__{a}.jsonl")}
            S[f"have_{a}"] = S.id.isin(A.keys())
            vs, pa, no, ni, fi = [], [], [], [], []
            for i in S.id:
                r = A.get(i)
                if r is None: vs.append(np.nan); pa.append(np.nan); no.append(np.nan); ni.append(np.nan); fi.append(None); continue
                fm = FORCED.get(r["key"]); fm = np.nan if fm is None else fm
                vs.append(r["v"] if r["v"] in (0, 1) else (int(fm < 0) if np.isfinite(fm) else 0)); pa.append(int(r["v"] in (0, 1)))
                no.append(r.get("n_out")); ni.append(r.get("n_in")); fi.append(str(r.get("finish")))
            S[f"{a}_v"], S[f"{a}_parsed"], S[f"{a}_n_out"], S[f"{a}_n_in"], S[f"{a}_finish"] = vs, pa, no, ni, fi
        out.append(S)
    return pd.concat(out, ignore_index=True)


def frame_fake():
    """Synthetic reads with a known structure: gut weak, medium better on CHECK, low close to medium at 0.2 of its tokens."""
    It = pd.read_parquet(f"{D}/item_table.parquet"); rng = np.random.default_rng(7); out = []
    for j in JUDGES:
        S = It.copy(); S["judge"] = j; n = len(S); y = S.gold.values; chk = (S.klass == "CHECK").values
        S["g"] = (2 * y - 1) * 0.8 + rng.normal(0, 2, n); S["have_gut"] = True; S["gut_n_in"] = 700
        p_med = np.where(chk, 0.80, 0.70); p_low = np.where(chk, 0.77, 0.68)
        for a, p, tok in (("med", p_med, 700), ("low", p_low, 140), ("low_t07", p_low, 140)):
            ok = rng.random(n) < p; S[f"{a}_v"] = np.where(ok, y, 1 - y); S[f"{a}_parsed"] = (rng.random(n) > 0.03).astype(int)
            S[f"{a}_n_out"] = rng.gamma(2, tok / 2, n); S[f"{a}_n_in"] = 700; S[f"{a}_finish"] = np.where(rng.random(n) < 0.04, "length", "stop")
            S[f"have_{a}"] = True if a != "low_t07" else S.dup.values
        out.append(S)
    return pd.concat(out, ignore_index=True)


def prepare(R):
    R = R.copy(); R["q"] = R.qid; R["hfill"] = [h(f"BRIEF35:fill:{i}") for i in R.id]
    R["g0"] = np.where(np.isfinite(R.g.astype(float)), R.g.astype(float), 0.0)
    fits, pfits = {}, {}
    for (j, b), s in R[R.split == "cal"].groupby(["judge", "bench"]):
        fits[(j, b)] = K.fit_thr(s.g.astype(float), s.gold)
        if s.have_med.all(): pfits[(j, b)] = K.fit_thr(s.g.astype(float), s.med_v.astype(int))
    def apply(fs):
        ab = np.array([fs.get((j, b), (np.nan, np.nan, 0.0, False)) for j, b in zip(R.judge, R.bench)], dtype=object)
        a = ab[:, 0].astype(float); bb = ab[:, 1].astype(float); thr = ab[:, 2].astype(float)
        okb = np.isfinite(bb) & (bb > 0); lo = np.where(okb, a + bb * R.g0.values, 0.0)
        return thr, lo, okb
    thr, lo, okb = apply(fits); R["thr"] = thr; R["lo"] = lo; R["conf"] = np.abs(lo)
    R["tuned"] = np.where(np.isfinite(R.g.astype(float)), (R.g.astype(float) > R.thr).astype(int), 0)
    R["raw"] = np.where(np.isfinite(R.g.astype(float)), (R.g.astype(float) > 0).astype(int), 0)
    if pfits:
        pthr, plo, pok = apply(pfits); R["pthr"] = pthr; R["plo"] = plo; R["pconf"] = np.abs(plo)
        R["pseudo_t"] = np.where(np.isfinite(R.g.astype(float)), (R.g.astype(float) > R.pthr).astype(int), 0)
        R["pseudo_v"] = np.where(pok, (plo > 0).astype(int), R.pseudo_t)
    med_cut = {(j, b): float(np.nanmedian(s.g.astype(float))) for (j, b), s in R[R.split == "cal"].groupby(["judge", "bench"])}
    R["calmed"] = [int(g > med_cut.get((j, b), 0.0)) if np.isfinite(g) else 0 for j, b, g in zip(R.judge, R.bench, R.g.astype(float))]
    for c in ("tuned", "raw", "med_v", "low_v"): R[f"ok_{c}"] = (R[c] == R.gold).astype(float)
    if "pseudo_t" in R: R["ok_pseudo_t"] = (R.pseudo_t == R.gold).astype(float); R["ok_pseudo_v"] = (R.pseudo_v == R.gold).astype(float)
    R["ok_calmed"] = (R.calmed == R.gold).astype(float)
    return R, fits


# ------------------------------------------------------------------------------------------- helpers
def fill(S, s, score="conf", tokcol="med_n_out"):
    """G08 fill: most confident first (ties by fill hash), skip while the skipped share stays <= s + 0.001, stop at >= s - 0.001."""
    o = S.sort_values([score, "hfill"], ascending=[False, True]); tok = o[tokcol].fillna(0).values.astype(float); tot = tok.sum()
    skip = np.zeros(len(o), bool); cum = 0.0
    for i, t in enumerate(tok):
        if cum >= (s - 0.001) * tot: break
        if cum + t <= (s + 0.001) * tot: skip[i] = True; cum += t
    return pd.Series(skip, index=o.index).reindex(S.index).values, cum / tot


def gate(S, s, score="conf", gutcol="ok_tuned"):
    """Per judge fill to share s (scalar or {judge: s}); returns ok vector and realised shares."""
    ok = np.zeros(len(S)); skip = np.zeros(len(S), bool); got = {}
    for j, G in S.groupby("judge"):
        sj = s[j] if isinstance(s, dict) else s
        sk, gs = fill(G, sj, score); idx = S.index.get_indexer(G.index); skip[idx] = sk; got[j] = round(float(gs), 4)
        ok[idx] = np.where(sk, G[gutcol].values, G.ok_med_v.values)
    return ok, skip, got


def boot(x, q): return pt(K.boot(np.asarray(x, float), np.asarray(q)))


def eqw(S, x):
    pts, draws = [], []
    for _, G in S.assign(_x=np.asarray(x, float)).groupby("bench"):
        Wt = K.M.cluster_weights(G.q.values, B, SEED); pts.append(G._x.mean()); draws.append((Wt * G._x.values).sum(1) / np.maximum(Wt.sum(1), 1e-12))
    v = np.mean(draws, 0); return pt((np.mean(pts), np.percentile(v[1:], 2.5), np.percentile(v[1:], 97.5)))


def eqw_ratio(S, num, den):
    pn, pd_, dn, dd = [], [], [], []
    for _, G in S.assign(_n=num, _d=den).groupby("bench"):
        Wt = K.M.cluster_weights(G.q.values, B, SEED); sw = np.maximum(Wt.sum(1), 1e-12)
        pn.append(G._n.mean()); pd_.append(G._d.mean()); dn.append((Wt * G._n.values).sum(1) / sw); dd.append((Wt * G._d.values).sum(1) / sw)
    v = np.mean(dn, 0) / np.mean(dd, 0); return rt((np.mean(pn) / np.mean(pd_), np.nanpercentile(v[1:], 2.5), np.nanpercentile(v[1:], 97.5)))


def rho_block(S):
    g, lo, md, q = S.ok_tuned.values, S.ok_low_v.values, S.ok_med_v.values, S.q.values
    tl, tm = S.low_n_out.values.astype(float), S.med_n_out.values.astype(float)
    return dict(n=len(S), n_q=int(S.q.nunique()), acc_gut=boot(g, q), acc_low=boot(lo, q), acc_med=boot(md, q),
                gain_low=boot(lo - g, q), gain_med=boot(md - g, q), low_minus_med=boot(lo - md, q),
                rho=rt(K.ratio(lo - g, md - g, q)), rho_bench_resampled=rt(K.ratio(lo - g, md - g, S.bench.values)) if S.bench.nunique() > 1 else None,
                tok_low=round(float(np.mean(tl)), 1), tok_med=round(float(np.mean(tm)), 1), tok_ratio=rt(K.ratio(tl, tm, q)))


def parse_table(R):
    t = {}
    for (j, b), G in R.groupby(["judge", "bench"]):
        for a in ("med", "low", "low_t07"):
            H_ = G[G[f"have_{a}"].astype(bool)]
            if not len(H_): continue
            t[f"{j}|{b}|{a}"] = dict(n=len(H_), parsed=round(float(H_[f"{a}_parsed"].mean()), 4),
                                    length_stops=round(float((H_[f"{a}_finish"] == "length").mean()), 4), mean_out=round(float(H_[f"{a}_n_out"].mean()), 1))
        t[f"{j}|{b}|gut"] = dict(n=int(G.have_gut.sum()), margin_ok=round(float(np.isfinite(G.g.astype(float)).mean()), 4))
    return t


def ledger_cost(S, a):
    pin, pout = np.array([PRICE[j][0] for j in S.judge]) / 1e6, np.array([PRICE[j][1] for j in S.judge]) / 1e6
    return S[f"{a}_n_in"].fillna(0).values * pin + S[f"{a}_n_out"].fillna(0).values * pout, S.gut_n_in.fillna(0).values * pin + pout


# ------------------------------------------------------------------------------------------- main
def main():
    R0 = frame_fake() if FAKE else frame_real()
    R, fits = prepare(R0); res = dict(mode="fake" if FAKE else ("pilot" if PILOT else "scored"))
    res["parse"] = parse_table(R[R.split == ("cal" if PILOT else "test")])
    C = R[R.split == "cal"]
    res["cal_fits"] = {f"{j}|{b}": [None if (isinstance(v, float) and not np.isfinite(v)) else (round(v, 4) if isinstance(v, float) else v) for v in f]
                       for (j, b), f in fits.items()}
    if PILOT:
        res["pilot_tokens"] = {j: dict(low=round(float(G.low_n_out.mean()), 1), med=round(float(G.med_n_out.mean()), 1), gut_in=round(float(G.gut_n_in.mean()), 1))
                               for j, G in C.groupby("judge")}
        res["pilot_acc_unscored"] = {j: dict(gut_raw=round(100 * G.ok_raw.mean(), 1), low=round(100 * G.ok_low_v.mean(), 1), med=round(100 * G.ok_med_v.mean(), 1))
                                     for j, G in C.groupby("judge")}
        res["gate_min_parsed"] = min(v.get("parsed", v.get("margin_ok", 1)) for v in res["parse"].values())
        json.dump(res, open(f"{OUT}/results_pilot.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str)); return
    S = R[(R.split == "test") & R.have_gut & R.have_med & R.have_low].copy().reset_index(drop=True)
    res["rows"] = dict(test_complete=len(S), test_expected=int((R.split == "test").sum()))
    q = S.q.values; CH = S[S.klass == "CHECK"]; HO = S[S.klass == "HOL"]
    # ---------------- P1
    p1 = rho_block(CH); p1["oss120"] = rho_block(CH[CH.judge == "oss120"]); p1["oss20"] = rho_block(CH[CH.judge == "oss20"])
    guard = p1["gain_med"][1] <= 0
    p1["denominator_guard_tripped"] = bool(guard)
    p1["holds"] = bool(not guard and p1["rho"][0] >= 0.75 and p1["rho"][1] >= 0.50 and p1["tok_ratio"][0] <= 0.50
                       and p1["oss120"]["rho"][0] >= 0.50 and p1["oss120"]["tok_ratio"][0] <= 0.50)
    p1["fails"] = bool(not guard and p1["rho"][2] < 0.50)
    p1["rho_eqw"] = eqw_ratio(CH, CH.ok_low_v.values - CH.ok_tuned.values, CH.ok_med_v.values - CH.ok_tuned.values)
    res["P1"] = p1
    # ---------------- P2
    s = {j: float(1 - G.low_n_out.mean() / G.med_n_out.mean()) for j, G in S.groupby("judge")}
    okcc, skip, got = gate(S, s); d = S.ok_low_v.values - okcc
    p2 = dict(s={j: round(v, 4) for j, v in s.items()}, saved_share=got, skipped_rows=int(skip.sum()), n=len(S),
              always_low=boot(S.ok_low_v, q), conf_cal=boot(okcc, q), always_med=boot(S.ok_med_v, q), tuned_gut=boot(S.ok_tuned, q),
              diff=boot(d, q), diff_bench_resampled=boot(d, S.bench.values), diff_eqw=eqw(S, d),
              per_judge={j: boot(d[S.judge.values == j], q[S.judge.values == j]) for j in JUDGES})
    p2["holds"] = bool(p2["diff"][1] > 0 and all(v[0] > 0 for v in p2["per_judge"].values())); p2["fails"] = bool(p2["diff"][2] < 0)
    # RANDOM@s: per-row skip probability from 200 random fills at the same s
    pr = np.zeros(len(S)); rng = np.random.default_rng(0)
    for _ in range(200):
        S2 = S.assign(rnd=rng.random(len(S))); _, sk2, _ = gate(S2, s, score="rnd"); pr += sk2
    pr /= 200; okr = pr * S.ok_tuned.values + (1 - pr) * S.ok_med_v.values
    p2["RANDOM"] = dict(acc=boot(okr, q), always_low_minus=boot(S.ok_low_v.values - okr, q), conf_cal_minus=boot(okcc - okr, q))
    # deployable fixed cut: |log-odds| cut that skips share s_cal of medium tokens on the judge's cal rows, applied to test rows
    fx = {}; okf = np.zeros(len(S))
    for j, G in S.groupby("judge"):
        Cj = C[C.judge == j]; scal = float(1 - Cj.low_n_out.mean() / Cj.med_n_out.mean())
        o = Cj.sort_values("conf", ascending=False); cs = o.med_n_out.fillna(0).cumsum().values / o.med_n_out.fillna(0).sum()
        cut = float(o.conf.values[min(np.searchsorted(cs, scal), len(o) - 1)])
        skf = G.conf.values > cut; idx = S.index.get_indexer(G.index); okf[idx] = np.where(skf, G.ok_tuned.values, G.ok_med_v.values)
        fx[j] = dict(s_cal=round(scal, 4), cut=round(cut, 3), saved_share=round(float((G.med_n_out * skf).sum() / G.med_n_out.sum()), 4))
    p2["fixed_cut"] = dict(per_judge=fx, conf_cal=boot(okf, q), always_low_minus=boot(S.ok_low_v.values - okf, q))
    res["P2"] = p2
    # ---------------- verdict
    if p1["holds"] and p2["holds"]: v = "CONFIRMED"
    elif p1["fails"] or p2["fails"]: v = "NOT_CONFIRMED"
    else: v = "UNRESOLVED"
    res["verdict"] = v; res["verdict_parts"] = dict(P1="holds" if p1["holds"] else ("fails" if p1["fails"] else ("guard" if guard else "neither")),
                                                    P2="holds" if p2["holds"] else ("fails" if p2["fails"] else "neither"))
    # ---------------- controls
    ctl = {}
    ctl["HOL"] = dict(n=len(HO), low_minus_gut=boot(HO.ok_low_v - HO.ok_tuned, HO.q), med_minus_gut=boot(HO.ok_med_v - HO.ok_tuned, HO.q),
                      low_minus_med=boot(HO.ok_low_v - HO.ok_med_v, HO.q),
                      within_3=bool(abs(np.mean(HO.ok_low_v - HO.ok_tuned)) <= 0.03 and abs(np.mean(HO.ok_med_v - HO.ok_tuned)) <= 0.03))
    Du = S[S.have_low_t07.astype(bool)]
    if len(Du):
        fl = (Du.low_v.values != Du.low_t07_v.values).astype(float)
        ctl["dup_flip_low_T0_vs_T07"] = dict(n=len(Du), flip=boot(fl, Du.q), per_judge={j: round(100 * float(fl[Du.judge.values == j].mean()), 1) for j in JUDGES},
                                             g08_reference=G08_DUP_FLIP)
    res["controls"] = ctl
    # ---------------- secondaries
    sec = {}
    sec["low_minus_med"] = dict(all=boot(S.ok_low_v - S.ok_med_v, q), **{k: boot(G.ok_low_v - G.ok_med_v, G.q) for k, G in S.groupby("klass")},
                                per_judge={j: boot(G.ok_low_v - G.ok_med_v, G.q) for j, G in S.groupby("judge")})
    sec["rho_per_bench"] = {b: rho_block(G) for b, G in CH.groupby("bench")}
    sec["rho_per_judge"] = {j: p1[j]["rho"] for j in JUDGES}
    sec["rho_eqw"] = p1["rho_eqw"]
    nl = CH[CH.med_finish != "length"]; sec["rho_drop_med_length_stops"] = dict(n=len(nl), dropped=len(CH) - len(nl), **{k: v for k, v in rho_block(nl).items() if k in ("rho", "tok_ratio", "gain_med")})
    # CONF-CAL tie point: largest s on a 0.01 grid (same s for both judges) where CONF-CAL@s >= ALWAYS-LOW, pooled
    curve = {}
    for sg in np.round(np.arange(0.0, 0.96, 0.05), 2):
        okg, _, _ = gate(S, float(sg)); curve[float(sg)] = round(100 * float(okg.mean() - S.ok_low_v.mean()), 2)
    tie = None
    for sg in np.round(np.arange(0.0, 1.0, 0.01), 2):
        okg, _, _ = gate(S, float(sg))
        if okg.mean() >= S.ok_low_v.mean(): tie = float(sg)
        else: break
    sec["conf_cal_tie"] = dict(tie_saved_share=tie, note="largest grid share from 0 upward with CONF-CAL >= ALWAYS-LOW before the first loss; None if it loses at 0",
                               curve_conf_minus_low_pts=curve)
    # LADDER (credited): HOL -> tuned gut, else low
    lad = np.where(S.klass.values == "HOL", S.ok_tuned.values, S.ok_low_v.values)
    sl = {j: float(1 - np.where(G.klass == "HOL", 0, G.low_n_out).sum() / G.med_n_out.sum()) for j, G in S.groupby("judge")}
    okl, _, gl = gate(S, sl)
    sec["LADDER"] = dict(credited="Janys and Ingrid", saved_share=dict((j, round(v, 4)) for j, v in sl.items()), acc=boot(lad, q),
                         minus_always_med=boot(lad - S.ok_med_v, q), minus_always_low=boot(lad - S.ok_low_v, q), minus_conf_cal_matched=boot(lad - okl, q))
    # dollars, G04 frozen model scenario (b): gut read on every gated row, no prefix reuse; real = ledger / 1.65
    cm, cg = ledger_cost(S, "med"); cl, _ = ledger_cost(S, "low")
    pol = {"ALWAYS-MED": cm, "ALWAYS-LOW": cl, "CONF-CAL@s": cg + np.where(skip, 0, cm), "LADDER": np.where(S.klass.values == "HOL", cg, cl)}
    dol = {}
    for nm, c in pol.items():
        dol[nm] = dict(real_total=round(float(c.sum()) / METER, 4),
                       saved_vs_med={j: round(float(1 - c[S.judge.values == j].sum() / cm[S.judge.values == j].sum()), 4) for j in JUDGES},
                       saved_vs_med_pooled=round(float(1 - c.sum() / cm.sum()), 4))
    sec["dollars_scenario_b"] = dol
    # G02 B fresh (credited): PSEUDO-CONF@30 - ALWAYS-MED, CONF-CAL@30 as the reference
    if "pconf" in S:
        okp, _, gp = gate(S, 0.30, score="pconf", gutcol="ok_pseudo_v"); okc30, _, gc = gate(S, 0.30)
        sec["G02B_fresh"] = dict(credited="Janys and Ingrid", pseudo_conf30_minus_med=boot(okp - S.ok_med_v, q), conf_cal30_minus_med=boot(okc30 - S.ok_med_v, q),
                                 pseudo_minus_conf=boot(okp - okc30, q), saved=dict(pseudo=gp, conf=gc))
        # PSEUDO-T - T30 only in judge x benchmark cells where RAW - T30 has upper bound < 0; cal-median cut is the control
        cells = {}
        for (j, b), G in S.groupby(["judge", "bench"]):
            rt30 = boot(G.ok_raw - G.ok_tuned, G.q); ent = dict(raw_minus_t30=rt30)
            if rt30[2] < 0: ent.update(pseudo_t_minus_t30=boot(G.ok_pseudo_t - G.ok_tuned, G.q), calmedian_minus_t30=boot(G.ok_calmed - G.ok_tuned, G.q))
            cells[f"{j}|{b}"] = ent
        sec["pseudo_t_cells"] = cells
    # bits added over the gut, K.crossfit by benchmark (cells = benchmark x judge)
    try:
        bits = {}
        for nm, G in (("CHECK", CH), ("all", S)):
            Pq = G.assign(m=G.g0, qid=G.q, subset=G.bench, juror=G.judge).reset_index(drop=True)
            for c in ("low_v", "med_v"):
                bb, *_ = K.crossfit(Pq.assign(rr=Pq[c].astype(float)), feats=("m",), rcol="rr"); bits[f"{nm}|{c}"] = rt(K.boot(bb, Pq.qid.values))
        sec["bits"] = bits
    except Exception as e: sec["bits"] = f"failed: {e}"
    sec["acc_by_bench_judge"] = {f"{j}|{b}": dict(n=len(G), gut=round(100 * G.ok_tuned.mean(), 1), raw=round(100 * G.ok_raw.mean(), 1), low=round(100 * G.ok_low_v.mean(), 1),
                                                 med=round(100 * G.ok_med_v.mean(), 1), tok_low=round(G.low_n_out.mean()), tok_med=round(G.med_n_out.mean()))
                                 for (j, b), G in S.groupby(["judge", "bench"])}
    sec["acc_by_class_judge"] = {f"{j}|{k}": dict(n=len(G), gut=round(100 * G.ok_tuned.mean(), 1), low=round(100 * G.ok_low_v.mean(), 1), med=round(100 * G.ok_med_v.mean(), 1))
                                 for (j, k), G in S.groupby(["judge", "klass"])}
    res["secondary"] = sec
    tag = "_fake" if FAKE else ""
    json.dump(res, open(f"{OUT}/results{tag}.json", "w"), indent=1, default=str)
    S[["judge", "id", "bench", "subset", "klass", "q", "gold", "g", "tuned", "conf", "low_v", "med_v", "low_n_out", "med_n_out", "med_finish"]].to_csv(f"{OUT}/rows{tag}.csv", index=False)
    print(json.dumps({k: res[k] for k in ("verdict", "verdict_parts")}, indent=1))
    print(json.dumps(dict(P1={k: p1[k] for k in ("rho", "rho_bench_resampled", "tok_ratio", "gain_med", "acc_gut", "acc_low", "acc_med")},
                          oss120={k: p1["oss120"][k] for k in ("rho", "tok_ratio")}, P2={k: p2[k] for k in ("s", "saved_share", "diff", "diff_bench_resampled", "per_judge")}), indent=1, default=str))


if __name__ == "__main__":
    main()
