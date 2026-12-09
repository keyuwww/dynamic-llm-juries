"""C1 post-hoc checks (exploratory, labelled; not part of the frozen verdict). $0."""
import json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, "overturn/sweep/kit")
import kit as K  # noqa: E402
sys.argv = [sys.argv[0]]
sys.path.insert(0, "overturn/gutpaper/promote/C1"); import analyze as A  # noqa: E402
R, _ = A.prepare(A.frame_real()); S = R[R.split == "test"].reset_index(drop=True); CH = S[S.klass == "CHECK"]
out = {}
g, lo, md, q = CH.ok_tuned.values, CH.ok_low_v.values, CH.ok_med_v.values, CH.q.values
out["rho_raw_gut"] = A.rt(K.ratio(lo - CH.ok_raw.values, md - CH.ok_raw.values, q))
out["lobo"] = {b: A.rt(K.ratio((lo - g)[CH.bench != b], (md - g)[CH.bench != b], q[CH.bench != b])) for b in CH.bench.unique()}
out["accept_rate"] = {k: round(float(CH[c].mean()), 3) for k, c in (("gut", "tuned"), ("low", "low_v"), ("med", "med_v"))}
out["by_gold"] = {int(y): {k: round(100 * float(G[c].mean()), 1) for k, c in (("gut", "ok_tuned"), ("low", "ok_low_v"), ("med", "ok_med_v"))} for y, G in CH.groupby("gold")}
out["agree_low_med"] = {b: round(float((G.low_v == G.med_v).mean()), 3) for b, G in S.groupby("bench")}
out["med_length_stops"] = {j: int((G.med_finish == "length").sum()) for j, G in S.groupby("judge")}
out["med_unparsed"] = {j: int((G.med_parsed == 0).sum()) for j, G in S.groupby("judge")}
pr = S.groupby("judge").apply(lambda G: (G.pseudo_t == G.tuned).mean()).round(3).to_dict(); out["pseudo_t_equals_tuned"] = pr
print(json.dumps(out, indent=1)); json.dump(out, open("overturn/gutpaper/promote/C1/out/skeptic_checks.json", "w"), indent=1)
