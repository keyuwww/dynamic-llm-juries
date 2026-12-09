"""JAUD: rebuild the pilot, retest and paraphrase selections from the protocol text (section 4.7, 5.2, 5.4) and the shown-text rule."""
import hashlib, json, os
import numpy as np, pandas as pd
os.chdir(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"))
JC = "overturn/freshroute/JC"
salt = lambda tag, k: hashlib.sha256(f"BRIEF45:{tag}:{k}".encode()).hexdigest()
Q = pd.read_parquet(f"{JC}/data/questions.parquet"); M = pd.read_parquet(f"{JC}/data/qmap.parquet")
# shown-text rule and qkey
def cut(q, n=4000, keep_head=1500):
    return q
I = pd.read_parquet("overturn/checkroute/data/items_all.parquet"); F = pd.read_parquet("overturn/freshroute/R/items.parquet")
print("items", len(I), len(F), "qkey == q + sha256(text)[:12]:", bool((Q.qkey == "q" + Q.text.map(lambda t: hashlib.sha256(t.encode()).hexdigest()[:12])).all()))
# dev and test from the reads (split only, no outcome columns used)
R = pd.read_parquet("overturn/checkroute/data/reads_all.parquet", columns=["uid", "split", "in_primary"]); R = R[R.in_primary]
um = M[M.set == "checkroute"].drop_duplicates("uid").set_index("uid")
for sp in ("cal", "test"):
    r = R[R.split == sp]; print(sp, "rows", len(r), "items", r.uid.nunique(), "questions", r.uid.map(um.qkey).nunique())
devq = set(R[R.split == "cal"].uid.map(um.qkey)); testq = set(R[R.split == "test"].uid.map(um.qkey)); print("dev and test overlap", len(devq & testq))
# pilot
qb = M.drop_duplicates("qkey").set_index("qkey").bench
d = pd.DataFrame(dict(qkey=sorted(devq))); d["bench"] = d.qkey.map(qb); d["h"] = d.qkey.map(lambda k: salt("pilot", k))
d = d.sort_values("h"); d["rank"] = d.groupby("bench").cumcount()
mine = set(d.sort_values(["rank", "h"]).head(40).qkey)
print("pilot benches", d.bench.nunique(), "| my pilot == flagged:", mine == set(Q[Q.pilot].qkey), "| per bench", d[d.qkey.isin(mine)].bench.value_counts().to_dict())
# retest and para
Q["hr"] = Q.qkey.map(lambda k: salt("retest", k)); ret = Q.sort_values("hr").head(200).qkey.tolist()
print("retest == flagged:", set(ret) == set(Q[Q.retest].qkey), "by set", pd.Series(ret).map(M.drop_duplicates('qkey').set_index('qkey')['set']).value_counts().to_dict())
cand = [k for k in ret if k in testq]; para = sorted(cand, key=lambda k: salt("para", k))[:100]
print("para candidates (checkroute test in retest)", len(cand), "| para == flagged:", set(para) == set(Q[Q.para].qkey))
P = pd.read_parquet(f"{JC}/data/paraphrase.parquet"); print("paraphrase.parquet qkeys == para:", set(P.qkey) == set(para), len(P))
# label-file blinding of the client source
src = open(f"{JC}/code/run_jev_classify.py").read()
print("client mentions:", {w: (w in src) for w in ("qmap", "reads", "items_all", "labels/", "gold", "bench")})
