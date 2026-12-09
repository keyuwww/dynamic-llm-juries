"""Offline, matched-question inference with independent signal/decision/review rounds."""
import collections,gzip,hashlib,itertools,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from policy import canonical, decision, parse, state, test as policy_test
MODELS=('qwen','llama','nano')
SEEDS=(2601,2602,2603)
B=20000

def load(path):return json.loads(gzip.decompress(path.read_bytes()))
def credit(v,g):
    d=decision(v);return d if g else 1-d

def item(votes,gold):
    total=np.zeros(6);base=[];review=[];fixed=[];agree_signal=0;known_signal=0
    for i,j,k in itertools.permutations(range(3)):
        a=credit(canonical(votes[j]),gold)
        b=credit(canonical(votes[j])+canonical(votes[k]),gold)
        base.append(a);review.append(b)
        # Operational policy uses the same independent signal to allocate a review.
        sig=state(votes[i]);fixed.append(b if sig!='agree' else a)
        if sig=='missing':continue
        known_signal+=1;agree_signal+=sig=='agree'
        col=3 if sig=='agree' else 0
        total[col:col+3]+=[1,1-a,b-a]
    return total,dict(base=float(np.mean(base)),review=float(np.mean(review)),selective=float(np.mean(fixed)),valid=all(None not in r for r in votes),states=[state(r) for r in votes])

def rates(t):
    with np.errstate(divide='ignore',invalid='ignore'):
        split=t[...,1:3]/t[...,:1];agree=t[...,4:6]/t[...,3:4]
    return np.stack([split,agree,split-agree],axis=-2)

def simulate(x,seed=260611,nboot=B):
    # x: question × model × six sufficient statistics. One common resample across models.
    assert x.ndim==3 and len(x)>1
    rng=np.random.default_rng(seed);draw=[]
    for start in range(0,nboot,100):
        ix=rng.integers(len(x),size=(min(100,nboot-start),len(x)))
        draw.append(rates(x[ix].sum(axis=1)))
    return rates(x.sum(axis=0)),np.concatenate(draw)

def interval(draw,point,family=9):
    v=np.asarray(draw);v=v[np.isfinite(v)]
    if not np.isfinite(point) or len(v)<.99*len(draw):
        return dict(mean=float(point) if np.isfinite(point) else None,ci95=None,ci90=None,ci_adjusted=None,bootstrap_valid=len(v),status='Insufficient signal-group support')
    return dict(mean=float(point),ci95=np.quantile(v,[.025,.975]).tolist(),ci90=np.quantile(v,[.05,.95]).tolist(),ci_adjusted=np.quantile(v,[.025/family,1-.025/family]).tolist(),bootstrap_valid=len(v))

def cell(point,draw,x):
    result=dict(n=len(x),split_roles=int(x[:,0].sum()),agree_roles=int(x[:,3].sum()),signal_questions=int(((x[:,0]+x[:,3])>0).sum()))
    for j,name in enumerate(['risk','value']):
        result[name]=interval(draw[:,2,j],point[2,j])
        for i,label in enumerate(['split','agree']):
            result[name][label]=interval(draw[:,i,j],point[i,j])
    rci=result['risk']['ci_adjusted'];vci=result['value']['ci90']
    result['risk_adjusted_positive']=bool(rci and rci[0]>0)
    result['risk_adjusted_above_2pp']=bool(rci and rci[0]>.02)
    result['value_equivalent_2pp']=bool(vci and vci[0]>-.02 and vci[1]<.02)
    return result

def records(pairs,raw,seeds,strict=False,hash_offset=0):
    totals=[];stats=[];details=[]
    for p in pairs:
        hs=p['hashes'][hash_offset:hash_offset+2]
        votes=[[parse(raw[h,s]['text'],strict=strict) for h in hs] for s in seeds]
        t,d=item(votes,p['gold']);totals.append(t);stats.append(d)
        details.append(dict(id=p['id'],bench=p['bench'],category=p.get('category','preference'),gold=p['gold'],votes=votes,totals=t.tolist(),**d))
    return np.array(totals),stats,details

def raw_cache(folder,model):
    rows=[json.loads(l) for l in (folder/(model+'.jsonl')).open()]
    raw={(r['h'],r['seed']):r for r in rows};assert len(raw)==len(rows)
    return raw

def archive():
    out={}
    for folder,seeds,models,offset in [('e21_review_allocation',(2101,2102,2103),MODELS,2),('e22_review_confirmation',(2201,2202,2203),MODELS[:2],0)]:
        root=HERE.parent/folder;pairs=load(root/'pairs.json.gz')
        for model in models:
            raw=raw_cache(root,model)
            for bench in sorted({p['bench'] for p in pairs}):
                pp=[p for p in pairs if p['bench']==bench];x,stats,_=records(pp,raw,seeds,hash_offset=offset)
                pt,bs=simulate(x[:,None,:]);r=cell(pt[0],bs[:,0],x)
                if folder.startswith('e22'):
                    old=json.loads((root/'results.json').read_text())[model]['all']
                    for m in ['risk','value']:assert abs(r[m]['mean']-old[m]['mean'])<1e-12
                r.update(study=folder[:3].upper(),model=model,bench=bench,cap=1024,base_accuracy=float(np.mean([d['base'] for d in stats])))
                out[folder[:3]+'/'+model+'/'+bench]=r
    (HERE/'retrospective-results.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    print('Retrospective replay verified E22 point estimates exactly.',flush=True)

def analyze():
    pairs=load(HERE/'pairs.json.gz');result=dict(cells={},interactions={},categories={},secondary={},interaction_sensitivity={},methods=dict(bootstrap_replicates=B,family_size=9,cap=4096,seeds=SEEDS))
    raw={m:raw_cache(HERE,m) for m in MODELS}
    expected={(h,s) for p in pairs for h in p['hashes'] for s in SEEDS}
    for m in MODELS:
        assert set(raw[m])==expected, f'{m}: {len(raw[m])}/{len(expected)} calls'
        assert all(r['max_tokens']==4096 for r in raw[m].values())
    details={};datasets={}
    for m in MODELS:
        totals,stats,rows=records(pairs,raw[m],SEEDS);datasets[m]=(totals,stats);details[m]=rows
    (HERE/'item-results.json.gz').write_bytes(gzip.compress(json.dumps(details,sort_keys=True).encode(),mtime=0))
    all_interaction_draws=collections.defaultdict(list);all_interaction_points=collections.defaultdict(list)
    for bench in sorted({p['bench'] for p in pairs}):
        ix=[i for i,p in enumerate(pairs) if p['bench']==bench];pp=[pairs[i] for i in ix]
        seed=int(hashlib.sha256(('E26-bootstrap|'+bench).encode()).hexdigest()[:8],16)
        x=np.stack([datasets[m][0][ix] for m in MODELS],axis=1);pt,bs=simulate(x,seed=seed)
        for j,m in enumerate(MODELS):
            r=cell(pt[j],bs[:,j],x[:,j]);dd=[datasets[m][1][i] for i in ix]
            rr=[raw[m][h,s] for p in pp for h in p['hashes'] for s in SEEDS]
            r.update(model=m,bench=bench,base_accuracy=float(np.mean([d['base'] for d in dd])),review_accuracy=float(np.mean([d['review'] for d in dd])),
                missing_votes=sum(parse(v['text']) is None for v in rr),truncated_votes=sum(v['finish']=='length' for v in rr),calls=len(rr),
                states=dict(collections.Counter(s for d in dd for s in d['states'])),all_readable_questions=sum(d['valid'] for d in dd))
            result['cells'][m+'/'+bench]=r
            # Per-model complete-case and strict-parser sensitivities, never substitute primary.
            for variant in ['complete','strict']:
                if variant=='complete':xx=x[np.array([d['valid'] for d in dd]),j]
                else:xx,_,_=records(pp,raw[m],SEEDS,strict=True)
                p2,b2=simulate(xx[:,None,:]);result['secondary'][m+'/'+bench+'/'+variant]=cell(p2[0],b2[:,0],xx)
        for a,b in itertools.combinations(range(3),2):
            label=MODELS[a]+'−'+MODELS[b];val=pt[a,2,1]-pt[b,2,1];v=bs[:,a,2,1]-bs[:,b,2,1]
            result['interactions'][bench+'/'+label]=interval(v,val)
            all_interaction_draws[label].append(v);all_interaction_points[label].append(val)
        for variant in ['all_models_complete','strict']:
            if variant=='all_models_complete':
                mask=np.array([all(datasets[m][1][i]['valid'] for m in MODELS) for i in ix])
                xx=x[mask]
            else:xx=np.stack([records(pp,raw[m],SEEDS,strict=True)[0] for m in MODELS],axis=1)
            ps,ss=simulate(xx,seed=seed)
            for a,b in itertools.combinations(range(3),2):
                key=bench+'/'+MODELS[a]+'−'+MODELS[b]+'/'+variant
                result['interaction_sensitivity'][key]=dict(n=len(xx),**interval(ss[:,a,2,1]-ss[:,b,2,1],ps[a,2,1]-ps[b,2,1]))
        print(bench,'primary complete',flush=True)
        if bench!='helpsteer':
            def cat(p):
                c=p['category']
                if bench=='rb2':return c
                if c.startswith('mmlu-pro'):return 'Knowledge (MMLU-Pro)'
                return {'livecodebench':'Code','livebench-math':'Math','livebench-reasoning':'Reasoning'}[c]
            for category in sorted({cat(p) for p in pp}):
                ci=[i for i,p in enumerate(pp) if cat(p)==category]
                pc,bc=simulate(x[ci])
                for j,m in enumerate(MODELS):
                    result['categories'][m+'/'+bench+'/'+category]=cell(pc[j],bc[:,j],x[ci,j])
    result['equal_benchmark_interactions']={k:interval(np.mean(v,axis=0),np.mean(all_interaction_points[k]),family=3) for k,v in all_interaction_draws.items()}
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for key,r in result['cells'].items():print(key, 'risk',round(100*r['risk']['mean'],2),'value',round(100*r['value']['mean'],2),flush=True)

def checks():
    policy_test()
    # Consistent correct voting has zero risk/value in agreement; wrong consistent votes risk one.
    a,_=item([[1,0]]*3,1);assert np.array_equal(a,[0,0,0,6,0,0])
    a,_=item([[0,1]]*3,1);assert np.array_equal(a,[0,0,0,6,6,0])
    # Complete positional disagreement gives chance accuracy, no gains, all split signals.
    a,_=item([[1,1]]*3,1);assert np.array_equal(a,[6,3,0,0,0,0])
    # Globally exchanging response identities and gold must preserve all scores.
    for flat in itertools.product([None,0,1],repeat=6):
        votes=[list(flat[i:i+2]) for i in range(0,6,2)]
        inv=[[v[1],v[0]] for v in votes]
        assert np.array_equal(item(votes,1)[0],item(inv,0)[0])
    assert parse('VERDICT: A\ncomment',strict=True) is None
    print('Scoring invariance and missing-vote checks passed.',flush=True)

if __name__=='__main__':
    checks()
    if len(sys.argv)>1 and sys.argv[1]=='archive':archive()
    elif len(sys.argv)>1 and sys.argv[1]=='check':pass
    else:analyze()
