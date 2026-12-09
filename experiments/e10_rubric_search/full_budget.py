"""Locked secondary check; reuse the primary ledger and exact stored inference calls."""
import asyncio
import fcntl
import json
import random
import time
import zlib
from statistics import mean

from run import OUT,HERE,REF,DEADLINE,Engine,load,save,metric,parse,render_examples,sample
from itertools import combinations

def choose_pairs(tr,size,seed):
    rng=random.Random(seed)
    edges=[(i,j) for i,j in combinations(range(len(tr)),2) if tr[i]['id']==tr[j]['id'] and tr[i]['gold']!=tr[j]['gold']]
    rng.shuffle(edges);used=set();pairs=[]
    for i,j in edges:
        if i in used or j in used:continue
        used.update([i,j]);pairs.append((i,j) if rng.randrange(2) else (j,i))
        if len(pairs)*2>=max(2,size):break
    assert pairs
    return pairs

async def main():
    ledger=Engine(OUT,budget=19.90);await ledger.init()
    m=load(OUT/'manifest.json');templates={k:(REF/(k+'.txt')).read_text().replace('[Aspect]','relevance') for k in ('draft','refine','judge')}
    costs={'grade':[],'generate':[]}
    for cost,payload in ledger.saved.db.execute('select cost,payload from calls where charged=1'):
        r=json.loads(zlib.decompress(payload));phase=r['meta']['phase']
        if phase.startswith('newsroom-'):
            costs['grade' if phase.endswith(('-train','-dev','-test')) else 'generate'].append(cost)
    projection=1.25*(mean(costs['grade'])*(168*32+32+2*80)+mean(costs['generate'])*168)
    completed=[];spends=[];decisions=[];full=OUT/'full_budget';full.mkdir(exist_ok=True)
    async def ask(p,stage,seed=None):
        if time.time()>DEADLINE-90:raise RuntimeError('Deadline')
        r=await ledger.call('9b',[dict(role='user',content=p)],dict(phase='extended-'+stage),seed=seed,max_tokens=32 if seed is None else 768)
        return r['response']['outputs'][0]['text'].strip()
    for f in range(3):
        d=full/str(f);d.mkdir(exist_ok=True);plan=m['plans'][f'newsroom-{f}']
        if (d/'freeze.json').exists():completed.append(f);continue
        expected=max(projection,max(spends,default=0)*1.15)
        decisions.append(dict(fold=f,spent=ledger.spent,estimated_required=expected))
        save(full/'decisions.json',decisions)
        if ledger.spent+expected>19.90:break
        before=ledger.spent
        rows={p:sum((m['data']['newsroom'][k] for k in ids),[]) for p,ids in plan.items()};tr=rows['train'];rng=random.Random(1246+f)
        async def grade(rubric,rs):
            async def one(row):
                prompt=templates['judge'].replace('[Calibrated criteria for evaluating this aspect]',rubric).replace('[Article and Summary to be evaluated]',sample(row))
                v=parse(await ask(prompt,'grade'));return 3 if v is None else v
            return await asyncio.gather(*(one(x) for x in rs))
        specs=[]
        for size in (4,6,8,10,12):
            for _ in range(4):
                idx=rng.sample(range(len(tr)),size)
                specs.extend([(size,idx)]*3)
        async def arm(method):
            records=[];parent=None;errs=None
            for start in range(0,84,4):
                if start==60 and method=='auto':
                    parent=max(records,key=lambda x:x['score']);pred=await grade(parent['rubric'],tr)
                    errs=sorted(range(len(tr)),key=lambda j:-abs(tr[j]['gold']-pred[j]))[:12]
                async def one(i):
                    seed=31000+f*100+i
                    size=specs[i][0] if i<60 else (1,2,4)[(i-60)//8]
                    if method=='contrast':
                        pairs=choose_pairs(tr,size,seed)
                        examples='\n\n'.join('Pair:\n'+render_examples([tr[a],tr[b]]) for a,b in pairs)
                        prompt='Draft a concise general rubric for relevance of news summaries. Infer what distinguishes higher and lower human ratings in each pair. Convert those distinctions into observable checks and 1–5 scoring anchors. Omit example-specific details. Return only the rubric.\n'+examples
                    elif i<60:
                        prompt=templates['draft'].replace('[In-Context Few-Shot Samples]',render_examples([tr[j] for j in specs[i][1]]))
                    else:
                        ids=random.Random(seed-i%2).sample(errs,size)
                        prompt=templates['refine'].replace('[Task]','news summarization').replace('[Source acronym (e.g. article)]','article').replace('[Target acronym (e.g. summary)]','summary').replace('[Previous Criteria Drafts]',parent['rubric']).replace('[In-Context Few-Shot Samples]',render_examples([tr[j] for j in ids],[pred[j] for j in ids]))
                    rub=await ask(prompt,method,seed)
                    scores=await grade(rub,rows['dev']) if rub else []
                    return dict(i=i,rubric=rub,dev=scores,score=metric('newsroom',rows['dev'],scores) if scores else -2)
                records.extend(await asyncio.gather(*(one(i) for i in range(start,start+4))))
                save(d/(method+'.json'),records)
            return max(records,key=lambda x:x['score'])
        winners=await asyncio.gather(arm('auto'),arm('contrast'))
        threshold=load(OUT/f'newsroom-{f}'/'freeze.json')['threshold']
        freeze={k:dict(candidate=v['i'],dev=v['score'],rubric=v['rubric'] if v['score']>threshold else '') for k,v in zip(('auto','contrast'),winners)}
        save(d/'freeze.json',freeze);completed.append(f);spends.append(ledger.spent-before)
        print('Extended freeze',f,ledger.spent,flush=True)
    for f in completed:
        d=full/str(f);fr=load(d/'freeze.json');rs=sum((m['data']['newsroom'][k] for k in m['plans'][f'newsroom-{f}']['test']),[])
        async def test(k):
            ps=[templates['judge'].replace('[Calibrated criteria for evaluating this aspect]',fr[k]['rubric']).replace('[Article and Summary to be evaluated]',sample(x)) for x in rs]
            vals=[parse(v) for v in await asyncio.gather(*(ask(p,'test') for p in ps))]
            return dict(pred=[3 if v is None else v for v in vals],invalid=vals.count(None))
        save(d/'test.json',dict(zip(fr,await asyncio.gather(*(test(k) for k in fr)))))
    save(full/'completion.json',dict(folds=completed,all_studies_spent=ledger.spent,calls=ledger.calls,finished=time.time(),decisions=decisions))
if __name__=='__main__':
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(asyncio.wait_for(main(),max(1,DEADLINE-time.time())))
