# CR3FIX (Nov 30, 2026): copied byte for byte from review/audit_work/cr3rr1/fresh_subset.py (CR3RR1), post hoc, $0. Output: recompute/cr3fix_fresh_subset.txt.
# CR3RR1 (post hoc, $0): on the six new benchmarks, (1) split inside bench x subset, (2) split from the subset-majority label,
# (3) oss20 vs oss120 split on the same items. Reuses CR2FIX's frame (Track R frozen gut, fixed cut-offs, question-cluster bootstrap).
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/sweep/kit'); import kit as K
sys.path.insert(0,'/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/freshroute/R/analysis')
import frozen as F
L=F.read_labels()
R=pd.read_parquet('/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/freshroute/R/reads.parquet'); R=R[R.in_primary].copy()
C=R[R.split=='cal'].copy(); T=R[(R.split=='test')&R.r.notna()].copy().reset_index(drop=True)
T=T.merge(L[['uid','label']],on='uid',how='left'); T['label']=T.label.fillna('REASONING'); T['hol']=(T.label=='HOLISTIC').values
T['key']=list(zip(T.source,T.juror,T.bench)); T['okr']=(T.r.astype(int)==T.gold).astype(float)
th={k:K.fit_thr(s.g.values,s.gold.values)[2] for k,s in C.groupby(['source','juror','bench'])}
t=np.array([th.get(k,0.0) for k in T.key]); tuned=np.where(np.isfinite(T.g),(T.g.values>t).astype(int),0)
T['gain']=T.okr.values-(tuned==T.gold.values)
T['sub']=T.bench+':'+T.subset.astype(str)
def split(D,col='hol'):
    h=D[col].values; return 100*(D.gain[~h].mean()-D.gain[h].mean())
print('point split', round(split(T),2))
# subset composition
g=T.groupby('sub').agg(n=('gain','size'),hol=('hol','mean')).sort_values('n',ascending=False); print(g.to_string())
# (1) within-subset: weight each mixed subset by n, diff of class means
def within(D,minc=10):
    out=[];w=[]
    for s,d in D.groupby('sub'):
        nh=d.hol.sum(); nc=(~d.hol).sum()
        if nh>=minc and nc>=minc: out.append(100*(d.gain[~d.hol].mean()-d.gain[d.hol].mean())); w.append(len(d))
    return (np.average(out,weights=w) if out else np.nan), len(out), sum(w)
# (2) subset-majority label
maj=T.groupby('sub').hol.mean()>0.5; T['hol_sub']=T['sub'].map(maj).values
def majsplit(D): return split(D,'hol_sub')
# (3) per judge on 4 shared sets
S4=T[T.juror.isin(['oss20','oss120'])]
def jd(D):
    a=D[D.juror=='oss20'];b=D[D.juror=='oss120']; return split(a)-split(b)
rng=np.random.default_rng(7373); cl=T.qcluster.unique(); idx={c:np.where(T.qcluster.values==c)[0] for c in cl}
res={'within10':[],'within20':[],'maj':[],'lab':[],'jd':[]}
for b in range(2000):
    Tb=T.iloc[np.concatenate([idx[c] for c in rng.choice(cl,len(cl))])]
    res['within10'].append(within(Tb,10)[0]); res['within20'].append(within(Tb,20)[0])
    res['maj'].append(majsplit(Tb)); res['lab'].append(split(Tb))
    S=Tb[Tb.juror.isin(['oss20','oss120'])]; res['jd'].append(jd(S))
pt={'within10':within(T,10),'within20':within(T,20),'maj':majsplit(T),'lab':split(T),'jd':jd(S4)}
for k,v in res.items():
    v=np.array(v); v=v[np.isfinite(v)]
    print(k, pt[k], '[%.1f, %.1f]'%tuple(np.percentile(v,[2.5,97.5])), 'n_draws',len(v))
print('oss20 split', round(split(S4[S4.juror=="oss20"]),2),'oss120',round(split(S4[S4.juror=="oss120"]),2))
