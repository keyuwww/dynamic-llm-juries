import sys; sys.argv=['x']
sys.path.insert(0,'overturn/checkroute/analysis')
import frozen as F, numpy as np, pandas as pd
K=F.K
L=F.read_labels(); T=F.frame(L)
it=pd.read_parquet('overturn/checkroute/data/items_all.parquet').drop_duplicates('uid')
T=T.merge(it[['uid','q_chars']],on='uid',how='left')
T['tok']=T.rsn_tokens.fillna(0).astype(float)
T['rcell']=T.source+'|'+T.juror+'|'+T.bench
def match(T,sx_col):
    pr,pm,pl=[],[],[]
    for c,G in T.groupby('rcell'):
        tok=G.tok; tt=tok.sum() or 1; sx=(tok*G[sx_col]).sum()/tt; sm=(tok*G.skip_topic).sum()/tt
        pr.append(pd.Series(sx,index=G.index))
        if sm==0: p=np.full(len(G),sx)
        elif sx<=sm: p=G.skip_topic.values*sx/sm
        else: p=np.where(G.skip_topic==1,1.0,(sx-sm)/(1-sm))
        pm.append(pd.Series(np.asarray(p,float),index=G.index))
        o=G.sort_values(['q_chars','uid']); cs=o.tok.cumsum()/tt
        sel=(cs.shift(fill_value=0)<sx-1e-12)&(sx>0)
        pl.append(sel.astype(float).reindex(G.index))
    return pd.concat(pr),pd.concat(pm),pd.concat(pl)
T['p_r'],T['p_m'],T['p_l']=match(T,'skip_claude')
ev=lambda p:(1-p)*T['ok_ALWAYS-R']+p*T['ok_TUNED-GUT']
q=T.qcluster.values
f=lambda x:[round(100*v,2) for v in K.boot(np.asarray(x,float),q,0,2000)]
C=T['ok_CLAUDE-ROUTE']
print('n',len(T),'claude tok',(T.tok*T.skip_claude).sum()/T.tok.sum(),'topic tok',(T.tok*T.skip_topic).sum()/T.tok.sum(),'len tok',(T.tok*T.p_l).sum()/T.tok.sum())
print('CLAUDE-ALWAYS',f(C-T['ok_ALWAYS-R']))
print('CLAUDE-RANDOM',f(C-ev(T.p_r)))
print('CLAUDE-METAMATCHED',f(C-ev(T.p_m)))
print('CLAUDE-TOPIC',f(C-T['ok_TOPIC']))
print('CLAUDE-LENGTH',f(C-ev(T.p_l)))
print('LENGTH-RANDOM',f(ev(T.p_l)-ev(T.p_r)))
print('LENGTH-ALWAYS',f(ev(T.p_l)-T['ok_ALWAYS-R']))
print('METAMATCHED-RANDOM',f(ev(T.p_m)-ev(T.p_r)))
T.to_parquet('overturn/freshroute/JC/jcrit_work/T_checkroute_claude.parquet')
