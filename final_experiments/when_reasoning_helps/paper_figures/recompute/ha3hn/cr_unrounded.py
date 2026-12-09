"""HA3HN (post hoc, $0): the 14's pooled split at full precision, as recompute.py builds fig_replications.csv (checkroute frozen.py
imported unchanged, K.boot, B = 2,000, seed 0), and card B's waterfall levels from counts. Nothing is written except stdout."""
import importlib.util, os
import numpy as np
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("cr_fz", "overturn/checkroute/analysis/frozen.py")
CR = importlib.util.module_from_spec(spec); spec.loader.exec_module(CR); os.chdir(ROOT)
K = CR.K
T = CR.frame(CR.read_labels()); T["gain"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
for k, S in (("HOLISTIC", T[T.label == "HOLISTIC"]), ("REASONING+MIXED", T[T.label != "HOLISTIC"])):
    v = [100 * float(x) for x in K.boot(S.gain.values.astype(float), S.qcluster.values, 0, 2000)]
    g, r = S["ok_TUNED-GUT"].values, S["ok_ALWAYS-R"].values
    fixed = int(((g == 0) & (r == 1)).sum()); broken = int(((g == 1) & (r == 0)).sum())
    print(k, "rows", len(S), "gain", [round(x, 6) for x in v], "gut right", g.sum(), "reasoned right", r.sum(), "fixed", fixed, "broken", broken,
          "wrong gut", int((g == 0).sum()))
    for j, G in S.groupby("juror"):
        gg, rr = G["ok_TUNED-GUT"].values, G["ok_ALWAYS-R"].values
        print("   ", j, len(G), "fix rate", round(100 * ((gg == 0) & (rr == 1)).sum() / max((gg == 0).sum(), 1), 2),
              "break rate", round(100 * ((gg == 1) & (rr == 0)).sum() / max((gg == 1).sum(), 1), 2))
print("rows", len(T), "uids", T.uid.nunique() if "uid" in T else None)
# per-judge holistic on the 14 (the forest tooltips), full precision
for j, G in T[T.label == "HOLISTIC"].groupby("juror"):
    if len(G) < 100: continue
    v = [100 * float(x) for x in K.boot(G.gain.values.astype(float), G.qcluster.values, 0, 2000)]
    print("per-judge HOLISTIC", j, len(G), [round(x, 6) for x in v])
