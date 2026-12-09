import sys; sys.path.insert(0,'overturn/sweep/kit'); import kit as K, numpy as np, pandas as pd
T=pd.read_parquet('overturn/freshroute/JC/jcrit_work/T_checkroute_claude.parquet'); q=T.qcluster.values
f=lambda x:[round(100*v,2) for v in K.boot(np.asarray(x,float),q,0,2000)]
o=T.sort_values(['q_chars','uid']); cs=o.tok.cumsum()/o.tok.sum()
for s in [.1,.2,.3]:
    sel=pd.Series((cs.shift(fill_value=0)<s).values,index=o.index).reindex(T.index).astype(float)
    acc=(1-sel)*T['ok_ALWAYS-R']+sel*T['ok_TUNED-GUT']
    print('LEN pooled',s,f(acc-T['ok_ALWAYS-R']))
# Claude HOL+MIXED to gut
m=(T.label!='REASONING').astype(float); print('HOL+MIX tok',(T.tok*m).sum()/T.tok.sum(), f((1-m)*T['ok_ALWAYS-R']+m*T['ok_TUNED-GUT']-T['ok_ALWAYS-R']))
print('fmt', T.groupby('format').skip_claude.mean())
