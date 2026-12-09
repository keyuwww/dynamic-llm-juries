"""Matched four-proposal AutoCalibrate transfer vs first-round guided evolution."""
import argparse
import asyncio
from collections import defaultdict
import fcntl
import json
from pathlib import Path
import random
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'judge_initialization_evolution'))
sys.path.insert(0,str(HERE.parent/'judge_evolution_published'))
import run_rewardbench_fit as fit
import single_answer_search as s
from engine import Engine
from leakage_guard import normalize

OUT=HERE/'results/matched_calibration_v1'
SOURCE=fit.OUT
BENCHES=('bff','rewardbench_reasoning')
read=lambda p:json.loads(p.read_text())

def strata_sample(pool,n,rng):
    buckets=defaultdict(list)
    for x in pool:
        buckets[x['category'],x['gold']].append(x)
    assert n%len(buckets)==0
    return [x for key in sorted(buckets) for x in rng.sample(buckets[key],n//len(buckets))]

def prepare(m,bench,fold):
    run=f'{bench}__fold{fold}__guided_batch_4x3'
    historic=read(SOURCE/'searches'/f'{run}.json')
    guided=[c for c in historic['candidates'] if c.get('attempt',0)<=4]
    assert len(guided)==5 and all(a['parent']=='original' for a in historic['attempts'][:4])
    train=fit.training_items(m,fold,bench)
    held=set(m['folds'][fold]['parts']['test'])
    test=[x for x in m['items'] if x['bench']==bench and x['key'] in held]
    feedback=set(k for a in historic['attempts'][:4] for k in a['feedback_keys'])
    groups={x['component'] for x in train if x['key'] in feedback}
    rng=random.Random(1946+fold)
    selection=strata_sample([x for x in train if x['component'] not in groups],64,rng)
    sg={x['component'] for x in selection}
    pool=[x for x in train if x['component'] not in sg]
    drafts=[strata_sample(pool,8,rng) for _ in range(2)]
    assert not {x['component'] for x in train}&{x['component'] for x in test}
    return run,guided,selection,drafts,test

async def evaluate(e,m,c,items,tag):
    async def one(x):
        rec=await e.call('9b',s.messages(m,c,x),dict(phase=tag,item=x['key']))
        parsed=s.parse_verdict(rec['response']['outputs'][0]['text'])
        return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],
                    **parsed,correct=parsed['valid'] and parsed['pred']==x['gold'],cost=rec['cost'],hash=rec['hash'])
    return await asyncio.gather(*(one(x) for x in items))

async def generate(e,base,examples,task,stage,seed):
    instructions=('Draft reusable judging criteria from the scored examples. ' if stage=='draft' else
                  'Refine the supplied draft using observed disagreements. Modify, paraphrase, or add missing checks. ')
    messages=[dict(role='system',content=instructions+fit.MUTATE),
              dict(role='user',content=json.dumps(dict(task=task,parent={k:base[k] for k in ('turn1','turn2')},
                                                       training_examples=examples),ensure_ascii=False))]
    # Match historical guided optimizer temperature (.7), renderer, seed convention and token cap.
    result=await e.call(fit.OPT,messages,dict(phase=stage),seed=seed)
    try:
        c=s.decode_mutation(result['response']['outputs'][0]['text'])
        for ex in examples:
            for turn in ex['conversation']:
                t=normalize(turn['content'])
                if len(t)>=60 and any(t in normalize(c[k]) for k in ('turn1','turn2')):
                    raise ValueError('Copied feedback text')
        return dict(c,id=f'{stage}{seed}',request=result['hash'])
    except (ValueError,KeyError,TypeError):
        return None

def packet(x):
    return dict(conversation=x['conv'],target_turn=x['turn'],correctness_label='Correct' if x['gold'] else 'Incorrect')

async def train(e,m,bench,fold):
    run,guided,selection,drafts,_=prepare(m,bench,fold)
    out=OUT/run
    if (out/'freeze.json').exists():return
    keys={x['key'] for x in selection}
    bykey={x['key']:x for x in selection}
    original=guided[0];scores={}
    for c in guided:
        path=SOURCE/'evaluations'/run/f'{c["id"]}_train_qwen3.5-9b.json'
        rows=[r for r in read(path) if r['item'] in keys]
        assert {r['item'] for r in rows}==keys
        scores[c['id']]=rows
    opts=[original]
    task='Financial correctness' if bench=='bff' else 'Math and Python code correctness'
    attempts=[]
    async def add(parent,examples,stage,i):
        c=await generate(e,parent,examples,task,stage,25800+fold*10+i)
        attempts.append(dict(stage=stage,valid=bool(c),id=c['id'] if c else None))
        if c:
            opts.append(c);scores[c['id']]=await evaluate(e,m,c,selection,run+'_selection')
    for i,batch in enumerate(drafts):await add(original,list(map(packet,batch)),'draft',i)
    draft=fit.select(opts[1:] or opts,scores,bench)
    wrong=[r for r in scores[draft['id']] if not r['correct']]
    rng=random.Random(1946+fold)
    for i in range(2):
        if not wrong:break
        feedback=[]
        for r in rng.sample(wrong,min(4,len(wrong))):
            rec=e.saved[r['hash']] if r['hash'] in e.saved else historical_record(e,r['hash'])
            feedback.append(dict(**packet(bykey[r['item']]),judge_output=rec['response']['outputs'][0]['text']))
        await add(draft,feedback,'refine',2+i)
    winners=dict(original=original,evolution=fit.select(guided,scores,bench),calibrated=fit.select(opts,scores,bench))
    s.dump(out/'freeze.json',dict(winners=winners,attempts=attempts,selection=sorted(keys),
        drafts=[[x['key'] for x in xs] for xs in drafts],candidates=opts+guided[1:],
        metrics={k:fit.metric(v,bench) for k,v in scores.items()}))
    print('FROZEN',run,{k:c['id'] for k,c in winners.items()},flush=True)

def historical_record(e,key):
    from fit_engine import unpack
    return unpack(e.sources[0][0].execute('select payload from calls where hash=?',(key,)).fetchone()[0])

class MatchedEngine(Engine):
    async def call(self,model,messages,meta,seed=None,max_tokens=8192):
        if model!=fit.OPT:return await super().call(model,messages,meta,seed,max_tokens)
        config=dict(model=s.MODEL_IDS[model],renderer=self.clients['optimizer'].renderer_name,
                    messages=messages,max_tokens=8192,temperature=.7,seed=seed)
        key=s.digest(config)
        if key in self.saved:return self.saved[key]
        return await self._call(key,'optimizer',config,meta)

async def main(check):
    m=read(SOURCE/'manifest.json');fit.prep.audit_folds(m)
    jobs=[(b,f) for b in BENCHES for f in range(5)]
    tests=[prepare(m,b,f)[-1] for b,f in jobs]
    assert len({x['key'] for t in tests for x in t})==sum(map(len,tests))==2021
    print('Preflight passed: 10 searches, 64 selection responses each, 2021 unique test items',flush=True)
    if check:return
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    e=MatchedEngine(OUT,budget=15);await e.init()
    path=SOURCE/'cache.sqlite'
    e.sources.insert(0,(sqlite3.connect(f'file:{path}?mode=ro',uri=True),True,str(path)))
    await asyncio.gather(*(train(e,m,b,f) for b,f in jobs))
    for (bench,fold),test in zip(jobs,tests):
        run=prepare(m,bench,fold)[0];out=OUT/run
        for arm,c in read(out/'freeze.json')['winners'].items():
            rows=await evaluate(e,m,c,test,run+'_'+arm)
            s.dump(out/(arm+'.json'),rows)
        print('TESTED',run,flush=True)
    s.dump(OUT/'complete.json',dict(cost=e.spent,folds=5,test_items=2021))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true')
    asyncio.run(main(ap.parse_args().check))
