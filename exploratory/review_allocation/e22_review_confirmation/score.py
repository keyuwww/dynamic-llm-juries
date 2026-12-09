"""Score the E22 confirmation, with a whole-question bootstrap over six role assignments."""
import gzip
import itertools
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from analyze import boot, score_votes, selected
from policy import canonical, key, parse, state, test
SEEDS=(2201,2202,2203)
def estimate(questions):
    # One row per question; columns are split count and sums, then agreement count and sums.
    x=np.stack(questions)
    def rates(total):
        return total[...,1:3]/total[...,:1],total[...,4:]/total[...,3:4]
    totals=x.sum(axis=0);a,b=rates(totals)
    rng=np.random.default_rng(2206);draws=[]
    for _ in range(100):
        ix=rng.integers(len(x),size=(100,len(x)))
        splits,agreements=rates(x[ix].sum(axis=1));draws.extend(splits-agreements)
    quants=np.quantile(draws,[.025,.05,.95,.975],axis=0)
    out={}
    for j,metric in enumerate(['risk','value']):
        out[metric]=dict(split=float(a[j]),agree=float(b[j]),mean=float(a[j]-b[j]),
            ci=quants[[0,3],j].tolist(),ci90=quants[[1,2],j].tolist())
    out['risk_pass']=out['risk']['ci90'][0]>.02
    out['equivalence_pass']=out['value']['ci90'][0]>-.02 and out['value']['ci90'][1]<.02
    out.update(n=len(x),split_roles=int(totals[0]),agree_roles=int(totals[3]))
    return out

def run(name,pairs):
    raw={(r['h'],r['seed']):r for r in map(json.loads,(HERE/(name+'.jsonl')).open())}
    expected={(h,s) for p in pairs for h in p['hashes'] for s in SEEDS}
    assert raw.keys()==expected and len(raw)==6*len(pairs)
    arrays=[];complete=[];forward=[]
    for p in pairs:
        votes=[[parse(raw[h,seed]['text']) for h in p['hashes']] for seed in SEEDS]
        usable=all(None not in pair for pair in votes)
        totals=np.zeros(6)
        for i,j,k in itertools.permutations(range(3)):
            signal=state(votes[i])
            if signal=='missing':continue
            column=3 if signal=='agree' else 0
            base=score_votes(canonical(votes[j]),p['gold'])
            reviewed=score_votes(canonical(votes[j])+canonical(votes[k]),p['gold'])
            totals[column:column+3]+=[1,1-base,reviewed-base]
        arrays.append(totals)
        if usable:complete.append(totals)
        base=score_votes(canonical(votes[0]),p['gold'])
        four=score_votes(canonical(votes[0])+canonical(votes[1]),p['gold'])
        signal=state(votes[0]);stop=base if signal=='agree' else four
        forward.append(dict(id=p['id'],tie=key(p['id']),state=signal,base=base,four=four,stop=stop))
    g=pd.DataFrame(forward);mask,_=selected(g,.25)
    result=dict(all=estimate(arrays),complete=estimate(complete),missing_votes=sum(parse(r['text']) is None for r in raw.values()),
        quarter_vs_random=boot((mask-mask.mean())*(g.four-g.base)),stop_vs_four=boot(g.stop-g.four),
        calls_saved=float((g.state=='agree').mean()/2),raw_count=len(raw))
    return result

def main():
    test()
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    result={m:run(m,pairs) for m in ('qwen','llama')}
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for m,c in result.items():print(m,c['all'])
if __name__=='__main__':main()
