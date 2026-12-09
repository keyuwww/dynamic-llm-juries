"""Extra check: tuned gut with ONE pooled cut-off fit on the same 30 cal items Jev used (no type information), vs Jev tuned."""
import hashlib, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
JUR = ["oss20", "oss120", "q36"]
def thr(x, y):
    f = LogisticRegression().fit(np.asarray(x, float)[:, None], np.asarray(y, int)); a, b = f.intercept_[0], f.coef_[0, 0]; return -a / b if b > 0 else 0.0
T = pd.read_csv("overturn/freshroute/J/audit_work/frame_audit.csv")
O = pd.read_csv("overturn/scale/OX02/pairs.csv"); O = O[(O.bench == "bff") & O.arm.isin(["A", "B"])]
RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); RA = RA[RA.source == "WRH"].drop_duplicates("item_id").set_index("item_id")
O["split"] = O.item_id.map(RA.split)
cal = O[(O.split == "cal") & (O.group == "unanimous")].drop_duplicates("item_id").copy()
cal["h"] = [hashlib.sha256(f"BRIEF43:J:cal|{i}".encode()).hexdigest() for i in cal.item_id]
ids = set(pd.concat([G.sort_values("h").head(10) for _, G in cal.groupby("cls")]).item_id)
qs = np.unique(T.qc); rng = np.random.default_rng(3); rows = {q: np.where(T.qc.values == q)[0] for q in qs}
D = [np.arange(len(T))] + [np.concatenate([rows[q] for q in rng.choice(qs, len(qs))]) for _ in range(2000)]
ci = lambda x: [round(100 * x.mean(), 1)] + list(np.round(100 * np.percentile([x[ix].mean() for ix in D[1:]], [2.5, 97.5]), 1))
for c, a in (("noref", "A"), ("ref", "B")):
    oks = []
    for j in JUR:
        X = O[(O.juror == j) & (O.arm == a) & O.item_id.isin(ids)]; t = thr(-X.margin, X.gold)
        oks.append(((T[f"m_{c}_{j}"] > t).astype(int) == T.gold).astype(float).values); print(c, j, "pooled-30 gut cut-off", round(t, 3), "acc", round(100 * oks[-1].mean(), 1))
    g = np.mean(oks, 0); jt = (T[f"jt_{c}"] == T.gold).astype(float).values
    print(c, "gut pooled-30 acc", ci(g), "| Jev tuned - gut pooled-30", ci(jt - g))
