"""One rubric addition from one verified sorting incident. Freeze groups before inference."""
import asyncio
from collections import Counter
import fcntl
import json
import random
import sqlite3
import zlib

from rewardbench_transfer import OUT as PRIOR, SOURCE, HERE, old, Engine, grade

OUT = HERE/'results/ordering_repair'
# Ordered results (including derived collections), rearrangement, or explicitly
# choosing a tied input by position or secondary key. Exclude order predicates,
# path search, scalar rounding, and incidental sorting in an implementation.
ORDER = {3704,3706,3711,3712,3717,3725,3726,3729,3750,3760,3762,3766,3778,3779,
         3780,3796,3797,3808,3812,3815,3837,3841,3845,3850,3855}
SEED=3808

async def experiment():
    design=old.read(PRIOR/'design.json')
    cases=old.read(PRIOR/'ordering_repair_subset.json')['cases']
    all_ids={int(q) for q in design['tasks']}
    primary={r['source_id'] for r in cases}-{SEED}
    assert primary < ORDER <= all_ids and len(all_ids)==163
    controls=random.Random(20261116).sample(sorted(all_ids-ORDER),8)
    protocol=dict(category='Return an explicitly ordered or rearranged collection, or select a tied input by an explicit priority. Exclude predicates, scalar rounding, path search and incidental sorting.', ordering_ids=sorted(ORDER), outside_ids=sorted(all_ids-ORDER),
                  seed=SEED, diagnostic_ids=sorted(primary),other_control_ids=controls)
    old.dump(OUT/'design.json',protocol)
    m=old.read(SOURCE)
    ids=(ORDER-{SEED})|set(controls)
    test=[dict(x,branch=int(x['key'].split('/')[1]) in ORDER) for x in m['items'] if x['category']=='code' and int(x['key'].split('/')[1]) in ids]
    assert len(test)==2*len(ids)
    assert all(Counter(x['gold'] for x in test if int(x['key'].split('/')[1])==q)=={0:1,1:1} for q in ids)
    key=f'rb/{SEED}/1'
    with sqlite3.connect(f'file:{PRIOR}/cache.sqlite?mode=ro',uri=True) as db:
        for req,rec in db.execute('select r.payload,c.payload from requests r join calls c using(hash)'):
            req=json.loads(zlib.decompress(req))
            if req['meta']==dict(phase='published',item=key):break
        else:raise ValueError('Missing verified seed judgment')
    text=json.loads(zlib.decompress(rec))['response']['outputs'][0]['text']
    example=next(x for x in cases if x['source_id']==SEED)
    baseline=design['rubrics']['published']
    engine=Engine(OUT,budget=1)
    await engine.init()
    messages=[dict(role='system',content='Write one brief general instruction to add to a Python correctness judging rubric, using the verified incident. Output just the instruction, without a heading, example, function name, concrete input, or verdict. Address the demonstrated reasoning error and how to detect genuine defects.'),
              dict(role='user',content=json.dumps(dict(rubric=baseline,question_and_code=req['config']['messages'][-1]['content'],incorrect_judgment=text,verified=example['reason'],input=example['args'],expected_output=example['expected'])))]
    rec=await engine.call('optimizer',messages,dict(phase='edit'),seed=20261116,max_tokens=4096)
    answer=rec['response']['outputs'][0]
    edit=answer['text'].strip()
    assert answer['clean'] and edit and 'sort_array' not in edit and '[[Incorrect]]' not in edit
    rubric=edit+'\n\n'+baseline
    old.dump(OUT/'frozen.json',dict(edit=edit,criteria=rubric))
    rows=await grade(engine,m,old,rubric,test,'ordering_edit')
    old.dump(OUT/'verdicts.json',rows)
    base={r['key']:r for r in old.read(PRIOR/'published.json')}
    out={}
    for name,group in [('diagnostic',primary),('ordering',ORDER-{SEED}),('remaining_ordering',ORDER-{SEED}-primary),('outside_controls',set(controls))]:
        z=[(base[r['key']],r) for r in rows if int(r['key'].split('/')[1]) in group]
        out[name]=dict(functions=len(group),programs=len(z),original=sum(a['correct'] for a,b in z),edited=sum(b['correct'] for a,b in z),
                       fixes=[b['key'] for a,b in z if b['correct'] and not a['correct']],
                       losses=[b['key'] for a,b in z if a['correct'] and not b['correct']],
                       invalid=sum(not b['valid'] for a,b in z))
    old.dump(OUT/'summary.json',dict(results=out,cost=engine.spent))
    print(out,flush=True)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(experiment())
