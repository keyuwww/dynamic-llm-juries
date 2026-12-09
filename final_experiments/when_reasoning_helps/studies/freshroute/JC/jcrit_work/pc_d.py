import sys; sys.argv=['x']
sys.path.insert(0,'overturn/freshroute/R/analysis')
import frozen as F, numpy as np, pandas as pd
K=F.K
L=F.read_labels(); T=F.frame(L)
S=T[T.bench.isin(['felm','rmbench'])].copy(); print(len(S))
out=[]
for c,G in S.groupby('rcell'):
    tok=G.tok; sx=(tok*G.skip_claude).sum()/tok.sum(); sm=(tok*G.skip_meta).sum()/tok.sum()
    if sm==0: p=np.full(len(G),sx)
    elif sx<=sm: p=G.skip_meta*sx/sm
    else: p=np.where(G.skip_meta==1,1.0,(sx-sm)/(1-sm))
    out.append(pd.Series(np.asarray(p,float),index=G.index))
S['p_mm']=pd.concat(out)
S['ok_MM']=(1-S.p_mm)*S['ok_ALWAYS-R']+S.p_mm*S['ok_TUNED-GUT']
q=S.qcluster.values
f=lambda x:[round(100*v,2) for v in K.boot(x,q,0,2000)]
print('CLAUDE-MM',f((S['ok_CLAUDE-ROUTE']-S.ok_MM).values))
print('CLAUDE-META',f((S['ok_CLAUDE-ROUTE']-S['ok_METADATA']).values))
print('CLAUDE-RANDOM',f((S['ok_CLAUDE-ROUTE']-S['ok_RANDOM']).values))
print('META-RANDOM@CLAUDE',f((S['ok_METADATA']-S['ok_RANDOM']).values))
print('META tok share',(S.tok*S.skip_meta).sum()/S.tok.sum(),'claude',(S.tok*S.skip_claude).sum()/S.tok.sum())
print('rows differing claude vs meta', (S.skip_claude!=S.skip_meta).mean())
print(pd.crosstab(S.meta_class,S.label))
