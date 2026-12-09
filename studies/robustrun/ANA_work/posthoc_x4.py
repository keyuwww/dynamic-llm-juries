"""ANA post hoc (not frozen, no bar): X4 sensitivity to Sonnet's class-dependent gut-gate exclusions (RUNP flag 1).
Uses analyze_a's own x4_rows and S_of on the saved freeze/out_a/x4_frame.parquet. Does not run analyze_a's main."""
import sys, json
sys.path.insert(0, "overturn/robustrun/freeze")
import analyze_a as A
import numpy as np, pandas as pd
F = pd.read_parquet("overturn/robustrun/freeze/out_a/x4_frame.parquet")
T, _ = A.x4_rows(F, "terra"); S, _ = A.x4_rows(F, "sonnet")
fmt = lambda r: "%+.2f [%+.2f, %+.2f]" % (r["S"]["pt"], r["S"]["lo"], r["S"]["hi"])
out = {}
out["terra_all"] = fmt(A.S_of(T))
keep = set(S.uid)
Tk = T[T.uid.isin(keep)]
out["terra_on_sonnet_items"] = fmt(A.S_of(Tk)); out["n_terra_on_sonnet_items"] = len(Tk)
out["pooled_on_common_items"] = fmt(A.S_of(pd.concat([Tk, S], ignore_index=True)))
# Sonnet with the 148 gate failures scored anyway: gut counts wrong (as RUNP suggests), reasoned as read
G = F[(F.judge == "sonnet") & (F["sample"] == 0) & F.x4 & (F.klass != "")].copy()
G = G[G.gut_sp_err.eq(False) & G.rsn_err.eq(False)]
y = G.goldA.values; gate = G.gut_sp_gate.fillna(False).astype(bool).values
gv = G.gut_sp_v.fillna(-1).astype(int).values; rv = G.rsn_v.astype(int).values
okg = np.where(gate, (gv == y), False).astype(float)
rv = np.where(rv == -1, np.where(gate, gv, -1), rv)
G["ok_g"] = okg; G["ok_r"] = (rv == y).astype(float); G["gain"] = G.ok_r - G.ok_g
out["sonnet_failed_as_gut_wrong"] = fmt(A.S_of(G)); out["n_sonnet_all"] = len(G)
out["pooled_with_sonnet_failed_as_wrong"] = fmt(A.S_of(pd.concat([T, G], ignore_index=True)))
# failed reads: verdict parsed anyway?
out["failed_reads_gut_parsed"] = int(((gv != -1) & ~gate).sum())
print(json.dumps(out, indent=1))
json.dump(out, open("overturn/robustrun/ANA_work/posthoc_x4.json", "w"), indent=1)
