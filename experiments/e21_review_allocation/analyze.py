"""Score complete cells on the frozen questions. No network access or model calls."""
import collections,gzip,hashlib,json,itertools
from pathlib import Path
import numpy as np
import pandas as pd
from policy import canonical,decision,group_order,key,outcomes,parse,state,test
HERE=Path(__file__).resolve().parent
SEEDS=[2101,2102,2103]
BUDGETS=[0,.10,.25,.50,.75,1]
def read(name):return json.loads(gzip.decompress((HERE/name).read_bytes()))
def boot(values):
    v=np.asarray(values,dtype=float);n=len(v)
    if not n:return None
    rng=np.random.default_rng(212121)
    sims=np.concatenate([v[rng.integers(n,size=(250,n))].mean(axis=1) for _ in range(40)])
    return dict(mean=float(v.mean()),ci=np.quantile(sims,[.025,.975]).tolist())
def score_votes(v,g):
    d=decision(v);return d if g else 1-d
def selected(df,frac):
    k=int(len(df)*frac); groups=df.state.map(group_order)
    idx=df.assign(priority=groups).sort_values(['priority','tie']).index[:k]
    mask=df.index.isin(idx).astype(float)
    chance=np.zeros(len(df));remaining=k
    for group in [0,1,2]:
        ix=groups.to_numpy()==group;n=int(ix.sum())
        if n:
            chance[ix]=min(remaining,n)/n;remaining-=min(remaining,n)
    assert mask.sum()==k and np.isclose(chance.sum(),k)
    return mask,chance
def load_model(name,pairs):
    rows=[json.loads(s) for s in (HERE/(name+'.jsonl')).read_text().splitlines()]
    expected={(h,s) for r in pairs for i,h in enumerate(r['hashes']) for s in (SEEDS if i>=2 else SEEDS[:1])}
    result={(r['h'],r['seed']):r for r in rows}
    assert len(rows)==len(expected) and set(result)==expected,name+' incomplete'
    return result
def make_rows(pairs,raw,model,strict,rot,strength):
    second=(rot+1)%3;third=(rot+2)%3
    rows=[]
    for r in pairs:
        h=r['hashes'];gold=r['gold'];single=[raw[model][k,SEEDS[0]] for k in h[:2]]
        def draws(m):
            return [[raw[m][k,s] for k in h[2:]] for s in SEEDS]
        own=draws(model);other=draws('llama' if model=='qwen' else 'qwen')
        def votes(seq):return [parse(x['text'],strict=strict) for x in seq]
        def cost(seq):return sum(x['n_in']+x['n_out'] for x in seq)
        def outcost(seq):return sum(x['n_out'] for x in seq)
        initial,repeat,unused=map(votes,[own[rot],own[second],own[third]])
        scalar=[parse(x['text'],single=True,strict=strict) for x in single]
        base,review,switch,ind=outcomes(initial,repeat,scalar,gold)
        original=canonical(initial)
        cross=score_votes(original+canonical(votes(other[second])),gold)
        other_base=score_votes(canonical(votes(other[rot])),gold)
        same_order=[]
        for j in range(2):
            additional=[x if j==0 else 1-x for x in (repeat[j],unused[j]) if x is not None]
            same_order.append(score_votes(original+additional,gold))
        own_votes=[votes(x) for x in own]
        diffs=[[],[]]
        for i,j in itertools.permutations(range(3),2):
            for pos in (0,1):
                for swap in (0,1):
                    a=own_votes[i][pos];b=own_votes[j][pos^swap]
                    if a is not None and b is not None:diffs[swap].append(int(a!=(b^swap)))
        rows.append(dict(id=r['id'],category=r['category'],strength=strength.get(r['id'],0),bench=r['bench'],model=model,rot=rot,
            gold=gold,state=state(initial),tie=key(r['id']),base=base,repeat=review,switch=switch,independent=ind,
            cross=cross,other_base=other_base,same_order=float(np.mean(same_order)),valid=all(x is not None for x in initial+repeat+scalar),
            initial_tokens=cost(own[rot]),repeat_tokens=cost(own[second]),switch_tokens=cost(single),cross_tokens=cost(other[second]),
            initial_output=outcost(own[rot]),repeat_output=outcost(own[second]),switch_output=outcost(single),
            same_flip=np.mean(diffs[0]) if diffs[0] else np.nan,swapped_flip=np.mean(diffs[1]) if diffs[1] else np.nan))
    return pd.DataFrame(rows)
def summarize(df,budget=.25,detail=False):
    n=len(df);mask,expected=selected(df,budget);f=mask.mean()
    base=df.base.to_numpy();d=(df.repeat-df.base).to_numpy()
    target=base+mask*d;random=base+f*d
    out=dict(n=n,k=int(mask.sum()),base=float(base.mean()),target=float(target.mean()),random=float(random.mean()),
        expected_priority=float((base+expected*d).mean()),tokens_target=float((df.initial_tokens+mask*df.repeat_tokens).mean()),
        tokens_random=float((df.initial_tokens+f*df.repeat_tokens).mean()),delta=float((target-random).mean()))
    if not detail:return out
    gain=np.maximum(d,0);loss=np.maximum(-d,0)
    tokfrac=min(1,float((mask*df.repeat_tokens).sum()/df.repeat_tokens.sum()))
    out.update(ci=boot(target-random),vs_base=boot(target-base),vs_uniform_tokens=boot(target-(base+tokfrac*d)),
        expected_delta=boot((expected-f)*d),net_correct=float((target-base).sum()),gained=float((mask*gain).sum()),lost=float((mask*loss).sum()),
        target_output=float((df.initial_output+mask*df.repeat_output).mean()),random_output=float((df.initial_output+f*df.repeat_output).mean()),
        independent=float(df.independent.mean()),other_base=float(df.other_base.mean()),vs_independent=boot(target-df.independent))
    for action in ['switch','cross','same_order']:
        a=base+mask*(df[action].to_numpy()-base)
        out[action]=dict(acc=float(a.mean()),vs_repeat=boot(a-target))
        if action=='cross':out[action]['vs_other_base']=boot(a-df.other_base)
        if action in ('switch','cross'):
            out[action]['tokens']=float((df.initial_tokens+mask*df[action+'_tokens']).mean())
    out['states']={}
    for s,g in df.groupby('state'):
        diff=g.repeat-g.base
        out['states'][s]=dict(n=len(g),selected=int(mask[df.index.get_indexer(g.index)].sum()),base=g.base.mean(),repeat=g.repeat.mean(),
            switch=g.switch.mean(),cross=g.cross.mean(),gain=diff.clip(lower=0).sum(),loss=(-diff).clip(lower=0).sum(),net=boot(diff),switch_vs_repeat=boot(g.switch-g.repeat))
    out['same_flip']=float(df.same_flip.mean());out['swapped_flip']=float(df.swapped_flip.mean());out['excess_flip']=boot((df.swapped_flip-df.same_flip).dropna())
    return out
def run():
    test();pairs=read('pairs.json.gz');raw={m:load_model(m,pairs) for m in ['qwen','llama']}
    strength_path=HERE/'strength.json'
    if strength_path.exists():strength=json.loads(strength_path.read_text())
    else:
        strength={}
        for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
            r=json.loads(line);id=hashlib.sha256(r['prompt'].encode()).hexdigest()
            if any(x['id']==id and x['bench']=='helpsteer' for x in pairs):strength[id]=abs(r['preference_strength'])
        strength_path.write_text(json.dumps(strength,sort_keys=True))
    assert all(strength[r['id']]>0 for r in pairs if r['bench']=='helpsteer')
    assert all(v=='repeat' for v in json.loads((HERE/'frozen-rule.json').read_text()).values())
    cells={};curves=[];items=[];categories=[]
    for model in raw:
        for rot in range(3):
            for strict in ([False,True] if rot==0 else [False]):
                df=make_rows(pairs,raw,model,strict,rot,strength)
                if not strict:items.append(df)
                for b,g in df.groupby('bench'):
                    tag=f'{model}/{b}';cell=cells.setdefault(tag,{})
                    if strict:
                        cell['strict']=summarize(g,detail=True); continue
                    summary=summarize(g,detail=True)
                    cell['rotation'+str(rot)]=summary
                    if rot==0:
                        cell['complete_case']=summarize(g[g.valid],detail=True)
                        for f in BUDGETS:curves.append(dict(model=model,bench=b,budget=f,**summarize(g,f)))
                        cols=['category'] if b=='ppe' else ['strength','category']
                        for col in cols:
                            for value,subset in g.groupby(col):
                                # Apply the full-cohort policy first, then stratify its effect.
                                m,_=selected(g,.25);ix=g.index.get_indexer(subset.index)
                                d=(subset.repeat-subset.base).to_numpy()
                                categories.append(dict(model=model,bench=b,field=col,value=value,n=len(subset),selected=int(m[ix].sum()),delta_vs_random=np.mean((m[ix]-m.mean())*d)))
    pd.concat(items).to_csv(HERE/'decisions.csv.gz',index=False)
    pd.DataFrame(curves).to_csv(HERE/'budget-curves.csv',index=False);pd.DataFrame(categories).to_csv(HERE/'subgroups.csv',index=False)
    (HERE/'results.json').write_text(json.dumps(cells,indent=2,allow_nan=False))
    for k,v in cells.items():print(k,v['rotation0']['ci'])
if __name__=='__main__':run()
