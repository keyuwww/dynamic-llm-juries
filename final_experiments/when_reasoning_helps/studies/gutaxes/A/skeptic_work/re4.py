import sys, numpy as np, pandas as pd
from scipy.stats import spearmanr, rankdata
sys.path.insert(0,"overturn/gutaxes/A/code"); import labels_io
A="overturn/gutaxes/A"
Ld,_=labels_io.read_diff("primary")
O=pd.read_parquet(f"{A}/data/objective.parquet").merge(Ld[["uid","score"]],on="uid",how="left")
Fe=pd.read_parquet(f"{A}/data/features.parquet")[["item_key","len_chars","feat_score"]]
O=O.merge(Fe,on="item_key",how="left"); O["score"]=O.score.fillna(1)
def pr(x,y,z):
    rx,ry,rz=rankdata(x),rankdata(y),rankdata(z)
    ex=rx-np.polyval(np.polyfit(rz,rx,1),rz); ey=ry-np.polyval(np.polyfit(rz,ry,1),rz)
    return np.corrcoef(ex,ey)[0,1]
rows=[]
for b in ["mtbench_math_verdicts","bbeh","bff","processbench","ppe","financebench"]:
    G=O[(O.bench==b)&O.solve_diff.notna()]
    acc={"score":[],"len":[],"feat":[],"partial":[]}; ws=[]
    for _,S in G.groupby("solve_stratum"):
        subs=[Sg for _,Sg in S.groupby("gold")] if (S.format=="absolute").all() else [S]
        v={k:[] for k in acc}
        for Sg in subs:
            if len(Sg)<5 or Sg.solve_diff.std()==0: continue
            v["score"].append(spearmanr(Sg.score,Sg.solve_diff).correlation if Sg.score.std()>0 else np.nan)
            v["len"].append(spearmanr(Sg.len_chars,Sg.solve_diff).correlation)
            v["feat"].append(spearmanr(Sg.feat_score,Sg.solve_diff).correlation if Sg.feat_score.std()>0 else np.nan)
            v["partial"].append(pr(Sg.score.values,Sg.solve_diff.values,Sg.len_chars.values) if Sg.score.std()>0 else np.nan)
        for k in acc: acc[k].append(np.nanmean(v[k]))
        ws.append(len(S))
    r={k:np.average(np.nan_to_num(acc[k]),weights=ws) for k in acc}; r.update(bench=b,n=len(G)); rows.append(r)
R=pd.DataFrame(rows).set_index("bench").round(3); print(R)
w=R.n.values
for c in ("score","len","feat","partial"): print(c, round(np.average(R[c],weights=w),3), "held", round(np.average(R.loc[["ppe","financebench"],c],weights=R.loc[["ppe","financebench"],"n"]),3))
