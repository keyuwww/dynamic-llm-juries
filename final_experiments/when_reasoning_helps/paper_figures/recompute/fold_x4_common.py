"""FOLD (Nov 30, 2026), post hoc, $0, saved data only: rerun robustrun ANA's posthoc_x4 'pooled_on_common_items' with full precision,
to round the printed Table B1 bound safely (the 2-decimal json shows +5.55). Run from interp_oct17. Asserts the 2-decimal values."""
import sys
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_a as A
import pandas as pd
F = pd.read_parquet("overturn/robustrun/freeze/out_a/x4_frame.parquet")
T, _ = A.x4_rows(F, "terra"); S, _ = A.x4_rows(F, "sonnet")
Tk = T[T.uid.isin(set(S.uid))]
r = A.S_of(pd.concat([Tk, S], ignore_index=True))["S"]
print("pooled_on_common_items S pt %.6f lo %.6f hi %.6f n_terra %d n_sonnet %d" % (r["pt"], r["lo"], r["hi"], len(Tk), len(S)))
assert "%+.2f [%+.2f, %+.2f]" % (r["pt"], r["lo"], r["hi"]) == "+1.92 [-1.76, +5.55]"
a = A.S_of(pd.concat([T, S], ignore_index=True))
for k in ("S", "gain_check", "gain_hol"):
    if k in a: print("primary", k, "pt %.6f lo %.6f hi %.6f" % (a[k]["pt"], a[k]["lo"], a[k]["hi"]))
# unrounded percentiles via the same draws (analyze_a.con_draws, seeds 0 and 1)
import numpy as np
D = pd.concat([Tk, S], ignore_index=True)
a = (D.klass == "CHECK").values; h = (D.klass == "HOL").values
s, va, vh = A.con_draws(D["gain"].values, D.qcluster.values, a, h)
bs = s[1:][np.isfinite(s[1:])]
print("unrounded common S pt %.5f lo %.5f hi %.5f" % (100 * s[0], 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)))
