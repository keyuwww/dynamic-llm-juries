"""BR3RN: is the regex mock's dev M2 (+1.13, 13 benchmarks) comparable with Claude's (+4.17, 7 benchmarks)? Post hoc, $0.
Recompute the mock's M2 on its own set and on Claude's 7 benchmarks, plus a noiseless cue rule. Run from interp_oct17."""
import json, re, numpy as np, pandas as pd, importlib.util, sys
spec = importlib.util.spec_from_file_location("b3", "../paper/v2/recompute/br3fix_rn_base.py")
src = open("../paper/v2/recompute/br3fix_rn_base.py").read().split("# ---------------------------------------------------------------- B.")[0]
src = src.replace('open("../paper/v2/recompute/br3fix_rn_base.txt", "w")', "None and open(")
ns = {}; exec(src, ns)   # section A only: my own dev frame T (labels, tuned gut, gain)
T, wboot, ci = ns["T"], ns["wboot"], ns["ci"]
qm = pd.read_parquet("overturn/freshroute/JC/data/qmap.parquet"); qm = qm[qm.set == "checkroute"]
u2q = qm.drop_duplicates("uid").set_index("uid").qkey
mock = {json.loads(l)["qkey"]: json.loads(l)["label"] for l in open("overturn/freshroute/JC/jev/choice_mock.jsonl")}
T["qkey"] = T.uid.map(u2q); T["mock"] = T.qkey.map(mock)
print("dev rows with a mock label", int(T.mock.notna().sum()), "of", len(T))
qtext = pd.read_parquet("overturn/freshroute/JC/data/questions.parquet")
print("questions cols", qtext.columns.tolist())
tcol = [c for c in qtext.columns if c in ("text", "question")][0]
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
qt = qtext.drop_duplicates("qkey").set_index("qkey")[tcol]
z = {k: 0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0) for k, t in qt.items()}
T["clean"] = np.where(T.qkey.map(z) > 0, "REASONING", "HOLISTIC")
def m2(col, benches):
    W = wboot(T.qcluster.values); vals, pts, used = [], [], []
    for b in benches:
        m = (T.bench == b).values; aa = m & T[col].isin(["REASONING", "MIXED"]).values; hh = m & (T[col] == "HOLISTIC").values
        if aa.sum() < 50 or hh.sum() < 50: continue
        x = T.gain.values; used.append(b)
        va = (W * x * aa).sum(1) / np.maximum((W * aa).sum(1), 1e-9); vh = (W * x * hh).sum(1) / np.maximum((W * hh).sum(1), 1e-9)
        vals.append(va - vh); pts.append(x[aa].mean() - x[hh].mean())
    return ci(np.mean(vals, 0), np.mean(pts)), len(used), used
allb = sorted(T.bench.unique())
claude7 = ["healthbench", "helpsteer3", "mtbench", "ppe", "rewardbench2", "writingprefbench", "xstest"]
for col in ["lab", "mock", "clean"]:
    print(col, "own set", m2(col, allb)[:2], "| Claude's 7", m2(col, claude7)[:2])
for col in ["mock", "clean"]:
    tw = T.dropna(subset=[col]); a2 = tw[col].isin(["REASONING", "MIXED"]).astype(int); c2 = tw.lab.isin(["REASONING", "MIXED"]).astype(int)
    from sklearn.metrics import cohen_kappa_score as K; print(col, "kappa vs Claude (all dev test rows)", round(K(c2, a2), 3), "holistic share", round(1 - a2.mean(), 3))
