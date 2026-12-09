"""OC1 reviewer checks (post hoc, $0, saved data only). Not paper numbers until a writer re-runs them with intervals.
Run from interp_oct17: ../.venv/bin/python -W ignore ../paper/v2/recompute/oc1_checks.py
1. Gut-confidence escalation on the development reads at the label router's token saving (13.23%).
2. Savings-maximizing subset oracle at the label router's accuracy cost (-0.32 points), in sample.
3. Split with the untuned gut (cut-off 0)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.abspath("overturn/checkroute/analysis"))
import frozen as F  # noqa: E402  (chdirs to interp_oct17)

T = F.frame(F.read_labels())
tok = T.rsn_tokens.fillna(0).values
base = T["ok_ALWAYS-R"].mean()

def at_saving(skip):
    acc = np.where(skip, T["ok_TUNED-GUT"], T["ok_ALWAYS-R"]).mean()
    return 100 * (acc - base), 100 * (tok * skip).sum() / tok.sum()

print("label router  (acc diff, tokens saved):", [round(v, 2) for v in at_saving(T.skip_claude.values.astype(bool))])

# 1. confidence = |g - thr|, ranked within juror x cell so scales are comparable; skip the most confident rows
T["conf"] = (T.g - T.thr).abs()
T["crank"] = T.groupby(["juror", "cell"]).conf.rank(pct=True)
for target in (13.23, 27.9, 31.3):
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2; s = at_saving((T.crank >= m).values)[1]
        lo, hi = (m, hi) if s > target else (lo, m)
    print(f"confidence gate at {target}% tokens saved:", [round(v, 2) for v in at_saving((T.crank >= lo).values)])

# 2. savings-max subset oracle under the label router's accuracy cost
g = T.assign(d=T["ok_TUNED-GUT"] - T["ok_ALWAYS-R"], t=tok).groupby("cell").agg(d=("d", "sum"), t=("t", "sum"))
g["ratio"] = g.d / g.t.clip(lower=1)
g = g.sort_values("ratio", ascending=False)
budget = -0.0032 * len(T); cum = 0.0; chosen = []
for c, r in g.iterrows():
    if cum + r.d >= budget: cum += r.d; chosen.append(c)
skip = T.cell.isin(chosen).values
print("savings-max subset oracle at <= 0.32 pt cost:", [round(v, 2) for v in at_saving(skip)], "cells", len(chosen), "of", len(g))

# 3. untuned gut split
for k in ("HOLISTIC", "REASONING"):
    S = T[T.klass == k]
    print(k, "gain over untuned gut", round(100 * (S["ok_ALWAYS-R"] - S["ok_RAW-GUT"]).mean(), 2),
          "over tuned", round(100 * (S["ok_ALWAYS-R"] - S["ok_TUNED-GUT"]).mean(), 2), "rows", len(S))
