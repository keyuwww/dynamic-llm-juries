"""BRIEF43 RENG: pre-label power reference from verdicts only (no Claude label exists or is read). METADATA routing (the benchmarks'
own HOL class -> tuned gut) stands in for a labeller that agrees with the metadata. Run from ROOT. Writes R/build/power_check.json."""
import json, os, sys
import pandas as pd
sys.path.insert(0, "overturn/freshroute/R/analysis"); import frozen as F  # noqa: E402
T = F.frame(pd.DataFrame(columns=["uid", "label"]))
out = {}
for name, S in [("pooled", T), ("mixed_type", T[T.bench.isin(F.MIXED_TYPE)])] + [(f"bench:{b}", G) for b, G in T.groupby("bench")]:
    q = S.qcluster.values
    out[name] = dict(n_rows=len(S), acc_always=F.pt(F.K.boot(S["ok_ALWAYS-R"].values, q)), acc_tuned=F.pt(F.K.boot(S["ok_TUNED-GUT"].values, q)),
                     METADATA_minus_ALWAYS=F.pt(F.K.boot((S["ok_METADATA"] - S["ok_ALWAYS-R"]).values, q)),
                     tokens_saved_METADATA=F.tok_share(S, "skip_meta"))
json.dump(out, open("overturn/freshroute/R/build/power_check.json", "w"), indent=1); print(json.dumps(out, indent=1))
