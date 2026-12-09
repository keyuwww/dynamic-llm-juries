"""BR3RN: how different is the noiseless mock rule from the printed '= or a digit' rule? Post hoc, $0. Run from interp_oct17."""
import re, numpy as np, pandas as pd
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
qm = pd.read_parquet("overturn/freshroute/JC/data/qmap.parquet"); qt = pd.read_parquet("overturn/freshroute/JC/data/questions.parquet").drop_duplicates("qkey").set_index("qkey").text
print("cue alternatives in the mock regex:", len(CUE.pattern.split("|")))
for st in ["checkroute", "fresh"]:
    q = qt[qm[qm.set == st].qkey.unique()]
    clean = np.array([0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0) > 0 for t in q])
    eqd = np.array([("=" in t) or bool(re.search(r"\d", t)) for t in q])
    print(st, "questions", len(q), f"clean REASONING {clean.mean():.3f}", f"'= or digit' {eqd.mean():.3f}", f"agree {np.mean(clean == eqd):.3f}",
          "clean-only", int((clean & ~eqd).sum()), "eqd-only", int((~clean & eqd).sum()))
