"""Compare RAUD's recompute.json against the frozen outputs in R/out/ (every interval triple and share)."""
import json, ast, pandas as pd, numpy as np
r = json.load(open("audit_work/recompute.json")); n = bad = 0; diffs = []
def cmp(a, b, tag, tol=0.006):
    global n, bad
    a = np.atleast_1d(np.asarray(a, float)); b = np.atleast_1d(np.asarray(b, float)); n += a.size
    ok = np.allclose(a, b, atol=tol, equal_nan=True)
    if not ok: bad += a.size; diffs.append((tag, a.tolist(), b.tolist()))
P = lambda s: ast.literal_eval(s) if isinstance(s, str) else s
R = pd.read_csv("out/ana_routing.csv")
key = {"pooled": "pooled", "mixed_type (felm, rmbench)": "mixed_type"}
mp = {"acc_ALWAYS-R": "acc_rv", "acc_TUNED-GUT": "acc_tg", "acc_RAW-GUT": "acc_gut01", "acc_METADATA": "acc_meta", "acc_CLAUDE-ROUTE": "acc_claude",
      "acc_RANDOM": "acc_rand", "acc_ORACLE-SUBSET": "acc_oracle", "CLAUDE-ROUTE_minus_ALWAYS": "claude-R", "METADATA_minus_ALWAYS": "meta-R",
      "RANDOM_minus_ALWAYS": "rand-R", "TUNED-GUT_minus_ALWAYS": "tg-R", "ORACLE-SUBSET_minus_ALWAYS": "oracle-R", "CLAUDE_minus_RANDOM": "claude-rand",
      "CLAUDE_minus_METADATA": "claude-meta", "tokens_saved_CLAUDE": "sav_claude", "tokens_saved_RANDOM": "sav_rand", "tokens_saved_METADATA": "sav_meta",
      "tokens_saved_ORACLE": "sav_oracle", "random_tokens_saved_at_CLAUDE_acc": "s_star", "calls_saved_CLAUDE": "calls_claude",
      "calls_saved_METADATA": "calls_meta", "share_holistic_items": "share_hol_items", "n_rows": "rows", "n_items": "items", "n_q": "clusters"}
for _, row in R.iterrows():
    g = key.get(row.group, row.group); mine = r["routing"][g]
    for c, m in mp.items(): cmp(P(row[c]), mine[m], f"routing {g} {c}")
S = pd.read_csv("out/ana_sens.csv")
for i, g in ((0, "sens_notrunc"), (1, "sens_low")):
    for c, m in mp.items(): cmp(P(S.iloc[i][c]), r[g][m], f"{g} {c}")
for c, m in (("CLAUDE_minus_ALWAYS_eq", "claude-R"), ("CLAUDE_minus_RANDOM_eq", "claude-rand"), ("CLAUDE_minus_METADATA_eq", "claude-meta")):
    cmp(P(S.iloc[2][c]), r["sens_eq"][m], f"eq {c}")
for f, pre in (("ana_pooled.csv", None), ("ana_by_bench.csv", "split_bench:"), ("ana_by_juror.csv", "split_juror:")):
    D = pd.read_csv(f"out/{f}")
    for _, row in D.iterrows():
        mine = r["pooled_split"] if pre is None else r[pre + row.group]
        if row.klass.startswith("REASONING-minus"):
            if "contrast" in mine: cmp(P(row.gain), mine["contrast"], f"{f} {row.group} contrast")
            cmp(100 * row.share_holistic_items, mine["share_hol_items"], f"{f} {row.group} share_hol_items", 0.06)
            cmp(100 * row.share_mixed_items, mine["share_mixed_items"], f"{f} {row.group} share_mixed", 0.06)
            continue
        k = mine[row.klass]
        if not k.get("rows"): continue
        cmp(row.n_rows, k["rows"], f"{f} {row.group} {row.klass} rows")
        for c, m in (("gut", "raw"), ("tuned", "tuned"), ("reasoned", "rsn"), ("gain", "gain")): cmp(P(row[c]), k[m], f"{f} {row.group} {row.klass} {c}")
rel = json.load(open("out/ana_reliability.json"))
cmp([rel["agree_2way"], rel["kappa_2way"], rel["agree_3way"], rel["kappa_3way"]], r["rel"]["two"] + r["rel"]["three"], "reliability")
print(f"values compared: {n}, mismatched: {bad}")
for d in diffs: print(d)
