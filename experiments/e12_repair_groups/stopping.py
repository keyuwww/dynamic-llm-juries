"""Learn two stop actions on earlier tasks, then test on two held-out story criteria."""
import asyncio,ast,csv,fcntl,random,time
from collections import defaultdict
from pathlib import Path
import numpy as np
from procedure import e,DEST,TASKS,EVENTS,ACTIONS,PAIRS,donor,next_choices,vote,rank,rho,decode,load

D=e.OUT/'stopping'
ACT=(*ACTIONS,'retain original','use first only')
def enrich(k,rows):
    from ties import prepare
    if k=='webnlg':
        root=e.OUT/'external';data=load(root/'manifest.json')['data'];base=load(root/'baseline.json')['scores']
    else:root=e.OUT/'ties';data,base,_=prepare(k)
    generic={}
    for f in (root/k).glob('*-test.json'):generic.update(load(f)['standard'])
    for r in rows:
        d=r['d'];a=np.array([vote(base[d],i,j) for i,j in PAIRS]);b=np.array([generic[d][f'{i}-{j}']['win'] for i,j in PAIRS])
        r['pay']+= [r['original'],rho(data[d]['gold'],rank(a,b,[r['first']]))]
    return rows
def fit():
    old=load(DEST/'freeze.json')['hanna']
    groups={k:{r['d']:r for r in enrich(k,donor(k))} for k in TASKS}
    def performance(policy,part):
        scores=[];cost=[]
        for k,split in old['donors'].items():
            vals=[];calls=[]
            for d in split[part]:
                r=groups[k][d];a=policy[r['event']];vals.append(r['pay'][a]);calls.append(0 if all(v==5 for v in policy) else 1 if a>=5 else 2)
            scores.append(np.mean(vals));cost.append(np.mean(calls))
        return round(float(np.mean(scores)),12),-round(float(np.mean(cost)),12)
    static=[(a,)*5 for a in range(7)]
    parent=max(static,key=lambda x:performance(x,0))
    tree=[parent];used=set();mutations=[]
    for rnd in range(3):
        opts=[]
        for event in sorted(set(range(5))-used):
            for a in range(7):
                if a==tree[-1][event]:continue
                p=list(tree[-1]);p[event]=a;opts.append((tuple(p),event))
        child,event=max(opts,key=lambda x:performance(x[0],0))
        if performance(child,0)<=performance(tree[-1],0):break
        tree.append(child);used.add(event);mutations.append((EVENTS[event],ACT[child[event]]))
    best=max(tree,key=lambda x:performance(x,1))
    return dict(policy=best,static=max(static,key=lambda x:performance(x,1)),forced=old['adaptive'],tree=tree,mutations=mutations,
                train=[performance(p,0) for p in tree],validation=[performance(p,1) for p in tree],selected=tree.index(best))
def labels():
    src=Path('/private/tmp/e17-hanna-stories.csv');mts=Path('/private/tmp/e17-hanna-metrics.csv');human=defaultdict(lambda:defaultdict(list));models=defaultdict(set)
    for r in csv.DictReader(src.open()):
        i=int(r['Story ID']);models[r['Model']].add(i)
        for aspect in ('Coherence','Engagement'):human[aspect][i].append(int(r[aspect]))
    metrics={}
    for r in csv.DictReader(mts.open()):
        ids=sorted(models[r['Model']])
        for aspect,tag in [('Coherence','CH'),('Engagement','EG')]:
            avg=ast.literal_eval(r[aspect]);assert len(avg)==len(ids)==96
            assert all(abs(np.mean(human[aspect][i])-v)<1e-6 for i,v in zip(ids,avg))
            measures=[ast.literal_eval(r[f'ChatGPT {tag} {j}']) for j in range(1,5)]
            for j,i in enumerate(ids):metrics[aspect,i]=[float(m[j]) for m in measures]
    original=load(DEST/'hanna.json')['data']
    return {a:{d:dict(gold=[float(np.mean(human[a][i])) for i in r['ids']],published=[metrics[a,i] for i in r['ids']]) for d,r in original.items()} for a in human}
async def main():
    D.mkdir(exist_ok=True)
    if not (D/'freeze.json').exists():e.save(D/'freeze.json',fit())
    gold=labels();e.save(D/'labels.json',gold)
    docs=load(DEST/'hanna.json')['data'];engine=e.Engine(e.OUT,budget=5.94);await engine.init();states=[]
    for aspect in ('Coherence','Engagement'):
        path=D/(aspect+'.json')
        if path.exists():states.append(load(path)['state']);continue
        desc={'Coherence':'narrative coherence','Engagement':'reader engagement'}[aspect]
        msgs=[]
        for d,r in docs.items():
            for i,t in enumerate(r['texts']):
                p=f'Rate the story on {desc} on a scale from 1 (very poor) to 5 (excellent).\nWriting prompt:\n'+r['source']+'\nStory:\n'+t+'\nReturn one integer from 1 to 5.'
                msgs.append((d,(i,),p,32))
            for i,j in PAIRS:
                for a,b in ((i,j),(j,i)):
                    p=f'Compare these two stories solely on {desc}. Which is better?\nWriting prompt:\n'+r['source']+'\nCandidate A:\n'+r['texts'][a]+'\nCandidate B:\n'+r['texts'][b]+'\nReturn only A or B.'
                    msgs.append((d,(a,b),p,16))
        reserve=0.;chat=engine.clients['9b']
        for _,_,p,c in msgs:
            msg=chat.renderer.build_generation_prompt([dict(role='user',content=p)]);n=msg.length() if callable(msg.length) else msg.length
            reserve+=(n*.30+c*.807)/1e6
        start=engine.spent
        if start+reserve>5.94:states.append(dict(aspect=aspect,admitted=False,reserve=reserve,opening=start));continue
        async def ask(p,cap):
            if time.time()>e.DEADLINE-60:raise RuntimeError('Deadline')
            rec=await engine.call('9b',[dict(role='user',content=p)],dict(phase='e18-scalar' if cap==32 else 'e18-pair'),max_tokens=cap)
            return rec['response']['outputs'][0]['text'].strip()
        raw=await asyncio.gather(*(ask(p,cap) for _,_,p,cap in msgs));base={d:[None]*4 for d in docs};vs=defaultdict(dict);bad=0
        for (d,ix,_,c),s in zip(msgs,raw):
            if c==32:
                v=e.parse(s);base[d][ix[0]]=v if v is not None else 3;bad+=v is None
            else:
                v=decode(s);vs[d][ix]=v;bad+=v is None
        assert bad<.05*len(msgs)
        pairs={d:{f'{i}-{j}':dict(win=((.5 if v[i,j] is None else float(v[i,j]=='A'))+(.5 if v[j,i] is None else float(v[j,i]=='B')))/2) for i,j in PAIRS} for d,v in vs.items()}
        st=dict(aspect=aspect,admitted=True,opening=start,reserve=reserve,cost=engine.spent-start,invalid=bad)
        e.save(path,dict(state=st,base=base,votes=pairs));states.append(st)
    assert not engine.saved.unresolved()
    e.save(D/'completion.json',dict(decisions=states,calls=engine.calls,total_cost=engine.spent,finished=time.time()))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);assert (e.OUT/'expert/format-repair/completion.json').exists()
        asyncio.run(main())
