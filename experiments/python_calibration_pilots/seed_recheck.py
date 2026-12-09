"""Grade each seed pair directly before and after its frozen sequential note."""
import asyncio
import sqlite3
import fcntl
from sequential_memory import OUT as SEQ, PREVIOUS, PRIOR, SOURCE, old, Engine, grade, ORDER, SEEDS, qid, cached, scored

OUT=SEQ/'seed_recheck'

async def run():
    m=old.read(SOURCE)
    prompts=[old.read(PRIOR/'design.json')['rubrics']['published']]+[old.read(SEQ/f'round_{i}.json')['rubric'] for i in (1,2,3)]
    engine=Engine(OUT,budget=.3)
    for folder in (PRIOR,SEQ,PREVIOUS):
        path=folder/'cache.sqlite'
        engine.sources.append((sqlite3.connect(f'file:{path}?mode=ro',uri=True),True,str(path)))
    await engine.init()
    rows=[]
    for i,k in enumerate(ORDER):
        items=[dict(x,branch=False) for x in m['items'] if x['category']=='code' and qid(x)==SEEDS[k]]
        assert sorted(x['gold'] for x in items)==[0,1]
        for side,rubric in zip(('before','after'),prompts[i:i+2]):
            phase=f'{k}_{side}'
            outcomes=await grade(engine,m,old,rubric,items,phase)
            logs=cached(engine.saved.db)
            for r in outcomes:
                rows.append(dict(category=k,side=side,key=r['key'],gold=r['gold'],strict=r['pred'],pred=scored(r,logs,phase)))
    assert len(rows)==12
    old.dump(OUT/'summary.json',dict(rows=rows,cost=engine.spent))
    print(rows)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(run())
