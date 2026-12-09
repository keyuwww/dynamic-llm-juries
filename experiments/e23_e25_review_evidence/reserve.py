"""Verify the initially sampled hidden winner against additional unseen tests and reversed execution order."""
import csv,gzip,json,sys
from collections import Counter
from pathlib import Path
from pairs import HERE,load,save,key
from sources import CACHE,DATA
def prepare():
    jobs=[]
    for bench in ['mbpp','human']:
        _,_,name,_=DATA[bench];all_source={r['task_id']:r for r in map(json.loads,gzip.decompress((CACHE/(name+'.gz')).read_bytes()).splitlines())}
        initial={r['id']:r for r in load(bench+'-source-inputs.json.gz')}
        for pair in load(bench+'-pairs.json.gz'):
            id=pair['id'];t=initial[id];original=all_source[id]
            enc=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True)
            blocked={enc(x) for x in original['base_input']+t['probes']+t['hidden']}
            remaining=sorted({enc(a) for a in original['plus_input'] if enc(a) not in blocked and len(enc(a))<=520},key=lambda a:key(id+'|reserve|'+a))[:32]
            assert blocked.isdisjoint(remaining)
            jobs.append(dict(id=id,entry=t['entry'],ref=t['ref'],candidates={m:t['candidates'][m] for m in pair['generators']},
                probes=[],hidden=[json.loads(a) for a in remaining]+(t['probes']+t['hidden'])[::-1],reserve_n=len(remaining)))
    save('audit-source-inputs.json.gz',jobs)
def summarize(bench):
    import numpy as np
    sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
    from analyze import boot
    tr={r['id']:r for r in load('audit-traces.json.gz')};inputs={r['id']:r for r in load('audit-source-inputs.json.gz')};original={r['id']:r for r in load(bench+'-traces.json.gz')}
    labels={};counts=Counter();n_inputs=0;changed=0
    for pair in load(bench+'-pairs.json.gz'):
        id=pair['id'];n=inputs[id]['reserve_n'];r=tr[id];o=original[id];a,b=pair['generators']
        if not r['oracle'] or not r['runs'][a] or not r['runs'][b]:
            counts['unscorable']+=1;continue
        identical=all([t[0] for t in x[n:]][::-1]==[t[0] for t in y] for x,y in [(r['oracle'],o['oracle']),(r['runs'][a],o['runs'][a]),(r['runs'][b],o['runs'][b])])
        changed+=not identical
        if not n:counts['no_unused_inputs']+=1;continue
        n_inputs+=n
        num=[sum(t[0]==gold[0] for t,gold in zip(r['runs'][m][:n],r['oracle'][:n])) for m in [a,b]]
        if num[0]==num[1]:counts['tied_on_reserve']+=1;continue
        winner=int(num[0]>num[1]);labels[id]=winner
        counts['same_winner' if winner==pair['gold'] else 'opposite_winner']+=1
    out=dict(counts=dict(counts),tested_reserve_inputs=n_inputs,changed_reversed_order=changed,judges={})
    rows=list(csv.DictReader(gzip.open(HERE/(bench+'-decisions.csv.gz'),'rt')))
    for m in ['qwen','llama']:
        g=[r for r in rows if r['judge']==m and r['id'] in labels]
        def outcome(r,k):return float(r[k]) if labels[r['id']]==int(r['gold']) else 1-float(r[k])
        out['judges'][m]={a+'-'+b:boot([outcome(r,a)-outcome(r,b) for r in g]) for a,b in [('random_ref','blind'),('active_mech','random_mech'),('active_ref','active_mech'),('random_ref','random_mech')]}
    (HERE/(bench+'-reserve.json')).write_text(json.dumps(out,indent=2));print(bench,out['counts'],'changed re-executions',changed)
if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:summarize(sys.argv[1])
