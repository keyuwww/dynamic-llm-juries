# CR1FIX: copy of review/audit_work/cr1rr2/fixbreak_fresh.py (CR1RR2, post hoc, $0), rerun to back App B's 'fix rates differ by 1.7 [-2.8, 6.1]'.
# CR1RR2 post hoc: fix and break rates by class on robustrun's fresh pairs (X2 open judges, X4 frontier).
# Reads AUD's own-code frames (overturn/robustrun/audit_work/*.parquet). Saved data only, $0.
import pandas as pd, numpy as np
A='/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn/robustrun/audit_work/'
x2=pd.read_parquet(A+'x2_mine.parquet')
x2=x2[x2.role=='test'].copy()  # frozen test rows (matches report accuracies)
print('X2 test rows',len(x2), x2.groupby(['source','klass']).size().to_dict())
def fb(d,gcol,rcol='ok_r'):
    g=d[gcol].astype(float); r=d[rcol].astype(float)
    wrong=g<0.5 if gcol!='ok_t' else None
    if gcol=='ok_t':  # bagged gut: expected rates weighting by P(gut right)
        fix=((1-g)*r).sum()/(1-g).sum(); brk=(g*(1-r)).sum()/g.sum(); err=(1-g).mean()
    else:
        fix=r[g==0].mean(); brk=(1-r[g==1]).mean(); err=(g==0).mean()
    return f"n {len(d):4d} gut err {100*err:5.1f}%  fix {100*fix:5.1f}%  break {100*brk:5.1f}%  net {100*(r.mean()-g.mean()):+5.1f}"
for gcol in ['ok_t','ok_raw']:
    print('\nX2 gut =',gcol)
    for (s,k),d in x2.groupby(['source','klass']): print(f"  {s:3s} {k:5s}", fb(d,gcol))
x4=pd.read_parquet(A+'x4_mine.parquet'); x4['judge']=x4.rsn_model.str.slice(0,14)
print('\nX4 judges',x4.judge.value_counts().to_dict())
for (j,s,k),d in x4.groupby(['judge','source','klass']): print(f"  {j:14s} {s:3s} {k:5s}", fb(d,'ok_g'))
for (j,k),d in x4.groupby(['judge','klass']): print(f"  {j:14s} all {k:5s}", fb(d,'ok_g'))
# bootstrap the within-SE fix-rate gap (bagged gut), clustering on question
rng=np.random.default_rng(11); se=x2[x2.source=='se']; qs=se.qcluster.unique(); grp={q:g for q,g in se.groupby('qcluster')}
def rates(d):
    g=d.ok_t.values; r=d.ok_r.values; k=d.klass.values; out=[]
    for c in ['CHECK','HOL']:
        m=k==c; out+= [((1-g[m])*r[m]).sum()/(1-g[m]).sum(), (g[m]*(1-r[m])).sum()/g[m].sum()]
    return np.array(out)
pt=rates(se); B=[]
for b in range(1000):
    s=rng.choice(qs,len(qs)); B.append(rates(pd.concat([grp[q] for q in s])))
B=np.array(B); lo,hi=np.percentile(B[:,0]-B[:,2],[2.5,97.5]); lo2,hi2=np.percentile(B[:,1]-B[:,3],[2.5,97.5])
print(f"\nWithin SE, bagged gut: fix gap CHECK-HOL {100*(pt[0]-pt[2]):+.1f} [{100*lo:.1f}, {100*hi:.1f}], break gap {100*(pt[1]-pt[3]):+.1f} [{100*lo2:.1f}, {100*hi2:.1f}] (B=1000, question clusters)")
