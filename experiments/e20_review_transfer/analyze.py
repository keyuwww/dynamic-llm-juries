"""Score complete cells, pairing each method on identical questions before bootstrapping."""
from collections import Counter
import json,sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from prepare import HERE,EX,DATA,load,KEYS,seq
from common import parse_verdict
from run_xb_judges import parse_pair
from local import local_plan

def boot(values,groups):
    data=pd.DataFrame({'v':values,'g':groups}).groupby('g').v.agg(['sum','count'])
    picks=np.random.default_rng(20201116).integers(len(data),size=(10000,len(data)))
    sims=data['sum'].to_numpy()[picks].sum(axis=1)/data['count'].to_numpy()[picks].sum(axis=1)
    return dict(delta=float(np.mean(values)),ci=np.quantile(sims,[.025,.975]).tolist())

def row_metrics(gold,sa,sb,ab,ba):
    unresolved=sa is None or sb is None or sa==sb
    scalar=.5 if unresolved else float(sa==gold)
    direct=(int(ab==gold)+int(ba==1-gold))/2  # missing vote gives zero
    conflict=ab is None or ba is None or ab==ba
    hybrid=direct if unresolved else scalar
    reverse=scalar if conflict else direct
    return dict(sa=sa,sb=sb,ab=ab,ba=ba,unresolved=unresolved,scalar=scalar,direct=direct,
        hybrid=hybrid,reverse=reverse,conflict=conflict,invalid=sum(v is None for v in (sa,sb,ab,ba)))
def tests():
    assert row_metrics(1,1,1,1,0)['hybrid']==1
    assert row_metrics(0,0,1,1,0)['hybrid']==1
    assert row_metrics(1,1,0,0,1)['hybrid']==1
    assert row_metrics(0,None,0,1,1)['hybrid']==.5
    assert row_metrics(1,0,0,None,None)['direct']==0
    for gold in [0,1]:
        a=row_metrics(gold,1,0,0,1)
        b=row_metrics(1-gold,0,1,1,0)
        assert [a[k] for k in ('direct','scalar','hybrid','reverse')]==[b[k] for k in ('direct','scalar','hybrid','reverse')]
def summarize(z):
    r=float(z.unresolved.mean()); v=z[['scalar','direct','hybrid','reverse']].mean().to_dict()
    direct=z.direct.to_numpy();s=z.scalar.to_numpy();h=z.hybrid.to_numpy()
    random=(1-r)*s+r*direct
    hits=z.loc[z.unresolved,'direct']
    v.update(n=len(z),groups=z.group.nunique(),ties=int(z.unresolved.sum()),tie_rate=r,random=float(random.mean()),
        reviewer_on_ties=float(hits.mean()) if len(hits) else None,
        scalar_on_strict=float(z.loc[~z.unresolved,'scalar'].mean()) if r<1 else None,
        direct_on_strict=float(z.loc[~z.unresolved,'direct'].mean()) if r<1 else None,
        position_conflicts=float(z.conflict.mean()),invalid=int(z.invalid.sum()),calls_per_pair=2+2*r)
    for base,col in [('direct',direct),('scalar',s),('random',random),('reverse',z.reverse.to_numpy())]:
        v['vs_'+base]=boot(h-col,z.group)
    return v
def vote(raw,single):
    return parse_verdict(raw) if single else parse_pair(raw)
def hosted_calls():
    db=sqlite3.connect(HERE/'hosted.sqlite')
    out={}
    for m,h,p in db.execute("select model,h,response from jobs where state='done'"):
        r=json.loads(p)
        out.setdefault(m,{})[h]=r['outputs'][0]['text']
    return out
def lines(path):return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
def alias_summary(z):
    # Four votes per pair: AB, BA in normal and relabeled presentation. Decode labels back to positions before scoring.
    n=len(z)
    first_orig=(z.ab.mean()+z.ba.mean())/2
    first_swap=1-(z.alt_ab.mean()+z.alt_ba.mean())/2
    orig=z.direct
    swap=(z.alt_ab.eq(1-z.gold).astype(int)+z.alt_ba.eq(z.gold).astype(int))/2
    alt_h=np.where(z.unresolved,swap,z.scalar)
    return dict(n=n,first_normal=float(first_orig),first_swapped=float(first_swap),
                letter_a_normal=float(first_orig),letter_a_swapped=float(1-first_swap),
                direct_original=float(orig.mean()),direct_swapped=float(swap.mean()),
                accuracy_change=boot(swap-orig,z.group),hybrid_original=float(z.hybrid.mean()),
                hybrid_swapped=float(alt_h.mean()),label_stability=float((z.ab.eq(z.alt_ab).mean()+z.ba.eq(z.alt_ba).mean())/2))
def run():
    tests();pairs=load('pairs.json.gz')
    archived={}
    for b in ['judgebench','rb2','alpacafarm']:
        data=pd.read_pickle(DATA/f'{b}_decisions.pkl')
        for m in ['nemotron3-nano-30b','qwen3.5-4b']:
            sub=data[data.judge.eq(m)&data.condition.eq('none')]
            assert sub.key.is_unique
            archived[b,m]={r.key:int(r.verdict) if r.parsed else None for r in sub.itertuples()}
    hosted=hosted_calls()
    if 'qwen3.5-4b/backfill' in hosted:
        hosted.setdefault('qwen3.5-4b',{}).update(hosted['qwen3.5-4b/backfill'])
    gpu=lines(HERE/'nano-bf16.jsonl')
    if gpu:
        assert len({r['h'] for r in gpu})==len(gpu)
        hosted['nemotron3-nano-30b']={r['h']:r['text'] for r in gpu if 'text'in r}
    modal_llama=lines(HERE/'llama3b-bf16.jsonl')
    if modal_llama:
        assert len({r['h'] for r in modal_llama})==len(modal_llama)
        hosted['llama-3b-bf16']={r['h']:r['text'] for r in modal_llama}
    local_votes={m:{r['k']:r['answer'] for r in lines(HERE/f) if 'answer' in r}
                 for m,f in [('llama-1b','llama.jsonl'),('llama-3b','llama3b.jsonl')]}
    _,map_local=local_plan()
    results=[];coverage=[];summary={};alias={}
    for model,mode in [('nemotron3-nano-30b','mixed'),('nemotron3-nano-30b','fresh'),('nemotron-3.5-lightning','fresh'),('qwen3.5-4b','mixed'),('qwen3.5-4b','fresh'),('llama-1b','local'),('llama-3b','local'),('llama-3b-bf16','fresh')]:
        for b in ['judgebench','rb2','alpacafarm','bff_repeat']:
            records=[r for r in pairs if r['bench']==b and (mode!='local' or r['local'])]
            if not records or (model=='nemotron3-nano-30b' and b=='bff_repeat' and mode=='mixed'):continue
            rows=[]
            for r in records:
                votes=[];extra={}
                if mode=='local':
                    llama=local_votes[model]
                    keys=map_local[r['id']]
                    if not all(k in llama for k in keys):continue
                    votes=[int(llama[k] in ['YES','A']) for k in keys[:4]]
                    if len(keys)>4:extra=dict(alt_ab=int(llama[keys[4]]=='A'),alt_ba=int(llama[keys[5]]=='A'))
                else:
                    for i,(h,key) in enumerate(zip(r['hashes'],r['cached'])):
                        if mode=='mixed' and key:
                            assert key in archived[b,model];votes.append(archived[b,model][key])
                        elif h in hosted.get(model,{}):votes.append(vote(hosted[model][h],i<2))
                        else:break
                if len(votes)<4:continue
                rows.append(dict(model=model,mode=mode,bench=b,id=r['id'],group=r['group'],category=r['cat'],gold=r['gold'],**row_metrics(r['gold'],*votes),**extra))
            key=f'{model}/{mode}/{b}'
            coverage.append(dict(key=key,complete=len(rows),expected=len(records)))
            if len(rows)!=len(records):continue
            results+=rows;z=pd.DataFrame(rows)
            summary[key]=summarize(z)
            cell=summary[key]
            valid=z[z.invalid==0]
            if len(valid):
                cell['valid_only']=dict(n=len(valid),direct=boot(valid.hybrid-valid.direct,valid.group),scalar=boot(valid.hybrid-valid.scalar,valid.group))
            revotes=hosted.get(model+'/revote',{})
            if revotes and all(h in revotes for rec in records for h in rec['hashes'][2:]):
                rank=sorted(range(len(z)),key=lambda j:(not z.iloc[j].conflict,seq('equal-budget|'+z.iloc[j].id)))
                chosen=set(rank[:int(z.unresolved.sum())])
                extra=z.direct.copy()
                for j in chosen:
                    pair=records[j]; ab=vote(revotes[pair['hashes'][2]],False);ba=vote(revotes[pair['hashes'][3]],False)
                    raw=[z.iloc[j].ab,1-z.iloc[j].ba,ab,None if ba is None else 1-ba]
                    raw=[v for v in raw if pd.notna(v)]
                    wins=sum(v==pair['gold'] for v in raw)
                    extra.iloc[j]=float(wins>len(raw)/2)+.5*float(wins==len(raw)/2) if raw else 0.
                cell['equal_budget']=dict(direct_accuracy=float(extra.mean()),extra_reviews=len(chosen),hybrid_advantage=boot(z.hybrid-extra,z.group))
            if 'alt_ab'in z:alias[f'{model}/{b}']=alias_summary(z.dropna(subset=['alt_ab','alt_ba']))
    out=pd.DataFrame(results);out.to_csv(HERE/'pair-results.csv',index=False)
    (HERE/'analysis.json').write_text(json.dumps(dict(cells=summary,coverage=coverage,alias=alias),indent=2,allow_nan=False))
    if len(out):
        cats=[]
        for (m,mode,b,c),g in out.groupby(['model','mode','bench','category']):
            cats.append(dict(model=m,mode=mode,bench=b,category=c,n=len(g),hybrid=g.hybrid.mean(),direct=g.direct.mean(),scalar=g.scalar.mean(),unresolved=g.unresolved.mean()))
        pd.DataFrame(cats).to_csv(HERE/'categories.csv',index=False)
    print([(c['key'],c['complete'],c['expected']) for c in coverage])
if __name__=='__main__':run()
