"""Contrast stopping on two agreeing valid votes with always obtaining four votes."""
from itertools import permutations,product
import json
import numpy as np
import pandas as pd
from analyze import HERE,read,load_model,score_votes,boot,SEEDS
from policy import canonical,parse,state
def diff(a,b,g):
    x=canonical(a);y=canonical(b)
    full=score_votes(x+y,g)
    stop=score_votes(x,g) if state(a)=='agree' else full
    return stop-full
def main():
    for a1,a2,b1,b2 in product([None,0,1],repeat=4):
        assert diff([a1,a2],[b1,b2],1)==-diff([b1,b2],[a1,a2],1)
    pairs=read('pairs.json.gz');results={}
    models=['qwen','llama']+(['nano'] if (HERE/'nano.jsonl').exists() and sum(1 for _ in (HERE/'nano.jsonl').open())==8*len(pairs) else [])
    for m in models:
        raw=load_model(m,pairs);records=[]
        for r in pairs:
            h=r['hashes'][2:];v=[[parse(raw[k,s]['text']) for k in h] for s in SEEDS]
            assert all(diff(v[i],v[j],r['gold'])==-diff(v[j],v[i],r['gold']) for i,j in permutations(range(3),2))
            saved=state(v[0])=='agree';a=canonical(v[0]);b=canonical(v[1]);full=score_votes(a+b,r['gold']);delta=diff(v[0],v[1],r['gold'])
            cost=[[raw[k,s]['n_in']+raw[k,s]['n_out'] for k in h] for s in SEEDS]
            records.append(dict(bench=r['bench'],saved=saved,full=full,stop=full+delta,delta=delta,
                tokens_saved=sum(cost[1])*saved,total_tokens=sum(cost[0]+cost[1]),changed=delta!=0))
        for b,g in pd.DataFrame(records).groupby('bench'):
            results[m+'/'+b]=dict(n=len(g),calls_saved_fraction=float(g.saved.mean()/2),tokens_saved_fraction=float(g.tokens_saved.sum()/g.total_tokens.sum()),
                full=float(g.full.mean()),stop=float(g.stop.mean()),delta=boot(g.delta),changed=int(g.changed.sum()),
                up=int((g.delta>0).sum()),down=int((g.delta<0).sum()),symmetrized_delta=0.)
    (HERE/'stopping.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main()
