"""SAUD v2: recompute the deciding Stage B numbers (DISC.md, CONF.md) from raw reads. Writes audit_work/v2/b_main.json."""
import json, sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_core import *  # noqa
from sklearn.linear_model import LogisticRegression

st = {}; D0 = build(st); D, thr = score(D0)
out = dict(alias=st, n_rows=len(D))

# ---- run hygiene from the raw rows
R_ = D[D.has_r]; G_ = D[D.has_g]
out["hyg"] = dict(
    gut_unpaid=int((G_.g_paid.fillna(0) <= 0).sum()), rsn_unpaid=int((R_.r_paid.fillna(0) <= 0).sum()),
    gut_seeds=G_.groupby("arm").g_seed.unique().astype(str).to_dict(), rsn_seeds=R_.groupby("arm").r_seed.unique().astype(str).to_dict(),
    rsn_T=R_.groupby("arm").r_T.unique().astype(str).to_dict(), rsn_maxt=R_.r_maxt.unique().astype(str).tolist(),
    gv_vs_margin_disagree=int(((G_.gv.isin([0, 1])) & np.isfinite(G_.m) & (G_.gv != G_.g01)).sum()))
# parse per juror x cell, by stage
pz = {}
for (j, a, s), G in D.groupby(["juror", "arm", "bsplit"]):
    gc, rc = ARMS[a]
    if G.has_g.any(): pz[f"{s}:{j}:{gc}"] = round(float(np.isfinite(G[G.has_g].m).mean()), 4)
    if G.has_r.any(): pz[f"{s}:{j}:{rc}"] = round(float(1 - G[G.has_r].unp.mean()), 4)
out["parse_min"] = {s: min((v, k) for k, v in pz.items() if k.startswith(s)) for s in ("cal", "dev", "conf")}
out["lstop"] = {s: round(float(R_[R_.bsplit == s].lstop.mean()), 4) for s in ("cal", "dev", "conf")}
# mention of the reference in traces
R_ = R_.assign(ment=R_.r_text.str.contains("reference|expert", case=False, regex=True))
out["mention"] = {f"{s}:{a}": round(float(G.ment.mean()), 3) for (s, a), G in R_.groupby(["bsplit", "arm"])}

# ---- per set
def logit_err(X, seed=SEED):
    Wt = weights(X.qc.values, seed); acc = {}
    for c in ("okg_0", "okr_0", "okg_1", "okr_1"):
        acc[c] = np.clip((Wt * X[c].values).sum(1) / Wt.sum(1), 1e-4, 1 - 1e-4)
    lg = {c: np.log(v / (1 - v)) for c, v in acc.items()}
    Al = (lg["okr_0"] - lg["okg_0"]) - (lg["okr_1"] - lg["okg_1"]); er = (1 - acc["okg_1"]) / (1 - acc["okr_1"])
    # proportional null: A if both lose the same share of errors
    e = {c: 1 - acc[c] for c in acc}; sg = 1 - e["okg_1"] / e["okg_0"]; sr = 1 - e["okr_1"] / e["okr_0"]
    Aprop = e["okg_0"] * sg - e["okr_0"] * sg  # gut errors cut at share sg; reasoning cut at the same share
    Aobs = (acc["okr_0"] - acc["okg_0"]) - (acc["okr_1"] - acc["okg_1"])
    # null with a common share s = pooled share of errors cut: A_null = s*(e_g0 - e_r0); report with the reasoning share as in BCON?
    ci = lambda v, k=1: [round(k * float(v[0]), 3), round(k * float(np.percentile(v[1:], 2.5)), 3), round(k * float(np.percentile(v[1:], 97.5)), 3)]
    return dict(A_logit=ci(Al), err_ratio=ci(er), share_cut_gut=ci(sg, 100), share_cut_rsn=ci(sr, 100),
                A_null_rsn_share=ci(sr * (e["okg_0"] - e["okr_0"]), 100), excess_vs_rsn_share=ci(Aobs - sr * (e["okg_0"] - e["okr_0"]), 100),
                log_err_interaction=ci(np.log((e["okg_0"] / e["okr_0"]) / (e["okg_1"] / e["okr_1"]))))


def bits_arm(T, arm):
    X = T[(T.arm == arm) & T.has_g & T.has_r & np.isfinite(T.m)].reset_index(drop=True).copy(); X["bits"] = np.nan
    fold = X.qid.map(lambda s: H("SAUD:fold:" + s) % 5).values
    for _, s in X.groupby(["subset", "juror"]):
        idx = s.index.values
        for k in range(5):
            te = idx[fold[idx] == k]; tr = idx[fold[idx] != k]
            if len(te) == 0: continue
            a = X.loc[tr]; b = X.loc[te]; y = b.gold.values
            if a.gold.nunique() < 2: X.loc[te, "bits"] = 0.0; continue
            g0 = LogisticRegression().fit(a[["m"]], a.gold); g1 = LogisticRegression().fit(a[["m", "r01"]], a.gold)
            ll = lambda p: -(y * np.log2(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log2(np.clip(1 - p, 1e-6, 1 - 1e-6)))
            X.loc[te, "bits"] = ll(g0.predict_proba(b[["m"]])[:, 1]) - ll(g1.predict_proba(b[["m", "r01"]])[:, 1])
    return X


def analyze(name):
    T = D[D.bsplit == name]; Wd = wide(T); R = {}
    R["pooled"] = core(Wd); R["raw"] = core(Wd, "okraw")
    for col in ("family", "bench", "juror", "chk"):
        R[f"by_{col}"] = {v: core(G) for v, G in Wd.groupby(col)}
    R["fam_x_bench"] = {f"{f}:{b}": core(G) for (f, b), G in Wd.groupby(["family", "bench"])}
    R["subset"] = {v: core(G) for v, G in Wd.groupby("subset")}
    X = Wd[core_mask(Wd)]
    R["mech"] = logit_err(X)
    R["mech_by"] = {f"{c}:{v}": logit_err(G) for c in ("family", "bench") for v, G in X.groupby(c)}
    R["mech_by"]["gptoss:financebench"] = logit_err(X[(X.family == "gptoss") & (X.bench == "financebench")])
    R["mech_by"]["qwen:financebench"] = logit_err(X[(X.family == "qwen") & (X.bench == "financebench")])
    nr = X.dropna(subset=["n_out_0", "n_out_1"]); Wt = weights(nr.qc.values)
    v = (Wt * nr.n_out_1.values.astype(float)).sum(1) / (Wt * nr.n_out_0.values.astype(float)).sum(1)
    R["tok_ratio"] = [round(v[0], 3), round(np.percentile(v[1:], 2.5), 3), round(np.percentile(v[1:], 97.5), 3)]
    b0, b1 = bits_arm(T, "0"), bits_arm(T, "1")
    J = b0[["juror", "item_id", "qc", "bits"]].merge(b1[["juror", "item_id", "bits"]], on=["juror", "item_id"], suffixes=("0", "1"))
    k = lambda x: [round(t / 100, 4) for t in bmean(x, J.qc.values)]
    R["bits"] = dict(n=len(J), bits0=k(J.bits0), bits1=k(J.bits1), diff=k(J.bits0 - J.bits1))
    Z = Wd.dropna(subset=["okg_pl", "okg_1"]); Z = Z[~Z.pl_same.astype(bool)]
    R["placebo"] = dict(n=len(Z), est=bmean(Z.okg_1 - Z.okg_pl, Z.qc.values),
                        by_bench={b: bmean(G.okg_1 - G.okg_pl, G.qc.values) for b, G in Z.groupby("bench")},
                        Gpl=round(100 * Z.okg_pl.mean(), 1), Gpl_by={b: round(100 * G.okg_pl.mean(), 1) for b, G in Z.groupby("bench")})
    Z2 = Wd.dropna(subset=["okg_pl", "okr_pl", "okg_0", "okr_0"]); Z2 = Z2[~Z2.pl_same.astype(bool)]
    x2 = (Z2.okr_pl - Z2.okr_0) - (Z2.okg_pl - Z2.okg_0)
    R["copy_vs_check"] = dict(n=len(Z2), est=bmean(x2, Z2.qc.values), by_bench={b: bmean(x2[G.index], G.qc.values) for b, G in Z2.groupby("bench")})
    R["R1_minus_Rpl"] = bmean((Z2.okr_1 - Z2.okr_pl).dropna(), Z2.dropna(subset=["okr_1"]).qc.values) if "okr_1" in Z2 else None
    # floors
    if name == "conf":
        f = {}
        for a, base in (("0d", "0"), ("1d", "1")):
            Y = Wd.dropna(subset=[f"tuned_{a}"]); f["G" + base] = float((Y[f"tuned_{a}"] != Y[f"tuned_{base}"]).mean())
            Y2 = Wd.dropna(subset=[f"r01_{a}", f"r01_{base}"]); f["R" + base] = float((Y2[f"r01_{a}"] != Y2[f"r01_{base}"]).mean())
            f[f"n_{a}"] = [len(Y), len(Y2)]
        N = int(Wd[["okg_0", "okr_0", "okg_1", "okr_1"]].notna().all(1).sum())
        FA = 196 * np.sqrt((f["G0"] + f["R0"] + f["G1"] + f["R1"]) / (2 * N)); FB = 196 * np.sqrt((f["G1"] + f["R1"]) / (2 * N))
        R["floor"] = dict(f={k_: (round(100 * v_, 2) if not k_.startswith("n_") else v_) for k_, v_ in f.items()}, N=N, F_A=round(FA, 3), F_B2=round(FB, 3))
        # old floor |A_dup - A_orig| on dup items
        Y = Wd[Wd.dup.astype(bool)].dropna(subset=["okg_0d", "okr_0d", "okg_1d", "okr_1d", "okg_0", "okr_0", "okg_1", "okr_1"])
        Ad = ((Y.okr_0d - Y.okg_0d) - (Y.okr_1d - Y.okg_1d)).mean(); Ao = ((Y.okr_0 - Y.okg_0) - (Y.okr_1 - Y.okg_1)).mean()
        R["floor"]["old_abs_diff"] = round(100 * abs(Ad - Ao), 2); R["floor"]["n_dup_rows"] = len(Y)
    else:
        R["floor"] = dict(F_A=0.0, F_B2=0.0)
    FA, FB = R["floor"]["F_A"], R["floor"]["F_B2"]; a, lo, hi = R["pooled"]["A"]; d, l2, h2 = R["pooled"]["G1_R1"]
    R["calls"] = dict(B1="holds" if (a >= 3 and lo > FA) else "fails" if hi < 3 else "unresolved",
                      B2="holds" if l2 - FB >= -1 else "fails" if h2 < -1 else "unresolved")
    R["signs"] = {k_: {v_: (np.sign(c[k_][0]) == np.sign(R["pooled"][k_][0])) for v_, c in {**R["by_family"], **R["by_bench"]}.items()}
                  for k_ in ("A", "G1_R1")}
    # parse-clean core
    Xc = X[(X.unp_0 == 0) & (X.unp_1 == 0) & (X.lstop_0 == 0) & (X.lstop_1 == 0)]
    R["parse_clean"] = dict(n_drop=len(X) - len(Xc), **{k_: core(Xc)[k_] for k_ in ("A", "G1_R1")})
    R["fixes"] = dict(n=int(((X.okg_0 == 0) & (X.okr_0 == 1)).sum()),
                      G1_right=round(100 * X[(X.okg_0 == 0) & (X.okr_0 == 1)].okg_1.mean(), 1),
                      R1_right=round(100 * X[(X.okg_0 == 0) & (X.okr_0 == 1)].okr_1.mean(), 1))
    # bridge against saved reads
    RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
    RA = RA[RA.in_primary & RA.source.isin(["SW2", "B2"])][["juror", "item_id", "gut01", "r"]]
    Bx = T[(T.arm == "0") & T.has_g & T.has_r].merge(RA, on=["juror", "item_id"])
    R["bridge"] = {}
    for j, G in list(Bx.groupby("juror")) + [("all", Bx)]:
        R["bridge"][j] = dict(n=len(G), gut_flip=round(100 * (G.g01 != G.gut01).mean(), 2), rsn_flip=round(100 * (G.r01 != G.r).mean(), 2),
                              d_gut=bmean((G.g01 == G.gold).astype(float) - (G.gut01 == G.gold).astype(float), G.qc.values),
                              d_rsn=bmean((G.r01 == G.gold).astype(float) - (G.r == G.gold).astype(float), G.qc.values))
    return R, Wd


for s in ("dev", "conf"):
    R, Wd = analyze(s); out[s] = R; Wd.to_parquet(f"{W}/b_{s}_wide_mine.parquet")
    # row-by-row against the team's wide file
    Tm = pd.read_csv(f"{GX}/B/out/b_{s}_wide.csv")
    M = Wd.merge(Tm, on=["juror", "item_id"], suffixes=("", "_t"))
    out[f"{s}_rowcheck"] = dict(n_mine=len(Wd), n_team=len(Tm), n_join=len(M),
                                **{c: int(((M[f"{c}"] != M[f"{t}"]) & ~(M[f"{c}"].isna() & M[f"{t}"].isna())).sum())
                                   for c, t in (("okg_0", "ok_g_0"), ("okg_1", "ok_g_1"), ("okr_0", "ok_r_0"), ("okr_1", "ok_r_1"),
                                                ("okg_pl", "ok_g_pl"), ("okr_pl", "ok_r_pl")) if t in M})
out["thr"] = {f"{k[0]}:{k[1]}:{k[2]}": round(v, 4) for k, v in thr.items()}
json.dump(out, open(f"{W}/b_main.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(json.dumps({k: out[k] for k in ("alias", "hyg", "parse_min", "lstop", "dev_rowcheck", "conf_rowcheck")}, indent=1, default=str))
for s in ("dev", "conf"):
    R = out[s]; print(s, "pooled", R["pooled"]); print(" raw", R["raw"]["A"], R["raw"]["G1_R1"]); print(" calls", R["calls"], R["floor"])
