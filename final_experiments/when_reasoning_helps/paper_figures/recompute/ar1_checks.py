# AR1_RR1 reviewer checks. Saved data only, $0, post hoc, point estimates (no new intervals).
# 1. Nominal headroom by class on development reads. In ana_by_bench.csv the REASONING row is reasoning + mixed (R+M), so MIXED is not added again.
# 2. New-set tuned gut and reasoned accuracy by benchmark x class (gold ceiling and within-benchmark headroom).
# 3. RB2 Precise IF: tuned gut vs thinking on every item.
import ast, pandas as pd
R = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn"
p = lambda s: ast.literal_eval(s)[0]
d = pd.read_csv(f"{R}/checkroute/data/ana_by_bench.csv")
d = d[d.klass.isin(["HOLISTIC", "REASONING"]) & (d.n_rows > 0)].copy()
d["t"], d["r"] = d.tuned.map(p), d.reasoned.map(p)
d["cls"] = d.klass.replace({"REASONING": "CHECK (R+M)"})
print("1. development, row-weighted")
for k, g in d.groupby("cls"):
    w = g.n_rows; t = (g.t * w).sum() / w.sum(); r = (g.r * w).sum() / w.sum()
    print(f"  {k:8s} rows {int(w.sum()):6d} tuned {t:.1f} reasoned {r:.1f} gain {r-t:+.1f} headroom {100-t:.1f}")
f = pd.read_csv(f"{R}/freshroute/R/out/ana_by_bench.csv"); f = f[(f.n_rows > 0) & f.tuned.notna()]
print("2. new set, by benchmark x class")
for _, x in f.iterrows():
    print(f"  {x.group:12s} {x.klass:9s} rows {int(x.n_rows):4d} tuned {p(x.tuned):6.2f} reasoned {p(x.reasoned):6.2f} gain {ast.literal_eval(x.gain)}")
c = pd.read_csv(f"{R}/checkroute/data/ana_cells.csv")
x = c[c.subset == "rb2_PreciseIF"].iloc[0]
print(f"3. RB2 Precise IF rows {x.rows}: tuned gut {100*x.acc_tuned:.1f}, thinking {100*x.acc_always:.1f}, gain {100*(x.acc_always-x.acc_tuned):+.1f}, share mixed {x.share_mixed:.2f}")
