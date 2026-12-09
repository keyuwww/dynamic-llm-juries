"""Three irreversible conditional mutations of a two-step review procedure."""
from collections import defaultdict
from pathlib import Path
import ast,asyncio,csv,fcntl,hashlib,itertools,json,random,time
import numpy as np
from report import D,load,rho
from ties import e,prepare,PAIRS,decode
from triage import vote,rank

DEST=D/'procedure'
TASKS=('tc','pc','newsroom','summeval','webnlg')
ACTIONS=('closest','touch either','touch higher','touch lower','disjoint')
EVENTS=('tie resolved','tie persists','strict confirmed','strict split','strict reversed')
def hanna_manifest():
    paths=[Path('/private/tmp/e17-hanna-'+s+'.csv') for s in ('stories','metrics')]
    labels=defaultdict(list);group=defaultdict(list);src_by_model=defaultdict(list)
    for r in csv.DictReader(paths[0].open()):
        ident=int(r['Story ID']);labels[ident].append(int(r['Relevance']))
        if len(labels[ident])==1:
            group[r['Prompt'].strip()].append((ident,r['Model'],r['Story'].strip()));src_by_model[r['Model']].append(ident)
    metrics={}
    for r in csv.DictReader(paths[1].open()):
        ids=sorted(src_by_model[r['Model']])
        human=ast.literal_eval(r['Relevance'])
        assert len(ids)==len(human)==96 and all(abs(np.mean(labels[i])-v)<1e-6 for i,v in zip(ids,human))
        models=[ast.literal_eval(r[f'ChatGPT RE {j}']) for j in range(1,5)]
        for k,i in enumerate(ids):metrics[i]=[float(v[k]) for v in models]
    docs={};seen=set();sources=set()
    for prompt,arr in sorted(group.items()):
        if e.norm(prompt) in sources:continue
        arr=arr.copy();random.Random('17'+prompt).shuffle(arr);picked=[];local=set()
        for i,model,text in arr:
            key=e.norm(text)
            if not key or key in seen or key in local:continue
            picked.append((i,model,text));local.add(key)
            if len(picked)==4:break
        if len(picked)!=4:continue
        key=hashlib.sha256(prompt.encode()).hexdigest()[:16];seen.update(local);sources.add(e.norm(prompt))
        docs[key]=dict(source=prompt,texts=[v[2] for v in picked],ids=[v[0] for v in picked],
                       gold=[float(np.mean(labels[v[0]])) for v in picked],published=[metrics[v[0]] for v in picked])
    assert all(len(x)==3 for x in labels.values()) and len(metrics)==1056
    return dict(data=docs,input_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},validated_released_human_scores=len(metrics))

def next_choices(original,first_vote,order):
    """Deliberately accepts no other outcome; opts contain the actual second edge."""
    margin=[abs(original[i]-original[j]) for i,j in PAIRS];edges=sorted(order,key=lambda z:margin[z])
    first=edges[0];left,right=PAIRS[first];p=vote(original,left,right)
    if original[right]>original[left] or (p==.5 and order.index(first)%2):left,right=right,left
    if p==.5:event=0 if first_vote!=.5 else 1
    else:event=3 if first_vote==.5 else 2 if first_vote==p else 4
    remaining=edges[1:]
    def pick(test):return next(z for z in remaining if test(set(PAIRS[z])))
    choices=[remaining[0],pick(lambda s:bool(s&{left,right})),pick(lambda s:left in s),pick(lambda s:right in s),pick(lambda s:not s&{left,right})]
    return first,event,choices
def cases(name,docs,base,votes):
    out=[]
    for d,row in sorted(docs.items()):
        y=row['gold'];a=np.array([vote(base[d],i,j) for i,j in PAIRS]);b=np.array([votes[d][f'{i}-{j}']['win'] for i,j in PAIRS])
        order=list(range(6));random.Random('e17'+d).shuffle(order)
        first=min(order,key=lambda k:abs(base[d][PAIRS[k][0]]-base[d][PAIRS[k][1]]))
        check,event,ix=next_choices(base[d],b[first],order);assert first==check and first not in ix
        out.append(dict(d=d,task=name,cat=row.get('category',''),event=event,first=first,actions=ix,pay=[rho(y,rank(a,b,[first,j])) for j in ix],
                        original=rho(y,base[d]),full=rho(y,rank(a,b,range(6))),texts=[e.norm(x) for x in [row['source'],*row['texts']]]))
    return out
def donor(k):
    root=D/('external' if k=='webnlg' else 'ties');dir=root/k
    if k=='webnlg':
        m=load(root/'manifest.json');docs=m['data'];base=load(root/'baseline.json')['scores'];plans=m['plans']
    else:docs,base,plans=prepare(k)
    votes={}
    for slug in plans:votes.update(load(dir/(slug+'-test.json'))['standard'])
    return cases(k,docs,base,votes)
def fit(by,target_texts):
    sets=[[],[]];donors={};dropped=0
    for name,rows in by.items():
        groups=defaultdict(list)
        for r in rows:
            if target_texts.intersection(r['texts']):dropped+=1;continue
            groups[r['cat']].append(r)
        donors[name]=[[],[]]
        for cat,group in sorted(groups.items()):
            random.Random('17split'+name+cat).shuffle(group)
            n=max(1,min(len(group)-1,round(.6*len(group))))
            for j,part in enumerate((group[:n],group[n:])):
                sets[j].extend(part);donors[name][j].extend([r['d'] for r in part])
    def macro(rows,policy):
        scores=defaultdict(list)
        for r in rows:scores[r['task']].append(r['pay'][policy[r['event']]])
        return float(np.mean([np.mean(v) for v in scores.values()]))
    rules=[(i,)*5 for i in range(5)]
    baseline=max(rules,key=lambda p:macro(sets[0],p));tree=[baseline];used=set();history=[]
    for rnd in range(3):
        opts=[]
        for event in sorted(set(range(5))-used):
            for a in range(5):
                if a==tree[-1][event]:continue
                p=list(tree[-1]);p[event]=a;opts.append((tuple(p),event))
        p,event=max(opts,key=lambda x:macro(sets[0],x[0]))
        if macro(sets[0],p)<=macro(sets[0],tree[-1])+1e-12:break
        assert all(tree[-1][i]==p[i] for i in range(5) if i!=event)
        used.add(event);tree.append(p);history.append(dict(event=EVENTS[event],action=ACTIONS[p[event]]))
    static=max(rules,key=lambda p:macro(sets[1],p))
    adaptive=max(tree,key=lambda p:macro(sets[1],p))
    return dict(static=static,adaptive=adaptive,ancestry=tree,mutations=history,train=[macro(sets[0],p) for p in tree],dev=[macro(sets[1],p) for p in tree],selected=tree.index(adaptive),donors=donors,excluded=dropped)
def score(rows,fr):
    out=[]
    for r in rows:
        a=fr['adaptive'][r['event']];s=fr['static'][r['event']]
        out.append(dict(d=r['d'],event=r['event'],adaptive=r['pay'][a],static=r['pay'][s],closest=r['pay'][0],changed=r['actions'][a]!=r['actions'][s],full=r['full'],original=r['original']))
    return out

def freeze():
    DEST.mkdir(exist_ok=True)
    m=hanna_manifest(); e.save(DEST/'hanna.json',m)
    groups={k:donor(k) for k in TASKS}
    freeze={}
    for k in (*TASKS,'hanna'):
        if k=='hanna':blocked={e.norm(x) for r in m['data'].values() for x in [r['source'],*r['texts']]}
        else:blocked={s for r in groups[k] for s in r['texts']}
        fr=fit({n:xs for n,xs in groups.items() if n!=k},blocked)
        freeze[k]=fr
        if k in groups:e.save(DEST/(k+'-results.json'),score(groups[k],fr))
    e.save(DEST/'freeze.json',freeze)
async def collect():
    assert (DEST/'freeze.json').exists();docs=load(DEST/'hanna.json')['data']
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    opening=engine.spent
    requests=[]
    for d,v in docs.items():
        for i,text in enumerate(v['texts']):
            prompt=('Rate how relevant the story is to the writing prompt on a scale from 1 (very poor) to 5 (excellent).\nWriting prompt:\n'+v['source']+
                    '\nStory:\n'+text+'\nReturn one integer from 1 to 5.')
            requests.append((d,(i,),prompt,32))
        for i,j in PAIRS:
            for a,b in ((i,j),(j,i)):
                prompt=('Compare these two stories solely on relevance to the writing prompt. Which is better?\nWriting prompt:\n'+v['source']+
                        '\nCandidate A:\n'+v['texts'][a]+'\nCandidate B:\n'+v['texts'][b]+'\nReturn only A or B.')
                requests.append((d,(a,b),prompt,16))
    chat=engine.clients['9b'];reserve=0.
    for _,_,p,cap in requests:
        x=chat.renderer.build_generation_prompt([dict(role='user',content=p)])
        size=x.length() if callable(x.length) else x.length;reserve+=(size*.30+cap*.807)/1e6
    if opening+reserve>5.94:
        e.save(DEST/'completion.json',dict(admitted=False,opening=opening,reserve=reserve,total_cost=engine.spent,calls=engine.calls,finished=time.time()));return
    async def ask(p,cap):
        if time.time()>e.DEADLINE-60:raise RuntimeError('Deadline')
        r=await engine.call('9b',[dict(role='user',content=p)],dict(phase='e17-scalar' if cap==32 else 'e17-pair'),max_tokens=cap)
        return r['response']['outputs'][0]['text'].strip()
    raw=await asyncio.gather(*(ask(p,cap) for _,_,p,cap in requests))
    base={d:[None]*4 for d in docs};direct=defaultdict(dict);bad=0
    for (d,ix,_,cap),r in zip(requests,raw):
        if cap==32:
            v=e.parse(r);base[d][ix[0]]=v if v is not None else 3;bad+=int(v is None)
        else:
            v=decode(r);direct[d][ix]=v;bad+=int(v is None)
    assert bad<=.05*len(requests)
    votes={}
    for d,dv in direct.items():
        votes[d]={}
        for i,j in PAIRS:
            left,right=dv[i,j],dv[j,i];win=((.5 if left is None else float(left=='A'))+(.5 if right is None else float(right=='B')))/2
            votes[d][f'{i}-{j}']=dict(win=win,outputs=[left,right])
    e.save(DEST/'observations.json',dict(base=base,votes=votes,invalid=bad))
    e.save(DEST/'hanna-results.json',score(cases('hanna',docs,base,votes),load(DEST/'freeze.json')['hanna']))
    e.save(DEST/'completion.json',dict(admitted=True,opening=opening,reserve=reserve,total_cost=engine.spent,calls=engine.calls,finished=time.time()))
if __name__=='__main__':
    import sys
    if '--freeze' in sys.argv:freeze()
    else:
        with (e.OUT/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);assert (e.OUT/'expert/completion.json').exists()
            asyncio.run(collect())
