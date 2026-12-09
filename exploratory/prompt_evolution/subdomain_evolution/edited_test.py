"""Test the best edited candidate even when development selection retained baseline."""
import asyncio
import fcntl
from pathlib import Path
import runpy
import sqlite3

lib=runpy.run_path(str(Path(__file__).with_name('run.py')))
old=lib['old']; Engine=lib['Engine']; s=lib['s']
base=lib['HERE']/'results'; read=old.read; dump=old.dump

async def main():
    out=base/'best_edited';out.mkdir(exist_ok=True)
    lock=(out/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    m,items,_,_=lib['prepare']()
    selected=[]
    for tag in ['v1','operator_followup']:
        folder=base/tag
        manifest=read(folder/'manifest.json')
        for slug in read(folder/'freeze.json'):
            v=read(folder/(slug+'_frozen.json'))
            if v['name']=='operator misuse' and tag=='v1':continue
            idx=1+max(range(4),key=lambda i:v['dev_scores'][i+1])
            selected.append(dict(slug=slug,tag=tag,arm=v['arm'],name=v['name'],idx=idx,
                gate=v['winner'],rubric=v['candidates'][idx],mistakes=len(v['feedback']),
                selection_points=100*(v['dev_scores'][idx]-v['dev_scores'][0]),
                test=manifest['split'][v['name']]['test'],transfer=manifest['plan'][v['name']]['transfer']))
    assert len(selected)==26
    dump(out/'freeze.json',selected)
    engine=Engine(out,budget=3)
    for tag in ['v1','operator_followup']:
        p=base/tag/'cache.sqlite'
        engine.sources.insert(0,(sqlite3.connect(f'file:{p}?mode=ro',uri=True),True,str(p)))
    await engine.init()
    async def test(v):
        slug=v['slug'];summary={k:v[k] for k in ('name','arm','idx','gate','mistakes','selection_points')}
        for part in ['test','transfer']:
            async def one(k):
                c=s.original(m);c['turn1']=v['rubric'];x=items[k]
                rec=await engine.call('9b',s.messages(m,c,x),dict(phase=part,item=k))
                pred=lib['parse_final_verdict'](rec['response']['outputs'][0]['text'])
                return dict(key=k,component=x['component'],gold=x['gold'],correct=int(pred['valid'] and pred['pred']==x['gold']),
                            valid=pred['valid'],original=x['base'],hash=rec['hash'])
            rows=await asyncio.gather(*(one(k) for k in v[part]))
            assert len(rows)==len({r['key'] for r in rows})
            dump(out/(slug+'_'+part+'.json'),rows)
            summary[part]=lib['accuracy'](rows)
            summary[part+'_base']=sum(r['original'] for r in rows)/len(rows)
            summary[part+'_n']=len(rows)
        return summary
    rs=await asyncio.gather(*(test(v) for v in selected))
    dump(out/'summary.json',dict(rows=rs,cost=engine.spent))
if __name__=='__main__':asyncio.run(main())
