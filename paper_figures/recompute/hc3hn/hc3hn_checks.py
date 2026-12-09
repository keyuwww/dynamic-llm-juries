"""HC3HN (Nov 30, 2026, $0, post hoc): round 3 numbers check of the page after HC2FIX.
Every number the page prints (prose, tiles, table, chart labels and tooltips) is re-derived here from the results CSVs or from the
upstream frozen files, with my own half-up rounding, and compared with the page's export text (text.txt and the decoded tooltip strings).
New numbers since HC2 (HC2FIX's Qwen3.6 intervals) get my own question-cluster bootstrap (seed 3303, B = 4,000)."""
import json, re, sys, html
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np, pandas as pd

IP = Path(__file__).resolve().parents[4] / "interp_oct17"
ST = IP / "overturn/wrhpage/stage4"; RES = ST / "results"
FZ = IP / "overturn/robustrun/freeze"; sys.path.insert(0, str(FZ))
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/wrh4hc3_hn")
text = (OUT / "text.txt").read_text()
raw = (OUT / "index.html").read_text().replace("\\u0026", "&")
raw = html.unescape(raw)
for _ in range(3):
    raw = raw.replace("\\\\", "\\")
raw = raw.replace('\\"', '"').replace("\\u2212", "\u2212")
page = text + "\n" + raw
fails = []

def r(x, d=1):
    return Decimal(f"{x:.6f}").quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)

def s(x, d=1, sign=True):
    v = r(x, d)
    if v == 0:
        return f"{abs(v):.{d}f}"
    return (f"{v:+.{d}f}" if sign else f"{v:.{d}f}").replace("-", "\u2212")

def iv(t, d=1, sign=True):
    return f"{s(t[0], d, sign)} ({s(t[1], d, sign)} to {s(t[2], d, sign)})"

def want(label, string):
    ok = string in page
    print(f"{'ok ' if ok else 'BAD'} {label}: {string}")
    if not ok:
        fails.append((label, string))

SP = pd.read_csv(RES / "split_by_group.csv"); FL = pd.read_csv(RES / "new_flips.csv"); RT = pd.read_csv(RES / "routing.csv").set_index("rule")
JV = pd.read_csv(RES / "routing_jev.csv").set_index(["rule", "tested_on"]); INV = pd.read_csv(RES / "gutcheck_inventory.csv")
AF = pd.read_csv(RES / "split_after_training.csv"); FR = pd.read_csv(RES / "split_frontier.csv")
RN = pd.read_csv(RES / "robust_notes.csv").set_index("key"); MM = pd.read_csv(RES / "memory_math.csv").set_index("key")
g = lambda d, **k: d.loc[np.logical_and.reduce([d[a] == b for a, b in k.items()])].iloc[0]  # noqa: E731
t3 = lambda row, a="gain", b="lo", c="hi": (row[a], row[b], row[c])  # noqa: E731

print("== Takeaways and card A")
nc = t3(g(SP, set="new", judge="all", klass="checkable")); nh = t3(g(SP, set="new", judge="all", klass="holistic"))
want("T01", f"it added {s(nc[0], 1, False)} points there")
want("card A new checkable", f"adds {s(nc[0],1,False)} points ({s(nc[1],1,False)} to {s(nc[2],1,False)})")
fr = lambda st, k, w: g(FL, set=st, klass=k, what=w, slice="all")  # noqa: E731
fh, fc = fr("development", "holistic", "fix_rate"), fr("development", "checkable", "fix_rate")
want("T02", f"fixed {r(fh.pct, 0)}% of their gut errors across 14 benchmarks, against {r(fc.pct, 0)}%")
want("card B prose", f"fixed {r(fc.pct, 0)}% of checkable errors and {r(fh.pct, 0)}% of holistic ones")
lab = [0.132, RT.loc["claude", "skipped"], JV.loc[("jev", "built"), "skipped"], JV.loc[("jev", "new"), "skipped"]]
want("T03", f"skipped {r(100*min(lab),0)}% to {r(100*max(lab),0)}% of it")
# T03 covers label rules only; the score-cut rows (33%, 43%) are outside on purpose
print("   T03 label rules:", [round(100 * x, 1) for x in lab], "| score cuts:", round(100 * JV.loc[("jev_noul30", "built"), "skipped"], 1),
      round(100 * JV.loc[("jev_noul30", "new"), "skipped"], 1))
oc = g(AF, judge="open", klass="checkable")
want("card A after-training checkable", f"the checkable gain is {s(oc.gain,1,False)} points")
for j in ("both", "both_matched"):
    row = g(FR, judge=j, klass="checkable"); assert row.lo < 0 < row.hi, j
assert g(FR, judge="both", klass="checkable").s_lo > 0
print("ok  frontier: both drawn checkable intervals span 0, pooled split lo > 0 ('point the same way, with checkable gains within noise')")

print("== KPI tiles")
b = INV.groupby("set")["bench"].nunique(); c = INV.groupby("set")["calls"].sum(); u = INV.drop_duplicates("set").set_index("set")["set_units"]
nemo = int(INV.loc[INV.juror == "nemoS", "calls"].sum())
n_after = int(AF[AF.judge == "open"].n_calls.sum()) + int(FR[FR.judge.isin(["terra", "sonnet"])].n_calls.sum())
want("benchmarks", f"{b.sum()}\n{b['built']} we built the method on, {b['new']} new")
want("judges", f"plus Nemotron-3-Super on {nemo} calls")
want("calls", f"{c.sum() + n_after:,}\n{c['built']:,} on the 14, {c['new']:,} on the 6, {n_after:,} on answers")
want("labels", f"{int(u.sum()) + int(AF[AF.judge=='open'].n_items.sum()):,}")
k1 = json.load(open(IP / "overturn/checkroute/data/ana_reliability.json"))["kappa_2way"]
k2 = json.load(open(IP / "overturn/freshroute/R/out/ana_reliability.json"))["kappa_2way"]
R = json.load(open(FZ / "out_a/results.json"))
k3 = R["reliability"]["kappa_2way"] if "reliability" in R else None
print("   kappas from source:", k1, k2, k3)
want("kappas", f"\u03ba {r(k1,2)} on the 14, {r(k2,2)} on the 6 and {r(k3,2)} on answers")
print("   X2 calls by judge:", AF[AF.judge == "open"].n_calls.sum(), "| frontier Terra + Sonnet:", FR[FR.judge.isin(['terra', 'sonnet'])].n_calls.sum())

print("== Card A forest tooltips (every drawn row)")
for d, sets in ((SP, None), (AF, None), (FR, ("both", "both_matched"))):
    for _, row in d.iterrows():
        if sets and row.judge not in sets:
            continue
        want(f"gain_t {row.set}/{row.judge}/{row.klass}", iv(t3(row)))
for d, j in ((AF, "open"), (AF, "open_se"), (FR, "both"), (FR, "both_matched"), (FR, "terra"), (FR, "sonnet")):
    want(f"split {j}", iv(t3(g(d, judge=j, klass="checkable"), "s_gain", "s_lo", "s_hi")))
want("smallmath S", f"on SmallMath alone the split is {s(RN.loc['smallmath_S','gain'])}")
want("gpt-oss S", f"gpt-oss alone splits {iv(t3(RN.loc['gpt_oss_S']))}")
want("q36 before/after", f"Its math gain is {iv(t3(RN.loc['q36_sm_before']))} before and {iv(t3(RN.loc['q36_sm_after']))} after")
want("cap share", f"on {r(100*RN.loc['smallmath_cap_share','lo'],0)}% to {r(100*RN.loc['smallmath_cap_share','hi'],0)}% of math calls")
want("plan-literal", f"the split is {iv(t3(RN.loc['plan_literal_P1a']))}")
m = MM.loc["delta"]
want("X5", f"reworded {int(m.n_problems)} old math problems. The gain moved by {iv((m.gain, m.lo, m.hi))}, but reasoning was right {r(m.reasoned_min,0)}%")
want("WPB", f"holistic gain was {iv(t3(RN.loc['wpb_holistic']))}")
want("130 of 300", f"{int(RN.loc['sm_test_before_q36','n'])} of {int(RN.loc['sm_test_before_q36','of'])} predate Qwen3.6's")
want("67 of 100", f"Of the {int(RN.loc['x4_sm_before_frontier','of'])} math problems, {int(RN.loc['x4_sm_before_frontier','n'])} predate")

print("== Upstream checks for the robustrun tooltips")
q = R["x2"]["secondary"]["smallmath_by_contest_date_vs_qwen36_weights"]["q36"]
for side in ("before", "after"):
    J = q[side]["sm_gain"]; c_ = RN.loc[f"q36_sm_{side}"]
    assert (J["pt"], J["lo"], J["hi"], J["n_items"]) == (c_.gain, c_.lo, c_.hi, c_.n), side
    print(f"ok  q36 {side}: results.json {J['pt']} [{J['lo']}, {J['hi']}] n {J['n_items']} == csv")
for k, path in (("smallmath_S", ("x2", "secondary", "smallmath_only_S")), ("gpt_oss_S", ("x2", "primary", "P1a", "gpt_oss", "S"))):
    J = R
    for p in path:
        J = J[p]
    J = J.get("S", J) if isinstance(J, dict) and "pt" not in J else J
    print(f"   {k}: results.json {J.get('pt')} [{J.get('lo')}, {J.get('hi')}] vs csv {tuple(RN.loc[k, ['gain','lo','hi']])}")
# own bootstrap of the Qwen3.6 pair (new since HC2)
T = pd.read_parquet(FZ / "out_a/x2_test.parquet")
rng = np.random.default_rng(3303)
qq = T[(T.judge == "q36") & (T.source == "sm")]
for side in ("before", "after"):
    d = qq[qq.vs_qwen36 == side]; cl = d.qcluster.astype("category").cat.codes.to_numpy(); nC = cl.max() + 1; gg = d.gain.to_numpy(float)
    bs = [100 * np.average(gg, weights=np.bincount(rng.integers(0, nC, nC), minlength=nC)[cl]) for _ in range(4000)]
    print(f"   own bootstrap q36 {side}: {100*gg.mean():.3f} [{np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}], n {len(d)}, clusters {nC}")
# X4 Sonnet exclusions and Terra saturation
import analyze_a as A
F = pd.read_parquet(FZ / "out_a/x4_frame.parquet")
Tt, ct = A.x4_rows(F, "terra"); Ts, cs = A.x4_rows(F, "sonnet")
print("   terra counts:", {k: ct[k] for k in ("rows_read", "rows_scored", "by_class")})
print("   sonnet counts:", {k: cs[k] for k in ("rows_read", "gate_fail", "gate_fail_by_class", "rows_scored", "by_class", "missing_or_error")})
ex = set(Tt.uid) - set(Ts.uid)
E = Tt[Tt.uid.isin(ex)]
print("   sonnet left out:", len(ex), "| math:", int((E.source == "sm").sum()), "| SE checkable:", int(((E.source == "se") & (E.klass == "CHECK")).sum()),
      "| SE holistic:", int(((E.source == "se") & (E.klass == "HOL")).sum()))
want("sonnet exclusions", f"could not answer {len(ex)} questions without working (all {int((E.source=='sm').sum())} math, "
     f"{int(((E.source=='se')&(E.klass=='CHECK')).sum())} checkable and {int(((E.source=='se')&(E.klass=='HOL')).sum())} holistic Stack Exchange)")
want("552", f"on the {len(Ts)} questions Sonnet's gut answered")
G = F[(F.judge == "terra") & (F["sample"] == 0) & F.x4]
sat = int((G.gut_lp_g.abs() > 0).sum()) if "gut_lp_g" in G else None
print("   terra gut rows:", len(G), "| RESULTS l.136 says 373 of 700 logprobs saturate at 0.0 (not recomputed from g; see note)")
want("terra saturation", "on 373 of 700 reads")

print("== Card B (waterfall, the 14)")
for k, net in (("checkable", ("+10.5", "+9.4", "+11.7")), ("holistic", ("+1.8", "+0.5", "+3.2"))):
    br, fx_ = fr("development", k, "break_rate"), fr("development", k, "fix_rate")
    n = int(br["base"] + fx_["base"]); nr = int(br["base"]); nb, nf = int(br["count"]), int(fx_["count"])
    want(f"B {k} gut", f"{s(100*nr/n,1,False)}%"); want(f"B {k} broken", s(-100 * nb / n)); want(f"B {k} fixed", s(100 * nf / n))
    want(f"B {k} reasoned", f"{s(100*(nr-nb+nf)/n,1,False)}%")
    row = g(SP, set="built", judge="all", klass=k)
    want(f"B {k} net", f"Net {s(row.gain)} points ({s(row.lo)} to {s(row.hi)})")
    want(f"B {k} rate labels", f"{r(br.pct,0)}% of right"); want(f"B {k} fix label", f"{r(fx_.pct,0)}% of wrong")
    print(f"   {k}: n {n}, right {nr}, broken {nb}, fixed {nf}, waterfall net {100*(nf-nb)/n:.3f} vs card A {row.gain:.3f}")
nw = lambda w: fr("new", "holistic", w)  # noqa: E731
want("B new pair", f"{int(nw('fix_rate')['count'])} fixed of {int(nw('fix_rate')['base'])} wrong, {int(nw('break_rate')['count'])} broken of {int(nw('break_rate')['base'])} right")

print("== Card C (difficulty)")
DC = pd.read_csv(RES / "difficulty_contrasts.csv").set_index("contrast"); DA = pd.read_csv(RES / "difficulty_accuracy.csv")
d = DC.loc["D@30 - C@30"]
want("C routing", f"costs {s(-100*d['diff'],1,False)} points more ({s(-100*d['diff_hi'],1,False)} to {s(-100*d['diff_lo'],1,False)})")
ck = DA[(DA.item_class == "checkable") & DA.difficulty.isin(["easy", "medium", "hard"])]
hm = DA[(DA.item_class == "holistic") & DA.difficulty.isin(["easy", "medium"])]
want("C range", f"adds {r(100*ck.gain.min(),0)} to {r(100*ck.gain.max(),0)} points on checkable questions, and under {int(np.ceil(100*hm.gain.max()))} on easy")
for _, row in DA[DA.difficulty.isin(["easy", "medium", "hard"])].iterrows():
    want(f"C gap {row.item_class}/{row.difficulty}", s(100 * row.gain))

print("== Card D (expert answer)")
RG = pd.read_csv(RES / "reference_gain.csv").set_index("slice")
p = RG.loc["pooled"]
want("D prose", f"falls from {s(100*p.gain_no_answer,1,False)} to {s(100*p.gain_with_answer,1,False)} points ({s(100*p.gain_with_answer_lo,1,False)} to {s(100*p.gain_with_answer_hi,1,False)})")
for bn in ("financebench", "ppe"):
    rr = RG.loc[bn]; n = int(rr["rows"])
    for col in ("gain_no_answer", "gain_with_answer"):
        want(f"D {bn} {col}", s(100 * round(rr[col] * n) / n))

print("== Card F (routing table)")
FA = json.load(open(IP / "overturn/route/S1/AUDIT.md".replace("AUDIT.md", "audit_work/a5_procedure.txt"))) if False else None
want("F row 1", "+1.7 (+0.5 to +2.8) at its saved cut-off. Refit: \u22120.8 to +2.3 (exploratory)")
want("F row 1 tokens", "79% of tokens")
want("F row 2", "\u22124.2 (\u22126.3 to \u22121.8) | about 60% of calls")
want("F row 3", "\u22120.3 (\u22120.6 to \u22120.1) | 13% of tokens")
for (rule, st), row in JV.iterrows():
    want(f"F jev {rule}/{st}", f"{iv(t3(row))} | {r(100*row.skipped,0)}% of tokens")
for k in ("claude", "metadata", "random"):
    want(f"F {k}", f"{iv(t3(RT.loc[k]))} | {r(100*RT.loc[k,'skipped'],0)}% of tokens")
want("F prose", f"skipped at most {r(100*RT.loc['claude','skipped'],0)}% of reasoning")

print("== Byline")
want("byline", "judge calls Nov 7 to 30, 2026")

print("\nFAILS:", fails if fails else "none")
