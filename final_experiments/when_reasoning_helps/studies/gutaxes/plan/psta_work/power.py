# PSTA $0 power check: SE of difficulty contrasts using random (placebo) tercile labels on BRIEF33 frame. No difficulty labels exist.
import sys, os, hashlib, numpy as np, pandas as pd
os.chdir(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
K = F.K
L = F.read_labels(); T = F.frame(L)
T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
h = lambda s: int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)
T["fake"] = [h("PSTA:"+u) % 3 for u in T.uid]   # placebo terciles by unit
print("discordant share", (T.d != 0).mean().round(3))
for name, S in [("all", T), ("chk", T[T.klass=="REASONING"]), ("hol", T[T.klass=="HOLISTIC"])]:
    a = (S.fake==2).values; b = (S.fake==0).values
    c = K.contrast(S.d.values, S.qcluster.values, a, b, 1000)[0]
    print(name, len(S), "hard-easy placebo contrast", np.round(np.array(c)*100,2), "halfwidth", round(50*(c[2]-c[1]),2))
# halves: placeholder split, half of benchmarks
dev = ["xstest","helpsteer3","ppe","healthbench","bff","financebench","judgebench"]
for nm, S0 in [("halfA", T[T.bench.isin(dev)]), ("halfB", T[~T.bench.isin(dev)])]:
    for k in ("REASONING","HOLISTIC"):
        S = S0[S0.klass==k]; a=(S.fake==2).values; b=(S.fake==0).values
        c = K.contrast(S.d.values, S.qcluster.values, a, b, 1000)[0]
        print(nm, k, len(S), "halfwidth", round(50*(c[2]-c[1]),2))
print(T.groupby("bench").apply(lambda G: pd.Series(dict(gain=100*G.d.mean(), hol=(G.klass=="HOLISTIC").mean(), rows=len(G)))).round(2).to_string())
