import csv,gzip,json,sys
import numpy as np
from pairs import HERE,load
from collect import plan
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from policy import parse,canonical,state,decision
from analyze import boot

def utility(v,gold):
    return v if gold else 1-v
def pick(match,fallback,gold):
    a,b=match
    return float(bool(a)==bool(gold)) if a!=b else fallback
def probability(priority,k):
    p=np.zeros(len(priority));remaining=k
    for level in sorted(set(priority),reverse=True):
        ix=np.asarray(priority)==level
        if remaining:
            amount=min(remaining,int(ix.sum()));p[ix]=amount/ix.sum();remaining-=amount
    assert abs(p.sum()-k)<1e-8
    return p
def credits(bench,m,pairs):
    records=[json.loads(l) for l in (HERE/(bench+'-'+m+'.jsonl')).open()]
    raw={(r['h'],r['seed']):r for r in records}
    assert len(raw)==len(records) and set(raw)=={j[:2] for j in plan(bench)}
    s=2401 if bench=='mbpp' else 2501;rows=[]
    for p in pairs:
        g=p['gold']
        def round_(kind,seed):return [parse(raw[h,seed]['text']) for h in p['hashes'][kind]]
        def acc(v):return utility(decision(canonical(v)),g)
        initial=round_('blind',s);repeat=round_('blind',s+1);b=acc(repeat);st=state(initial);active=p['active']
        r=dict(id=p['id'],gold=g,initial=acc(initial),blind=b,split=int(st.startswith('split')),missing=int(st=='missing'),
            divergence=int(p['divergences']>0),resolved_votes=utility(decision(canonical(initial)+canonical(repeat)),g))
        for mode,j in [('random',0),('active',active)]:
            match=p['match'][j]
            cert=match[0]!=match[1]
            e=round_(mode+'_ref',s+1);o=round_(mode+'_output',s+1)
            r.update({mode+'_ref':acc(e),mode+'_output':acc(o),mode+'_mech':pick(match,b,g),
                mode+'_mech_initial':pick(match,r['initial'],g),mode+'_alone':pick(match,.5,g),
                mode+'_certificate':int(cert),mode+'_mechanical_wrong':int(cert and pick(match,b,g)==0),
                mode+'_runtime':pick([not x for x in p['exceptions'][j]],b,g),
                mode+'_hybrid':pick(match,acc(e),g),mode+'_invalid':int(None in e)})
        successes=np.asarray(p['match']).sum(0)
        all_winner=(float(int(successes[0]>successes[1])==g) if successes[0]!=successes[1] else b)
        r.update(all_ref=all_winner,uniform_mech=np.mean([pick(x,b,g) for x in p['match']]),blind_invalid=int(None in repeat))
        rows.append(r)
    return rows
def paired(rows,a,b):return boot([r[a]-r[b] for r in rows])
def summarize(rows):
    from statistics import mean
    names=['initial','blind','resolved_votes','random_output','random_ref','random_alone','random_mech','random_mech_initial','active_output','active_ref','active_mech','active_alone','active_runtime','active_hybrid','all_ref','uniform_mech']
    contrasts=[('random_ref','blind'),('random_ref','random_mech'),('random_mech','blind'),('active_mech','random_mech'),('active_mech','uniform_mech'),('active_ref','active_mech'),('active_ref','active_output'),('active_output','blind'),('active_mech','blind'),('active_ref','random_ref'),('active_mech','active_runtime'),('all_ref','active_mech'),('active_hybrid','active_mech')]
    n=len(rows);k=n//4
    res=dict(n=n,accuracy={v:mean(r[v] for r in rows) for v in names},contrasts={a+'-'+b:paired(rows,a,b) for a,b in contrasts},
        counts={v:sum(r[v] for r in rows) for v in ['split','divergence','random_certificate','active_certificate','random_mechanical_wrong','active_mechanical_wrong','blind_invalid','active_invalid','random_invalid']},conditional={})
    for mode in ['active','random']:
        for cert in [0,1]:
            sub=[r for r in rows if r[mode+'_certificate']==cert]
            if sub:res['conditional'][mode+'-'+str(cert)]=dict(n=len(sub),judge=mean(r[mode+'_ref'] for r in sub),rule=mean(r[mode+'_mech'] for r in sub),delta=paired(sub,mode+'_ref',mode+'_mech'))
    base=np.array([r['blind'] for r in rows]);gain=np.array([r['active_mech']-r['blind'] for r in rows])
    priority={'uniform':[0]*n,'judge':[r['split'] for r in rows],'program':[r['divergence'] for r in rows],
        'both':[2*r['divergence']+r['split'] for r in rows]}
    res['budget']={}
    for name,pr in priority.items():
        sel=probability(pr,k)
        res['budget'][name]=dict(k=k,accuracy=float(np.mean(base+sel*gain)),vs_random=boot((sel-k/n)*gain))
    return res
def main(bench):
    pairs=load(bench+'-pairs.json.gz');allrows={m:credits(bench,m,pairs) for m in ['qwen','llama']}
    out={m:summarize(rr) for m,rr in allrows.items()}
    for m,rr in allrows.items():
        for r in rr:r['judge']=m
    out['model_comparison']={k:boot([r[k]-s['blind'] for r,s in zip(allrows['llama'],allrows['qwen'])]) for k in ['active_ref','active_mech','random_ref']}
    with gzip.open(HERE/(bench+'-decisions.csv.gz'),'wt',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(allrows['qwen'][0]));w.writeheader()
        for rr in allrows.values():w.writerows(rr)
    (HERE/(bench+'-results.json')).write_text(json.dumps(out,indent=2,allow_nan=False))
    for m in ['qwen','llama']:
        c=out[m];print(m,c['n'],{k:round(c['contrasts'][k]['mean']*100,2) for k in ['random_ref-blind','random_ref-random_mech','active_mech-random_mech','active_ref-active_mech']})
if __name__=='__main__':main(sys.argv[1])
