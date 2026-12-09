"""Category-separated external replication from the WebNLG organizers' release."""
import asyncio
import csv
import fcntl
import hashlib
import random
import re
from collections import defaultdict
from ties import e, main as run_ties
D=e.OUT/'external'
def manifest():
    path=e.HERE/'webnlg.csv';groups=defaultdict(list)
    for r in csv.DictReader(path.open()):
        mr='\n'.join(sorted(t.strip() for t in re.split(r'<br\s*/?>',r['mr'],flags=re.I)))
        groups[mr].append(r)
    data={};seen_output=set();seen_input=set();cats=defaultdict(list)
    for mr,rows in sorted(groups.items()):
        key=e.norm(mr)
        if key in seen_input:continue
        rs=rows.copy();random.Random('web15'+mr).shuffle(rs)
        chosen=[];tokens=set()
        for r in rs:
            t=e.norm(r['text'])
            if not t or t in seen_output or t in tokens:continue
            chosen.append(r);tokens.add(t)
            if len(chosen)==4:break
        if len(chosen)<4:continue
        doc=hashlib.sha256(mr.encode()).hexdigest()[:16];cat=rows[0]['category']
        assert all(r['category']==cat for r in rows)
        seen_input.add(key);seen_output.update(tokens);cats[cat].append(doc)
        data[doc]=dict(category=cat,source='Facts:\n'+mr,texts=[r['text'] for r in chosen],gold=[float(r['semantics']) for r in chosen])
        assert all(1<=g<=3 for g in data[doc]['gold'])
    categories=sorted(cats);random.Random(1512).shuffle(categories);plans={}
    for f in range(3):
        test=categories[f::3];remain=sorted(set(cats)-set(test))
        random.Random(1512+f).shuffle(remain);dev=remain[:2]
        train=[]
        for cat in remain[2:]:
            ds=cats[cat].copy();random.Random(cat+str(f)).shuffle(ds);train+=ds[:4]
        plans[f'webnlg-{f}']=dict(train=train,dev=sum((cats[c] for c in dev),[]),test=sum((cats[c] for c in test),[]))
        catsets=[{data[d]['category'] for d in ids} for ids in plans[f'webnlg-{f}'].values()]
        assert sum(map(len,catsets))==len(set.union(*catsets))==15
    return dict(data=data,plans=plans,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
async def main():
    D.mkdir(exist_ok=True);m=manifest();e.save(D/'manifest.json',m)
    prior=e.load(e.OUT/'ties/completion.json')
    if 5.94-prior['total_cost']<1.10:
        e.save(D/'skipped.json',dict(reason='Frozen reserve',opening=prior['total_cost']));return
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    base={}
    async def score(doc,text):
        if e.time.time()>e.DEADLINE-60:raise RuntimeError('WebNLG deadline')
        prompt=('Rate the semantic fidelity of the text to the supplied facts on a scale from 1 (very poor) to 5 (excellent).\n'
                +doc['source']+'\nText:\n'+text+'\nReturn one integer from 1 to 5.')
        raw=await engine.call('9b',[dict(role='user',content=prompt)],dict(phase='webnlg-original'),max_tokens=32)
        return e.parse(raw['response']['outputs'][0]['text'])
    for d,doc in m['data'].items():
        scores=await asyncio.gather(*(score(doc,t) for t in doc['texts']));base[d]=scores
    invalid=sum(x is None for vs in base.values() for x in vs)
    if invalid>.05*4*len(base):raise RuntimeError('WebNLG format failure')
    base={d:[3 if x is None else x for x in vs] for d,vs in base.items()}
    e.save(D/'baseline.json',dict(scores=base,invalid=invalid))
    await run_ties(tasks=('webnlg',),destination=D,load_task=lambda task:(m['data'],base,m['plans']),minimum=0)
if __name__=='__main__':
    import sys
    if '--check' in sys.argv:
        m=manifest();print(len(m['data']),[list(map(len,v.values())) for v in m['plans'].values()])
    else:
        with (e.OUT/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);asyncio.run(main())
