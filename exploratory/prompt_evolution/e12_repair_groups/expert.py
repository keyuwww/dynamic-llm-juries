"""Score original pointwise prompts with the project 120B reference judge."""
import asyncio
import fcntl
import math
import time
from ties import e,prepare
from run import ASPECT as SUMMARY_ASPECT,REF,sample,parse as parse_summary

D=e.OUT/'expert'
async def main():
    D.mkdir(exist_ok=True);engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    previous=e.load(e.OUT/'case-memory/completion.json')
    tasks=['webnlg','tc','pc','newsroom','summeval'];states=[]
    for task in tasks:
        p=D/(task+'.json')
        if p.exists():
            states.append(e.load(p)['state']);continue
        current=e.OUT/('external' if task=='webnlg' else 'ties')
        if not (current/task/'complete.json').exists():continue
        if task=='webnlg':
            m=e.load(current/'manifest.json');docs=m['data']
            prompts=[(d,i,'Rate the semantic fidelity of the text to the supplied facts on a scale from 1 (very poor) to 5 (excellent).\n'
                    +v['source']+'\nText:\n'+text+'\nReturn one integer from 1 to 5.') for d,v in docs.items() for i,text in enumerate(v['texts'])]
        elif task in ('tc','pc'):
            docs=e.load(e.OUT/'manifest.json')['data'][task]
            prompts=[(d,i,e.prompt(v,r['text'],'')) for d,v in docs.items() for i,r in enumerate(v['replies'])]
        else:
            docs=e.load(e.HERE.parent/'e10_rubric_search/results/manifest.json')['data'][task]
            template=(REF/'judge.txt').read_text().replace('[Aspect]',SUMMARY_ASPECT[task]).replace('[Calibrated criteria for evaluating this aspect]','')
            prompts=[(d,i,template.replace('[Article and Summary to be evaluated]',sample(r))) for d,rows in docs.items() for i,r in enumerate(rows)]
        parse=parse_summary if task in ('newsroom','summeval') else e.parse
        max_retry=math.ceil(.05*len(prompts))
        chat=engine.clients['optimizer']
        def size(text):
            p=chat.renderer.build_generation_prompt([dict(role='user',content=text)])
            return p.length() if callable(p.length) else p.length
        lengths=[size(text) for _,_,text in prompts]
        reserve=(sum(lengths)*.33+len(lengths)*768*.84+max_retry*(max(lengths)*.33+2048*.84))/1e6
        opening=engine.spent
        if opening+reserve>5.94:
            states.append(dict(task=task,admitted=False,opening=opening,reserve=reserve));continue
        async def ask(n,cap):
            if time.time()>e.DEADLINE-60:raise RuntimeError('Expert deadline')
            d,i,text=prompts[n]
            rec=await engine.call('optimizer',[dict(role='user',content=text)],dict(phase=f'expert-{task}'),max_tokens=cap)
            return parse(rec['response']['outputs'][0]['text'])
        scores=await asyncio.gather(*(ask(i,768) for i in range(len(prompts))))
        invalid=[i for i,s in enumerate(scores) if s is None]
        retries=invalid[:max_retry]
        for i,v in zip(retries,await asyncio.gather(*(ask(i,2048) for i in retries))):scores[i]=v
        remaining=[i for i,s in enumerate(scores) if s is None]
        out={d:[None]*4 for d in docs}
        for (d,i,_),v in zip(prompts,scores):out[d][i]=3 if v is None else v
        state=dict(task=task,admitted=True,opening=opening,reserve=reserve,cost=engine.spent-opening,
                   replies=len(prompts),retry=len(retries),invalid=len(invalid),final_invalid=len(remaining))
        e.save(p,dict(state=state,invalid_sources=sorted({prompts[i][0] for i in remaining}),scores=out));states.append(state)
        print('120B',task,state,flush=True)
    assert not engine.saved.unresolved()
    e.save(D/'completion.json',dict(decisions=states,total_cost=engine.spent,calls=engine.calls,finished=time.time()))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        asyncio.run(main())
