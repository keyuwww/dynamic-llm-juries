"""BRIEF43 Track J (EXPLORATORY, BFF is seen data). Jev (jev-1.13.0, Keyu's saved runs) inside the Gut Check split on BFF-Bench.

From interp_oct17/:  ../.venv/bin/python -W ignore overturn/freshroute/J/code/j_analysis.py
Writes overturn/freshroute/J/out/{frame.csv, j1.csv, j1_juror.csv, j1_sys1.csv, j2_*.csv, j3.csv, cost.json, all.json}. $0, no API calls.

Items: OX02 BFF test split (frozen_b.ox02_frame) joined to Jev items.csv on item id (unanimous expert labels only).
Our reads: 3 jurors (oss20, oss120, q36), tuned gut (frozen cut-offs per juror x type x arm, fit on the 99 OX02 cal items) and reasoned
verdict, arm A = no reference, arm B = expert reference. Jev: p >= 0.5, and a cut-off tuned on 30 labelled cal items per condition
(K.fit_thr, logistic gold ~ p), drawn by sha256 round-robin over the three BFF types. 95% question-cluster bootstrap, B = 2,000, seed 0.
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd

ROOT = os.getcwd()
sys.path.insert(0, "overturn/gutaxes/B/code")
import frozen_b as FB  # noqa: E402
from common import K   # noqa: E402

OUT = "overturn/freshroute/J/out"; os.makedirs(OUT, exist_ok=True)
JB = "overturn/pivot/team/repo/experiments/jev_bff"
SYS1 = {"jev": "jev_bff_results", "jeff": "jeff_bff_results", "laya": "laya_bff_results", "clm": "clm_bff_results"}
JURORS = ["oss20", "oss120", "q36"]; TYPES = ["fin_conc", "fin_mixed", "fin_comp"]
TN = {"fin_conc": "conceptual", "fin_mixed": "mixed", "fin_comp": "computational", "all": "all"}
B_, SEED = 2000, 0
JEV_PRICE = 0.042 / 1e6
ARM = {"noref": "0", "ref": "1"}


# ---------------------------------------------------------------- data
def our_reads():
    D = FB.score(FB.ox02_frame()); D = D[D.bench == "bff"].copy()
    cost = []
    for j in JURORS:
        for a, arm in (("A", "0"), ("B", "1")):
            for rd in ("gut", "rsn"):
                for l in open(f"overturn/scale/OX02/raw/{j}__{a}__{rd}.jsonl"):
                    r = json.loads(l); cost.append(dict(juror=j, arm=arm, item_id=r["item_id"], read=rd, cost=r["cost"], n_out_raw=r["n_out"]))
    C = pd.DataFrame(cost).drop_duplicates(["juror", "arm", "item_id", "read"], keep="last")
    C = C.pivot_table(index=["juror", "arm", "item_id"], columns="read", values="cost").add_prefix("cost_").reset_index()
    return D.merge(C, on=["juror", "arm", "item_id"], how="left")


def sys1(name):
    J = pd.read_csv(f"{JB}/{SYS1[name]}/items.csv")
    W = J.pivot_table(index="id", columns="cond", values=["p", "latency", "in_tok"])
    W.columns = [f"{a}_{b}" for a, b in W.columns]
    return W.reset_index().rename(columns={"id": "item_id"}).assign(human=J.groupby("id").human.first().reindex(W.index).values)


def frame():
    D = our_reads(); J = sys1("jev")
    it = D.drop_duplicates("item_id").set_index("item_id")[["qcluster", "qid", "subset", "gold", "split", "chk"]]
    F = J.merge(it, left_on="item_id", right_index=True, how="inner")
    assert (F.gold == F.human).all(), "gold mismatch"
    F = F.dropna(subset=["p_noref", "p_ref"])
    for name in ("jeff", "laya", "clm"):
        S = sys1(name)[["item_id", "p_noref", "p_ref"]].rename(columns={"p_noref": f"{name}_noref", "p_ref": f"{name}_ref"})
        F = F.merge(S, on="item_id", how="left")
    # our reads, wide per juror
    for j in JURORS:
        for arm in ("0", "1"):
            X = D[(D.juror == j) & (D.arm == arm)].set_index("item_id")
            for c in ("tuned", "rsn01", "ok_g", "ok_r", "m", "n_out", "cost_gut", "cost_rsn"):
                F[f"{c}_{arm}_{j}"] = F.item_id.map(X[c])
    return F.reset_index(drop=True), D


def cal30(F):
    """30 cal items, 10 per BFF type, by sha256 rank (fixed before looking at any Jev test number)."""
    C = F[F.split == "cal"].copy(); C["h"] = [hashlib.sha256(f"BRIEF43:J:cal|{i}".encode()).hexdigest() for i in C.item_id]
    return C.sort_values("h").groupby("subset").head(10)


# ---------------------------------------------------------------- stats
def W_of(q): return K.M.cluster_weights(q, B_, SEED)


def ci(v): v = np.asarray(v, float); return [round(float(v[0]), 4), round(float(np.nanpercentile(v[1:], 2.5)), 4), round(float(np.nanpercentile(v[1:], 97.5)), 4)]


def wmean(W, x): return (W * x).sum(1) / np.maximum(W.sum(1), 1e-12)


def wkappa(W, y, yh):
    ws = np.maximum(W.sum(1), 1e-12); po = (W * (y == yh)).sum(1) / ws; p1 = (W * y).sum(1) / ws; q1 = (W * yh).sum(1) / ws
    pe = p1 * q1 + (1 - p1) * (1 - q1); return np.where(pe < 1, (po - pe) / np.maximum(1 - pe, 1e-12), np.nan)


def wphi(W, a, b):
    ws = np.maximum(W.sum(1), 1e-12); ma = (W * a).sum(1) / ws; mb = (W * b).sum(1) / ws; mab = (W * a * b).sum(1) / ws
    den = np.sqrt(np.maximum(ma * (1 - ma) * mb * (1 - mb), 1e-12)); return (mab - ma * mb) / den


def wauroc(W, y, s):
    """Cluster-bootstrap AUROC: weighted Mann-Whitney with the same row weights (ties count 1/2)."""
    y = np.asarray(y); s = np.asarray(s, float); pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0: return np.full(W.shape[0], np.nan)
    I = (pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])
    Wp, Wn = W[:, y == 1], W[:, y == 0]
    return ((Wp @ I) * Wn).sum(1) / np.maximum(Wp.sum(1) * Wn.sum(1), 1e-12)


def auroc(y, s):
    from sklearn.metrics import roc_auc_score
    return round(float(roc_auc_score(y, s)), 4) if len(np.unique(y)) == 2 else None


def pts(v): return [round(100 * x, 2) for x in v]


# ---------------------------------------------------------------- main
def main():
    F, D = frame(); F.to_csv(f"{OUT}/frame.csv", index=False)
    C30 = cal30(F); Call = F[F.split == "cal"]
    thr = {c: K.fit_thr(C30[f"p_{c}"], C30.gold)[2] for c in ARM}
    thr_type = {(c, s): K.fit_thr(G[f"p_{c}"], G.gold)[2] for c in ARM for s, G in Call.groupby("subset")}
    thr_all = {c: K.fit_thr(Call[f"p_{c}"], Call.gold)[2] for c in ARM}
    T = F[F.split == "test"].reset_index(drop=True); y = T.gold.values.astype(float)
    for c in ARM:
        T[f"jev05_{c}"] = (T[f"p_{c}"] >= 0.5).astype(int); T[f"jevt_{c}"] = (T[f"p_{c}"] > thr[c]).astype(int)
        T[f"jevty_{c}"] = [int(p > thr_type[(c, s)]) for p, s in zip(T[f"p_{c}"], T.subset)]
        T[f"jeva_{c}"] = (T[f"p_{c}"] > thr_all[c]).astype(int)
    R = dict(n_test=len(T), n_test_q=int(T.qcluster.nunique()), n_cal_pool=len(Call), cal30_types=C30.subset.value_counts().to_dict(),
             thr_cal30={c: round(v, 4) for c, v in thr.items()}, thr_type={f"{c}|{s}": round(v, 4) for (c, s), v in thr_type.items()},
             thr_cal_all={c: round(v, 4) for c, v in thr_all.items()}, n_test_by_type=T.subset.value_counts().to_dict())

    # ---------- J1
    rows, jrows = [], []
    for t in TYPES + ["all"]:
        S = T if t == "all" else T[T.subset == t]; W = W_of(S.qcluster.values); ys = S.gold.values.astype(float)
        for c, a in ARM.items():
            r = dict(type=TN[t], cond=c, n=len(S), n_q=int(S.qcluster.nunique()), base_rate=round(float(ys.mean()), 4))
            for k, col in (("jev05", f"jev05_{c}"), ("jevt", f"jevt_{c}"), ("jevty", f"jevty_{c}")):
                v = S[col].values.astype(float)
                r[f"acc_{k}"] = pts(ci(wmean(W, (v == ys).astype(float)))); r[f"kap_{k}"] = ci(wkappa(W, ys, v))
            r["auroc_jev"] = auroc(ys, S[f"p_{c}"].values)
            aj = wauroc(W, ys, S[f"p_{c}"].values); ag = np.nanmean([wauroc(W, ys, S[f"m_{a}_{j}"].values) for j in JURORS], 0)
            r["auc_jev"] = ci(aj); r["auc_gut"] = ci(ag); r["auc_jev_minus_gut"] = ci(aj - ag)
            r["acc_const_accept"] = round(100 * float(ys.mean()), 2)
            g = np.mean([S[f"ok_g_{a}_{j}"].values for j in JURORS], 0); rr = np.mean([S[f"ok_r_{a}_{j}"].values for j in JURORS], 0)
            r["acc_gut"] = pts(ci(wmean(W, g))); r["acc_rsn"] = pts(ci(wmean(W, rr)))
            r["kap_gut"] = ci(np.nanmean([wkappa(W, ys, S[f"tuned_{a}_{j}"].values.astype(float)) for j in JURORS], 0))
            r["kap_rsn"] = ci(np.nanmean([wkappa(W, ys, S[f"rsn01_{a}_{j}"].values.astype(float)) for j in JURORS], 0))
            ok_jt = (S[f"jevt_{c}"].values == ys).astype(float); ok_j5 = (S[f"jev05_{c}"].values == ys).astype(float)
            r["d_jevt_gut"] = pts(ci(wmean(W, ok_jt - g))); r["d_jevt_rsn"] = pts(ci(wmean(W, ok_jt - rr)))
            r["d_jev05_rsn"] = pts(ci(wmean(W, ok_j5 - rr)))
            maj = (np.sum([S[f"rsn01_{a}_{j}"].values for j in JURORS], 0) >= 2).astype(float)
            r["acc_maj3_rsn"] = pts(ci(wmean(W, (maj == ys).astype(float)))); r["d_jevt_maj3"] = pts(ci(wmean(W, ok_jt - (maj == ys))))
            rows.append(r)
            for j in JURORS:
                jrows.append(dict(type=TN[t], cond=c, juror=j, acc_gut=pts(ci(wmean(W, S[f"ok_g_{a}_{j}"].values))),
                                  acc_rsn=pts(ci(wmean(W, S[f"ok_r_{a}_{j}"].values))),
                                  d_jevt_gut=pts(ci(wmean(W, ok_jt - S[f"ok_g_{a}_{j}"].values))),
                                  d_jevt_rsn=pts(ci(wmean(W, ok_jt - S[f"ok_r_{a}_{j}"].values)))))
    pd.DataFrame(rows).to_csv(f"{OUT}/j1.csv", index=False); pd.DataFrame(jrows).to_csv(f"{OUT}/j1_juror.csv", index=False)
    R["j1"] = rows; R["j1_juror"] = jrows

    # other System One models, same test items, same 30-item cut-off rule
    srows = []
    for name in ("jev", "jeff", "laya", "clm"):
        for c in ARM:
            col = f"p_{c}" if name == "jev" else f"{name}_{c}"
            ok = C30[col].notna() & T[col].notna().all()
            th = K.fit_thr(C30[col], C30.gold)[2]
            for t in ("all", "fin_conc", "fin_comp"):
                S = T if t == "all" else T[T.subset == t]; W = W_of(S.qcluster.values); ys = S.gold.values.astype(float); p = S[col].values
                srows.append(dict(model=name, cond=c, type=TN[t], n=len(S), thr=round(th, 4), auroc=auroc(ys, p),
                                  acc05=pts(ci(wmean(W, ((p >= 0.5) == ys).astype(float)))), acct=pts(ci(wmean(W, ((p > th) == ys).astype(float)))),
                                  kapt=ci(wkappa(W, ys, (p > th).astype(float)))))
    pd.DataFrame(srows).to_csv(f"{OUT}/j1_sys1.csv", index=False); R["j1_sys1"] = srows

    # cut-off noise: 200 random 30-item cal draws (10 per type), test accuracy of Jev tuned
    rng = np.random.default_rng(0); draws = {c: [] for c in ARM}
    for _ in range(200):
        Cd = pd.concat([G.sample(10, random_state=int(rng.integers(1e9))) for _, G in Call.groupby("subset")])
        for c in ARM:
            th = K.fit_thr(Cd[f"p_{c}"], Cd.gold)[2]; draws[c].append(float(((T[f"p_{c}"] > th) == T.gold).mean()))
    R["cutoff_noise"] = {c: dict(mean=round(100 * np.mean(v), 2), p2_5=round(100 * np.percentile(v, 2.5), 2), p97_5=round(100 * np.percentile(v, 97.5), 2)) for c, v in draws.items()}

    # ---------- J2
    W = W_of(T.qcluster.values); m = {t: (T.subset == t).values.astype(float) for t in TYPES}

    def sub_mean(x, t): return (W * x * m[t]).sum(1) / np.maximum((W * m[t]).sum(1), 1e-12)
    vec = {}
    for c, a in ARM.items():
        vec[f"jev_{c}"] = (T[f"jevt_{c}"].values == y).astype(float)
        vec[f"jev05_{c}"] = (T[f"jev05_{c}"].values == y).astype(float)
        vec[f"gut_{c}"] = np.mean([T[f"ok_g_{a}_{j}"].values for j in JURORS], 0)
        vec[f"rsn_{c}"] = np.mean([T[f"ok_r_{a}_{j}"].values for j in JURORS], 0)
    gap = []
    for c in ARM:
        g = {k: sub_mean(vec[f"{k}_{c}"], "fin_conc") - sub_mean(vec[f"{k}_{c}"], "fin_comp") for k in ("jev", "jev05", "gut", "rsn")}
        gap.append(dict(cond=c, jev=pts(ci(g["jev"])), jev05=pts(ci(g["jev05"])), gut=pts(ci(g["gut"])), rsn=pts(ci(g["rsn"])),
                        jev_minus_gut=pts(ci(g["jev"] - g["gut"])), jev_minus_rsn=pts(ci(g["jev"] - g["rsn"]))))
    R["j2_gap_conc_minus_comp"] = gap
    refe = []
    for t in TYPES + ["all"]:
        f = (lambda x: wmean(W, x)) if t == "all" else (lambda x, t=t: sub_mean(x, t))
        e = {k: f(vec[f"{k}_ref"]) - f(vec[f"{k}_noref"]) for k in ("jev", "jev05", "gut", "rsn")}
        refe.append(dict(type=TN[t], jev=pts(ci(e["jev"])), jev05=pts(ci(e["jev05"])), gut=pts(ci(e["gut"])), rsn=pts(ci(e["rsn"])),
                         jev_minus_gut=pts(ci(e["jev"] - e["gut"])), jev_minus_rsn=pts(ci(e["jev"] - e["rsn"]))))
    R["j2_ref_effect"] = refe
    # error correlation (phi between error indicators), per juror then averaged; references: gut vs reasoned (same juror), gut vs gut
    ec = []
    for c, a in ARM.items():
        ej = 1 - vec[f"jev_{c}"]
        pg = [wphi(W, ej, 1 - T[f"ok_g_{a}_{j}"].values) for j in JURORS]; pr = [wphi(W, ej, 1 - T[f"ok_r_{a}_{j}"].values) for j in JURORS]
        gr = [wphi(W, 1 - T[f"ok_g_{a}_{j}"].values, 1 - T[f"ok_r_{a}_{j}"].values) for j in JURORS]
        gg = [wphi(W, 1 - T[f"ok_g_{a}_{j}"].values, 1 - T[f"ok_g_{a}_{k}"].values) for j in JURORS for k in JURORS if j < k]
        rr = [wphi(W, 1 - T[f"ok_r_{a}_{j}"].values, 1 - T[f"ok_r_{a}_{k}"].values) for j in JURORS for k in JURORS if j < k]
        ec.append(dict(cond=c, jev_gut=ci(np.mean(pg, 0)), jev_rsn=ci(np.mean(pr, 0)), diff=ci(np.mean(pg, 0) - np.mean(pr, 0)),
                       ref_gut_rsn=ci(np.mean(gr, 0)), ref_gut_gut=ci(np.mean(gg, 0)), ref_rsn_rsn=ci(np.mean(rr, 0))))
    R["j2_error_phi"] = ec
    # error direction: false accept (says correct when wrong) and false reject, per type
    ed = []
    for c, a in ARM.items():
        for t in TYPES + ["all"]:
            S = T if t == "all" else T[T.subset == t]; ys = S.gold.values
            def rates(v): return dict(FA=round(float(((v == 1) & (ys == 0)).sum() / max((ys == 0).sum(), 1)), 3), FR=round(float(((v == 0) & (ys == 1)).sum() / max((ys == 1).sum(), 1)), 3))
            gu = [rates(S[f"tuned_{a}_{j}"].values) for j in JURORS]; rs = [rates(S[f"rsn01_{a}_{j}"].values) for j in JURORS]
            ed.append(dict(cond=c, type=TN[t], n_wrong=int((ys == 0).sum()), n_right=int((ys == 1).sum()), jev=rates(S[f"jevt_{c}"].values),
                           gut=dict(FA=round(np.mean([x["FA"] for x in gu]), 3), FR=round(np.mean([x["FR"] for x in gu]), 3)),
                           rsn=dict(FA=round(np.mean([x["FA"] for x in rs]), 3), FR=round(np.mean([x["FR"] for x in rs]), 3))))
    R["j2_error_direction"] = ed
    from scipy.stats import spearmanr
    R["j2_spearman_jev_vs_gut"] = {c: {j: round(float(spearmanr(T[f"p_{c}"], T[f"m_{a}_{j}"]).correlation), 3) for j in JURORS} for c, a in ARM.items()}
    R["j2_spearman_gut_vs_gut"] = {c: {f"{j}|{k}": round(float(spearmanr(T[f"m_{a}_{j}"], T[f"m_{a}_{k}"]).correlation), 3) for j in JURORS for k in JURORS if j < k} for c, a in ARM.items()}
    R["j2_spearman_within_type"] = {c: {TN[t]: dict(jev_gut=round(float(np.mean([spearmanr(G[f"p_{c}"], G[f"m_{a}_{j}"]).correlation for j in JURORS])), 3),
                                                     gut_gut=round(float(np.mean([spearmanr(G[f"m_{a}_{j}"], G[f"m_{a}_{k}"]).correlation for j in JURORS for k in JURORS if j < k])), 3))
                                         for t, G in T.groupby("subset")} for c, a in ARM.items()}

    # ---------- J3 routing
    conc = (T.subset == "fin_conc").values
    chk_low = T.chk.isin(["HOLISTIC", "MIXED"]).values
    ntok = {a: np.mean([T[f"n_out_{a}_{j}"].values for j in JURORS], 0) for a in ("0", "1")}
    crsn = {a: np.mean([T[f"cost_rsn_{a}_{j}"].values for j in JURORS], 0) for a in ("0", "1")}
    cgut = {a: np.mean([T[f"cost_gut_{a}_{j}"].values for j in JURORS], 0) for a in ("0", "1")}
    cjev = {c: T[f"in_tok_{c}"].values * JEV_PRICE for c in ARM}
    maj = {a: (np.sum([T[f"rsn01_{a}_{j}"].values for j in JURORS], 0) >= 2) for a in ("0", "1")}
    pol = []

    def add(name, world, ok, routed, fast_cost, base_ok, world_arm):
        tok_saved = float((ntok[world_arm] * routed).sum() / ntok[world_arm].sum())
        cost = float(np.where(routed, fast_cost, crsn[world_arm]).sum()); cost_R = float(crsn[world_arm].sum())
        d = wmean(W, ok - base_ok)
        pol.append(dict(policy=name, world=world, acc=pts(ci(wmean(W, ok))), d_vs_always_R=pts(ci(d)), share_routed=round(float(routed.mean()), 4),
                        rsn_tokens_saved=round(tok_saved, 4), cost_usd=round(cost, 4), cost_always_R_usd=round(cost_R, 4),
                        bar=("holds" if (100 * ci(d)[1] >= -1.0 and tok_saved >= 0.30) else "fails" if (100 * ci(d)[2] < -1.0 or tok_saved < 0.30) else "unresolved")))
    for c, a in ARM.items():
        Rk = vec[f"rsn_{c}"]; Gk = vec[f"gut_{c}"]; Jk = vec[f"jev_{c}"]; J5 = vec[f"jev05_{c}"]; w = c
        none = np.zeros(len(T), bool); allr = np.ones(len(T), bool)
        add("always reasoning", w, Rk, none, 0, Rk, a)
        add("majority of 3 reasoned (cost x3 not counted)", w, (maj[a] == y).astype(float), none, 0, Rk, a)
        add("tuned gut on conceptual, reasoning on rest", w, np.where(conc, Gk, Rk), conc, cgut[a], Rk, a)
        add("Jev (tuned) on conceptual, reasoning on rest", w, np.where(conc, Jk, Rk), conc, cjev[c], Rk, a)
        add("Jev (0.5) on conceptual, reasoning on rest", w, np.where(conc, J5, Rk), conc, cjev[c], Rk, a)
        add("Jev (tuned) on Claude HOLISTIC+MIXED, reasoning on rest", w, np.where(chk_low, Jk, Rk), chk_low, cjev[c], Rk, a)
        add("constant 'correct' on conceptual, reasoning on rest", w, np.where(conc, (y == 1).astype(float), Rk), conc, 0.0, Rk, a)
        add("tuned gut everywhere", w, Gk, allr, cgut[a], Rk, a)
        add("Jev (tuned) everywhere", w, Jk, allr, cjev[c], Rk, a)
        add("Jev (0.5) everywhere", w, J5, allr, cjev[c], Rk, a)
        # random routing at the same share as conceptual, 500 draws, mean accuracy and its spread
        k = int(conc.sum()); rng = np.random.default_rng(1); acc_r = []
        for _ in range(500):
            msk = np.zeros(len(T), bool); msk[rng.choice(len(T), k, replace=False)] = True; acc_r.append(float(np.where(msk, Jk, Rk).mean()))
        pol.append(dict(policy="Jev (tuned) on random items, same share as conceptual (500 draws)", world=w, acc=[round(100 * np.mean(acc_r), 2), round(100 * np.percentile(acc_r, 2.5), 2), round(100 * np.percentile(acc_r, 97.5), 2)],
                        d_vs_always_R=[round(100 * (np.mean(acc_r) - Rk.mean()), 2)], share_routed=round(k / len(T), 4)))
    # cross-world: Jev with the reference everywhere vs always reasoning without the reference
    add("Jev (tuned) with ref everywhere, vs reasoning without ref", "ref vs noref", vec["jev_ref"], np.ones(len(T), bool), cjev["ref"], vec["rsn_noref"], "0")
    add("Jev (tuned) with ref on conceptual, reasoning without ref on rest", "ref vs noref", np.where(conc, vec["jev_ref"], vec["rsn_noref"]), conc, cjev["ref"], vec["rsn_noref"], "0")
    # Jev split minus gut split (same routed items), and Jev ref everywhere minus strongest baselines
    R["j3_contrasts"] = {}
    for c, a in ARM.items():
        js = np.where(conc, vec[f"jev_{c}"], vec[f"rsn_{c}"]); gs = np.where(conc, vec[f"gut_{c}"], vec[f"rsn_{c}"])
        R["j3_contrasts"][f"{c}: Jev split - gut split"] = pts(ci(wmean(W, js - gs)))
        R["j3_contrasts"][f"{c}: Jev everywhere - majority of 3 reasoned"] = pts(ci(wmean(W, vec[f"jev_{c}"] - (maj[a] == y))))
        R["j3_contrasts"][f"{c}: Jev everywhere - tuned gut everywhere"] = pts(ci(wmean(W, vec[f"jev_{c}"] - vec[f"gut_{c}"])))
        best = max(JURORS, key=lambda j: T[f"ok_r_{a}_{j}"].mean())
        R["j3_contrasts"][f"{c}: Jev everywhere - best single reasoned juror ({best})"] = pts(ci(wmean(W, vec[f"jev_{c}"] - T[f"ok_r_{a}_{best}"].values)))
    pd.DataFrame(pol).to_csv(f"{OUT}/j3.csv", index=False); R["j3"] = pol

    # ---------- cost and latency
    J = pd.read_csv(f"{JB}/jev_bff_results/items.csv")
    lat = {c: dict(p50=round(float(J[J.cond == c].latency.median()), 3), p95=round(float(J[J.cond == c].latency.quantile(0.95)), 3),
                   mean=round(float(J[J.cond == c].latency.mean()), 3), in_tok_mean=round(float(J[J.cond == c].in_tok.mean()), 1),
                   usd_per_1k_items=round(float(J[J.cond == c].in_tok.mean() * JEV_PRICE * 1000), 4)) for c in ARM}
    ours = {}
    for c, a in ARM.items():
        ours[c] = dict(rsn_out_tok_mean=round(float(ntok[a].mean()), 1), rsn_usd_per_1k_items=round(float(crsn[a].mean() * 1000), 4),
                       gut_usd_per_1k_items=round(float(cgut[a].mean() * 1000), 4),
                       rsn_usd_per_1k_by_juror={j: round(float(T[f"cost_rsn_{a}_{j}"].mean() * 1000), 4) for j in JURORS},
                       rsn_out_tok_by_type={TN[t]: round(float(ntok[a][T.subset.values == t].mean()), 1) for t in TYPES})
    # reasoning wall time: OX02 logs only have chunk times (100 parallel requests per chunk), no per-call latency
    import re
    wall = {}
    for j in JURORS:
        for l in open(f"overturn/scale/OX02/logs/{j}.log"):
            mm = re.search(rf"{j} ([AB]) (gut|rsn) chunk \d+ n (\d+) cost [\d.]+ (\d+)s", l)
            if mm: wall.setdefault(f"{j}|{mm.group(1)}|{mm.group(2)}", []).append(int(mm.group(4)))
    R["cost"] = dict(jev=lat, ours=ours, ox02_chunk_wall_s={k: dict(n_chunks=len(v), median=float(np.median(v)), max=int(max(v))) for k, v in wall.items()})
    json.dump(R["cost"], open(f"{OUT}/cost.json", "w"), indent=1)
    json.dump(R, open(f"{OUT}/all.json", "w"), indent=1, default=str)
    print(json.dumps({k: R[k] for k in ("n_test", "n_test_q", "n_cal_pool", "cal30_types", "thr_cal30", "thr_type", "thr_cal_all", "n_test_by_type", "cutoff_noise")}, indent=1))


if __name__ == "__main__":
    main()
