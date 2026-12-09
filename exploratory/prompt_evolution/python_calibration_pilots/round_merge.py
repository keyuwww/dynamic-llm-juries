"""Three rounds with category-local feedback and one shared rubric per round."""
import asyncio
from collections import defaultdict
import fcntl
import json
import random
import sqlite3

from ordering_repair import ORDER
from two_category_repair import ARMS, cached, scored
from rewardbench_transfer import HERE, OUT as PRIOR, SOURCE, old, Engine, grade

OUT = HERE/'results/round_merge'
GROUPS = {'ordering': ORDER, **{k:set(v['ids']) for k,v in ARMS.items()}}
SEEDS = {'ordering':3808, **{k:v['seed'] for k,v in ARMS.items()}}
BASE = 'published'
def qid(row):
    return int(row['key'].split('/')[1])

async def propose(engine, instruction, evidence, phase, seed):
    messages=[dict(role='system',content=instruction),dict(role='user',content=json.dumps(evidence))]
    rec=await engine.call('optimizer',messages,dict(phase=phase),seed=seed,max_tokens=4096)
    out=rec['response']['outputs'][0]
    text=out['text'].strip()
    assert out['clean'] and text and '[[Correct]]' not in text and '[[Incorrect]]' not in text
    return text

def compare(pairs):
    n=len(pairs)
    def hit(row,field):return int(row[field]==row['gold'])
    gains=[hit(row,'edited')-hit(row,'baseline') for row in pairs]
    by_group=defaultdict(list)
    for r,d in zip(pairs,gains):by_group[r['component']].append(d)
    units=[(sum(ds),len(ds)) for ds in by_group.values()]
    rng=random.Random(3856);boot=[]
    for _ in range(5000):
        s=rng.choices(units,k=len(units));boot.append(100*sum(v for v,w in s)/sum(w for v,w in s))
    boot.sort()
    assert 2*sum(r['gold'] for r in pairs)==n
    return dict(n=n,baseline=sum(hit(r,'baseline') for r in pairs),edited=sum(hit(r,'edited') for r in pairs),
                fixed=gains.count(1),lost=gains.count(-1),ci=[boot[124],boot[4874]],
                strict=[sum(r[k] for r in pairs) for k in ('base_strict','correct')],
                by_gold={g:[sum(hit(r,k) for r in pairs if r['gold']==g) for k in ('baseline','edited')] for g in (0,1)})

async def main():
    stage=old.read(PRIOR/'design.json');m=old.read(SOURCE)
    baseline=stage['rubrics'][BASE]
    eligible={int(q) for q in stage['tasks']}
    items=[dict(x,branch=False) for x in m['items'] if x['category']=='code' and qid(x) in eligible]
    training_groups={x['component'] for x in items if qid(x) in SEEDS.values()}
    test=[x for x in items if x['component'] not in training_groups]
    tids={qid(x) for x in test};union=set.union(*GROUPS.values()) & tids
    assert len(test)==2*len(tids) and not tids.intersection(SEEDS.values())
    scopes={'all':tids,'three_categories':union,**{k:v & tids for k,v in GROUPS.items()},'outside':tids-union}
    protocol=dict(rounds=3,primary='round 3 vs published on three-category union and all eligible programs; paired comparison against concatenated original edits',seeds=SEEDS,
                  scopes={k:sorted(v) for k,v in scopes.items()},score='single terminal verdict, allowing Markdown backticks as in prior category pilots')
    old.dump(OUT/'design.json',protocol)
    edits={'ordering':old.read(HERE/'results/ordering_repair/frozen.json')['edit'],
           **{k:old.read(HERE/f'results/two_category_repair/{k}_frozen.json')['edit'] for k in ARMS}}
    witnesses={'ordering':'Python sort is stable. Pre-sorting numerically preserves value order within equal primary bit counts.',
               **{k:v['witness'] for k,v in ARMS.items()}}
    engine=Engine(OUT,budget=4)
    engine.sem=asyncio.Semaphore(40)
    await engine.init()
    frozen={'concat':'\n'.join(edits.values())+'\n\n'+baseline}
    merged=''
    for i in range(1,4):
        if i>1:
            for k,q in SEEDS.items():
                seed_items=[x for x in items if qid(x)==q]
                phase=f'r{i}_{k}_seed'
                rows=await grade(engine,m,old,merged+'\n\n'+baseline,seed_items,phase)
                logs=cached(engine.saved.db)
                feedback=[]
                for x,r in zip(seed_items,rows):
                    raw=logs[phase,x['key']][1]
                    feedback.append(dict(conversation=x['conv'],expected=x['gold'],judge_explanation=raw))
                edits[k]=await propose(engine,'Propose one concise, reusable change to the current shared Python judging checklist for this specialty. Use the feedback to preserve successful reasoning or repair an error. Omit examples, names, verdicts, and concrete inputs. Return the proposed instruction only.',
                    dict(specialty=k,shared=merged,verified_observation=witnesses[k],seed_feedback=feedback),phase+'_proposal',20261116+10*i+q)
        merged=await propose(engine,'Merge the three proposed instructions with the current shared checklist into a single compact Python judging checklist. Preserve applicable checks for all three specialties. Consolidate redundant guidance. Use conditional instructions when a check does not apply. Return only the checklist, no preamble, named seed function, examples or verdict tokens.',
                             dict(current=merged,category_proposals=edits),f'merge_{i}',3856+i)
        frozen[f'round_{i}']=merged+'\n\n'+baseline
        old.dump(OUT/f'round_{i}.json',dict(proposals=edits,merged=merged))
    old.dump(OUT/'frozen.json',frozen)
    base={r['key']:r for r in old.read(PRIOR/'published.json')}
    with sqlite3.connect(f'file:{PRIOR}/cache.sqlite?mode=ro',uri=True) as db:orig=cached(db)
    outcomes={}
    for name,rubric in frozen.items():
        rows=await grade(engine,m,old,rubric,test,name)
        raw=cached(engine.saved.db)
        for r in rows:
            b=base[r['key']]
            r.update(baseline=scored(b,orig,BASE),edited=scored(r,raw,name),base_strict=b['correct'])
        old.dump(OUT/(name+'_scores.json'),rows)
        outcomes[name]={k:compare([r for r in rows if qid(r) in ids]) for k,ids in scopes.items()}
        print(name,outcomes[name]['all'],flush=True)
    concat={r['key']:r for r in old.read(OUT/'concat_scores.json')}
    pairs=[dict(r,baseline=concat[r['key']]['edited'],base_strict=concat[r['key']]['correct']) for r in rows]
    outcomes['round_3_vs_concat']={k:compare([r for r in pairs if qid(r) in ids]) for k,ids in scopes.items()}
    old.dump(OUT/'summary.json',dict(results=outcomes,cost=engine.spent))
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(main())
