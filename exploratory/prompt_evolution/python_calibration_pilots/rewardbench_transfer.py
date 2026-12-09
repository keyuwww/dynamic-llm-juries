"""Frozen rubric transfer. Freeze question labels and partitions before inference."""
import asyncio
from collections import defaultdict, Counter
import fcntl
import json
from pathlib import Path
import random
import sqlite3
import sys

from all_edits import old, Engine, HERE, FROZEN
from python_search import grade

OUT = HERE/'results/rewardbench_transfer'
SOURCE = old.prep.OUT/'manifest.json'
RULE = ('Branch-sensitive: the specification or reference contains competing output rules, an ordered threshold, '
        'or an explicit overriding exception to a defined default operation. '
        'Exclude mere guards against undefined operations, disjoint cases, sorting tie-breakers, '
        'simple filters and conjunctions without a privileged rule. Classification is by source task.')
WITNESS = {
    3757:'A shift longer than the digit count requires reversal instead of ordinary rotation.',
    3772:'For a two-letter word every triple vacuously passes; minimum length takes priority.',
    3773:'A high GPA satisfies several lower cutoffs; select the highest applicable grade.',
    3785:'A vowel qualifies for ordinary case swapping but also requires the vowel-specific transformation.',
    3787:'All keys vacuously share case in an empty dictionary; the empty-input rule requires False.',
    3791:'For a halfway value use the specified away-from-zero tie rule instead of ordinary Python rounding.',
    3795:'The reversed input range requires -1 before applying the ordinary rounded-average expression.',
    3817:'Text with both spaces and commas follows the whitespace rule.',
    3818:'An ascending list containing three equal values must be rejected.',
    3820:'The empty ledger requires None instead of the value from ordinary sum/product identities.',
    3823:'When all digits are even return zero instead of the empty product.',
    3832:'A run of three spaces becomes a hyphen instead of individual underscores.',
    3834:'An index divisible by both three and four selects the square rule before cubing.',
    3853:'A string containing no letters is reversed instead of the normal per-character operation.',
    3854:'The empty string has a defined MD5 digest but the specification overrides it with None.',
}
def freeze():
    m=old.read(SOURCE)
    original=m['original']['1']['instructions']
    rubrics={'published':original,'evolved':old.read(FROZEN/'frozen.json')['criteria']}
    seed_group=next(x['component'] for x in m['items'] if x['key']=='rb/3794/1')
    items=[x for x in m['items'] if x['category']=='code' and x['component']!=seed_group]
    tasks={}
    for x in items:
        q=int(x['key'].split('/')[1])
        x['branch']=q in WITNESS
        tasks[q]=dict(question=x['conv'][0]['content'],component=x['component'],branch=x['branch'],reason=WITNESS.get(q,'No qualifying override under the frozen rule.'))
    assert len(items)==326 and len(tasks)==163 and set(WITNESS)<=set(tasks)
    assert all({r['gold'] for r in items if int(r['key'].split('/')[1])==q}=={0,1} for q in tasks)
    rng=random.Random(15112026)
    groups=defaultdict(list)
    for q,t in tasks.items():groups[t['component']].append(q)
    counts=Counter()
    for category in (True,False):
        keys=sorted(g for g,qs in groups.items() if any(tasks[q]['branch'] for q in qs)==category)
        rng.shuffle(keys)
        for g in keys:
            half=min((1,2),key=lambda h:(counts[h],h))
            for q in groups[g]:tasks[q]['half']=half
            counts[half]+=len(groups[g])
    manifest=dict(rule=RULE,seed=15112026,rubrics=rubrics,tasks={str(q):t for q,t in tasks.items()},
                  gate='Both halves gain >=2 pp, pooled paired 95% component bootstrap lower bound >0.',
                  known_exposure='Two baseline cases (split_words and is_sorted) were previously discussed; subgroup is exploratory.')
    path=OUT/'design.json'
    if path.exists():assert old.read(path)==manifest
    else:old.dump(path,manifest)
    return m,items,manifest

def summarize(a,b,design):
    cells=defaultdict(list)
    for x,y in zip(a,b,strict=True):
        assert (x['key'],x['gold'])==(y['key'],y['gold'])
        t=design['tasks'][x['key'].split('/')[1]]
        for name in ('all',f"half_{t['half']}",'branch' if t['branch'] else 'other'):
            cells[name].append((x,y))
    out={}
    for name,pairs in cells.items():
        assert sum(x['gold'] for x,y in pairs)*2==len(pairs)
        n=len(pairs)
        scores=[sum(p[i]['correct'] for p in pairs)/n for i in (0,1)]
        groups=defaultdict(list)
        for x,y in pairs:groups[x['component']].append(int(y['correct'])-int(x['correct']))
        units=[(sum(ds),len(ds)) for ds in groups.values()]
        rng=random.Random(15112026);boot=[]
        for _ in range(10000):
            sample=rng.choices(units,k=len(units))
            boot.append(100*sum(d for d,n in sample)/sum(n for d,n in sample))
        boot.sort()
        out[name]=dict(programs=n,baseline=scores[0],evolved=scores[1],delta_pp=100*(scores[1]-scores[0]),
                       ci=[boot[249],boot[9749]],fixed=sum(y['correct'] and not x['correct'] for x,y in pairs),
                       lost=sum(x['correct'] and not y['correct'] for x,y in pairs),
                       by_gold={g:[sum(p[i]['correct'] for p in pairs if p[i]['gold']==g) for i in (0,1)] for g in (0,1)})
    return out

async def main():
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        m,items,design=freeze()
        print('Frozen question groups:',Counter(x['branch'] for x in design['tasks'].values()),flush=True)
        if '--prepare' in sys.argv:return
        if (OUT/'summary.json').exists():return
        engine=Engine(OUT,budget=2)
        for path in [old.OUT/'cache.sqlite',HERE/'results/auto/cache.sqlite']:
            engine.sources.append((sqlite3.connect(f'file:{path}?mode=ro',uri=True),True,str(path)))
        engine.sem=asyncio.Semaphore(24)
        await engine.init()
        runs=[]
        for name,rubric in design['rubrics'].items():
            rows=await grade(engine,m,old,rubric,items,name)
            old.dump(OUT/f'{name}.json',rows);runs.append(rows)
        scores=summarize(*runs,design)
        cache=list(engine.saved.db.execute('select charged,count(*),sum(cost*charged) from calls group by charged'))
        old.dump(OUT/'summary.json',dict(scores=scores,cache=cache,cost=engine.spent))
        print(json.dumps(scores),flush=True)
if __name__=='__main__':asyncio.run(main())
