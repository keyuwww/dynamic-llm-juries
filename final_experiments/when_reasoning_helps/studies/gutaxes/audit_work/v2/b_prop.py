"""SAUD v2: proportional-error null with the gut's share (BSKP, BCON form), A - pg*(eG0 - eR0), by slice, dev and conf."""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_core import *  # noqa
out = {}
for s in ("dev", "conf"):
    Wd = pd.read_parquet(f"{W}/b_{s}_wide_mine.parquet"); X = Wd[core_mask(Wd)]
    sl = {"pooled": X, "financebench": X[X.bench == "financebench"], "ppe": X[X.bench == "ppe"], "gptoss": X[X.family == "gptoss"],
          "qwen": X[X.family == "qwen"], "gptoss:fb": X[(X.family == "gptoss") & (X.bench == "financebench")],
          "qwen:fb": X[(X.family == "qwen") & (X.bench == "financebench")]}
    o = {}
    for k, Z in sl.items():
        Wt = weights(Z.qc.values); e = {c: 1 - (Wt * Z[c].values).sum(1) / Wt.sum(1) for c in ("okg_0", "okr_0", "okg_1", "okr_1")}
        pg = 1 - e["okg_1"] / e["okg_0"]; pr = 1 - e["okr_1"] / e["okr_0"]
        A = (e["okg_0"] - e["okr_0"]) - (e["okg_1"] - e["okr_1"]); x = 100 * (A - pg * (e["okg_0"] - e["okr_0"]))
        o[k] = dict(cut_gut=round(100 * pg[0]), cut_rsn=round(100 * pr[0]), excess=[round(x[0], 2), round(np.percentile(x[1:], 2.5), 2), round(np.percentile(x[1:], 97.5), 2)])
    out[s] = o; print(s, json.dumps(o))
json.dump(out, open(f"{W}/b_prop.json", "w"), indent=1)
