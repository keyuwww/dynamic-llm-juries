"""Read original pointwise answers; preserve first-pass scores and explicit retry history."""
import asyncio,fcntl,json,time,zlib,sqlite3
from expert import D,e,SUMMARY_ASPECT,REF,sample,parse_summary

def summary(raw):
    # Only remove inline bold delimiters on the first line. Never search the reasoning.
    lines=raw.strip().splitlines()
    if not lines:return None
    return parse_summary(lines[0].replace('**','')) if lines[0].startswith('**') else parse_summary(raw)

async def main():
    fixed=D/'format-repair';fixed.mkdir(exist_ok=True)
    assert summary('**Coherence Score (1-5): 4**\nWhy: 2...')==4 and summary('The article describes 4 people') is None
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    if (fixed/'completion.json').exists():return
    db=engine.saved.db;lookup={}
    for req,reply in db.execute("select r.payload,c.payload from requests r join calls c on r.hash=c.hash where c.model='optimizer'"):
        cfg=json.loads(zlib.decompress(req))['config'];r=json.loads(zlib.decompress(reply))
        lookup[cfg['messages'][0]['content'],cfg['max_tokens']]=r['response']['outputs'][0]['text']
    # Demonstrate whether decorative heading normalization changes historical 9B grades.
    changes=0;inspected=0
    with sqlite3.connect('file:'+str(e.HERE.parent/'e10_rubric_search/results/cache.sqlite')+'?mode=ro',uri=True) as old:
        for req,reply in old.execute('select r.payload,c.payload from requests r join calls c on r.hash=c.hash'):
            cfg=json.loads(zlib.decompress(req))['config']
            if cfg['max_tokens']!=32 or '## Evaluation' not in cfg['messages'][0]['content']:continue
            raw=json.loads(zlib.decompress(reply))['response']['outputs'][0]['text']
            inspected+=1;changes+=summary(raw)!=parse_summary(raw)
    details=[]
    for task in ('newsroom','summeval','pc'):
        if not (D/(task+'.json')).exists():continue
        old=e.load(D/(task+'.json'));before=old['state'];opening=engine.spent;out={};bad=[];first=0;retried=0;reused=0
        if task=='pc':
            docs=e.load(e.OUT/'manifest.json')['data'][task];parser=e.parse
            items=[(d,i,e.prompt(v,r['text'],'')) for d,v in docs.items() for i,r in enumerate(v['replies'])]
        else:
            docs=e.load(e.HERE.parent/'e10_rubric_search/results/manifest.json')['data'][task];parser=summary
            template=(REF/'judge.txt').read_text().replace('[Aspect]',SUMMARY_ASPECT[task]).replace('[Calibrated criteria for evaluating this aspect]','')
            items=[(d,i,template.replace('[Article and Summary to be evaluated]',sample(r))) for d,rows in docs.items() for i,r in enumerate(rows)]
        for d,i,p in items:
            value=parser(lookup[p,768])
            if value is None:
                first+=1
                if (p,2048) in lookup:raw=lookup[p,2048];reused+=1
                else:
                    assert time.time()<e.DEADLINE-60
                    r=await engine.call('optimizer',[dict(role='user',content=p)],dict(phase='expert-repair-'+task),max_tokens=2048)
                    raw=r['response']['outputs'][0]['text'];retried+=1
                value=parser(raw)
            if value is None:bad.append(d)
            out.setdefault(d,[None]*4)[i]=3 if value is None else value
        state=dict(before,invalid=first,final_invalid=len(bad),retry=before['retry']+retried,cost=before['cost']+engine.spent-opening)
        e.save(fixed/(task+'.json'),dict(state=state,scores=out,invalid_sources=sorted(set(bad))))
        details.append(dict(task=task,original_first_invalid=before['invalid'],corrected_first_invalid=first,existing_retries_used=reused,additional_retries=retried,final_invalid=len(bad)))
    assert not engine.saved.unresolved()
    e.save(fixed/'completion.json',dict(checked_9b=inspected,changed_9b=changes,details=details,calls=engine.calls,total_cost=engine.spent,finished=time.time()))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);assert (e.OUT/'procedure/completion.json').exists()
        asyncio.run(main())
