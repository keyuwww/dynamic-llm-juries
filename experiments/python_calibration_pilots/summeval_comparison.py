"""Recompute G-Eval's published metric and test two adaptations on fresh articles."""
import asyncio
from collections import defaultdict
import json
import math
import random
import re
from statistics import mean
from scipy.stats import spearmanr
import codecontests_comparison as py
from engine import Engine

OUT=py.ROOT/'summeval'
OLD=py.pilot.HERE/'results/summeval_coherence'
def save(name,val):(OUT/(name+'.json')).write_text(json.dumps(val,indent=1))
def rho(groups,field):
    result={}
    for doc,rows in groups.items():
        pred=[r[field] for r in rows];gold=[r['scores']['coherence'] for r in rows]
        if None not in pred and len(set(pred))>1 and len(set(gold))>1:
            result[doc]=float(spearmanr(gold,pred).statistic)
    return result
def conf(deltas):
    rng=random.Random(71731);v=list(deltas);boot=sorted(mean(rng.choices(v,k=len(v))) for _ in range(4000))
    return [boot[99],boot[3899]]
async def main():
    OUT.mkdir(exist_ok=True)
    archive=json.loads(open('/private/tmp/geval-py-screen-scores.json').read())
    groups=defaultdict(list)
    for x in archive:
        samples=[re.match(r'^ ?([\d.]+)',r) for r in x['all_responses']]
        x['archive']=mean(float(m[1]) if m else 0 for m in samples)
        groups[x['doc_id']].append(x)
    original=rho(groups,'archive')
    old=json.loads((OLD/'split.json').read_text())
    exposed={x['id'] for v in old.values() for x in v}
    assert all(k in groups for k in exposed)
    seen={' '.join(x['summary'].lower().split()) for v in old.values() for x in v}
    rng=random.Random(71731)
    docs=sorted(set(groups)-exposed);rng.shuffle(docs)
    systems=sorted({r['system_id'] for r in archive})
    systems=sorted(rng.sample(systems,8))
    held={}
    for doc in docs:
        rows=[dict(x) for x in groups[doc] if x['system_id'] in systems]
        texts={' '.join(x['system_output'].lower().split()) for x in rows}
        if seen & texts or len(rows)!=8:continue
        held[doc]=rows;seen.update(texts)
        if len(held)==32:break
    assert len(held)==32
    sel=json.loads((OLD/'selection.json').read_text())
    save('design',dict(ids=list(held),systems=systems,calibrated=sel['rubrics'][sel['winner']],baseline=sel['rubrics'][0],original_rho=mean(original.values()),original_n=len(original)))
    e=Engine(OUT,budget=4);e.sem=asyncio.Semaphore(40);await e.init()
    async def grade(x,k,seed=None):
        prompt=x['prompt'] if k=='geval' else (sel['rubrics'][0 if k=='base' else sel['winner']]+'\nArticle:\n'+x['source']+'\nSummary:\n'+x['system_output'])
        rec=await e.call('9b',[dict(role='system',content='Return only the requested integer score from 1 to 5.'),dict(role='user',content=prompt)],dict(phase=k,doc=x['doc_id'],system=x['system_id']),seed=seed,max_tokens=16)
        raw=rec['response']['outputs'][0]['text'].strip()
        return int(raw) if re.fullmatch('[1-5]',raw) else None
    for k in ('base','auto','geval'):
        for seed in (range(700,705) if k=='geval' else [None]):
            rows=[x for rs in held.values() for x in rs]
            vals=await asyncio.gather(*(grade(x,k,seed) for x in rows))
            for r,val in zip(rows,vals):r.setdefault(k+'_draws',[]).append(val)
        for r in rows:
            valid=[x for x in r[k+'_draws'] if x is not None]
            r[k]=mean(valid) if valid else None
        print('Scored',k,len(rows),flush=True)
    keys=['base','auto','geval','archive'];rhos={k:rho(held,k) for k in keys}
    common=set.intersection(*(set(x) for x in rhos.values()))
    summary=dict(archive_full_rho=mean(original.values()),archive_full_n=len(original),common_n=len(common),
        common_rho={k:mean(v[i] for i in common) for k,v in rhos.items()},
        ci_diff_vs_base={k:conf([rhos[k][i]-rhos['base'][i] for i in sorted(common)]) for k in keys[1:]},
        individually_defined_docs={k:len(v) for k,v in rhos.items()},cost=e.spent,calls=e.calls)
    save('scores',{doc:[{k:x[k] for k in ['system_id','scores',*keys]} for x in xs] for doc,xs in held.items()})
    save('summary',summary);print(summary,flush=True)
if __name__=='__main__':asyncio.run(main())
