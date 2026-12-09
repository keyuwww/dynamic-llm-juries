"""Single-incident replication of ordering_repair with two frozen category inventories."""
import asyncio
from collections import Counter
import fcntl
import json
import random
import re
import sqlite3
import zlib

from rewardbench_transfer import OUT as PRIOR, SOURCE, HERE, old, Engine, grade

OUT = HERE/'results/two_category_repair'
ARMS = {
    'prime': dict(rule='Task explicitly requires primality or prime factors, including primality of a derived number. Exclude general divisors and factorials.',
                  ids=[3717,3723,3731,3751,3767,3770,3774,3786,3788,3819,3835,3842], seed=3717,
                  name='factorize', witness='For 49 the trial divisor 7 is reached, 7 is appended and the remaining 7 is appended after the loop. A residual greater than one after exhausting divisors up to its square root is prime. The extra trial allowed by the bound does not skip a factor.'),
    'transform': dict(rule='Task explicitly requires a cyclic shift or rotation, or converting letters by case or an alphabet shift; include recognition via rotation. Exclude plain reversals and incidental case normalization.',
                      ids=[3719,3730,3742,3757,3781,3785,3801,3846,3853],seed=3730,name='decode_cyclic',
                      witness='On a full triple abc the left rotations are abc -> bca -> cab -> abc. Two left rotations invert one left rotation. The supplied helper preserves trailing groups shorter than three.')
}

def cached(db):
    records={}
    for rq,res in db.execute('select r.payload,c.payload from requests r join calls c using(hash)'):
        req=json.loads(zlib.decompress(rq)); meta=req['meta']
        if 'item' in meta:
            records[meta['phase'],meta['item']]=(req,json.loads(zlib.decompress(res))['response']['outputs'][0]['text'])
    return records

def scored(r,records,phase):
    if r['valid']:return r['pred']
    entry=records.get((phase+'_fallback',r['key'])) or records[phase,r['key']]
    text=entry[1]
    match=re.search(r'`\[\[(Correct|Incorrect)\]\]`\s*$',text,re.I)
    if match and len(re.findall(r'\[\[(Correct|Incorrect)\]\]',text,re.I))==1:
        return int(match[1].lower()=='correct')
    return None

async def main():
    design=old.read(PRIOR/'design.json')
    ids=set(map(int,design['tasks']))
    m=old.read(SOURCE)
    common_controls=random.Random(20261117).sample(sorted(ids-set(ARMS['prime']['ids'])-set(ARMS['transform']['ids'])),8)
    protocol=dict(arms=ARMS,shared_controls=common_controls,scoring='Strict and single Markdown-wrapped terminal marker; identical rule for baseline and edit.')
    if (OUT/'design.json').exists():assert old.read(OUT/'design.json')==protocol
    else:old.dump(OUT/'design.json',protocol)
    engine=Engine(OUT,budget=1)
    await engine.init()
    baseline=design['rubrics']['published']
    base={r['key']:r for r in old.read(PRIOR/'published.json')}
    with sqlite3.connect(f'file:{PRIOR}/cache.sqlite?mode=ro',uri=True) as db:
        original=cached(db)
    outcome={}
    for name,a in ARMS.items():
        key=f"rb/{a['seed']}/1"
        req,rationale=original['published',key]
        assert base[key]['pred']==0 and base[key]['gold']==1
        messages=[dict(role='system',content='Write one brief general instruction to add to a Python correctness judging rubric, using the verified incident. Output just the instruction, without a heading, example, function name, concrete input, or verdict. Address the demonstrated reasoning error and how to detect genuine defects.'),
                  dict(role='user',content=json.dumps(dict(rubric=baseline,question_and_code=req['config']['messages'][-1]['content'],incorrect_judgment=rationale,verified=a['witness'])))]
        rec=await engine.call('optimizer',messages,dict(phase=name+'_edit'),seed=20261116,max_tokens=4096)
        answer=rec['response']['outputs'][0];edit=answer['text'].strip()
        assert answer['clean'] and edit and not re.search(r'\[\[(Correct|Incorrect)\]\]',edit,re.I)
        rubric=edit+'\n\n'+baseline
        old.dump(OUT/(name+'_frozen.json'),dict(edit=edit,criteria=rubric))
        group=set(a['ids'])-{a['seed']}
        test=[dict(x,branch=False) for x in m['items'] if x['category']=='code' and int(x['key'].split('/')[1]) in group|set(common_controls)]
        assert len(test)==2*(len(group)+8) and a['seed'] not in common_controls
        rows=await grade(engine,m,old,rubric,test,name)
        raw=cached(engine.saved.db)
        for r in rows:
            k=r['key'];r['baseline_pred']=scored(base[k],original,'published');r['edited_pred']=scored(r,raw,name)
        old.dump(OUT/(name+'_verdicts.json'),rows)
        outcome[name]={}
        for label,subset in [('category',group),('outside',set(common_controls))]:
            z=[r for r in rows if int(r['key'].split('/')[1]) in subset]
            assert Counter(r['gold'] for r in z)=={0:len(subset),1:len(subset)}
            outcome[name][label]=dict(n=len(z),baseline=sum(r['baseline_pred']==r['gold'] for r in z),edited=sum(r['edited_pred']==r['gold'] for r in z),strict_baseline=sum(base[r['key']]['correct'] for r in z),strict_edited=sum(r['correct'] for r in z),fixes=[r['key'] for r in z if r['baseline_pred']!=r['gold']==r['edited_pred']],losses=[r['key'] for r in z if r['baseline_pred']==r['gold']!=r['edited_pred']])
        print(name,outcome[name],flush=True)
    old.dump(OUT/'summary.json',dict(results=outcome,cost=engine.spent))
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(main())
