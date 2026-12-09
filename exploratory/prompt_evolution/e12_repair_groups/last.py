"""Measure the E13 training witness and run the restricted-edit study serially."""
import asyncio
import fcntl
import time
from ties import main as ties
from scoped import e

async def witnesses():
    folder=e.OUT/'scoped'
    if not (folder/'completion.json').exists():return
    if (folder/'witnesses.json').exists():return
    m=e.load(e.OUT/'manifest.json')
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    out=[]
    for slug in m['plans']:
        f=e.load(folder/slug/'freeze.json')
        if not f['eligible']:continue
        w=f['examples']['regression'];doc=m['data'][slug.split('-')[0]][w['d']]
        for cell,c in f['cells'].items():
            preds=[]
            for ix in (w['i'],w['j']):
                if time.time()>e.DEADLINE-60:raise RuntimeError('Deadline')
                p=e.prompt(doc,doc['replies'][ix]['text'],c['rubric'])
                rec=await engine.call('9b',[dict(role='user',content=p)],dict(phase='e13-witness'),max_tokens=32)
                preds.append(e.parse(rec['response']['outputs'][0]['text']))
            out.append(dict(slug=slug,doc=w['d'],cell=cell,pred=preds,restored=None if None in preds else preds[0]>preds[1]))
    e.save(folder/'witnesses.json',out)
async def main():
    assert (e.OUT/'seed-200/completion.json').exists() or (e.OUT/'seed-skipped.json').exists()
    await witnesses();await ties()
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        asyncio.run(main())
