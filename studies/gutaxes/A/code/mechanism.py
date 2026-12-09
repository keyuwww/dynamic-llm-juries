"""BRIEF34 Stage A mechanism check and descriptive extras (PROTOCOL.md 2.2, 2.7). Written after FREEZE, uses only frozen functions
(frozen_a.a1, base, with_diff) and frozen data. Run from interp_oct17/ after the held-out run:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/mechanism.py      -> A/out/a_mechanism.json
1. PPE and FinanceBench: A1 with within-benchmark terciles of the objective solve measure in place of the rating (checkable rows),
   beside the rating A1 on the same rows.
2. LegalBench lb_diversity: gain with 4 vs 2 party pairs (descriptive).
3. Label ambiguity (separate construct, descriptive): gain and HARD share by BFF/CMT group, HelpSteer3 |preference|, WPB gap, MT-Bench tie.
4. Credited control (Keyu's lane, exploratory): ProcessBench A1 within q36_solve strata (dev)."""
import json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/gutaxes/A/code"); import frozen_a as FA, labels_io  # noqa: E402
K = FA.K; pt = FA.pt
Ld, _ = labels_io.read_diff("primary"); T = FA.with_diff(FA.base(), Ld)
O = pd.read_parquet("overturn/gutaxes/A/data/objective.parquet")
res = {}

# 1. objective terciles (item level, among items with the measure, within benchmark)
O2 = O[O.bench.isin(["ppe", "financebench"]) & O.solve_diff.notna()].copy()
O2["ot"] = O2.groupby("bench").solve_diff.transform(lambda s: pd.qcut(s.rank(method="average"), 3, labels=False, duplicates="drop"))
H = T[T.bench.isin(["ppe", "financebench"]) & T.chk].merge(O2[["item_key", "ot"]], on="item_key", how="inner")
H["OT"] = H.ot.map({0: "EASY", 1: "MEDIUM", 2: "HARD"})
c_obj, p_obj, rows_obj = FA.a1(H, col="OT"); c_rat, p_rat, rows_rat = FA.a1(H, col="D")
res["objective_terciles"] = dict(rows=len(H), A1_objective=pt(c_obj), A1_rating_same_rows=pt(c_rat), per_bench_objective=rows_obj,
                                 per_bench_rating=rows_rat,
                                 gain_by_objective_tercile={f"{b}:{t}": pt(FA.boot(G.d, G.qcluster)) for (b, t), G in H.groupby(["bench", "OT"])})

# 2. LegalBench lb_diversity 4 vs 2 party pairs
L = T[T.bench == "legalbench"].merge(O[["item_key", "lb_n_pd_pairs"]], on="item_key")
L = L[L.lb_n_pd_pairs.notna()]
a, b = (L.lb_n_pd_pairs == 4).values, (L.lb_n_pd_pairs == 2).values
con = K.contrast(L.d.values, L.qcluster.values, a, b, FA.B)
res["legalbench_4_vs_2"] = dict(rows=len(L), n4=int(a.sum()), n2=int(b.sum()), gain4=pt(con[1]), gain2=pt(con[2]), diff=pt(con[0]),
                                hard_share4=round(float((L.D[a] == "HARD").mean()), 3), hard_share2=round(float((L.D[b] == "HARD").mean()), 3),
                                easy_share4=round(float((L.D[a] == "EASY").mean()), 3), easy_share2=round(float((L.D[b] == "EASY").mean()), 3))

# 3. label ambiguity, descriptive
amb = {}
for col, bench in (("amb_group", ["bff", "mtbench_math_verdicts"]), ("amb_hs3_abs_pref", ["helpsteer3"]), ("amb_wpb_gap", ["writingprefbench"])):
    S = T[T.bench.isin(bench)].merge(O[["item_key", col]], on="item_key"); S = S[S[col].notna()]
    amb[col] = {str(k): dict(rows=len(G), gain=pt(FA.boot(G.d, G.qcluster)), hard_share=round(float((G.D == "HARD").mean()), 3),
                             easy_share=round(float((G.D == "EASY").mean()), 3)) for k, G in S.groupby(col)}
S = T[T.bench == "mtbench"].merge(O[["item_key", "amb_mtb_n_tie"]], on="item_key"); S = S[S.amb_mtb_n_tie.notna()]
S["tie"] = np.where(S.amb_mtb_n_tie > 0, "any tie", "no tie")
amb["mtbench_tie"] = {k: dict(rows=len(G), gain=pt(FA.boot(G.d, G.qcluster)), hard_share=round(float((G.D == "HARD").mean()), 3)) for k, G in S.groupby("tie")}
res["ambiguity"] = amb

# 4. credited control: ProcessBench A1 within q36_solve strata (dev)
qs = {}
for l in open("overturn/bench/B3/data/items.jsonl"):
    x = json.loads(l); qs[x["item_id"]] = x.get("q36_solve")
P = T[(T.bench == "processbench") & T.chk].copy(); P["q36_solve"] = P.item_id.map(qs)
res["control_processbench_q36_solve"] = {str(k): dict(rows=len(G), A1=pt(FA.a1(G)[0]), n_hard=int((G.D == "HARD").sum()), n_easy=int((G.D == "EASY").sum()))
                                         for k, G in P.groupby(P.q36_solve.astype(str))}
json.dump(res, open("overturn/gutaxes/A/out/a_mechanism.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "objective_terciles"}, indent=1, default=str))
print(json.dumps({k: v for k, v in res["objective_terciles"].items() if k not in ("per_bench_objective", "per_bench_rating")}, indent=1, default=str))
print(res["objective_terciles"]["per_bench_objective"], res["objective_terciles"]["per_bench_rating"])
