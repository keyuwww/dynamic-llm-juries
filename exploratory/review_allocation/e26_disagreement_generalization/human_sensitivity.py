"""Exploratory reference sensitivity, added after Llama results; no new model calls."""
import collections,gzip,hashlib,json
import numpy as np
from score import HERE,MODELS,SEEDS,load,raw_cache,records,simulate,cell

def main():
    pairs=[p for p in load(HERE/'pairs.json.gz') if p['bench']=='helpsteer']
    source=collections.defaultdict(list)
    for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
        r=json.loads(line);source[hashlib.sha256((r['prompt']+'|'+r['response_1']).encode()).hexdigest()].append(r)
    supports=[];counts=collections.Counter()
    for p in pairs:
        matches=[]
        for r in source[p['source_id']]:
            win,lose=(r['response_2'],r['response_1']) if r['preference_strength']>0 else (r['response_1'],r['response_2'])
            if win!=p['winner'] or lose!=p['loser']:continue
            raters=r['all_preferences_unprocessed'];assert raters
            support=float(np.mean([(.5+.5*np.sign(v['strength'])*np.sign(r['preference_strength'])) for v in raters]))
            matches.append(support);counts[len(raters)]+=1
        assert len(matches)==1
        supports.append(matches[0])
    support=np.array(supports);result=dict(status='exploratory; not a primary test',n=len(pairs),unanimous=int((support==1).sum()),mean_support=float(support.mean()),rater_counts=dict(counts),cells={})
    for m in MODELS:
        x,_,_=records(pairs,raw_cache(HERE,m),SEEDS);weighted=x.copy();scale=2*support-1
        for offset in [0,3]:
            weighted[:,offset+1]=.5*x[:,offset]+scale*(x[:,offset+1]-.5*x[:,offset])
            weighted[:,offset+2]=scale*x[:,offset+2]
        for name,xx in [('individual_raters',weighted),('unanimous',x[support==1])]:
            pt,bs=simulate(xx[:,None,:]);result['cells'][m+'/'+name]=cell(pt[0],bs[:,0],xx)
    (HERE/'human-reference-sensitivity.json').write_text(json.dumps(result,indent=2,allow_nan=False));print('Saved human-reference sensitivity, unanimous n=',result['unanimous'])
if __name__=='__main__':main()
