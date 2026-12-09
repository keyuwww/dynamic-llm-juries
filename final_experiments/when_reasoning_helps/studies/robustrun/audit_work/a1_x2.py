"""AUD: recompute X2 from the raw reads, the frozen item list and the blind labels. Own parsers, own split, own thresholds
(scipy logistic), own bagged gut, own bootstrap. Prints every X2 number RESULTS.md quotes, beside the frozen value."""
import json, math, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from alib import *  # noqa

JUR = ["oss20", "oss120", "q36"]; FAM = dict(oss20="oss", oss120="oss", q36="qwen")
R = json.load(open(f"{P}/freeze/out_a/results.json"))

# ---------------------------------------------------------------- items and labels
I = pd.read_csv(f"{P}/freeze/items_a.csv", dtype={"hrank": str, "sm_split": str, "x4_class": str}, keep_default_na=False)
for c in ("read_x2", "x2_pilot", "x2_noise", "x4", "x4_opus", "x4_noise", "x4_pilot"): I[c] = I[c].astype(str).eq("True")
SE = pd.read_parquet(f"{P}/X2/se_items.parquet"); SM = pd.read_parquet(f"{P}/X2/sm_items.parquet")
X = I.merge(pd.concat([SE[["uid", "question", "response_a", "response_b", "ratio_bin", "aug11_slice", "w_new_acct", "l_new_acct"]],
                       SM[["uid", "question", "response_a", "response_b", "vs_qwen36", "vs_strict"]]]), on="uid", how="left")
assert X.uid.is_unique and len(X) == len(I)
import glob
lab = {}
for f in sorted(glob.glob(f"{P}/X2/labels/B*.jsonl")):
    for r in jl(f):
        L_ = str(r.get("label", "")).strip().upper()
        if L_ in ("REASONING", "HOLISTIC", "MIXED") and r.get("uid") and r["uid"] not in lab: lab[r["uid"]] = L_
qa = {}
for r in jl(f"{P}/X2/labels/QA.jsonl"):
    L_ = str(r.get("label", "")).strip().upper()
    if L_ in ("REASONING", "HOLISTIC", "MIXED") and r.get("uid") and r["uid"] not in qa: qa[r["uid"]] = L_
print("labels", len(lab), pd.Series(lab).value_counts().to_dict())
J = [(lab[u], qa[u]) for u in qa if u in lab]
two = lambda s: "HOL" if s == "HOLISTIC" else "CHK"
def kap(pairs):
    a = np.array([p[0] for p in pairs]); b = np.array([p[1] for p in pairs]); po = (a == b).mean()
    pe = sum((a == c).mean() * (b == c).mean() for c in set(a) | set(b)); return po, (po - pe) / (1 - pe)
print("QA n", len(J), "2-way agree/kappa %.4f %.4f" % kap([(two(a), two(b)) for a, b in J]), "3-way %.4f %.4f" % kap(J))
X["label"] = X.uid.map(lab); X["klass"] = np.where(X.label.isna(), "", np.where(X.label == "HOLISTIC", "HOL", "CHECK"))

# ---------------------------------------------------------------- SE split (PROTOCOL_A rule, own code)
S = X[X.source == "se"].copy()
S["role"] = np.where(~S.read_x2, "unread", np.where(S.klass == "", "unlabelled", "reserve"))
for k in ("CHECK", "HOL"):
    pool = S[(S.role == "reserve") & (S.klass == k)].sort_values("hrank")
    cal = list(pool[~pool.x4].index[:30]); S.loc[cal, "role"] = "cal"; rest = pool.drop(cal)
    if k == "CHECK":
        x4i = list(rest[rest.x4].index); fill = list(rest[~rest.x4].index[:max(0, 800 - len(x4i))]); S.loc[x4i + fill, "role"] = "test"
    else:
        non = rest[rest.subset != "philosophy"]; ph = rest[rest.subset == "philosophy"].sort_values(["x4", "hrank"], ascending=[False, True])
        allowed = max(int(math.floor(0.25 * len(non) + 1e-9)), int(ph.x4.sum()))
        S.loc[non.index, "role"] = "test"; S.loc[ph.index[:allowed], "role"] = "test"
X["role"] = X.uid.map(S.set_index("uid").role)
sm = X.source == "sm"
X.loc[sm, "role"] = np.where(X.loc[sm, "sm_split"] == "cal", "cal", np.where(X.loc[sm, "klass"] == "", "unlabelled", "test"))
X["cell"] = np.where(sm, "smallmath", "se_" + X.klass)
print("SE roles", S.groupby(["role", "klass"]).size().to_dict())
print("philosophy share of SE HOL test", round((S[(S.role == "test") & (S.klass == "HOL")].subset == "philosophy").mean(), 4))
print("X4 items in X2 test", int((X.x4 & (X.role == "test")).sum()), "of", int(X.x4.sum()))

# ---------------------------------------------------------------- raw reads, own parse
R_ = X[X.read_x2].copy()
grp = R_.groupby(["question", "response_a", "response_b"]).uid.apply(list)
alias = {}
for ids in grp:
    for u in ids: alias[u] = ids
rows = []; mism = dict(gut=0, rsn=0, n=0, sw_from_alias=0, from_alias=0)
for j in JUR:
    G = {r["item_id"]: r for r in jl(f"{P}/X2/run/raw/{j}__gut.jsonl")}
    Rs = {r["item_id"]: r for r in jl(f"{P}/X2/run/raw/{j}__rsn.jsonl")}
    R2 = {r["item_id"]: r for r in jl(f"{P}/X2/run/raw/{j}__rsn2.jsonl")}
    FR = {r["src_key"]: r["margin"] for r in jl(f"{P}/X2/run/raw/{j}__forced.jsonl") if r.get("src_key")}
    def get(d, u, suf=""):
        if u + suf in d: return d[u + suf], False
        for v in alias.get(u, []):
            if v + suf in d: return d[v + suf], True
        return None, False
    for r in R_.itertuples():
        g, a1 = get(G, r.uid); rr, a2 = get(Rs, r.uid)
        if g is None or rr is None: continue
        mism["from_alias"] += a1 or a2
        m = gut_margin_m(g)
        if g.get("margin") is not None and np.isfinite(m) and abs(-g["margin"] - m) > 1e-6: mism["gut"] += 1
        v = rsn_verdict(rr, FAM[j]); mism["rsn"] += int(v != rr["v"]); mism["n"] += 1
        fm = FR.get(rr.get("key"), np.nan); fm = np.nan if fm is None else fm
        rsn01 = v if v in (0, 1) else (int(fm < 0) if np.isfinite(fm) else 0)
        gs, a3 = get(G, r.uid, "-sw"); msw = -gut_margin_m(gs) if gs is not None else np.nan   # swapped margin, signed toward original A
        r2 = R2.get(r.uid); rsn2 = (rsn_verdict(r2, FAM[j]) if r2 else np.nan)
        rsn2 = (rsn2 if rsn2 in (0, 1) else 0) if r2 else np.nan
        rows.append(dict(judge=j, uid=r.uid, m=m, m_sw=msw, rsn01=rsn01, unp=int(v == -1), len_stop=int("length" in str(rr.get("finish"))), rsn2=rsn2))
D = pd.DataFrame(rows).merge(X.drop(columns=["question", "response_a", "response_b"]), on="uid", how="left")
print("parse check vs stored fields:", mism)
D["gut01"] = np.where(np.isfinite(D.m), (D.m > 0).astype(int), -1)
D["m2"] = np.where(np.isfinite(D.m_sw), (D.m + D.m_sw) / 2, D.m)
D["gut2"] = np.where(D.m2 > 0, 1, np.where(D.m2 < 0, 0, D.gut01))
print("rows by judge", D.groupby("judge").size().to_dict())

# pilot L6 rule (label-free)
pl = D[D.x2_pilot & (D.judge == "oss20") & (D.source == "sm") & (D.level == 6)]
print("oss20 L6 pilot n %d trunc %.4f" % (len(pl), pl.len_stop.mean()))
pg = D[D.x2_pilot].groupby(["judge", "cell_site"]).apply(lambda g: pd.Series(dict(rsn_parse=(g.unp == 0).mean(), gut_parse=(np.isfinite(g.m) & np.isfinite(g.m_sw)).mean(), cap=g.len_stop.mean(), unp_eq_cap=bool(((g.unp == 1) <= (g.len_stop == 1)).all()))))
print("pilot parse\n", pg.round(3).to_string())
unp_pil = D[D.x2_pilot & (D.unp == 1)]; print("pilot unparsed", len(unp_pil), "of which cap hits", int(unp_pil.len_stop.sum()), unp_pil.groupby("judge").size().to_dict())
if pl.len_stop.mean() > 0.25: D = D[~((D.judge == "oss20") & (D.source == "sm") & (D.level == 6))].copy()
D["ok_r"] = (D.rsn01 == D.goldA).astype(float); D["ok_raw"] = (D.gut01 == D.goldA).astype(float); D["ok_sw"] = (D.gut2 == D.goldA).astype(float)

# fixed cut-offs
thr = {(j, c): logit_thr(g.m, g.goldA) for (j, c), g in D[D.role == "cal"].groupby(["judge", "cell"])}
print("fixed thresholds (mine vs frozen):", {f"{j}|{c}": (round(t, 3), R["x2"]["thresholds"].get(f"{j}|{c}")) for (j, c), t in thr.items()})
D["thr"] = [thr.get((j, c), 0.0) for j, c in zip(D.judge, D.cell)]
D["ok_tf"] = ((np.where(np.isfinite(D.m), (D.m > D.thr).astype(int), 0)) == D.goldA).astype(float)

# bagged cross-fitted gut
D = D.reset_index(drop=True); D["ok_t"] = np.nan
pool = D[D.role.isin(["cal", "test", "reserve"])]
for (j, c), g in pool.groupby(["judge", "cell"]):
    uids = np.array(sorted(g.uid.unique())); te = D.index[(D.judge == j) & (D.cell == c) & (D.role == "test")]
    gi = g.set_index("uid"); m = D.loc[te, "m"].values; y = D.loc[te, "goldA"].values; tu = D.loc[te, "uid"].values
    acc = np.zeros(len(te)); cnt = np.zeros(len(te))
    keys = np.array([sha_int(f"BRIEF46:FRTA:bag:{kk}|{u}") for kk in range(1, 201) for u in uids], dtype=object).reshape(200, len(uids))
    for kk in range(200):
        pick = uids[np.argsort(keys[kk])[:30]]; s_ = gi.loc[pick]; t = logit_thr(s_.m.values, s_.goldA.values)
        out = ~np.isin(tu, pick); ok = (np.where(np.isfinite(m), (m > t).astype(int), 0) == y); acc[out] += ok[out]; cnt[out] += 1
    D.loc[te, "ok_t"] = acc / np.maximum(cnt, 1)
D["gain"] = D.ok_r - D.ok_t; D["gain_f"] = D.ok_r - D.ok_tf
D.to_parquet(f"{P}/audit_work/x2_mine.parquet")
T = D[D.role == "test"].copy(); SEt = T[T.source == "se"]
OUT = {}
def show(name, mine, frozen=None):
    s = fmt(mine) if isinstance(mine, dict) else str(mine)
    f = "" if frozen is None else (fmt(frozen) if isinstance(frozen, dict) and "pt" in frozen else str(frozen))
    match = ""
    if isinstance(mine, dict) and isinstance(frozen, dict) and "pt" in frozen:
        match = "OK" if all(abs(mine[k] - frozen[k]) < 0.006 for k in ("pt", "lo", "hi") if np.isfinite(frozen[k])) else "DIFF"
    print(f"  {name:48s} mine {s:28s} frozen {f:28s} {match}"); OUT[name] = mine
print("test items", dict(sm=T[T.source == 'sm'].uid.nunique(), se_check=SEt[SEt.klass == 'CHECK'].uid.nunique(), se_hol=SEt[SEt.klass == 'HOL'].uid.nunique()))
x2 = R["x2"]; p = x2["primary"]; sec = x2["secondary"]
b = Sblock(T); bo = Sblock(T[T.judge.isin(["oss20", "oss120"])])
show("P1a S", b["S"], p["P1a"]["block"]["S"]); show("P1a CHECK gain", b["chk"], p["P1a"]["block"]["gain_check"]); show("P1a HOL gain", b["hol"], p["P1a"]["block"]["gain_hol"])
show("P1a gpt-oss S", bo["S"], p["P1a"]["gpt_oss"]["S"]); print("  P1a p one-sided", round(b["S"]["p"], 5), "rows", b["na"], b["nh"])
bf = Sblock(T, "gain_f"); show("P1a plan-literal S", bf["S"], p["P1a"]["plan_fixed_cutoffs"]["block"]["S"])
show("P1a plan-literal CHECK gain", bf["chk"], p["P1a"]["plan_fixed_cutoffs"]["block"]["gain_check"]); show("P1a plan-literal HOL gain", bf["hol"], p["P1a"]["plan_fixed_cutoffs"]["block"]["gain_hol"])
bb = Sblock(SEt); show("P1b S", bb["S"], p["P1b"]["block"]["S"]); show("P1b SE CHECK gain (gate)", bb["chk"], p["P1b"]["block"]["gain_check"]); show("P1b SE HOL gain", bb["hol"], p["P1b"]["block"]["gain_hol"])
bbf = Sblock(SEt, "gain_f"); show("P1b plan-literal S", bbf["S"], p["P1b"]["plan_fixed_cutoffs"]["block"]["S"]); show("P1b plan-literal SE CHECK gain", bbf["chk"], p["P1b"]["plan_fixed_cutoffs"]["block"]["gain_check"])
for j in JUR: show(f"per judge S {j}", Sblock(T[T.judge == j])["S"], p["per_judge"][j])
for j in JUR: show(f"per judge within-SE S {j}", Sblock(SEt[SEt.judge == j])["S"], p["per_judge_within_se"][j])
# seed robustness of the primaries
b2 = Sblock(T, seeds=(11, 12)); bb2 = Sblock(SEt, seeds=(11, 12))
print("  seed 11/12: P1a", fmt(b2["S"]), "P1b gate", fmt(bb2["chk"]), "P1b S", fmt(bb2["S"]))
# accuracies
for (src, k), g in T.groupby(["source", "klass"]):
    print(f"  accuracy {src}|{k}: reasoned {100*g.ok_r.mean():.1f} tuned {100*g.ok_t.mean():.1f} raw {100*g.ok_raw.mean():.1f} rows {len(g)}  frozen {sec['accuracy'][f'{src}|{k}']}")
it = T.drop_duplicates("uid").copy(); la, lb = it.response_a_len if "response_a_len" in it else None, None
SEi = pd.concat([SE[["uid", "response_a", "response_b"]], SM[["uid", "response_a", "response_b"]]]).set_index("uid")
T["len_a"] = T.uid.map(SEi.response_a.str.len()); T["len_b"] = T.uid.map(SEi.response_b.str.len()); SEt = T[T.source == "se"]
it = T.drop_duplicates("uid").copy()
it["len_ok"] = np.where(it.len_a == it.len_b, 0.5, ((it.len_a > it.len_b).astype(int) == it.goldA).astype(float))
print("  length-only baseline", {f"{s}|{k}": round(100 * g.len_ok.mean(), 2) for (s, k), g in it.groupby(["source", "klass"])})
mx = T[T.label == "MIXED"]; show("MIXED alone gain", summ(wmean(mx.gain.values, mx.qcluster.values)), sec["mixed_alone_gain"])
show("SmallMath-only S", Sblock(T[((T.source == "sm") & (T.klass == "CHECK")) | ((T.source == "se") & (T.klass == "HOL"))])["S"], sec["smallmath_only_S"]["S"])
for nm, col in (("label-free cut0", "ok_raw"), ("label-free SWAVG", "ok_sw")):
    show(f"{nm} P1a", Sblock(T.assign(gain=T.ok_r - T[col]))["S"], sec["label_free_gut_S"]["cut0_one_order" if col == "ok_raw" else "swavg_two_order"]["P1a"])
    show(f"{nm} P1b", Sblock(SEt.assign(gain=SEt.ok_r - SEt[col]))["S"], sec["label_free_gut_S"]["cut0_one_order" if col == "ok_raw" else "swavg_two_order"]["P1b"])
sc = lambda d: d.assign(klass=np.where(d.site_class == "HOL", "HOL", "CHECK"))
show("site class label-free pooled", Sblock(sc(T))["S"], sec["by_site_class_label_free"]["pooled"]["S"])
show("site class label-free within SE", Sblock(sc(SEt))["S"], sec["by_site_class_label_free"]["within_se"]["S"])
for k_, nm in (("HOL", "hol_gain_by_vote_ratio"), ("CHECK", "check_gain_by_vote_ratio")):
    for rb, g in SEt[SEt.klass == k_].groupby("ratio_bin"): show(f"{k_} gain ratio {rb}", summ(wmean(g.gain.values, g.qcluster.values)), sec[nm].get(rb))
lm = T[(np.minimum(T.len_a, T.len_b) / np.maximum(T.len_a, T.len_b)) >= 0.8]
show("length-matched within SE", Sblock(lm[lm.source == "se"])["S"], sec["length_matched"]["within_se"]["S"]); show("length-matched pooled", Sblock(lm)["S"], sec["length_matched"]["pooled"]["S"])
sites = SEt.drop_duplicates("uid").subset.value_counts(); lo = {st: Sblock(SEt[SEt.subset != st])["S"] for st in sorted(sites[sites >= 20].index)}
print("  LOSO within SE: pts %.2f to %.2f, max lower %.2f, n sites %d (frozen %s %s %s)" % (min(v["pt"] for v in lo.values()), max(v["pt"] for v in lo.values()), max(v["lo"] for v in lo.values()), len(lo),
      sec["leave_one_site_out_within_se"]["min_pt"], sec["leave_one_site_out_within_se"]["max_pt"], sec["leave_one_site_out_within_se"]["min_lo"]))
old = SEt[(SEt.w_new_acct == False) & (SEt.l_new_acct == False)]; new = SEt[(SEt.w_new_acct == True) | (SEt.l_new_acct == True)]  # noqa
show("account both before 2023 S", Sblock(old)["S"], sec["account_age_within_se"]["both_before_2023"]["S"])
bn = Sblock(new); show("account any from 2023 S", bn["S"], sec["account_age_within_se"]["any_from_2023"]["S"]); show("account any from 2023 CHECK gain", bn["chk"], sec["account_age_within_se"]["any_from_2023"]["gain_check"])
sl = SEt[SEt.aug11_slice == True]  # noqa
show("Aug 11 within SE", Sblock(sl)["S"], sec["aug11_slice"]["within_se"]["S"]); show("Aug 11 pooled", Sblock(pd.concat([T[T.source == "sm"], sl]))["S"], sec["aug11_slice"]["pooled_all_smallmath"]["S"])
q = T[(T.judge == "q36") & (T.source == "sm") & (T.klass == "CHECK")]
for side in ("before", "after", "unsure"):
    g = q[q.vs_qwen36 == side]; print(f"  q36 SmallMath gain {side}: {100*g.gain.mean():+.2f} (n {len(g)}) frozen {sec['smallmath_by_contest_date_vs_qwen36_weights']['q36'][side]['sm_gain']['pt']}")
w = np.where(SEt.klass == "HOL", 1.0 / SEt.groupby(["judge", "subset"]).uid.transform("size").values, 1.0)
show("HOL sites weighted equally within SE", Sblock(SEt, w=w)["S"], sec["within_se_hol_sites_weighted_equally"]["S"])
show("P1a without capped rows", Sblock(T[T.len_stop == 0])["S"], sec["without_truncated"]["P1a_no_cap_rows"])
print("  SmallMath cap share by judge (test):", {j: round(g.len_stop.mean(), 4) for j, g in T[T.source == "sm"].groupby("judge")}, "frozen", {k: v for k, v in sec["without_truncated"]["cap_share_by_judge_cell"].items() if "smallmath" in k})
# routing
hol = T[T.klass == "HOL"]
show("routing reweighted 18%", summ(0.18 * wmean((hol.ok_t - hol.ok_r).values, hol.qcluster.values)), sec["routing"]["reweighted_18pct"])
T["rma"] = np.where(T.klass == "HOL", T.ok_t - T.ok_r, 0.0); show("routing fresh mix", summ(wmean(T.rma.values, T.qcluster.values)), sec["routing"]["fresh_mix"])
print("  fresh HOL share of rows", round((T.klass == "HOL").mean(), 4))
# noise floor
N = D[D.x2_noise & D.rsn2.notna()]
print("  noise floor:", {f"{j}|{c}": round((g.rsn01 == g.rsn2).mean(), 4) for (j, c), g in N.groupby(["judge", "cell_site"])})
# pairwise gut, C2 secondary: SWAVG at cut 0 vs mean of 200 30-label cuts from cal + reserve
poolr = D[D.role.isin(["cal", "reserve"])]; Tt = D[D.role == "test"].reset_index(drop=True); OK = np.zeros((len(Tt), 200))
ids = {c: sorted(g.uid.unique()) for c, g in poolr.groupby("cell")}
for k in range(1, 201):
    pick = {c: set(sorted(v, key=lambda u: sha_int(f"BRIEF46:FRZA:draw:{k}|{u}"))[:30]) for c, v in ids.items()}
    th = {(j, c): logit_thr(g[g.uid.isin(pick[c])].m, g[g.uid.isin(pick[c])].goldA) for (j, c), g in poolr.groupby(["judge", "cell"])}
    t = np.array([th.get((j, c), 0.0) for j, c in zip(Tt.judge, Tt.cell)])
    OK[:, k - 1] = (np.where(np.isfinite(Tt.m), (Tt.m.values > t).astype(int), 0) == Tt.goldA.values)
Tt["ok_t30"] = OK.mean(1)
show("pairwise gut SWAVG - mean T30", summ(wmean((Tt.ok_sw - Tt.ok_t30).values, Tt.qcluster.values)), sec["pairwise_gut"]["D_swavg_minus_mean_t30"])
print("  per judge", {j: round(100 * (g.ok_sw - g.ok_t30).mean(), 2) for j, g in Tt.groupby("judge")})
# refit interval (P1a), rng 7, cal resampled per cell
cal = D[D.role == "cal"]; rng = np.random.default_rng(7); cells = {c: sorted(g.uid.unique()) for c, g in cal.groupby("cell")}
by = {(j, c): g.set_index("uid") for (j, c), g in cal.groupby(["judge", "cell"])}
Tr = T.reset_index(drop=True); keys = list(zip(Tr.judge, Tr.cell)); m = Tr.m.values; y = Tr.goldA.values; okr = Tr.ok_r.values
G = np.zeros((B + 1, len(Tr))); G[0] = Tr.gain_f.values
for bb_ in range(1, B + 1):
    pick = {c: [v[i] for i in rng.integers(0, len(v), len(v))] for c, v in cells.items()}; th = {}
    for (j, c), g in by.items():
        s_ = g.reindex(pick[c]).dropna(subset=["m"]); th[(j, c)] = logit_thr(s_.m.values, s_.goldA.values) if len(s_) else 0.0
    t = np.array([th.get(k, 0.0) for k in keys]); G[bb_] = okr - (np.where(np.isfinite(m), (m > t).astype(int), 0) == y)
def refit(mask):
    a = mask & (Tr.klass == "CHECK").values; h = mask & (Tr.klass == "HOL").values; q = Tr.qcluster.values
    Wa = cw(q[a], 0); Wh = cw(q[h], 1); va = (Wa * G[:, a]).sum(1) / Wa.sum(1); vh = (Wh * G[:, h]).sum(1) / Wh.sum(1); return summ(va - vh)
show("P1a refit interval", refit(np.ones(len(Tr), bool)), sec["cutoff_refit_interval"]["P1a"]["S"])
show("P1b refit interval", refit((Tr.source == "se").values), sec["cutoff_refit_interval"]["P1b"]["S"])
json.dump({k: {kk: float(vv) for kk, vv in v.items()} if isinstance(v, dict) else v for k, v in OUT.items()}, open(f"{P}/audit_work/x2_mine.json", "w"), indent=1)
