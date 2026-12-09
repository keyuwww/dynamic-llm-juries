"""Retrospective held-out evaluation of frozen Python rubrics; never reselect candidates."""
import asyncio
import fcntl
import json
from pathlib import Path
import sqlite3
import sys

from python_search import items, grade

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'judge_initialization_evolution'))
import run as old
from engine import Engine

FROZEN = HERE/'results/python_clean'
OUT = HERE/'results/python_all_edits'

async def main():
    OUT.mkdir(exist_ok=True)
    lock = (OUT/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    m=old.read(old.OUT/'manifest.json')
    design=old.read(FROZEN/'design.json')
    test=items(design['test'], True)
    archive=old.read(FROZEN/'candidates.json')
    assert len(archive)==13 and len(set(x['key'] for x in test))==len(test)==120
    assert not {x['component'] for x in test} & {x['component'] for x in archive[0]['rows']}
    assert archive[5]['criteria']==old.read(FROZEN/'frozen.json')['criteria']
    engine=Engine(OUT,budget=5)
    for name in ('python_clean','python'):
        path=HERE/'results'/name/'cache.sqlite'
        engine.sources.insert(0,(sqlite3.connect(f'file:{path}?mode=ro',uri=True),True,str(path)))
    await engine.init()
    summary=[]
    for edit,candidate in enumerate(archive):
        rows=await grade(engine,m,old,candidate['criteria'],test,f'heldout_edit_{edit}')
        if edit in (0,5):
            assert rows==old.read(FROZEN/('original.json' if edit==0 else 'evolved.json'))
        old.dump(OUT/f'edit_{edit:02}.json',rows)
        def balanced(part):
            return sum(sum(r['correct'] for r in part if r['gold']==g)/sum(r['gold']==g for r in part) for g in (0,1))/2
        summary.append(dict(edit=edit,round=(edit+3)//4,development=candidate['score'],
                            test=balanced(rows),branch=balanced([r for r in rows if r['branch']]),
                            other=balanced([r for r in rows if not r['branch']]),invalid=sum(not r['valid'] for r in rows)))
        print(f'Finished edit {edit}: {summary[-1]["test"]:.4f}',flush=True)
    old.dump(OUT/'summary.json',dict(scores=summary,cost=engine.spent))
if __name__=='__main__':
    asyncio.run(main())
