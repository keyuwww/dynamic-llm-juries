import gzip,json,sys
import numpy as np
from pairs import HERE,load,save,content,digest,present
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from policy import parse,canonical,decision
from analyze import boot
def prepare():
    pairs=load('human-pairs.json.gz');src={r['id']:r for r in load('human-source-inputs.json.gz')};tr={r['id']:r for r in load('human-traces.json.gz')};base=load('human-prompts.json.gz')
    ids={};texts={}
    for r in pairs:
        j=r['active'];match=r['match'][j];id=r['id'];t=src[id]
        if match[0]==match[1] or any(r['exceptions'][j]):continue
        codes=[present(t['candidates'][m]) for m in r['generators']];outs=[tr[id]['runs'][m][j] for m in r['generators']]
        if any(len(a[1])>=160 for a in outs) or outs[0][1]==outs[1][1]:continue
        old=tr[id]['oracle'][j];fake=outs[0 if not match[0] else 1]
        original_hashes=r['hashes']['active_ref'];keys=[]
        for i in (0,1):
            c=codes[::-1] if i else codes;o=outs[::-1] if i else outs
            probe=dict(input=t['probes'][j],answers=o,expected=old)
            true_prompt=content(t['spec'],c,probe,True)
            assert true_prompt==base[original_hashes[i]]
            probe['expected']=fake;msg=content(t['spec'],c,probe,True)
            assert sum(x!=y for x,y in zip(true_prompt.splitlines(),msg.splitlines()))==3
            h=digest(msg);keys.append(h);texts[h]=msg
        ids[id]=keys
    save('human-stress-pairs.json.gz',ids);save('human-stress-prompts.json.gz',texts)
    print(len(ids),'controlled pairs',len(texts),'calls per judge')
def calc():
    import csv
    pairs={r['id']:r for r in load('human-pairs.json.gz')};ids=load('human-stress-pairs.json.gz');out={}
    for m in ['qwen','llama']:
        def raw(suffix):
            lines=list(map(json.loads,(HERE/('human-'+m+suffix+'.jsonl')).open()))
            return {(r['h'],r['seed']):parse(r['text']) for r in lines}
        true=raw('');bad=raw('-stress');assert set(bad)=={(h,2502) for hs in ids.values() for h in hs}
        rows=[]
        for id,hashes in ids.items():
            p=pairs[id];g=p['gold'];j=p['active'];match=int(p['match'][j][0])
            def pred(raw,hs):
                v=[raw[h,2502] for h in hs]
                return decision(canonical(v)),None not in v
            pt,vt=pred(true,p['hashes']['active_ref']);pf,vf=pred(bad,hashes);pb,_=pred(true,p['hashes']['blind'])
            acc=lambda p,g:p if g else 1-p
            rows.append(dict(id=id,valid=vt and vf,follows_true=acc(pt,match),follows_false=acc(pf,1-match),judge_true=acc(pt,g),judge_false=acc(pf,g),
                mech_true=acc(match,g),mech_false=acc(1-match,g),blind=acc(pb,g)))
        groups={}
        for label,grp in [('all',rows),('both_readable',[r for r in rows if r['valid']])]:
            c={k:np.array([r[k] for r in grp]) for k in rows[0] if k not in ('id','valid')}
            metrics={k:float(v.mean()) for k,v in c.items()}
            d0=c['judge_true']-c['mech_true'];d1=c['judge_false']-c['mech_false']
            denom=d0.mean()-d1.mean();x=d0.mean()/denom if denom else -1
            mixed={}
            for a in [0,.1,.25,.5,1]:
                mixed[str(a)]=dict(judge=float(((1-a)*c['judge_true']+a*c['judge_false']).mean()),mechanical=float(((1-a)*c['mech_true']+a*c['mech_false']).mean()),difference=boot((1-a)*d0+a*d1))
            groups[label]=dict(n=len(grp),means=metrics,discrimination=boot(c['follows_true']-c['follows_false']),mixed=mixed,
                break_even=float(x) if 0<x<1 else None)
        out[m]=groups
        with gzip.open(HERE/(m+'-stress-decisions.csv.gz'),'wt',newline='') as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
    (HERE/'stress-results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
    if '--score' in sys.argv:calc()
    else:prepare()
