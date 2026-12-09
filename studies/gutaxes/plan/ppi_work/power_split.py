# PPI $0: PSTA's placebo-tercile power check rerun on the frozen Stage A split. No difficulty label exists.
import sys, os, hashlib, numpy as np, pandas as pd
os.chdir(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
K = F.K; T = F.frame(F.read_labels()); T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
h = lambda s: int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)
T["fake"] = [h("PSTA:"+u) % 3 for u in T.uid]
dev = ["writingprefbench","mtbench","mtbench_math_verdicts","rewardbench2","bbeh","bff","processbench","judgebench"]
for nm, S0 in [("dev", T[T.bench.isin(dev)]), ("held", T[~T.bench.isin(dev)])]:
    print(nm, "rows", len(S0), "holistic rows", int((S0.klass=="HOLISTIC").sum()), "gain", round(100*S0.d.mean(),2))
    for k in ("REASONING","HOLISTIC"):
        S = S0[S0.klass==k]; a=(S.fake==2).values; b=(S.fake==0).values
        c = K.contrast(S.d.values, S.qcluster.values, a, b, 1000)[0]
        print(" ", k, len(S), "hard-easy placebo", np.round(100*np.array(c),2), "halfwidth", round(50*(c[2]-c[1]),2))
H = T[~T.bench.isin(dev)]
print("held-out discordant share", round((H.d!=0).mean(),3), "q clusters", H.qcluster.nunique())
