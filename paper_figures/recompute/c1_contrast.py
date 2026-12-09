"""Post hoc CHECK - HOL contrast of medium-effort gain over the tuned gut on C1's fresh rows (CTX2, Nov 30, 2026). $0.
C1 froze the CHECK gain (denominator guard) and the HOL control separately, not their difference, so this contrast is POST HOC.
Same kit contrast as checkroute (questions resampled within each group, B 2000, seeds 0 and 1).
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/c1_contrast.py"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../interp_oct17"))
sys.path.insert(0, os.path.join(ROOT, "overturn/sweep/kit")); import kit as K  # noqa: E402
R = pd.read_csv(os.path.join(ROOT, "overturn/gutpaper/promote/C1/out/rows.csv"))
R["x"] = (R.med_v == R.gold).astype(float) - (R.tuned == R.gold).astype(float)
lines = []
f = lambda t: "%+.1f [%+.1f, %+.1f]" % tuple(100 * v for v in t)
for name, S in [("both judges", R)] + [(j, G) for j, G in R.groupby("judge")]:
    a = (S.klass == "CHECK").values; h = (S.klass == "HOL").values
    con, va, vb = K.contrast(S.x.values, S.q.values, a, h, 2000)
    lines.append(f"C1 {name}: CHECK rows {a.sum()}, HOL rows {h.sum()}; medium - tuned gut CHECK {f(va)}, HOL {f(vb)}, CHECK - HOL {f(con)}")
print("\n".join(lines)); open(os.path.join(HERE, "c1_contrast.txt"), "w").write("\n".join(lines) + "\n")
