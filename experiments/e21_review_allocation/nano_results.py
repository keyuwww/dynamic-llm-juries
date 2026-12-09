"""Third-family replication and an independent reconstruction of the missing E20 control."""
import csv,gzip,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from analyze import HERE,BUDGETS,SEEDS,load_model,read,make_rows,summarize,boot,selected
from policy import parse,canonical,decision
def legacy(rep):
    old=HERE.parent/'e20_review_transfer'
    pairs={r['id']:r for r in json.loads(gzip.decompress((old/'pairs.json.gz').read_bytes()))}
    df=pd.read_csv(old/'pair-results.csv')
    df=df[(df.model=='nemotron3-nano-30b')&(df['mode']=='fresh')]
    results={}
    for b,g in df.groupby('bench'):
        n=len(g);k=int(g.unresolved.sum())
        order=sorted(range(n),key=lambda j:(not g.iloc[j].conflict,hashlib.sha256(('E20-v1|equal-budget|'+g.iloc[j].id).encode()).hexdigest()))
        keep=set(order[:k]);acc=g.direct.to_numpy().copy()
        for j,row in enumerate(g.itertuples()):
            if j not in keep:continue
            ab,ba=[None if pd.isna(v) else int(v) for v in [row.ab,row.ba]]
            votes=canonical([ab,ba])+canonical([rep[h] for h in pairs[row.id]['hashes'][2:]])
            s=decision(votes)
            acc[j]=(s if row.gold else 1-s) if votes else 0
        group=g.assign(delta=acc-g.hybrid).groupby('group').delta.agg(['sum','count'])
        rng=np.random.default_rng(20201116);sim=[]
        for _ in range(40):
            ix=rng.integers(len(group),size=(250,len(group)))
            sim.extend(group['sum'].to_numpy()[ix].sum(axis=1)/group['count'].to_numpy()[ix].sum(axis=1))
        results[b]=dict(n=n,reviewed=k,repeated=float(acc.mean()),selective=float(g.hybrid.mean()),
            repeated_minus_selective=dict(mean=float((acc-g.hybrid).mean()),ci=np.quantile(sim,[.025,.975]).tolist()))
    return results
def main():
    pairs=read('pairs.json.gz');raw={m:load_model(m,pairs) for m in ('qwen','nano')}
    strength=json.loads((HERE/'strength.json').read_text());result={};curves=[]
    for rot in range(3):
        g=make_rows(pairs,raw,'nano',False,rot,strength)
        for b,sub in g.groupby('bench'):
            result[b+'/'+str(rot)]=summarize(sub,detail=True)
            if rot==0:
                curves.extend(dict(model='nano',bench=b,budget=f,**summarize(sub,f)) for f in BUDGETS)
    p=HERE/'nano-e20-repeat.jsonl'
    if p.exists():
        reps={r['h']:parse(r['text']) for r in map(json.loads,p.read_text().splitlines())}
        if len(reps)==1628:result['E20']=legacy(reps)
    (HERE/'nano-results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    pd.DataFrame(curves).to_csv(HERE/'nano-budget-curves.csv',index=False)
if __name__=='__main__':main()
