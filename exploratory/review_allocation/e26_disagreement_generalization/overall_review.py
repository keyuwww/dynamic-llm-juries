"""Exploratory post-outcome clarification: which model benefits from reviewing every item?"""
import hashlib,itertools,json
import numpy as np
from score import HERE,MODELS,B,load,interval

def main():
    d=load(HERE/'item-results.json.gz');ids={m:[p['id'] for p in d[m]] for m in MODELS}
    assert ids['qwen']==ids['llama']==ids['nano']
    out=dict(status='Exploratory analysis added after primary outcomes; distinguishes overall review gain from disagreement-based targeting',cells={},interactions={},complete_interactions={})
    for bench in sorted({p['bench'] for p in d['qwen']}):
        ix=[i for i,p in enumerate(d['qwen']) if p['bench']==bench]
        x=np.array([[d[m][i]['review']-d[m][i]['base'] for m in MODELS] for i in ix])
        complete=np.array([all(d[m][i]['valid'] for m in MODELS) for i in ix])
        for variant,xx in [('all',x),('complete',x[complete])]:
            rng=np.random.default_rng(int(hashlib.sha256(('E26-overall|'+bench+'|'+variant).encode()).hexdigest()[:8],16))
            sims=np.concatenate([xx[rng.integers(len(xx),size=(100,len(xx)))].mean(axis=1) for _ in range(B//100)])
            mean=xx.mean(axis=0)
            if variant=='all':
                for j,m in enumerate(MODELS):out['cells'][m+'/'+bench]=dict(n=len(xx),**interval(sims[:,j],mean[j]))
            for a,b in itertools.combinations(range(3),2):
                out['interactions' if variant=='all' else 'complete_interactions'][bench+'/'+MODELS[a]+'−'+MODELS[b]]=dict(n=len(xx),**interval(sims[:,a]-sims[:,b],mean[a]-mean[b]))
    (HERE/'overall-review.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    for k,v in out['cells'].items():print(k,round(100*v['mean'],2),[round(100*x,2) for x in v['ci95']])
    for k,v in out['interactions'].items():
        if v['ci_adjusted'][0]>0 or v['ci_adjusted'][1]<0:print('ADJUSTED',k,round(100*v['mean'],2),[round(100*x,2) for x in v['ci95']],[round(100*x,2) for x in v['ci_adjusted']])
if __name__=='__main__':main()
