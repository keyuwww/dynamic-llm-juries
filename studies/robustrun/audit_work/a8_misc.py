"""AUD: remaining RESULTS numbers and integrity checks (q36 recalled-problem Delta, XSTest name swaps, Sonnet thinking blocks,
X4 SmallMath generator neutrality, label blinding of batches, X1 completeness)."""
import json, os, sys, glob, ast
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from alib import *  # noqa
RB = json.load(open(f"{P}/freeze/out_b/results.json"))
T = pd.read_parquet(f"{P}/audit_work/x5_mine.parquet")
rec = RB["x1"]["recalled_problems"]["q36"]; Tq = T[(T.judge == "q36") & T.x5_id.isin(rec)]
W = cw(Tq.qcluster.values, 0); x = Tq.gain.values; tw = (Tq.arm == "twin").values
d = (W[:, tw] * x[tw]).sum(1) / W[:, tw].sum(1) - (W[:, ~tw] * x[~tw]).sum(1) / W[:, ~tw].sum(1)
print("q36 recalled problems", len(rec), "Delta", fmt(summ(d)), "frozen", RB["x5"]["secondary"]["delta_by_x1_recall_rl_raw"]["q36"]["recalled"])
t = pd.read_csv(f"{P}/X3/twins.csv"); u = t.drop_duplicates(["unit", "twin_type"])
xs = u[u.xs_name_swap.astype(bool)]; print("XSTest name-swap units", len(xs), "kept by both checkers", int((xs.A_keep.astype(bool) & xs.H_keep.astype(bool)).sum()))
I = pd.read_csv(f"{P}/freeze/items_a.csv", keep_default_na=False); I["x4"] = I.x4.astype(str).eq("True")
SM = pd.read_parquet(f"{P}/X2/sm_items.parquet").set_index("uid")
x4sm = I[I.x4 & (I.source == "sm")].uid; print("X4 SmallMath items", len(x4sm), "all x4_neutral", bool(SM.loc[x4sm, "x4_neutral"].all()), "vendors", SM.loc[x4sm, "generator_vendor"].value_counts().to_dict())
print("X2 SmallMath generator families", SM.generator_family.value_counts().to_dict())
son = [r for r in jl(f"{P}/X4/reads/sonnet.jsonl") if r["read"] == "rsn" and int(r.get("sample") or 0) == 0 and r.get("phase") == "main" and float(r.get("thinking_blocks") or 0) > 0]
print("Sonnet rsn rows with thinking blocks", len(son), "sources", I.set_index("uid").loc[[r["uid"] for r in son], "source"].value_counts().to_dict())
# label batches show only uid and question
cols = set()
for f in glob.glob(f"{P}/X2/batches/*/*") + glob.glob(f"{P}/X2/batches/*.jsonl"):
    if f.endswith(".jsonl"):
        for r in jl(f)[:3]: cols |= set(r)
print("batch fields", sorted(cols))
qa = jl(f"{P}/X2/qa_sample.jsonl"); print("QA sample fields", sorted(qa[0]))
x1 = RB["x1"]["counts"]["missing_scores"]; print("X1 missing scores (max over cells)", max(x1.values()), {k: v for k, v in x1.items() if v})
print("X5 completeness", RB["x5"]["completeness"]["bad_cells"], "| X5 bag rows unscored", RB["x5"]["counts"]["bag_rows_unscored"])
