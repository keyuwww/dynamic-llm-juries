import sys; sys.path.insert(0,'overturn/sweep/kit'); import kit as K, numpy as np, pandas as pd
T=pd.read_parquet('overturn/freshroute/JC/jcrit_work/T_checkroute_claude.parquet')
ev=lambda S,p:(1-S[p])*S['ok_ALWAYS-R']+S[p]*S['ok_TUNED-GUT']
MB=['bff','financebench','healthbench','helpsteer3','judgebench','legalbench','mtbench','ppe','rewardbench2']
for name,b in [('9 meta-mixed',MB),('8 without bff',[x for x in MB if x!='bff'])]:
    S=T[T.bench.isin(b)]; q=S.qcluster.values
    f=lambda x:[round(100*v,2) for v in K.boot(np.asarray(x,float),q,0,2000)]
    print(name,len(S),'C-MM',f(S['ok_CLAUDE-ROUTE']-ev(S,'p_m')),'C-RAND',f(S['ok_CLAUDE-ROUTE']-ev(S,'p_r')),'C-TOPIC',f(S['ok_CLAUDE-ROUTE']-S['ok_TOPIC']))
S=T[T.bench!='bff']; q=S.qcluster.values; f=lambda x:[round(100*v,2) for v in K.boot(np.asarray(x,float),q,0,2000)]
print('no bff C-RAND',f(S['ok_CLAUDE-ROUTE']-ev(S,'p_r')),'C-ALW',f(S['ok_CLAUDE-ROUTE']-S['ok_ALWAYS-R']))
print(T.groupby('bench').apply(lambda G:(G.tok*G.skip_claude).sum()/G.tok.sum()).round(3))
