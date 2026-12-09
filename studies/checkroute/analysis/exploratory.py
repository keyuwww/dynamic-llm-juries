"""EXPLORATORY (ANA, Nov 23, 2026). Not part of the frozen analysis and changes no bar.
Uses frozen.frame() unchanged, then adds one post hoc policy, MIXED-TO-GUT: the tuned gut on HOLISTIC and MIXED items, r on REASONING.
Also writes the CSVs behind figs/pooled.png and figs/by_benchmark.png from the frozen outputs.
Run from interp_oct17: ../.venv/bin/python -W ignore overturn/checkroute/analysis/exploratory.py"""
import ast, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frozen as F  # noqa: E402  (frozen.py chdirs to ROOT)
K = F.K; D = F.D; B = F.B; SEED = F.SEED; pt = F.pt

T = F.frame(F.read_labels())
T["skip_mx"] = (T.label != "REASONING").astype(float)
T["ok_MX"] = np.where(T.label != "REASONING", T["ok_TUNED-GUT"], T["ok_ALWAYS-R"])

def row(S, name):
    q = S.qcluster.values; tok = S.rsn_tokens.fillna(0).values
    return dict(group=name, n_rows=len(S),
                MX_minus_ALWAYS=pt(K.boot((S.ok_MX - S["ok_ALWAYS-R"]).values, q, SEED, B)),
                MX_minus_TOPIC=pt(K.boot((S.ok_MX - S["ok_TOPIC"]).values, q, SEED, B)),
                tokens_saved_MX=pt(K.ratio(tok * S.skip_mx.values, tok, q, SEED, B)),
                calls_saved_MX=round(100 * float(S.skip_mx.mean()), 1))

E = pd.DataFrame([row(T, "pooled"), row(T[T.bench.isin(F.TOPIC_FAILED)], "topic_failed")]
                 + [row(G, b) for b, G in T.groupby("bench")])
E.to_csv(f"{D}/explore_mixed_to_gut.csv", index=False)

# mean reasoning tokens per test row, by class (descriptive, explains the token share)
tk = T.groupby("label").rsn_tokens.mean().round(0).to_dict(); json.dump(tk, open(f"{D}/explore_tokens_by_label.json", "w"), indent=1)

# figure CSVs from the frozen outputs (no recomputation)
P = pd.read_csv(f"{D}/ana_pooled.csv"); out = []
for _, r in P[P.klass.isin(["HOLISTIC", "MIXED", "REASONING"])].iterrows():
    for m in ("gut", "tuned", "reasoned", "gain"):
        v = ast.literal_eval(r[m]); out.append(dict(klass=r.klass, n_rows=int(r.n_rows), metric=m, point=v[0], lo=v[1], hi=v[2]))
pd.DataFrame(out).to_csv(f"{D}/fig_pooled.csv", index=False)

BB = pd.read_csv(f"{D}/ana_by_bench.csv"); R = pd.read_csv(f"{D}/ana_routing.csv").set_index("group"); out = []
for b, G in BB.groupby("group"):
    sh = G[G.klass == "REASONING-minus-HOLISTIC gain"].iloc[0]; d = dict(bench=b, share_holistic_items=sh.share_holistic_items)
    for k in ("HOLISTIC", "REASONING"):
        g = G[G.klass == k].iloc[0]; d[f"n_rows_{k}"] = int(g.n_rows)
        v = ast.literal_eval(g.gain) if isinstance(g.gain, str) else [np.nan] * 3
        d[f"gain_{k}"], d[f"gain_{k}_lo"], d[f"gain_{k}_hi"] = v
    for c in ("CLAUDE-ROUTE_minus_ALWAYS", "TOPIC_minus_ALWAYS", "tokens_saved_CLAUDE", "tokens_saved_TOPIC"):
        v = ast.literal_eval(R.loc[b, c]); d[c], d[c + "_lo"], d[c + "_hi"] = v
    out.append(d)
pd.DataFrame(out).to_csv(f"{D}/fig_by_benchmark.csv", index=False)
print(E.to_string()); print(tk)
