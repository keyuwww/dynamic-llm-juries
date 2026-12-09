"""HA3HN (post hoc, $0): JC's frozen routing rows at full precision. Imports JC/code/analyze.py unchanged, swaps only its 2-decimal
rounding (pt) for 6 decimals, runs run(write=False) so nothing in JC/out is touched, and prints the four pooled rows the page uses."""
import importlib.util, os, sys
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("jc_an", "overturn/freshroute/JC/code/analyze.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
import numpy as np
A.MODEL = "jev-1.14.0"  # DEVIATIONS 4: the run's pin
A.pt = lambda t, k=100: [round(k * v, 6) if np.isfinite(v) else None for v in t]
res, _ = A.run(write=False)
rt = res["routing"]
for s in ("checkroute", "fresh"):
    r = rt[(rt.set == s) & (rt.group == "pooled")].iloc[0]
    for k in ("JEV-ROUTE_minus_ALWAYS-R", "NOUL-30_minus_ALWAYS-R", "CLAUDE-ROUTE_minus_ALWAYS-R", "tokens_saved_JEV-ROUTE", "tokens_saved_NOUL-30"):
        print(s, k, r[k])
print("t30", res["t30"])
