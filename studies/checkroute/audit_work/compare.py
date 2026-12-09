"""Compare AUD recomputation with ANA's frozen outputs: points must match exactly, CI ends within tolerance."""
import ast, json, os
import numpy as np, pandas as pd
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
P = lambda v: ast.literal_eval(v.replace("np.float64", "").replace("nan", "None")) if isinstance(v, str) and v.startswith("[") else None  # noqa: E731
rows = []
def cmp(where, ana, aud):
    a, b = P(ana), (P(aud) if isinstance(aud, str) else (aud if isinstance(aud, list) else None))
    if a is None and b is None: return
    if a is None or b is None: rows.append(dict(where=where, ana=a, aud=b, pt_ok=False, ci_diff=np.nan)); return
    rows.append(dict(where=where, ana=a, aud=b, pt_ok=abs(a[0] - b[0]) < 0.011, ci_diff=max(abs(a[1] - b[1]), abs(a[2] - b[2]))))
# pooled and by bench
for f_ana, f_aud in (("data/ana_pooled.csv", "audit_work/aud_pooled.csv"), ("data/ana_by_bench.csv", "audit_work/aud_by_bench.csv")):
    A = pd.read_csv(f_ana); D = pd.read_csv(f_aud)
    A["klass"] = A.klass.replace({"REASONING-minus-HOLISTIC gain": "R-minus-H gain"})
    for (_, a), (_, d) in zip(A.iterrows(), D.iterrows()):
        assert a.group == d.group and a.klass == d.klass, (a.group, d.group, a.klass, d.klass)
        for m in ("gut", "tuned", "reasoned", "gain"): cmp(f"{f_ana}:{a.group}:{a.klass}:{m}", a[m], d[m])
        if a.klass == "R-minus-H gain":
            for x, y in (("share_holistic_items", "share_hol_items"), ("share_holistic_rows", "share_hol_rows"), ("share_mixed_items", "share_mixed_items")):
                rows.append(dict(where=f"{f_ana}:{a.group}:{x}", ana=a[x], aud=d[y], pt_ok=abs(100 * a[x] - d[y]) < 0.06, ci_diff=0))
        if a.klass != "R-minus-H gain" and not np.isnan(a.n_rows):
            rows.append(dict(where=f"{f_ana}:{a.group}:{a.klass}:n", ana=a.n_rows, aud=d.n_rows, pt_ok=a.n_rows == d.n_rows, ci_diff=0))
A = pd.read_csv("data/ana_routing.csv").set_index("group"); D = pd.read_csv("audit_work/aud_routing.csv").set_index("group")
mp = {"acc_ALWAYS-R": "acc_always", "acc_TUNED-GUT": "acc_tuned", "acc_TOPIC": "acc_topic", "acc_CLAUDE-ROUTE": "acc_claude", "acc_ORACLE-SUBSET": "acc_oracle",
      "TOPIC_minus_ALWAYS": "topic_m_always", "CLAUDE-ROUTE_minus_ALWAYS": "claude_m_always", "ORACLE-SUBSET_minus_ALWAYS": "oracle_m_always",
      "CLAUDE_minus_TOPIC": "claude_m_topic", "tokens_saved_CLAUDE": "tok_claude", "tokens_saved_TOPIC": "tok_topic", "tokens_saved_ORACLE": "tok_oracle"}
for g in A.index:
    for x, y in mp.items(): cmp(f"routing:{g}:{x}", A.loc[g, x], D.loc[g, y])
    for x, y in (("calls_saved_CLAUDE", "calls_claude"), ("calls_saved_TOPIC", "calls_topic")):
        rows.append(dict(where=f"routing:{g}:{x}", ana=A.loc[g, x], aud=D.loc[g, y], pt_ok=abs(A.loc[g, x] - D.loc[g, y]) < 0.06, ci_diff=0))
E = pd.read_csv("data/explore_mixed_to_gut.csv").set_index("group")
for g in E.index:
    cmp(f"explore:{g}:MX_minus_ALWAYS", E.loc[g, "MX_minus_ALWAYS"], D.loc[g, "mx_m_always"]); cmp(f"explore:{g}:tokens_MX", E.loc[g, "tokens_saved_MX"], D.loc[g, "tok_mx"])
S = pd.read_csv("data/ana_sens.csv"); Sd = pd.read_csv("audit_work/aud_sens.csv")
for i in range(2):
    for x, y in mp.items(): cmp(f"sens:{S.check[i]}:{x}", S.loc[i, x], Sd.loc[i, y])
cmp("sens:eq:CLAUDE_minus_ALWAYS", S.loc[2, "CLAUDE_minus_ALWAYS_eq"], Sd.loc[2, "claude_m_always"]); cmp("sens:eq:CLAUDE_minus_TOPIC", S.loc[2, "CLAUDE_minus_TOPIC_eq"], Sd.loc[2, "claude_m_topic"])
C = pd.DataFrame(rows); C.to_csv("audit_work/compare.csv", index=False)
print(len(C), "comparisons;", int((~C.pt_ok).sum()), "point mismatches; max CI-end diff", C.ci_diff.max(), "; CI diff > 0.3:", int((C.ci_diff > 0.3).sum()))
print(C[~C.pt_ok].to_string()); print(C.sort_values("ci_diff", ascending=False).head(12).to_string())
