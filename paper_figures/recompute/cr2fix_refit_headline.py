# CR2FIX rerun of CR2RR1 refit_headline.py with its own seed (post hoc, $0): does the headline 12.7 / -0.2 / 12.9 interval carry cut-off noise?
# Track R frozen frame() logic, re-implemented; bootstrap A = test question clusters only (threshold fixed, as printed);
# bootstrap B = test clusters AND the 30 cal rows per source x judge x benchmark, threshold refit each draw (K.fit_thr).
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/sweep/kit'); import kit as K
sys.path.insert(0,'/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/freshroute/R/analysis')
import frozen as F
L=F.read_labels()
R=pd.read_parquet('/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/freshroute/R/reads.parquet'); R=R[R.in_primary].copy()
C=R[R.split=='cal'].copy(); T=R[(R.split=='test')&R.r.notna()].copy().reset_index(drop=True)
T=T.merge(L[['uid','label']],on='uid',how='left'); T['label']=T.label.fillna('REASONING'); T['hol']=(T.label=='HOLISTIC').values
T['key']=list(zip(T.source,T.juror,T.bench)); T['okr']=(T.r.astype(int)==T.gold).astype(float)
cells={k:s for k,s in C.groupby(['source','juror','bench'])}
def thrs(cal):
    return {k:K.fit_thr(s.g.values,s.gold.values)[2] for k,s in cal.items()}
def stat(T,th):
    t=np.array([th.get(k,0.0) for k in T.key]); tuned=np.where(np.isfinite(T.g),(T.g.values>t).astype(int),0)
    gain=T.okr.values-(tuned==T.gold.values)
    h=T.hol.values; return 100*gain[~h].mean(),100*gain[h].mean(),100*(gain[~h].mean()-gain[h].mean())
th0=thrs(cells); print('point (should be 12.7, -0.2, 12.9):',['%.2f'%v for v in stat(T,th0)])
rng=np.random.default_rng(5252); cl=T.qcluster.unique(); idx={c:np.where(T.qcluster.values==c)[0] for c in cl}
A=[];B=[]
for b in range(2000):
    pick=np.concatenate([idx[c] for c in rng.choice(cl,len(cl))]); Tb=T.iloc[pick]
    A.append(stat(Tb,th0))
    cb={k:s.iloc[rng.integers(0,len(s),len(s))] for k,s in cells.items()}
    B.append(stat(Tb,thrs(cb)))
A=np.array(A);B=np.array(B)
for nm,M in [('fixed cut-off',A),('cut-off refit',B)]:
    print(nm,' | '.join('%s [%.1f, %.1f]'%(l,*np.percentile(M[:,i],[2.5,97.5])) for i,l in enumerate(['check','hol','diff'])))
