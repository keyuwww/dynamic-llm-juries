"""Transfer of the development-only predictor and the position × header intervention."""
import collections,gzip,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from analyze import HERE,read,load_model,selected,boot,score_votes
from policy import parse,state,canonical,group_order,key
from predict import score,feat
from run_headers import relabel
def boot_reallocate(g):
    # Sort once. A resampled row's multiplicity determines how many of its copies fit the review budget.
    sort=g.assign(priority=g.state.map(group_order)).sort_values(['priority','tie'])
    n=len(sort);k=n//4;d=(sort.repeat-sort.base).to_numpy();rng=np.random.default_rng(2104);draws=[]
    for _ in range(100):
        counts=rng.multinomial(n,np.full(n,1/n),size=100)
        eligible=np.clip(k-(counts.cumsum(axis=1)-counts),0,counts)
        draws.extend(((eligible-counts*k/n)*d).sum(axis=1)/n)
    return np.quantile(draws,[.025,.975]).tolist()
def run(headers):
    pairs=read('pairs.json.gz');prompts=read('prompts.json.gz')
    df=pd.read_csv(HERE/'decisions.csv.gz').query('rot==0').copy()
    fit=json.loads((HERE/'frozen-predictor.json').read_text())
    controls={};records=[]
    for model in ('qwen','llama'):
        raw=load_model(model,pairs)
        rel={}
        if headers:
            votes=[json.loads(l) for l in (HERE/(model+'-headers.jsonl')).open()]
            rel={(v['h'],v['seed']):v for v in votes}
            assert len(rel)==len(votes)==len(pairs)*4
        for r in pairs:
            hs=r['hashes'][2:];first=[raw[h,2101] for h in hs]
            orig=[parse(v['text']) for v in first];s=state(orig)
            record=dict(id=r['id'],model=model,pred=float(score(fit,feat(first,s))))
            if headers:
                alias=[hashlib.sha256(relabel(prompts[h]).encode()).hexdigest() for h in hs]
                by_seed=[]
                for seed in (2101,2102):
                    conventional=[parse(raw[h,seed]['text']) for h in hs]
                    letters=[parse(rel[h,seed]['text']) for h in alias]
                    physical=[None if v is None else 1-v for v in letters]
                    # Classify extent of label and position effects only when all four choices parsed.
                    good=None not in conventional+letters
                    if good:
                        first_rate=(sum(conventional)+sum(physical))/4
                        a_rate=(sum(conventional)+sum(letters))/4
                        changed=np.mean(np.array(conventional)!=np.array(physical))
                        initial_split=conventional[0]==conventional[1]
                        subtype=('same-letter' if letters==conventional else 'same-position' if physical==conventional else 'now-resolved') if initial_split else 'initial-agree'
                    else:first_rate=a_rate=changed=np.nan;subtype='missing'
                    by_seed.append((first_rate,a_rate,changed,subtype,physical))
                record.update(first_rate=by_seed[0][0],letter_rate=by_seed[0][1],changed=by_seed[0][2],subtype=by_seed[0][3],
                    header=score_votes(canonical(orig)+canonical(by_seed[1][4]),r['gold']),header_tokens=sum(rel[h,2102]['n_in']+rel[h,2102]['n_out'] for h in alias),
                    extra_missing=None in by_seed[1][4])
            records.append(record)
    df=df.merge(pd.DataFrame(records),on=['model','id'],validate='one_to_one')
    for (m,b),g in df.groupby(['model','bench']):
        mask,_=selected(g,.25);base=g.base.to_numpy();d=(g.repeat-g.base).to_numpy();target=base+mask*d
        res=dict(reallocate_ci=boot_reallocate(g),predictor={})
        for f in (.10,.25,.50):
            p,_=selected(g,f);k=int(p.sum())
            use=g.index.isin(g.sort_values(['pred','tie'],ascending=[False,True]).index[:k]).astype(float)
            res['predictor'][str(f)]=dict(vs_rule=boot((use-p)*d),accuracy=float((base+use*d).mean()))
        if headers:
            new=base+mask*(g.header-g.base).to_numpy()
            res.update(header_acc=new.mean(),header_vs_repeat=boot(new-target),header_vs_base=boot(new-base),header_tokens=float((g.initial_tokens+mask*g.header_tokens).mean()),
                subtype={k:int(v) for k,v in g.subtype.value_counts().items()},position_first=float(g.first_rate.mean()),letter_A=float(g.letter_rate.mean()),
                header_changed=float(g.changed.mean()),first4_readable=int(g.changed.notna().sum()),new_missing=int(g.extra_missing.sum()),
                per_state={s:dict(n=len(sub),header_vs_repeat=boot(sub.header-sub.repeat)) for s,sub in g.groupby('state')})
        controls[m+'/'+b]=res
    df.to_csv(HERE/'control-pairs.csv.gz',index=False)
    (HERE/'controls.json').write_text(json.dumps(controls,indent=2,allow_nan=False))
if __name__=='__main__':
    import sys
    run('--headers' in sys.argv)
