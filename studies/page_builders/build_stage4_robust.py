"""Build the page's robustrun tables (HFILL, Nov 30, 2026). Saved files only, $0, no model calls.
Run from interp_oct17, after ../paper/v2/recompute/hfill_robust.py:
    ../.venv/bin/python -W ignore overturn/wrhpage/tools/build_stage4_robust.py
Writes overturn/wrhpage/stage4/results/split_after_training.csv (SLOT X2), split_frontier.csv (SLOT X4) and memory_math.csv (SLOT X5).
Gates (findings.py slots cell): robustrun/RESULTS.md, AUDIT.md (grade B) and "BRIEF46 DONE" in robustrun/driver.log all exist.
Every value is checked against the frozen outputs (robustrun/freeze/out_a/results.json, out_b/results.json) or the quoted RESULTS line.
The forest rows come from hfill_robust.csv (frozen analyze_a functions, 6 decimals), which asserts itself against results.json.
Exits non-zero on any mismatch.
"""
import json
import sys
from pathlib import Path

import pandas as pd

IP = Path(__file__).resolve().parents[3]          # interp_oct17
PV = IP.parent / "paper" / "v2"
RR = IP / "overturn/robustrun"
OUT = IP / "overturn/wrhpage/stage4/results"
bad = []


def eq(name, got, want, tol=0.0006):
    if abs(float(got) - float(want)) > tol: bad.append(f"{name}: got {got}, want {want}")


# ---------------------------------------------------------------- gates
assert "BRIEF46 DONE" in (RR / "driver.log").read_text()
assert (RR / "RESULTS.md").exists() and "**Grade: B.**" in (RR / "AUDIT.md").read_text()
A = json.loads((RR / "freeze/out_a/results.json").read_text())
B = json.loads((RR / "freeze/out_b/results.json").read_text())
assert A["x2"]["primary"]["P1a"]["verdict"] == "HOLDS" and A["x2"]["primary"]["P1b"]["verdict"].startswith("UNRESOLVED (gate")
assert A["x4"]["primary"]["X4"]["verdict"] == "HOLDS" and B["x5"]["primary"]["X5"]["verdict"] == "PASS"

H = pd.read_csv(PV / "recompute/hfill_robust.csv")
SRC = "paper/v2/recompute/hfill_robust.csv (robustrun frozen analyze_a functions at 6 decimals)"

# ---------------------------------------------------------------- split_after_training.csv and split_frontier.csv
# One row per (row, klass), split_by_group.csv's columns plus the split S (checkable minus holistic) for the tooltips.
ROWS = {  # (set, judge): (row, row_label, gut, status)
    # HC1FIX: "All judges" as in the other panels (HC1_HS.md 6), the panel subtitle names them. The frontier pooled row keeps its names,
    # since that panel's subtitle carries the sample and the status tag. "Questions both kept" (HC2FIX, HC2_HD.md 4: both judges read all 700, the row is the 552 both kept after Sonnet's gut gate)
    # replaces HC1FIX's "Questions both judged" and "Both, shared questions" (HC1_HD.md 4).
    ("after_training", "open"): (1, "All judges", "tuned on 30 labels, averaged over 200 draws", "pre-registered"),
    ("after_training", "open_se"): (2, "Stack Exchange only", "tuned on 30 labels, averaged over 200 draws", "pre-registered"),
    ("frontier", "both"): (1, "Terra and Sonnet", "untuned", "pre-registered"),
    ("frontier", "terra"): (2, "GPT-6.1 Terra", "untuned: the verdict token's probability", "pre-registered"),
    ("frontier", "sonnet"): (3, "Claude Sonnet 5.5, no math", "untuned: a stated probability, thinking off", "pre-registered"),
    ("frontier", "both_matched"): (4, "Questions both kept", "untuned", "exploratory"),
}
frames = {}
for st in ("after_training", "frontier"):
    rows = []
    for (s_, j), (r, lab, gut, status) in ROWS.items():
        if s_ != st: continue
        h = H[(H.set == st) & (H.judge == j)].set_index("klass")
        for k in ("checkable", "holistic"):
            rows.append(dict(set=st, row=r, judge=j, row_label=lab, klass=k, gain=h.loc[k, "gain"], lo=h.loc[k, "lo"], hi=h.loc[k, "hi"],
                             n_calls=int(h.loc[k, "n_calls"]), n_items=int(h.loc[k, "n_items"]), s_gain=h.loc["split", "gain"],
                             s_lo=h.loc["split", "lo"], s_hi=h.loc["split", "hi"], gut=gut, status=status, source=SRC))
    frames[st] = pd.DataFrame(rows)

# cross-checks against the frozen 3-decimal outputs and the RESULTS lines the page leans on
x2, x4 = A["x2"]["primary"], A["x4"]["primary"]["X4"]
at = frames["after_training"].set_index(["judge", "klass"])
eq("P1a S", at.loc[("open", "checkable"), "s_gain"], x2["P1a"]["block"]["S"]["pt"])
eq("P1a S lo", at.loc[("open", "checkable"), "s_lo"], x2["P1a"]["block"]["S"]["lo"])
eq("P1a chk", at.loc[("open", "checkable"), "gain"], x2["P1a"]["block"]["gain_check"]["pt"])
eq("P1b gate chk lo", at.loc[("open_se", "checkable"), "lo"], x2["P1b"]["block"]["gain_check"]["lo"])
assert at.loc[("open_se", "checkable"), "lo"] <= 0  # the gate failed
eq("P1a n items", at.loc[("open", "checkable"), "n_items"] + at.loc[("open", "holistic"), "n_items"], 1755, 0)
fr = frames["frontier"].set_index(["judge", "klass"])
eq("X4 S", fr.loc[("both", "checkable"), "s_gain"], x4["pooled"]["S"]["pt"])
eq("X4 S lo", fr.loc[("both", "checkable"), "s_lo"], x4["pooled"]["S"]["lo"])
for v in ("terra", "sonnet"):
    eq(f"X4 {v} hol", fr.loc[(v, "holistic"), "gain"], x4["per_vendor"][v]["gain_hol"]["pt"])
    assert fr.loc[(v, "checkable"), "s_gain"] > 0  # each vendor's point > 0, part of the frozen bar
assert fr.loc[("both_matched", "checkable"), "s_lo"] < 0  # the matched split is not clear of zero (post hoc)
# Sonnet's exclusions by class (RESULTS §3.2): 148 of 700, 147 checkable (all 100 SmallMath, 47 SE), 1 holistic
sc = A["x4"]["counts"]["sonnet"]
assert (sc["gate_fail"], sc["gate_fail_by_class"], sc["rows_scored"]) == (148, {"CHECK": 147, "HOL": 1}, 552)
assert fr.loc[("sonnet", "checkable"), "n_items"] == 253 and A["x2"]["counts"]["test_items"]["sm"] == 300
# every interval fits the forest axis (-10 to 20)
for d in frames.values():
    assert d["lo"].min() > -10 and d["hi"].max() < 20

# ---------------------------------------------------------------- notes for the tooltips (robust_notes, inside split_after_training.csv's set)
sec = A["x2"]["secondary"]
cap = {k: v for k, v in sec["without_truncated"]["cap_share_by_judge_cell"].items() if k.endswith("smallmath")}
NOTES = pd.DataFrame([
    dict(key="smallmath_S", gain=sec["smallmath_only_S"]["S"]["pt"], lo=sec["smallmath_only_S"]["S"]["lo"], hi=sec["smallmath_only_S"]["S"]["hi"],
         source="robustrun/freeze/out_a/results.json x2.secondary.smallmath_only_S (RESULTS §3.1)"),
    dict(key="plan_literal_P1a", gain=x2["P1a"]["plan_fixed_cutoffs"]["block"]["S"]["pt"], lo=x2["P1a"]["plan_fixed_cutoffs"]["block"]["S"]["lo"],
         hi=x2["P1a"]["plan_fixed_cutoffs"]["block"]["S"]["hi"], source="results.json x2.primary.P1a.plan_fixed_cutoffs (RESULTS §3.1, reads FAILS)"),
    dict(key="smallmath_cap_share", gain=float("nan"), lo=min(cap.values()), hi=max(cap.values()),
         source="results.json x2.secondary.without_truncated.cap_share_by_judge_cell, SmallMath cells"),
    # X0 descriptive (audit score 4): robustrun/X0/RESULTS.md l.10, "gpt-oss holistic gain −1.2 [−6.0, +3.3] on a benchmark released after its weights"
    dict(key="wpb_holistic", gain=-1.2, lo=-6.0, hi=3.3, source="robustrun/X0/RESULTS.md l.10 (descriptive, 1 decimal)"),
])
# HC1FIX (HC1_HN.md must-fix 1): the contest-date facts for the open judges' and the frontier tooltips. gpt-oss's own split carries the
# hold rule (all SmallMath test problems postdate its weights, the earliest date_lo is Dec 1, 2025), and Qwen3.6's SmallMath gain is
# flat by contest date (exploratory secondary). Counts from X2/sm_items.parquet's test split, as X2/SMALLMATH.md l.98 to 106.
_go = x2["P1a"]["gpt_oss"]["S"]
_qd = sec["smallmath_by_contest_date_vs_qwen36_weights"]["q36"]
_it = pd.read_parquet(RR / "X2/sm_items.parquet")
_te = _it[_it["split"] == "test"]
_q36 = _te["vs_qwen36"].value_counts().to_dict()
_x4f = _te.loc[_te["x4"], "vs_frontier"].value_counts().to_dict()
assert len(_te) == 300 and _q36 == {"before": 130, "after": 112, "unsure": 58} and _x4f == {"before": 67, "after": 20, "unsure": 13}
assert str(_te["date_lo"].min())[:10] == "2025-12-01"  # gpt-oss's weights are from Aug 2025 (pretraining cutoff Jun 2024, robustplan PLAN l.37)
NOTES = pd.concat([NOTES, pd.DataFrame([
    dict(key="gpt_oss_S", gain=_go["pt"], lo=_go["lo"], hi=_go["hi"], source="results.json x2.primary.P1a.gpt_oss.S (pre-registered hold rule)"),
    dict(key="q36_sm_before", gain=_qd["before"]["sm_gain"]["pt"], lo=_qd["before"]["sm_gain"]["lo"], hi=_qd["before"]["sm_gain"]["hi"],
         n=_qd["before"]["sm_gain"]["n_items"], source="results.json x2.secondary.smallmath_by_contest_date_vs_qwen36_weights.q36.before (exploratory)"),
    dict(key="q36_sm_after", gain=_qd["after"]["sm_gain"]["pt"], lo=_qd["after"]["sm_gain"]["lo"], hi=_qd["after"]["sm_gain"]["hi"],
         n=_qd["after"]["sm_gain"]["n_items"], source="results.json x2.secondary.smallmath_by_contest_date_vs_qwen36_weights.q36.after (exploratory)"),
    dict(key="sm_test_before_q36", n=_q36["before"], of=len(_te), source="X2/sm_items.parquet test split, vs_qwen36 (SMALLMATH.md l.100)"),
    dict(key="x4_sm_before_frontier", n=_x4f["before"], of=int(_te["x4"].sum()), source="X2/sm_items.parquet test split, x4, vs_frontier (SMALLMATH.md l.106)"),
])], ignore_index=True)
_nn = NOTES.set_index("key")
eq("gpt-oss S", _nn.loc["gpt_oss_S", "gain"], 3.956); eq("gpt-oss S lo", _nn.loc["gpt_oss_S", "lo"], 0.663); eq("gpt-oss S hi", _nn.loc["gpt_oss_S", "hi"], 6.939)
eq("q36 before", _nn.loc["q36_sm_before", "gain"], 13.319); eq("q36 after", _nn.loc["q36_sm_after", "gain"], 13.52)
assert (_nn.loc["q36_sm_before", "n"], _nn.loc["q36_sm_after", "n"], _nn.loc["x4_sm_before_frontier", "of"]) == (130, 112, 100)
assert "−1.2 [−6.0, +3.3]" in (RR / "X0/RESULTS.md").read_text().splitlines()[9]
eq("SmallMath S", NOTES.set_index("key").loc["smallmath_S", "gain"], 13.167)
eq("plan-literal", NOTES.set_index("key").loc["plan_literal_P1a", "hi"], 8.437)
assert x2["P1a"]["plan_fixed_cutoffs"]["verdict"] == "FAILS" and round(min(cap.values()), 3) == 0.313 and round(max(cap.values()), 3) == 0.507

# ---------------------------------------------------------------- memory_math.csv (SLOT X5, tooltip only)
x5 = B["x5"]["primary"]["X5"]
acc = B["x5"]["secondary"]["accuracy_by_arm"]
rs = [v["reasoned"] for k, v in acc.items() if not k.startswith("pooled")]
MEM = pd.DataFrame([dict(key="delta", gain=x5["block"]["delta"]["pt"], lo=x5["block"]["delta"]["lo"], hi=x5["block"]["delta"]["hi"],
                         lo90=x5["block"]["delta"]["lo90"], verdict=x5["verdict"], reasoned_min=min(rs), reasoned_max=max(rs),
                         n_problems=x5["block"]["n_problems"], source="robustrun/freeze/out_b/results.json x5 (PROTOCOL_B B7, PASS, audit score 2)")])
eq("X5 delta", MEM.loc[0, "gain"], 0.195); eq("X5 lo90", MEM.loc[0, "lo90"], -2.25, 0.006)
assert (min(rs), max(rs), MEM.loc[0, "n_problems"]) == (98.24, 99.87, 397)

if bad:
    print("MISMATCH:\n  " + "\n  ".join(bad)); sys.exit(1)
frames["after_training"].to_csv(OUT / "split_after_training.csv", index=False)
frames["frontier"].to_csv(OUT / "split_frontier.csv", index=False)
NOTES.to_csv(OUT / "robust_notes.csv", index=False)
MEM.to_csv(OUT / "memory_math.csv", index=False)
print(frames["after_training"].iloc[:, :12].to_string(index=False)); print(frames["frontier"].iloc[:, :12].to_string(index=False))
print(NOTES.to_string(index=False)); print(MEM.to_string(index=False))
print("OK: all values match their sources")
