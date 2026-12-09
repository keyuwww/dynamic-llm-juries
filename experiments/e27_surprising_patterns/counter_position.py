"""One adaptive fixed policy, evaluated on existing E26 arrays only."""
import hashlib
import itertools
import json
import numpy as np
from analyze import HERE, MODELS, B, bootstrap, components, score, choice, ensemble_scores, digest


def policy(q, l, n, preferred):
    valid = np.isfinite(q)&np.isfinite(l)&np.isfinite(n)&np.isfinite(preferred)
    override = valid & (l == n) & (l != q) & (l != preferred)
    return np.where(override, l, q), override


def main():
    # Votes here are display labels. Label swaps must change the preferred label too.
    for q,l,n,p in itertools.product([0.,1.,np.nan],repeat=4):
        a,_=policy(np.array(q),np.array(l),np.array(n),np.array(p))
        b,_=policy(1-np.array(q),1-np.array(l),1-np.array(n),1-np.array(p))
        assert (np.isnan(a) and np.isnan(b)) or a==1-b
    z=np.load(HERE/'E26-arrays.npz')
    canonical=z['votes'];v=canonical.copy();v[:,:,:,1]=1-v[:,:,:,1]
    gold=z['gold'];ids=z['ids'];bench=z['benchmarks']
    folds=np.array([int(hashlib.sha256(('E27.1-fold|'+i).encode()).hexdigest()[:8],16)%5 for i in ids])
    preferred=np.full(len(v),np.nan);fold_records=[]
    for b in sorted(set(bench)):
        for f in range(5):
            train=(bench==b)&(folds!=f);test=(bench==b)&(folds==f)
            assert not set(ids[train])&set(ids[test])
            propensity=np.nanmean(v[train,1])
            pref=.5+.5*np.sign(propensity-.5)
            preferred[test]=np.nan if pref==.5 else pref
            fold_records.append(dict(bench=b,fold=f,train_questions=int(train.sum()),test_questions=int(test.sum()),llama_first_position_rate=float(propensity),preferred_first=bool(pref==1)))
    arrays={k:np.zeros(len(v)) for k in ['gated','jury','qwen_one','repairs','harms','overrides','follow_n','follow_correct','counter_n','counter_correct']}
    for seeds in itertools.product(range(3),repeat=3):
        for o in range(2):
            q,l,n=[v[:,m,seeds[m],o] for m in range(3)]
            p,override=policy(q,l,n,preferred)
            display_gold=gold if o==0 else 1-gold
            a=score(np.where(np.isnan(p),.5,p),display_gold)
            base=score(np.where(np.isnan(q),.5,q),display_gold)
            arrays['gated']+=a
            arrays['qwen_one']+=base
            arrays['jury']+=score(choice(np.stack([q,l,n],-1)),display_gold)
            arrays['repairs']+=np.maximum(a-base,0)
            arrays['harms']+=np.maximum(base-a,0)
            arrays['overrides']+=override
            conflict=np.isfinite(q)&np.isfinite(l)&np.isfinite(n)&(l==n)&(l!=q)
            for name,mask in [('follow',conflict&(l==preferred)),('counter',conflict&(l!=preferred))]:
                arrays[name+'_n']+=mask
                arrays[name+'_correct']+=mask*score(np.nan_to_num(l,nan=.5),display_gold)
    for name in arrays:arrays[name]/=54
    same3=ensemble_scores(canonical,z['lengths'],gold)['same3'][:,0]
    assert np.allclose(arrays['gated']-arrays['qwen_one'],arrays['repairs']-arrays['harms'])
    complete=np.isfinite(canonical).all((1,2,3))&z['stopped'].all((1,2,3))
    out=[];descriptive={}
    for b in sorted(set(bench)):
        ix=bench==b;metas=[];xx=[]
        for key,control in [('vs_jury',arrays['jury']),('vs_qwen3',same3),('vs_qwen1',arrays['qwen_one'])]:
            for variant in ['primary','complete_normal']:
                mask=complete if variant=='complete_normal' else None
                xx.append(components(arrays['gated'],control,mask,mask)[ix])
                metas.append(dict(id=f'E26/{b}/H9/{key}/{variant}',study='E26',bench=b,hypothesis='H9',model='gated_jury',
                                  variant=variant,primary=variant=='primary' and key!='vs_qwen1',kind='difference'))
        seed=int(hashlib.sha256(('E27.1-bootstrap|'+b).encode()).hexdigest()[:8],16)
        x=np.stack(xx,1);out+=bootstrap(x,metas,seed)
        descriptive[b]={k:float(a[ix].mean()) for k,a in arrays.items()}
        descriptive[b].update(n=int(ix.sum()),qwen3=float(same3[ix].mean()))
        for group in ['follow','counter']:
            descriptive[b][group+'_accuracy']=float(arrays[group+'_correct'][ix].sum()/arrays[group+'_n'][ix].sum())
        np.savez_compressed(HERE/('H9-'+b+'-sufficient.npz'),x=x,ids=ids[ix],metric_ids=np.array([m['id'] for m in metas]))
    earlier=json.loads((HERE/'results.json').read_text())
    prim=[dict(r) for r in earlier['results']+out if r['primary']]
    assert len(prim)==54
    last=0
    for i,r in enumerate(sorted(prim,key=lambda r:r['p'] if r['p'] is not None else 1)):
        last=max(last,min(1,(r['p'] if r['p'] is not None else 1)*(54-i)))
        r['p_holm_54']=last
    adjust={r['id']:r['p_holm_54'] for r in prim}
    for r in out:
        if r['primary']:r['p_holm_54']=adjust[r['id']]
    result=dict(status='Adaptive follow-up after H1–H8; no new data',new_model_calls=0,folds=fold_records,
                results=out,descriptive=descriptive,holm54=adjust,protocol_sha256=digest(HERE/'FOLLOWUP.md'),analysis_sha256=digest(HERE/'counter_position.py'))
    (HERE/'counter-position.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for r in out:
        if r['primary']:print(r['id'],round(100*r['effect'],2),[round(100*t,2) for t in r['ci95']],r['p_holm_54'])
    for b,d in descriptive.items():print(b,{k:round(100*d[k],2) for k in ['gated','jury','qwen_one','qwen3','repairs','harms','follow_accuracy','counter_accuracy']})


if __name__=='__main__':main()
