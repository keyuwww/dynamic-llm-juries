"""Does a first-round split predict errors and the value of review on independent draws?"""
import itertools,json
import numpy as np
import pandas as pd
from analyze import HERE,read,load_model,score_votes,SEEDS
from policy import parse,canonical,state
def contrasts(rows,col):
    # Keep all six seed assignments together whenever a question is resampled.
    gs=[]
    for s in ['split','agree']:
        g=rows[rows.state==s].groupby('id')[col].agg(['sum','count'])
        gs.append(g.reindex(sorted(rows.id.unique()),fill_value=0))
    rng=np.random.default_rng(2108);n=len(gs[0]);sims=[]
    mu=[g['sum'].sum()/g['count'].sum() for g in gs]
    for _ in range(40):
        ix=rng.integers(n,size=(250,n))
        a,b=[g['sum'].to_numpy()[ix].sum(1)/g['count'].to_numpy()[ix].sum(1) for g in gs]
        sims.extend(a-b)
    return dict(split=mu[0],agree=mu[1],mean=mu[0]-mu[1],ci=np.quantile(sims,[.025,.975]).tolist())
def independent_risk(pairs, cache):
    records=[]
    for r in pairs:
        votes=[[parse(cache[h,s]['text']) for h in r['hashes'][2:]] for s in SEEDS]
        for i,j,k in itertools.permutations(range(3)):
            signal=state(votes[i]);base=score_votes(canonical(votes[j]),r['gold'])
            updated=score_votes(canonical(votes[j])+canonical(votes[k]),r['gold'])
            records.append(dict(bench=r['bench'],id=r['id'],state='split' if signal.startswith('split') else signal,risk=1-base,value=updated-base))
    return {b:dict(risk=contrasts(g,'risk'),value=contrasts(g,'value')) for b,g in pd.DataFrame(records).groupby('bench')}
def main():
    p=read('pairs.json.gz');out={}
    models=['qwen','llama']+(['nano'] if (HERE/'nano-results.json').exists() else [])
    for m in models:
        for b,values in independent_risk(p,load_model(m,p)).items():
            out[m+'/'+b]=values
    (HERE/'risk.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
