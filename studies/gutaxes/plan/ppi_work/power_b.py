# PPI $0: saved no-reference gains and discordance on the frozen Stage B dev and confirmation rows (saved Tinker reads, no new call).
import sys, os, hashlib, numpy as np, pandas as pd
os.chdir(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
K = F.K; T = F.frame(F.read_labels()); T["d"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]
m = ((T.bench == "financebench") & T.subset.isin(["fb_closed", "fb_evidence"])) | ((T.bench == "ppe") & T.subset.isin(["math", "gpqa", "mmlupro"]))
S = T[m].copy(); S["dev"] = [int(hashlib.sha256(f"BRIEF34:B:{q}".encode()).hexdigest(), 16) % 3 == 0 for q in S.qcluster]
for nm, G in [("dev", S[S.dev]), ("conf", S[~S.dev])]:
    for b, H in [("all", G)] + list(G.groupby("bench")):
        c = K.boot(H.d.values, H.qcluster.values, 0, 1000)
        print(nm, b, "reads", len(H), "q", H.qcluster.nunique(), "gain0", np.round(100*np.array(c), 1), "hw", round(50*(c[2]-c[1]), 2),
              "tuned", round(100*H["ok_TUNED-GUT"].mean(), 1), "rsn", round(100*H["ok_ALWAYS-R"].mean(), 1), "discord", round((H.d != 0).mean(), 3),
              "holistic", int((H.klass == "HOLISTIC").sum()), "mixed", int((H.label == "MIXED").sum()))
