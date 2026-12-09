import sys, os, hashlib, numpy as np, pandas as pd
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
K = F.K; T = F.frame(F.read_labels()); T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
h = lambda s: int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)
T["ho"] = [h("PSTA:B:"+q) % 3 != 0 for q in T.qcluster]   # 2/3 held-out by question
sets = {"bff": T.bench=="bff", "ppe_correct": (T.bench=="ppe") & T.subset.isin(["math","mmlupro","gpqa","mbpp","ifeval"]),
        "processbench": T.bench=="processbench", "judgebench": T.bench=="judgebench", "rb2_math_fact": T.subset.isin(["rb2_Math","rb2_Factuality"]),
        "mtbench_ref_cats": (T.bench=="mtbench") & T.subset.isin(["math","reasoning","coding"]), "mtbench_math": T.bench=="mtbench_math_verdicts"}
for k, m in sets.items():
    S = T[m & T.ho]; c = K.boot(S.d.values, S.qcluster.values, 0, 1000)
    print(f"{k:18s} rows {len(S):5d} q {S.qcluster.nunique():4d} gain {100*c[0]:6.2f} hw {50*(c[2]-c[1]):5.2f} tuned {100*S['ok_TUNED-GUT'].mean():.1f} rsn {100*S['ok_ALWAYS-R'].mean():.1f} hol {(S.klass=='HOLISTIC').mean():.2f}")
S = T[np.logical_or.reduce(list(sets.values())) & T.ho]; c = K.boot(S.d.values, S.qcluster.values, 0, 1000)
print("pooled", len(S), S.qcluster.nunique(), np.round(100*np.array(c),2), "hw", round(50*(c[2]-c[1]),2))
