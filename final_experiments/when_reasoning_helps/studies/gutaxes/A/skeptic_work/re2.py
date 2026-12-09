import sys, hashlib, numpy as np, pandas as pd
sys.argv=[sys.argv[0]]; sys.path.insert(0,"overturn/gutaxes/A/code")
import frozen_a as FA
T=pd.read_pickle("overturn/gutaxes/A/skeptic_work/T.pkl")
H=T[T.half=="held"].reset_index(drop=True)
H["B"]=H.bench; H["BC"]=H.B+"|"+H.C; H["BD"]=H.B+"|"+H.D; H["BCD"]=H.B+"|"+H.CD; H["BL"]=H.B+"|"+H.L; H["BCL"]=H.B+"|"+H.CL
def rat(Dv,col,minn=100):
    g=Dv.groupby(col).agg(gain=("d","mean"),tok=("tok","mean"),n=("d","size"))
    r=(g.gain/g.tok).to_dict(); pooled=float(Dv.d.mean()/Dv.tok.mean())
    # fallback: drop last component
    for c,n in g.n.items():
        if n<minn and "|" in c:
            par=c.rsplit("|",1)[0]; m=Dv[col].str.rsplit("|",n=1).str[0]==par
            r[c]=float(Dv.d[m].mean()/Dv.tok[m].mean())
    return (r,{},pooled)
cols=["C","D","CD","L","CL","B","BC","BD","BCD","BL","BCL","RANDOM"]
res={c:[] for c in cols}; pair={k:[] for k in ["CD-C","D-C","BCD-BC","BD-BC","BC-B","BD-B","BCD-BCL","BL-B"]}
for s in range(10):
    f=H.qcluster.map(lambda x:int(hashlib.sha256(f"ASKP:{s}:{x}".encode()).hexdigest(),16)%2).values
    oks={c:np.zeros(len(H)) for c in cols}
    for k in (0,1):
        tr=H[f!=k]; te=H[f==k].reset_index(drop=True); idx=np.where(f==k)[0]
        for c in cols:
            ok,sk,sv=FA.route_at(te,c,rat(tr,c)); oks[c][idx]=ok
    okR=H["ok_ALWAYS-R"].values
    for c in cols: res[c].append(100*(oks[c]-okR).mean())
    for k in pair:
        a,b=k.split("-"); pair[k].append(100*(oks[a]-oks[b]).mean())
print("cross-fit within held-out (2 folds by qcluster, 10 splits), minus ALWAYS-R at 30% tokens:")
for c in cols: print(f"  {c:7s} mean {np.mean(res[c]):.2f}  range [{min(res[c]):.2f}, {max(res[c]):.2f}]")
for k,v in pair.items(): print(f"  {k:8s} mean {np.mean(v):+.2f}  range [{min(v):+.2f}, {max(v):+.2f}]")
