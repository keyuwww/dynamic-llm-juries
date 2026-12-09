"""BRIEF34 AENG: label-based difficulty measures, for scoring only (PROTOCOL.md 2.2). Never a router. Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/objective.py
One row per item_key of overturn/checkroute/data/items_all.parquet. Higher `solve_diff` = harder. Writes A/data/objective.parquet and
A/out/objective.json. Frozen measure per benchmark (column `solve_diff`, comparable only within `solve_stratum`):
  financebench, bff, mtbench_math_verdicts: 1 - share correct among the OTHER distinct completions of the item's qid (all splits),
      every copy of its own completion excluded; needs >= 2 other distinct completions, else missing.
      Completion = trailing id of item_id (FinanceBench, appears in fb_closed, fb_evidence, fb_placebo) or answer text (BFF, CMT).
  ppe: 1 - mean_score (overturn/bench/B2/items.jsonl, non-hp).      processbench: `level` (overturn/bench/B3/data/items.jsonl), within sub.
  bbeh: 1 - per-qid mean `correct` over the 5 non-juror models in fleet_oct15/data/bbeh_solve.parquet.
Descriptive only (not frozen measures): bbeh_loo (same, the item's own examinee dropped), legalbench lb_n_pd_pairs (lb_diversity),
label ambiguity (amb_*), FinanceBench question_type, PPE category and MATH level."""
import json, os
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
CR, A = "overturn/checkroute/data", "overturn/gutaxes/A"
os.makedirs(f"{A}/data", exist_ok=True); os.makedirs(f"{A}/out", exist_ok=True)
jl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8")]  # noqa: E731
I = pd.read_parquet(f"{CR}/items_all.parquet")
R = pd.read_parquet(f"{CR}/reads_all.parquet", columns=["item_key", "gold"])
G = R.groupby("item_key").gold.agg(["first", "nunique"])
assert (G["nunique"] == 1).all(), "an item has two golds across reads"
I["gold"] = I.item_key.map(G["first"])
O = I[["item_key", "uid", "bench", "source", "subset", "item_id", "qid", "format", "gold"]].copy()
O["solve_diff"], O["solve_src"], O["solve_stratum"] = np.nan, "", O.bench
O["n_other_distinct"] = np.nan
REPORT = {}

# ---- leave-own-completion-out solve rate (FinanceBench, BFF, CMT)
def loo(S, comp):
    S = S.assign(comp=comp)
    C = S.groupby(["qid", "comp"]).gold.agg(["first", "nunique"]).reset_index()
    assert (C["nunique"] == 1).all(), "copies of one completion disagree on gold"
    tot = C.groupby("qid")["first"].agg(["sum", "size"])
    own = C.set_index(["qid", "comp"])["first"]
    key = list(zip(S.qid, S.comp)); o = own.loc[key].values
    n_oth = tot.loc[S.qid, "size"].values - 1; k_oth = tot.loc[S.qid, "sum"].values - o
    with np.errstate(invalid="ignore", divide="ignore"):
        d = np.where(n_oth >= 2, 1 - k_oth / np.maximum(n_oth, 1), np.nan)
    # check: the measure equals a brute-force recount that never touches the item's own completion id
    for i in range(len(S)):
        others = C[(C.qid == S.qid.iat[i]) & (C.comp != S.comp.iat[i])]
        if len(others) >= 2: assert abs(d[i] - (1 - others["first"].mean())) < 1e-12
        else: assert np.isnan(d[i])
    return d, n_oth

for b, how in (("financebench", "comp"), ("bff", "text"), ("mtbench_math_verdicts", "text")):
    m = O.bench == b; S = I[m]
    if how == "comp":
        comp = S.item_id.str.rsplit("-", n=1).str[1]
        assert comp.str.fullmatch(r"[0-9a-f]{12}").all()
    else:
        comp = S.answer
        assert not S.duplicated(["qid", "answer"]).any(), f"{b}: duplicate answer text within a qid"
    d, n = loo(S, comp.values)
    O.loc[m, "solve_diff"], O.loc[m, "n_other_distinct"], O.loc[m, "solve_src"] = d, n, "loo_other_completions"
    qq = O[m].groupby("qid").solve_diff.apply(lambda s: s.notna().any())
    REPORT[b] = dict(items=int(m.sum()), completions=int(pd.Series(list(zip(S.qid, comp))).nunique()), qids=int(S.qid.nunique()),
                     qids_with_measure=int(qq.sum()), items_missing=int(O[m].solve_diff.isna().sum()))

# ---- PPE: 1 - mean_score of the examinee on that question (non-hp)
B2 = pd.DataFrame(jl("overturn/bench/B2/items.jsonl")).set_index("item_id")
m = O.bench == "ppe"; ms = pd.to_numeric(B2.mean_score.reindex(O.loc[m, "item_id"]), errors="coerce").values
assert B2.reindex(O.loc[m, "item_id"]).index.notna().all()
O.loc[m, "solve_diff"] = 1 - ms; O.loc[m, "solve_src"] = "1-mean_score"
O.loc[m, "ppe_category"] = B2.category.reindex(O.loc[m, "item_id"]).values
O.loc[m, "ppe_level"] = B2.level.reindex(O.loc[m, "item_id"]).values
hp = (O.subset == "hp") & m
assert O.loc[hp, "solve_diff"].isna().all() and O.loc[m & ~hp, "solve_diff"].notna().all()
REPORT["ppe"] = dict(items=int(m.sum()), with_measure=int(O.loc[m, "solve_diff"].notna().sum()), hp_no_measure=int(hp.sum()),
                     math_levels=O.loc[m & (O.subset == "math"), "ppe_level"].value_counts().to_dict())

# ---- ProcessBench: benchmark level, within source dataset
B3 = pd.DataFrame(jl("overturn/bench/B3/data/items.jsonl")).set_index("item_id")
m = O.bench == "processbench"; assert O.loc[m, "item_id"].isin(B3.index).all()
O.loc[m, "solve_diff"] = pd.to_numeric(B3.level.reindex(O.loc[m, "item_id"]), errors="coerce").values
O.loc[m, "solve_src"] = "level"; O.loc[m, "solve_stratum"] = "processbench:" + O.loc[m, "subset"]
REPORT["processbench"] = {s: dict(items=int(g.shape[0]), with_level=int(g.solve_diff.notna().sum()), levels=sorted(g.solve_diff.dropna().unique().tolist()))
                          for s, g in O[m].groupby("subset")}

# ---- BBEH: 1 - per-qid solve rate of the 5 non-juror models
NJ = ["qwen3.5-4b", "qwen3.5-9b", "nemotron3-nano-30b", "nemotron3-super-120b", "deepseek-v3.1"]
BB = pd.read_parquet("fleet_oct15/data/bbeh_solve.parquet"); BB = BB[BB.model.isin(NJ)]
assert BB.groupby("qid").model.nunique().eq(5).all()
m = O.bench == "bbeh"; q = O.loc[m, "qid"].str.replace("bbeh:", "", regex=False); ex = O.loc[m, "item_id"].str.split("|").str[1]
rate = BB.groupby("qid").correct.mean(); assert q.isin(rate.index).all()
O.loc[m, "solve_diff"] = 1 - rate.loc[q].values; O.loc[m, "solve_src"] = "1-solve5_nonjuror"
# descriptive: drop the item's own examinee when it is one of the 5 (its `correct` is the item's gold)
cor = BB.set_index(["qid", "model"]).correct
own_in = ex.isin(NJ).values
loo5 = [1 - BB[(BB.qid == qi) & (BB.model != e)].correct.mean() for qi, e in zip(q, ex)]
O.loc[m, "bbeh_loo"] = loo5
agree = [int(cor.loc[(qi, e)]) == int(g) for qi, e, g, oi in zip(q, ex, O.loc[m, "gold"], own_in) if oi]
REPORT["bbeh"] = dict(items=int(m.sum()), qids=int(q.nunique()), own_examinee_in_5=int(own_in.sum()),
                      own_correct_equals_gold=f"{sum(agree)}/{len(agree)}")

# ---- LegalBench: no solve measure; lb_diversity n_pd_pairs is a descriptive 2 vs 4 contrast
SW3 = {o["id"]: o["meta"] for o in jl("overturn/sweep/SW3/items.jsonl")}
m = O.bench == "legalbench"
O.loc[m, "lb_n_pd_pairs"] = [SW3.get(i, {}).get("n_pd_pairs") for i in O.loc[m, "item_id"]]
REPORT["legalbench"] = {str(k): int(v) for k, v in O.loc[m].groupby(["subset", O.loc[m, "lb_n_pd_pairs"].fillna(-1)]).size().items()}

# ---- label ambiguity (descriptive, a separate construct)
OX = {o["item_id"]: o.get("group") for o in jl("overturn/scale/OX02/items.jsonl") if o["bench"] in ("bff", "cmt")}
m = O.bench.isin(["bff", "mtbench_math_verdicts"]); O.loc[m, "amb_group"] = O.loc[m, "item_id"].map(OX)
SW4 = {o["id"]: o["meta"] for o in jl("overturn/sweep/SW4/items.jsonl")}
m = O.bench == "helpsteer3"; O.loc[m, "amb_hs3_abs_pref"] = [abs(SW4[i]["overall_preference"]) if i in SW4 else np.nan for i in O.loc[m, "item_id"]]
SW5 = {o["id"]: o["meta"] for o in jl("overturn/sweep/SW5/items.jsonl")}
m = O.bench == "writingprefbench"; O.loc[m, "amb_wpb_gap"] = [SW5[i]["gap"] if i in SW5 else np.nan for i in O.loc[m, "item_id"]]
P1 = pd.read_csv("overturn/bench/B1/pairs.csv").drop_duplicates("item_id").set_index("item_id")
m = O.bench == "mtbench"
for c in ("n_win", "n_lose", "n_tie"): O.loc[m, f"amb_mtb_{c}"] = P1[c].reindex(O.loc[m, "item_id"]).values
SW2 = {o["id"]: o["meta"] for o in jl("overturn/sweep/SW2/items.jsonl")}
m = O.bench == "financebench"; O.loc[m, "fb_question_type"] = [SW2.get(i, {}).get("question_type") for i in O.loc[m, "item_id"]]
REPORT["ambiguity_coverage"] = {
    "bff+cmt amb_group": {b: O[O.bench == b].amb_group.value_counts(dropna=False).rename(index=str).to_dict() for b in ("bff", "mtbench_math_verdicts")},
    "helpsteer3 abs_pref": O[O.bench == "helpsteer3"].amb_hs3_abs_pref.value_counts(dropna=False).rename(index=str).to_dict(),
    "writingprefbench gap": O[O.bench == "writingprefbench"].amb_wpb_gap.describe().round(3).to_dict(),
    "mtbench n_tie>0 share": round(float((O[O.bench == "mtbench"].amb_mtb_n_tie > 0).mean()), 3),
    "mtbench missing": int(O[O.bench == "mtbench"].amb_mtb_n_win.isna().sum())}

# ---- check 7 of the self-test: FinanceBench primary items never use their own completion id (asserted by brute force above)
R2 = pd.read_parquet(f"{CR}/reads_all.parquet", columns=["item_key", "bench", "in_primary"])
fbp = R2[(R2.bench == "financebench") & R2.in_primary].item_key.unique()
REPORT["financebench"]["primary_items_checked_no_own_completion"] = int(len(fbp))
O["solve_missing"] = O.solve_src.ne("") & O.solve_diff.isna()
O.to_parquet(f"{A}/data/objective.parquet", index=False)
REPORT["coverage"] = {b: dict(items=int(len(g)), with_solve=int(g.solve_diff.notna().sum()), missing=int(g.solve_missing.sum()))
                      for b, g in O.groupby("bench") if (g.solve_src != "").any()}
REPORT["summary_by_stratum"] = {s: g.solve_diff.describe().round(3).to_dict() for s, g in O[O.solve_diff.notna()].groupby("solve_stratum")}
json.dump(REPORT, open(f"{A}/out/objective.json", "w"), indent=1, default=str)
print(json.dumps(REPORT, indent=1, default=str))
