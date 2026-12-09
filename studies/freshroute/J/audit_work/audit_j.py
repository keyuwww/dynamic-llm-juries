"""JAUD audit of J/RESULTS.md. Independent recompute from raw files (no frozen_b, no kit, no J code).
From interp_oct17/:  ../.venv/bin/python -W ignore overturn/freshroute/J/audit_work/audit_j.py
Bootstrap: explicit row resampling by question cluster (not weights), B = 2000, own seed (11). A second pass with the J weights
recipe (rng.choice, seed 0) checks exact interval reproduction for a few headline numbers."""
import glob, hashlib, json, re, sys
import numpy as np, pandas as pd
from scipy.stats import rankdata, spearmanr
from sklearn.linear_model import LogisticRegression

JB = "overturn/pivot/team/repo/experiments/jev_bff"
OUT = "overturn/freshroute/J/audit_work"
JUR = ["oss20", "oss120", "q36"]; TY = ["fin_conc", "fin_mixed", "fin_comp"]
TN = dict(fin_conc="conceptual", fin_mixed="mixed", fin_comp="computational", all="all")
A = {"noref": "A", "ref": "B"}
PRICE = 0.042 / 1e6
log = {}


def thr_fit(x, y):
    x = np.asarray(x, float); y = np.asarray(y, int); k = np.isfinite(x); x, y = x[k], y[k]
    if len(set(y)) < 2: return 0.0
    f = LogisticRegression().fit(x[:, None], y); a, b = f.intercept_[0], f.coef_[0, 0]
    return -a / b if b > 0 else 0.0


# ------------------------------------------------------------------ frame
O = pd.read_csv("overturn/scale/OX02/pairs.csv")
O = O[(O.bench == "bff") & O.arm.isin(["A", "B"]) & O.juror.isin(JUR)].copy()
assert not O.duplicated(["juror", "arm", "item_id"]).any()
RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); RA = RA[RA.source == "WRH"]
# consistency of split / qcluster within WRH
g = RA.groupby("item_id").agg(ns=("split", "nunique"), nq=("qcluster", "nunique"))
log["wrh_split_or_qc_inconsistent"] = int(((g.ns > 1) | (g.nq > 1)).sum())
RA = RA.drop_duplicates("item_id").set_index("item_id")
O["split"] = O.item_id.map(RA.split); O["qc"] = O.item_id.map(RA.qcluster); O["uid"] = O.item_id.map(RA.uid)
log["ox02_bff_items"] = int(O.item_id.nunique()); log["ox02_missing_split"] = int(O.split.isna().sum())
lab = {}
for f in sorted(glob.glob("overturn/checkroute/labels/B*.jsonl")):
    for l in open(f):
        try: x = json.loads(l)
        except Exception: continue
        L = str(x.get("label", "")).strip().upper()
        if L in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in lab: lab[x["uid"]] = L
O["chk"] = O.uid.map(lab)
O["m"] = -O.margin
# gut cut-offs: BFF cal rows, per juror x cls x arm
cal = O[O.split == "cal"]
log["gut_cal_items_by_type"] = cal.drop_duplicates("item_id").cls.value_counts().to_dict()
TH = {k: thr_fit(G.m, G.gold) for k, G in cal.groupby(["juror", "cls", "arm"])}
log["gut_thr"] = {"|".join(k): round(v, 3) for k, v in TH.items()}
O["thr"] = [TH[(j, c, a)] for j, c, a in zip(O.juror, O.cls, O.arm)]
O["tuned"] = (O.m > O.thr).astype(int); O["okg"] = (O.tuned == O.gold).astype(float); O["okr"] = (O.rsn01 == O.gold).astype(float)
# costs and input tokens from raw (keep last per item)
raw = []
for j in JUR:
    for a in "AB":
        for rd in ("gut", "rsn"):
            for l in open(f"overturn/scale/OX02/raw/{j}__{a}__{rd}.jsonl"):
                r = json.loads(l); raw.append(dict(juror=j, arm=a, item_id=r["item_id"], read=rd, cost=r["cost"], n_in=r["n_in"], n_out=r["n_out"]))
RW = pd.DataFrame(raw)
log["raw_dup_rows"] = int(RW.duplicated(["juror", "arm", "item_id", "read"]).sum())
RW = RW.drop_duplicates(["juror", "arm", "item_id", "read"], keep="last")
for rd in ("gut", "rsn"):
    X = RW[RW.read == rd].set_index(["juror", "arm", "item_id"])
    k = pd.MultiIndex.from_frame(O[["juror", "arm", "item_id"]])
    for c in ("cost", "n_in", "n_out"): O[f"{rd}_{c}"] = X[c].reindex(k).values
log["n_out_pairs_vs_raw_mismatch"] = int((O.n_out != O.rsn_n_out).sum())


def jload(name):
    J = pd.read_csv(f"{JB}/{name}_bff_results/items.csv")
    assert not J.duplicated(["id", "cond"]).any()
    return J


J = jload("jev")
log["jev_rows"] = len(J); log["jev_ids"] = int(J.id.nunique()); log["jev_cond"] = J.cond.value_counts().to_dict()
log["jev_model"] = J.jev_model.unique().tolist(); log["jev_p_range"] = [float(J.p.min()), float(J.p.max())]
P = J.pivot(index="id", columns="cond", values="p")
hum = J.groupby("id").human.agg(["first", "nunique"]); assert (hum["nunique"] == 1).all()
items = O.drop_duplicates("item_id").set_index("item_id")
ids_j = set(P.index); ids_o = set(items.index)
log["jev_ids_in_ox02"] = len(ids_j & ids_o); log["jev_ids_not_in_ox02"] = sorted(ids_j - ids_o)
both = P.dropna().index
log["jev_ids_with_both_conds"] = len(both); log["jev_noref_only"] = sorted(set(P.index) - set(both))
log["noref_only_in_ox02"] = sorted(set(log["jev_noref_only"]) & ids_o)
keep = sorted(set(both) & ids_o); log["joined"] = len(keep)
I = items.loc[keep].copy()
I["human"] = hum.loc[keep, "first"]
log["gold_ne_human"] = int((I.gold != I.human).sum())
log["ox02_group_of_joined"] = I.group.value_counts().to_dict()
log["ox02_unanimous_items"] = int((items.group == "unanimous").sum())
log["ox02_unanimous_not_in_jev"] = int(((items.group == "unanimous") & ~items.index.isin(list(ids_j))).sum())
log["joined_split"] = I.split.value_counts().to_dict()
for c in ("noref", "ref"): I[f"p_{c}"] = P.loc[keep, c]
for name in ("jeff", "laya", "clm"):
    S = jload(name).pivot(index="id", columns="cond", values="p")
    for c in ("noref", "ref"): I[f"{name}_{c}"] = S[c].reindex(keep).values
    log[f"{name}_missing_on_joined"] = {c: int(I[f"{name}_{c}"].isna().sum()) for c in ("noref", "ref")}
log["clmraw_ids"] = int(pd.read_csv(f"{JB}/clm-raw_bff_results/items.csv").id.nunique())
JI = J.set_index(["id", "cond"])
for c in ("noref", "ref"): I[f"tok_{c}"] = [JI.loc[(i, c), "in_tok"] for i in keep]
for j in JUR:
    for c, a in A.items():
        X = O[(O.juror == j) & (O.arm == a)].set_index("item_id").loc[keep]
        for col in ("tuned", "okg", "okr", "rsn01", "m", "n_out", "gut_cost", "rsn_cost", "gut_n_in", "rsn_n_in"):
            I[f"{col}_{c}_{j}"] = X[col].values
I = I.reset_index().rename(columns={"index": "item_id"})

# Jev cut-off from 30 cal items
C = I[I.split == "cal"].copy(); C["h"] = [hashlib.sha256(f"BRIEF43:J:cal|{i}".encode()).hexdigest() for i in C.item_id]
C30 = pd.concat([G.sort_values("h").head(10) for _, G in C.groupby("cls")])
JTH = {c: thr_fit(C30[f"p_{c}"], C30.gold) for c in A}; log["jev_thr"] = {c: round(v, 4) for c, v in JTH.items()}
log["cal_by_type"] = C.cls.value_counts().to_dict(); log["cal_correct_by_type"] = C.groupby("cls").gold.agg(["sum", "count"]).to_dict()
T = I[I.split == "test"].reset_index(drop=True); y = T.gold.values.astype(int)
log["n_test"] = len(T); log["n_q"] = int(T.qc.nunique()); log["test_by_type"] = T.cls.value_counts().to_dict()
log["test_q_by_type"] = T.groupby("cls").qc.nunique().to_dict()
log["qc_cross_type"] = int((T.groupby("qc").cls.nunique() > 1).sum())
for c in A:
    T[f"j5_{c}"] = (T[f"p_{c}"] >= 0.5).astype(int); T[f"jt_{c}"] = (T[f"p_{c}"] > JTH[c]).astype(int)
# per-type Jev cut-off (all cal rows of the type) and all-cal
for c in A:
    th = {s: thr_fit(G[f"p_{c}"], G.gold) for s, G in C.groupby("cls")}
    pr = np.array([p > th[s] for p, s in zip(T[f"p_{c}"], T.cls)]).astype(int)
    log[f"pertype_thr_{c}"] = {s: round(v, 3) for s, v in th.items()}; log[f"pertype_acc_{c}"] = round(100 * (pr == y).mean(), 2)

# ------------------------------------------------------------------ bootstrap (row resampling)
B = 2000


def draws(qc, seed=11):
    qs, inv = np.unique(qc, return_inverse=True); rows = [np.where(inv == k)[0] for k in range(len(qs))]
    rng = np.random.default_rng(seed)
    return [np.arange(len(qc))] + [np.concatenate([rows[k] for k in rng.integers(0, len(qs), len(qs))]) for _ in range(B)]


def ci(f, D):
    v = np.array([f(ix) for ix in D], float); b = v[1:][np.isfinite(v[1:])]
    return [round(float(v[0]), 4), round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)]


def kap(yy, pp):
    po = (yy == pp).mean(); p1, q1 = yy.mean(), pp.mean(); pe = p1 * q1 + (1 - p1) * (1 - q1)
    return (po - pe) / (1 - pe) if pe < 1 else np.nan


def auc(yy, s):
    n1 = yy.sum(); n0 = len(yy) - n1
    if n1 == 0 or n0 == 0: return np.nan
    r = rankdata(s); return (r[yy == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def phi(a, b):
    ma, mb = a.mean(), b.mean(); d = np.sqrt(ma * (1 - ma) * mb * (1 - mb))
    return (np.mean(a * b) - ma * mb) / d if d > 0 else np.nan


pc = lambda v: [round(100 * x, 2) for x in v]  # noqa: E731
res = dict(log=log)
OK = {}
for c in A:
    OK[f"j5_{c}"] = (T[f"j5_{c}"].values == y).astype(float); OK[f"jt_{c}"] = (T[f"jt_{c}"].values == y).astype(float)
    OK[f"g_{c}"] = np.mean([T[f"okg_{c}_{j}"] for j in JUR], 0); OK[f"r_{c}"] = np.mean([T[f"okr_{c}_{j}"] for j in JUR], 0)
    OK[f"maj_{c}"] = ((np.sum([T[f"rsn01_{c}_{j}"] for j in JUR], 0) >= 2).astype(int) == y).astype(float)

# J1
j1 = []; jj = []
for t in TY + ["all"]:
    msk = np.ones(len(T), bool) if t == "all" else (T.cls == t).values
    S = T[msk].reset_index(drop=True); ys = y[msk]; D = draws(S.qc.values)
    for c in A:
        o = {k: v[msk] for k, v in OK.items()}
        r = dict(type=TN[t], cond=c, n=int(msk.sum()), nq=int(S.qc.nunique()), base=round(100 * ys.mean(), 2))
        for k in ("j5", "jt", "g", "r", "maj"): r[f"acc_{k}"] = pc(ci(lambda ix: o[f"{k}_{c}"][ix].mean(), D))
        r["d_jt_g"] = pc(ci(lambda ix: (o[f"jt_{c}"] - o[f"g_{c}"])[ix].mean(), D))
        r["d_jt_r"] = pc(ci(lambda ix: (o[f"jt_{c}"] - o[f"r_{c}"])[ix].mean(), D))
        for k in ("j5", "jt"): r[f"kap_{k}"] = ci(lambda ix: kap(ys[ix], S[f"{k}_{c}"].values[ix]), D)
        r["kap_g"] = ci(lambda ix: np.nanmean([kap(ys[ix], S[f"tuned_{c}_{j}"].values[ix]) for j in JUR]), D)
        r["kap_r"] = ci(lambda ix: np.nanmean([kap(ys[ix], S[f"rsn01_{c}_{j}"].values[ix]) for j in JUR]), D)
        r["auc_j"] = ci(lambda ix: auc(ys[ix], S[f"p_{c}"].values[ix]), D)
        r["auc_g"] = ci(lambda ix: np.nanmean([auc(ys[ix], S[f"m_{c}_{j}"].values[ix]) for j in JUR]), D)
        r["auc_d"] = ci(lambda ix: auc(ys[ix], S[f"p_{c}"].values[ix]) - np.nanmean([auc(ys[ix], S[f"m_{c}_{j}"].values[ix]) for j in JUR]), D)
        # error direction
        def fafr(v): return [round(float(((v == 1) & (ys == 0)).sum() / max((ys == 0).sum(), 1)), 3), round(float(((v == 0) & (ys == 1)).sum() / max((ys == 1).sum(), 1)), 3)]
        r["n_wrong"] = int((ys == 0).sum()); r["fafr_j"] = fafr(S[f"jt_{c}"].values)
        r["fafr_g"] = list(np.round(np.mean([fafr(S[f"tuned_{c}_{j}"].values) for j in JUR], 0), 3))
        r["fafr_r"] = list(np.round(np.mean([fafr(S[f"rsn01_{c}_{j}"].values) for j in JUR], 0), 3))
        r["accept_rate_jt_wrong"] = r["fafr_j"][0]
        j1.append(r)
        if t == "all":
            for j in JUR:
                gj = S[f"okg_{c}_{j}"].values; rj = S[f"okr_{c}_{j}"].values
                jj.append(dict(juror=j, cond=c, g=pc(ci(lambda ix: gj[ix].mean(), D)), r=pc(ci(lambda ix: rj[ix].mean(), D)),
                               dg=pc(ci(lambda ix: (o[f"jt_{c}"] - gj)[ix].mean(), D)), dr=pc(ci(lambda ix: (o[f"jt_{c}"] - rj)[ix].mean(), D))))
res["j1"] = j1; res["j1_juror"] = jj

# other System One models
DA = draws(T.qc.values); sy = []
for name in ("jev", "jeff", "laya", "clm"):
    for c in A:
        col = f"p_{c}" if name == "jev" else f"{name}_{c}"; th = thr_fit(C30[col], C30.gold); p = T[col].values
        sy.append(dict(model=name, cond=c, thr=round(th, 4), auroc=round(auc(y, p), 4), nnan=int(np.isnan(p).sum()),
                       acct=pc(ci(lambda ix: ((p[ix] > th) == y[ix]).mean(), DA))))
res["sys1"] = sy

# cut-off noise
rng = np.random.default_rng(5); nz = {c: [] for c in A}
for _ in range(200):
    Cd = pd.concat([G.sample(10, random_state=int(rng.integers(1e9))) for _, G in C.groupby("cls")])
    for c in A: nz[c].append(100 * ((T[f"p_{c}"] > thr_fit(Cd[f"p_{c}"], Cd.gold)) == y).mean())
res["cut_noise"] = {c: [round(np.mean(v), 2), round(np.percentile(v, 2.5), 2), round(np.percentile(v, 97.5), 2), round(min(v), 2), round(max(v), 2)] for c, v in nz.items()}

# J2
conc = (T.cls == "fin_conc").values; comp = (T.cls == "fin_comp").values
sm = lambda x, ix, m: x[ix][m[ix]].mean()  # noqa: E731
gap = {}
for c in A:
    for k in ("jt", "g", "r"): gap[f"{c}_{k}"] = pc(ci(lambda ix: sm(OK[f"{k}_{c}"], ix, conc) - sm(OK[f"{k}_{c}"], ix, comp), DA))
    for k in ("g", "r"):
        gap[f"{c}_jt-{k}"] = pc(ci(lambda ix: (sm(OK[f"jt_{c}"], ix, conc) - sm(OK[f"jt_{c}"], ix, comp)) - (sm(OK[f"{k}_{c}"], ix, conc) - sm(OK[f"{k}_{c}"], ix, comp)), DA))
res["gap"] = gap
refe = {}
for t in TY + ["all"]:
    m = np.ones(len(T), bool) if t == "all" else (T.cls == t).values
    e = {k: OK[f"{k}_ref"] - OK[f"{k}_noref"] for k in ("jt", "j5", "g", "r")}
    for k in e: refe[f"{TN[t]}_{k}"] = pc(ci(lambda ix: sm(e[k], ix, m), DA))
    for k in ("g", "r"): refe[f"{TN[t]}_jt-{k}"] = pc(ci(lambda ix: sm(e["jt"] - e[k], ix, m), DA))
res["ref_effect"] = refe
res["spear_jg"] = {c: [round(spearmanr(T[f"p_{c}"], T[f"m_{c}_{j}"]).correlation, 3) for j in JUR] for c in A}
res["spear_gg"] = {c: [round(spearmanr(T[f"m_{c}_{a}"], T[f"m_{c}_{b}"]).correlation, 3) for a in JUR for b in JUR if a < b] for c in A}
res["spear_within"] = {c: {TN[t]: [round(np.mean([spearmanr(G[f"p_{c}"], G[f"m_{c}_{j}"]).correlation for j in JUR]), 3),
                                   round(np.mean([spearmanr(G[f"m_{c}_{a}"], G[f"m_{c}_{b}"]).correlation for a in JUR for b in JUR if a < b]), 3)]
                           for t, G in T.groupby("cls")} for c in A}
ph = {}
for c in A:
    ej = 1 - OK[f"jt_{c}"]
    fg = lambda ix: np.mean([phi(ej[ix], 1 - T[f"okg_{c}_{j}"].values[ix]) for j in JUR])  # noqa: E731
    fr = lambda ix: np.mean([phi(ej[ix], 1 - T[f"okr_{c}_{j}"].values[ix]) for j in JUR])  # noqa: E731
    ph[c] = dict(jg=ci(fg, DA), jr=ci(fr, DA), d=ci(lambda ix: fg(ix) - fr(ix), DA))
res["phi"] = ph
res["fa_overall"] = {c: dict(jev=round(float(((T[f"jt_{c}"] == 1) & (y == 0)).sum() / (y == 0).sum()), 3),
                             gut=round(float(np.mean([((T[f"tuned_{c}_{j}"] == 1) & (y == 0)).sum() / (y == 0).sum() for j in JUR])), 3)) for c in A}
res["gut_accept_conc"] = {c: [round(float(T.loc[conc, f"tuned_{c}_{j}"].mean()), 3) for j in JUR] for c in A}

# J3
ntok = {c: np.mean([T[f"n_out_{c}_{j}"] for j in JUR], 0) for c in A}
crs = {c: np.mean([T[f"rsn_cost_{c}_{j}"] for j in JUR], 0) for c in A}
cgu = {c: np.mean([T[f"gut_cost_{c}_{j}"] for j in JUR], 0) for c in A}
cje = {c: T[f"tok_{c}"].values * PRICE for c in A}
chk = T.chk.isin(["HOLISTIC", "MIXED"]).values
log["chk_labels_test"] = T.chk.value_counts(dropna=False).to_dict()
j3 = []


def pol(name, w, ok, routed, fc, base, wa):
    sv = (ntok[wa] * routed).sum() / ntok[wa].sum(); cost = np.where(routed, fc, crs[wa]).sum()
    d = pc(ci(lambda ix: (ok - base)[ix].mean(), DA))
    j3.append(dict(policy=name, world=w, acc=pc(ci(lambda ix: ok[ix].mean(), DA)), d=d, routed=round(routed.mean(), 3), saved=round(sv, 3),
                   cost=round(float(cost), 3), bar="holds" if (d[1] >= -1 and sv >= .3) else "fails" if (d[2] < -1 or sv < .3) else "unresolved"))


one = np.ones(len(T), bool); zero = ~one
for c in A:
    R_ = OK[f"r_{c}"]
    pol("always R", c, R_, zero, 0, R_, c); pol("maj3", c, OK[f"maj_{c}"], zero, 0, R_, c)
    pol("gut conc", c, np.where(conc, OK[f"g_{c}"], R_), conc, cgu[c], R_, c)
    pol("const conc", c, np.where(conc, (y == 1).astype(float), R_), conc, 0, R_, c)
    pol("jev t conc", c, np.where(conc, OK[f"jt_{c}"], R_), conc, cje[c], R_, c)
    pol("jev 05 conc", c, np.where(conc, OK[f"j5_{c}"], R_), conc, cje[c], R_, c)
    pol("jev t chk", c, np.where(chk, OK[f"jt_{c}"], R_), chk, cje[c], R_, c)
    pol("gut all", c, OK[f"g_{c}"], one, cgu[c], R_, c); pol("jev t all", c, OK[f"jt_{c}"], one, cje[c], R_, c)
    pol("jev 05 all", c, OK[f"j5_{c}"], one, cje[c], R_, c)
    rg = np.random.default_rng(99); k = conc.sum(); acc = []
    for _ in range(500):
        mm = np.zeros(len(T), bool); mm[rg.choice(len(T), k, replace=False)] = True; acc.append(np.where(mm, OK[f"jt_{c}"], R_).mean())
    j3.append(dict(policy="random", world=c, acc=[round(100 * np.mean(acc), 2), round(100 * np.percentile(acc, 2.5), 2), round(100 * np.percentile(acc, 97.5), 2)],
                   d=[round(100 * (np.mean(acc) - R_.mean()), 2)]))
pol("jev ref all vs R noref", "x", OK["jt_ref"], one, cje["ref"], OK["r_noref"], "noref")
res["j3"] = j3
con = {}
for c in A:
    con[f"{c} jev split - gut split"] = pc(ci(lambda ix: (np.where(conc, OK[f"jt_{c}"], OK[f"r_{c}"]) - np.where(conc, OK[f"g_{c}"], OK[f"r_{c}"]))[ix].mean(), DA))
    con[f"{c} jev all - maj3"] = pc(ci(lambda ix: (OK[f"jt_{c}"] - OK[f"maj_{c}"])[ix].mean(), DA))
    con[f"{c} jev all - gut all"] = pc(ci(lambda ix: (OK[f"jt_{c}"] - OK[f"g_{c}"])[ix].mean(), DA))
    acc_j = {j: T[f"okr_{c}_{j}"].mean() for j in JUR}; best = max(acc_j, key=acc_j.get)
    con[f"{c} jev all - best ({best})"] = pc(ci(lambda ix: (OK[f"jt_{c}"] - T[f"okr_{c}_{best}"].values)[ix].mean(), DA))
    con[f"{c} juror rsn acc"] = {j: round(100 * v, 2) for j, v in acc_j.items()}
    con[f"{c} maj3 == best?"] = int((OK[f"maj_{c}"] == T[f"okr_{c}_{best}"].values).all())
res["contrasts"] = con

# cost and latency
lat = {}
for c in A:
    Jc = J[J.cond == c]
    lat[c] = dict(p50=round(Jc.latency.median(), 3), p95=round(Jc.latency.quantile(.95), 3), mean=round(Jc.latency.mean(), 3),
                  in_tok=round(Jc.in_tok.mean(), 1), usd_1k=round(Jc.in_tok.mean() * PRICE * 1000, 4),
                  test_in_tok=round(T[f"tok_{c}"].mean(), 1), test_usd_1k=round(cje[c].mean() * 1000, 4),
                  gut_in=round(np.mean([T[f"gut_n_in_{c}_{j}"].mean() for j in JUR]), 1), rsn_in=round(np.mean([T[f"rsn_n_in_{c}_{j}"].mean() for j in JUR]), 1),
                  rsn_out=round(ntok[c].mean(), 1), gut_usd_1k=round(cgu[c].mean() * 1000, 4), rsn_usd_1k=round(crs[c].mean() * 1000, 4),
                  rsn_usd_1k_j={j: round(T[f"rsn_cost_{c}_{j}"].mean() * 1000, 4) for j in JUR},
                  rsn_out_type={TN[t]: round(ntok[c][(T.cls == t).values].mean(), 1) for t in TY},
                  ratio_gut=round(cgu[c].mean() / cje[c].mean(), 2), ratio_rsn=round(crs[c].mean() / cje[c].mean(), 2))
wall = {}
for j in JUR:
    for l in open(f"overturn/scale/OX02/logs/{j}.log"):
        mm = re.search(rf"{j} ([AB]) (gut|rsn) chunk \d+ n (\d+) cost [\d.]+ (\d+)s", l)
        if mm: wall.setdefault(f"{j}|{mm.group(1)}|{mm.group(2)}", []).append(int(mm.group(4)))
lat["wall"] = {k: [len(v), float(np.median(v))] for k, v in wall.items()}
lat["n_calls"] = len(J)
res["cost"] = lat

# exact-recipe check (J weights: rng.choice, seed 0) for headline accuracies
def wci(x, qc):
    qs, inv = np.unique(qc, return_inverse=True); rng = np.random.default_rng(0); Wq = np.zeros((B + 1, len(qs))); Wq[0] = 1
    for b in range(1, B + 1): np.add.at(Wq[b], rng.choice(len(qs), len(qs)), 1)
    W = Wq[:, inv]; v = (W * x).sum(1) / W.sum(1)
    return pc([v[0], np.percentile(v[1:], 2.5), np.percentile(v[1:], 97.5)])
res["exact_recipe"] = {"jt_noref": wci(OK["jt_noref"], T.qc.values), "jt-r noref": wci(OK["jt_noref"] - OK["r_noref"], T.qc.values),
                       "jt ref - r ref": wci(OK["jt_ref"] - OK["r_ref"], T.qc.values),
                       "jev split - gut split noref": wci(np.where(conc, OK["jt_noref"], OK["r_noref"]) - np.where(conc, OK["g_noref"], OK["r_noref"]), T.qc.values)}
T.to_csv(f"{OUT}/frame_audit.csv", index=False)
json.dump(res, open(f"{OUT}/audit.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(json.dumps(log, indent=1, default=str))
