"""BR3RN: routing bars for the noiseless 12-cue regex on development calls (post hoc, $0), JC PROTOCOL 3 and 4.3 definitions,
my own code. Also the noisy mock as a check against JC/out_mock/summary.json. Run from interp_oct17."""
import json, re, numpy as np, pandas as pd
src = open("../paper/v2/recompute/br3fix_rn_base.py").read().split("# ---------------------------------------------------------------- B.")[0]
src = src.replace('open("../paper/v2/recompute/br3fix_rn_base.txt", "w")', "None and open(")
ns = {}; exec(src, ns); T, wboot, ci = ns["T"], ns["wboot"], ns["ci"]
qm = pd.read_parquet("overturn/freshroute/JC/data/qmap.parquet"); qm = qm[qm.set == "checkroute"]
T["qkey"] = T.uid.map(qm.drop_duplicates("uid").set_index("uid").qkey)
mock = {json.loads(l)["qkey"]: json.loads(l)["label"] for l in open("overturn/freshroute/JC/jev/choice_mock.jsonl")}
qt = pd.read_parquet("overturn/freshroute/JC/data/questions.parquet").drop_duplicates("qkey").set_index("qkey").text
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
z = {k: 0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0) for k, t in qt.items()}
T["x_mock"] = (T.qkey.map(mock) == "HOLISTIC").values
T["x_clean"] = (T.qkey.map(z) <= 0).values
T["x_claude"] = (T.lab == "HOLISTIC").values
T["cell"] = T.source + "|" + T.juror + "|" + T.bench
gok = (T.tuned == T.gold).astype(float).values; rok = (T.r == T.gold).astype(float).values; tok = T.rsn_tokens.fillna(0).values
met = T.topic_route.values.astype(bool)
DCR = ["bff", "financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "rewardbench2"]
for nm in ["x_claude", "x_mock", "x_clean"]:
    x = T[nm].values; acc_x = np.where(x, gok, rok); rnd = np.zeros(len(T)); mm = np.zeros(len(T))
    for c, idx in T.groupby("cell").indices.items():
        tt = tok[idx]; tot = max(tt.sum(), 1e-9); sx = tt[x[idx]].sum() / tot; sm = tt[met[idx]].sum() / tot
        rnd[idx] = sx * gok[idx] + (1 - sx) * rok[idx]
        if sx <= sm:
            p = np.where(met[idx], sx / sm if sm > 0 else 0.0, 0.0)
        else:
            p = np.where(met[idx], 1.0, (sx - sm) / (1 - sm) if sm < 1 else 1.0)
        mm[idx] = p * gok[idx] + (1 - p) * rok[idx]
    cl = T.qcluster.values; W = wboot(cl)
    sv = 100 * tok[x].sum() / tok.sum()
    f = lambda v, m=None: ci(((W * (v if m is None else v * m)).sum(1) / (W * (1 if m is None else m)).sum(1)) if m is not None else (W * v).sum(1) / W.sum(1), (v[m.astype(bool)].mean() if m is not None else v.mean()))
    A = f(100 * (acc_x - rok)); Bv = f(100 * (acc_x - rnd))
    d = np.isin(T.bench.values, DCR).astype(float); Dcr = f(100 * (acc_x - mm), d)
    print(f"{nm}: tokens saved {sv:.2f}%  A (vs always) {A}  B (vs random@X) {Bv}  D-cr (vs meta-matched, 9 sets, {int(d.sum())} rows) {Dcr}")
print("JC mock summary.json: JEV-ROUTE dev A -1.04 [-1.43, -0.69], B +0.08 [-0.24, 0.37], 17.82% saved, D-cr -0.43 [-0.79, -0.06]")
print("JC PROTOCOL positive control (Claude): A -0.32 [-0.58, -0.09] at 13.2%, B +0.29 [0.09, 0.49], D-cr +0.09 [-0.10, 0.27]")
