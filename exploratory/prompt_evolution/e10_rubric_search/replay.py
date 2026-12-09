"""E11 secondary controlled exposure intervention from identical frozen parents."""
import asyncio
import fcntl
import json
import time
from statistics import mean
from run import ASPECT,OUT,DEADLINE,REF,Engine,load,save,sample,parse
from engine import unpack
DEST=OUT/'memory'
async def main():
    m=load(OUT/'manifest.json');status=load(DEST/'completion.json')
    ledger=Engine(OUT,budget=19.90);await ledger.init()
    costs={'newsroom':[],'summeval':[]}
    for cost,blob in ledger.saved.db.execute('select cost,payload from calls where charged=1'):
        rec=unpack(blob)
        for n in costs:
            if rec['meta']['phase']==n+'-0-test':costs[n].append(cost)
    async def call(p,phase,seed,cap):
        if time.time()>DEADLINE-90:raise RuntimeError('Time cap')
        r=await ledger.call('9b',[dict(role='user',content=p)],dict(phase='replay-'+phase),seed=seed,max_tokens=cap)
        return r['response']['outputs'][0]['text'].strip()
    admitted=[];reserve=0.;root=DEST/'replay';root.mkdir(exist_ok=True)
    for slug in status['admitted']:
        n=slug.split('-')[0];aspect=ASPECT[n];p=DEST/slug;f=load(p/'freeze.json');ds=load(p/'discovery.json');a=ds['incidents'];d=m['data'][n]
        def ev(j):
            x=a[j];rs=d[x['doc']];i,h=x['i'],x['j']
            return 'Article: '+rs[i]['article']+f"\nSummary A (human {rs[i]['gold']:.2f}, original judge {x['baseline'][i]}): "+rs[i]['summary']+f"\nSummary B (human {rs[h]['gold']:.2f}, original judge {x['baseline'][h]}): "+rs[h]['summary']
        for pos in range(1,len(f['rounds'])):
            r=f['rounds'][pos];note=r['notes'][0]
            if not note:continue
            expected=1.35*2*4*len(f['test_ids'])*mean(costs[n])+.025
            if ledger.spent+reserve+expected>19.90:continue
            old=sum((g['semantic']['shown'] for g in f['rounds'][:pos]),[])
            diff,_,old_id,new_id=min((abs(len(ev(i))-len(ev(j))),ix,i,j) for ix,i in enumerate(old) for j in r['semantic']['shown'])
            parent=f['paths']['semantic_rewrite'][pos];seed=6100+r['round']
            fork=dict(slug=slug,round=r['round'],parent=parent,note=note,arms={})
            for arm,j in [('old',old_id),('current',new_id)]:
                example=ev(j)
                prompt=f'Rewrite the entire learned {aspect} rubric to integrate the new lesson, keeping useful earlier guidance. The ranked example below illustrates one observed judgment error; preserve applicable general distinctions. Return only concise judging instructions in at most {r["round"]*30} words. Omit names or details specific to the example.\nPrevious rubric:\n{parent}\nNew lesson:\n{note}\nRanked example:\n{example}'
                txt=await call(prompt,arm,seed,384);valid=0<len(txt.split())<=r['round']*40
                fork['arms'][arm]=dict(rubric=txt if valid else parent,valid=valid,example_doc=a[j]['doc'],example_chars=len(example),example_incident=j)
            admitted.append(fork);reserve+=expected
    save(root/'freeze.json',admitted)
    for x in admitted:
        slug=x['slug'];n=slug.split('-')[0];tmpl=(REF/'judge.txt').read_text().replace('[Aspect]',ASPECT[n])
        ids=m['plans'][slug]['test'];rs=sum((m['data'][n][d] for d in ids),[])
        for arm in ('old','current'):
            rub=x['arms'][arm]['rubric'];base=tmpl.replace('[Calibrated criteria for evaluating this aspect]',rub)
            ps=[base.replace('[Article and Summary to be evaluated]',sample(row)) for row in rs]
            vals=[parse(v) for v in await asyncio.gather(*(call(p,'test',None,32) for p in ps))]
            x['arms'][arm].update(pred=[3 if v is None else v for v in vals],invalid=vals.count(None))
        save(root/(slug+'-'+str(x['round'])+'.json'),x)
    save(root/'completion.json',dict(forks=len(admitted),calls=ledger.calls,spent=ledger.spent,finished=time.time()))
if __name__=='__main__':
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(asyncio.wait_for(main(),max(1,DEADLINE-time.time())))
