"""Fixed, offline E27 replays. No model client, downloads or inference imports."""
import collections
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np

HERE = Path(__file__).resolve().parent
EX = HERE.parent
sys.path.insert(0, str(EX / 'e21_review_allocation'))
from policy import parse

MODELS = ['qwen', 'llama', 'nano']
B = 20000
PAIRS = list(itertools.combinations(range(3), 2))
PERMS = list(itertools.permutations(range(3)))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def readgz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def savegz(path, obj):
    path.write_bytes(gzip.compress(json.dumps(obj, sort_keys=True, allow_nan=False).encode(), mtime=0))


def choice(v):
    """Last axis contains canonical votes. NaNs abstain; tied votes give half credit."""
    s = np.nansum(2 * v - 1, axis=-1)
    return .5 + .5 * np.sign(s)


def score(p, gold):
    return np.where(gold == 1, p, 1 - p)


def ensemble_scores(v, lengths, gold):
    # v: question × model × seed × order. Always canonical underlying response IDs.
    g = gold[:, None]
    n, nm = v.shape[:2]
    d = {}
    d['single'] = score(np.where(np.isnan(v), .5, v), gold[:, None, None, None]).mean((2, 3))
    d['same3'] = score(choice(v.transpose(0, 1, 3, 2)), gold[:, None, None]).mean(2)
    same2 = [score(choice(v[:, :, [a, b], o]), g) for a, b in PAIRS for o in range(2)]
    d['same2'] = np.mean(same2, axis=0)
    d['two'] = np.mean([score(choice(v[:, :, s, :]), g) for s in range(3)], axis=0)
    mixed3, balanced4, unbalanced4 = [], [], []
    for o in range(2):
        for ab in PAIRS:
            for s in range(3):
                z = np.concatenate([v[:, :, ab, o], v[:, :, s:s+1, 1-o]], axis=-1)
                mixed3.append(score(choice(z), g))
        for s in range(3):
            z = np.concatenate([v[:, :, :, o], v[:, :, s:s+1, 1-o]], axis=-1)
            unbalanced4.append(score(choice(z), g))
    for ab in PAIRS:
        for cd in PAIRS:
            balanced4.append(score(choice(np.concatenate([v[:, :, ab, 0], v[:, :, cd, 1]], -1)), g))
    d['mixed3'] = np.mean(mixed3, 0)
    d['balanced4'] = np.mean(balanced4, 0)
    d['unbalanced4'] = np.mean(unbalanced4, 0)
    d['four'] = np.mean([score(choice(v[:, :, [a, b], :].reshape(n, nm, 4)), g) for a, b in PAIRS], 0)
    for name, fn in [('shortest', np.min), ('longest', np.max)]:
        extreme = fn(lengths, axis=2, keepdims=True)
        mask = lengths == extreme
        credit = score(np.where(np.isnan(v), .5, v), gold[:, None, None, None])
        d[name] = ((credit * mask).sum(2) / mask.sum(2)).mean(2)
    if nm == 3:
        # Each orientation pattern has two of one order and one of the other.
        patterns = [o for o in itertools.product(range(2), repeat=3) if len(set(o)) == 2]
        votes = [score(choice(np.stack([v[:, m, s[m], o[m]] for m in range(3)], -1)), gold)
                 for s in itertools.product(range(3), repeat=3) for o in patterns]
        d['jury'] = np.mean(votes, 0)
    return d


def checks():
    assert choice(np.array([1., 0.])) == .5
    assert choice(np.array([np.nan, 0., 1.])) == .5
    assert choice(np.array([np.nan, np.nan])) == .5
    # Exhaust all six binary votes; display-order and response-ID changes preserve accuracy.
    v = np.array(list(itertools.product([0., 1.], repeat=6))).reshape(64, 1, 3, 2)
    lengths = np.tile(np.arange(6).reshape(1, 1, 3, 2), (64, 1, 1, 1))
    g = np.ones(64)
    a = ensemble_scores(v, lengths, g)
    for z, le, go in [(1-v, lengths, 1-g), (v[..., ::-1], lengths[..., ::-1], g)]:
        b = ensemble_scores(z, le, go)
        for k in a:
            assert np.allclose(a[k], b[k]), k
    # Two valid votes with half-credit ties are exactly the mean individual credit.
    assert np.allclose(a['two'], a['single']) and np.allclose(a['same2'], a['single'])
    # Complete positional locking is chance-accurate under both-order averaging.
    z = np.tile([1., 0.], (1, 1, 3, 1))
    for x in ensemble_scores(z, np.ones_like(z), np.ones(1)).values():
        assert np.allclose(x, .5)
    # Six correct votes always give full credit, regardless of selector.
    for x in ensemble_scores(np.ones((1, 3, 3, 2)), np.ones((1, 3, 3, 2)), np.ones(1)).values():
        assert np.allclose(x, 1)
    print('Synthetic scoring, label/order invariance and two-vote identity passed.', flush=True)


def load_study(study):
    folder = EX / {'E26':'e26_disagreement_generalization', 'E22':'e22_review_confirmation'}[study]
    models = MODELS if study == 'E26' else MODELS[:2]
    seeds = [2601, 2602, 2603] if study == 'E26' else [2201, 2202, 2203]
    pairs = readgz(folder/'pairs.json.gz')
    assert len({p['id'] for p in pairs}) == len(pairs)
    shape = (len(pairs), len(models), 3, 2)
    v = np.full(shape, np.nan)
    strict = np.full(shape, np.nan)
    lengths = np.zeros(shape, dtype=int)
    stopped = np.zeros(shape, dtype=bool)
    hashes = {'pairs.json.gz': digest(folder/'pairs.json.gz')}
    for m, name in enumerate(models):
        path = folder/(name+'.jsonl')
        records = [json.loads(line) for line in path.open()]
        raw = {(r['h'], r['seed']):r for r in records}
        assert len(raw) == len(records) == len(pairs)*6
        assert set(raw) == {(h,s) for p in pairs for h in p['hashes'] for s in seeds}
        hashes[path.name] = digest(path)
        for i, p in enumerate(pairs):
            for s, seed in enumerate(seeds):
                for o, h in enumerate(p['hashes']):
                    r = raw[h, seed]
                    for target, is_strict in [(v, False), (strict, True)]:
                        val = parse(r['text'], strict=is_strict)
                        target[i,m,s,o] = np.nan if val is None else (val if o == 0 else 1-val)
                    lengths[i,m,s,o] = r['n_out']
                    stopped[i,m,s,o] = r['finish'] == 'stop'
    return pairs, models, v, strict, lengths, stopped, hashes


def human_support(pairs):
    path = Path('/private/tmp/e21-pref.gz')
    if not path.exists():
        return np.full(len(pairs), np.nan), None
    by_q = collections.defaultdict(list)
    for r in map(json.loads, gzip.open(path, 'rt')):
        by_q[hashlib.sha256(r['prompt'].encode()).hexdigest()].append(r)
    result = []
    for p in pairs:
        if p['bench'] != 'helpsteer':
            result.append(np.nan)
            continue
        matches = by_q[p['id']]
        if 'source_id' in p:
            matches = [r for r in matches if hashlib.sha256((r['prompt']+'|'+r['response_1']).encode()).hexdigest() == p['source_id']]
        assert len(matches) == 1
        r = matches[0]
        result.append(float(np.mean([.5+.5*np.sign(z['strength'])*np.sign(r['preference_strength']) for z in r['all_preferences_unprocessed']])))
    return np.array(result), digest(path)


def components(a, b, ma=None, mb=None):
    ma = np.ones(len(a)) if ma is None else ma.astype(float)
    mb = np.ones(len(b)) if mb is None else mb.astype(float)
    z = np.zeros((len(a),8))
    z[:,:4] = np.stack([a*ma, ma, b*mb, mb], axis=1)
    return z


def rates_components(v, m):
    q = v[:,m]
    opposite = [(q[:,i,0],q[:,j,1]) for i in range(3) for j in range(3) if i != j]
    same = [(q[:,i,o],q[:,j,o]) for i,j in PAIRS for o in range(2)]
    z = np.zeros((len(v),8))
    for offset, pairs in [(0,opposite),(2,same)]:
        for a,b in pairs:
            valid = np.isfinite(a)&np.isfinite(b)
            z[:,offset] += valid & (a != b)
            z[:,offset+1] += valid
    return z


def alarm_components(v, w, gold):
    z = np.zeros((len(v),8))
    for i,j,k in PERMS:
        err = 1-score(choice(v[:,0,j,:]),gold)
        for o in range(2):
            anchor, other, repeat = v[:,0,i,o], v[:,w,i,o], v[:,0,k,o]
            valid = np.isfinite(anchor)&np.isfinite(other)&np.isfinite(repeat)&np.isfinite(v[:,0,j,:]).all(1)
            for offset, alarm in [(0,anchor!=other),(4,anchor!=repeat)]:
                z[:,offset] += valid*alarm*err  # TP
                z[:,offset+1] += valid*(~alarm)*err  # FN
                z[:,offset+2] += valid*alarm*(1-err)  # FP
                z[:,offset+3] += valid*(~alarm)*(1-err)  # TN
    return z


def estimate(sums, kinds):
    out = []
    with np.errstate(divide='ignore', invalid='ignore'):
        for k, kind in enumerate(kinds):
            z = sums[...,k,:]
            if kind == 'auc':
                a = .5*(z[...,0]/(z[...,0]+z[...,1])+z[...,3]/(z[...,2]+z[...,3]))
                b = .5*(z[...,4]/(z[...,4]+z[...,5])+z[...,7]/(z[...,6]+z[...,7]))
            else:
                a,b = z[...,0]/z[...,1], z[...,2]/z[...,3]
            out.append(np.stack([a-b,a,b],-1))
    return np.stack(out, axis=-2)


def bootstrap(x, metas, seed):
    kinds = [m['kind'] for m in metas]
    point = estimate(x.sum(0), kinds)
    rng = np.random.default_rng(seed)
    sims = []
    flat = x.reshape(len(x),-1)
    for start in range(0,B,200):
        weights = rng.multinomial(len(x), np.full(len(x),1/len(x)), size=min(200,B-start))
        sums = (weights @ flat).reshape(len(weights),len(metas),8)
        sims.append(estimate(sums,kinds))
    sims = np.concatenate(sims)
    out=[]
    for j,meta in enumerate(metas):
        r = dict(meta,n_questions=len(x))
        z = sims[:,j,0]
        good=np.isfinite(z)
        r.update(effect=float(point[j,0]),arm_a=float(point[j,1]),arm_b=float(point[j,2]),
                 support_a=float(x[:,j,1].sum()),support_b=float(x[:,j,3].sum()))
        if good.mean() < .99:
            r.update(ci95=None,p=None,valid_bootstrap=int(good.sum()))
        else:
            z=z[good]
            r.update(ci95=np.quantile(z,[.025,.975]).tolist(),
                     p=float((1+np.count_nonzero(abs(z-point[j,0])>=abs(point[j,0])-1e-12))/(len(z)+1)),
                     valid_bootstrap=len(z))
        if meta['kind']=='auc':
            sums=x[:,j].sum(0)
            r['signal_calls_averaged']=float(sums[:4].sum())
            r['cross_coverage']=float((sums[0]+sums[2])/sums[:4].sum())
            r['self_coverage']=float((sums[4]+sums[6])/sums[4:].sum())
        out.append(r)
    return out


def holm(results):
    vals=[r for r in results if r['primary']]
    assert len(vals)==48, len(vals)
    order=sorted(vals,key=lambda r:1 if r['p'] is None else r['p'])
    last=0
    for j,r in enumerate(order):
        p=1 if r['p'] is None else r['p']
        last=max(last,min(1,p*(len(order)-j)))
        r['p_holm']=last
        r['corrected_nonzero']=bool(last<.05)


def analyze(study):
    pairs,models,v,strict,lengths,stopped,hashes=load_study(study)
    gold=np.array([p['gold'] for p in pairs])
    d=ensemble_scores(v,lengths,gold)
    ds=ensemble_scores(strict,lengths,gold)
    complete=np.isfinite(v).all((2,3)) & stopped.all((2,3))
    support,human_hash=human_support(pairs)
    hashes['human_annotation_source']=human_hash
    if study=='E26':
        old=readgz(EX/'e26_disagreement_generalization/item-results.json.gz')
        for m,name in enumerate(models):
            assert [p['id'] for p in pairs]==[p['id'] for p in old[name]]
            assert np.allclose(d['two'][:,m],[p['base'] for p in old[name]])
            assert np.allclose(d['four'][:,m],[p['review'] for p in old[name]])
        print('E26 original baseline and review reproduced exactly.',flush=True)
    results=[];desc={};item_tables={}
    for bench in sorted({p['bench'] for p in pairs}):
        ix=np.array([i for i,p in enumerate(pairs) if p['bench']==bench])
        metas=[];xx=[]
        def add(h,m,a,b,variant='primary',ma=None,mb=None,z=None,kind='difference'):
            meta=dict(id=f'{study}/{bench}/{h}/{m}/{variant}',study=study,bench=bench,hypothesis=h,model=m,
                      variant=variant,primary=study=='E26' and variant=='primary',kind=kind)
            metas.append(meta)
            xx.append((components(a,b,ma,mb) if z is None else z)[ix])
        for m,name in enumerate(models):
            a,b=d['mixed3'][:,m],d['same3'][:,m]
            add('H1',name,a,b)
            add('H1',name,d['balanced4'][:,m],d['unbalanced4'][:,m],variant='four_votes')
            add('H1',name,a,b,variant='complete_normal',ma=complete[:,m],mb=complete[:,m])
            add('H2',name,d['shortest'][:,m],d['same3'][:,m])
            add('H2',name,d['longest'][:,m],d['same3'][:,m],variant='longest')
            add('H2',name,d['shortest'][:,m],d['longest'][:,m],variant='short_vs_long')
            add('H2',name,ds['shortest'][:,m],ds['same3'][:,m],variant='strict_parser')
            add('H7',name,d['shortest'][:,m],d['same3'][:,m],variant='complete_normal',ma=complete[:,m],mb=complete[:,m])
            add('H4',name,d['same3'][:,m],d['single'][:,m])
            add('H4',name,d['same3'][:,m],d['single'][:,m],variant='complete_normal',ma=complete[:,m],mb=complete[:,m])
            add('H5',name,None,None,z=rates_components(v,m))
            valid=np.isfinite(v[:,m]).all((1,2))
            same_stable=np.all(v[:,m,:,0]==v[:,m,:1,0],axis=1)&np.all(v[:,m,:,1]==v[:,m,:1,1],axis=1)&valid
            locked=same_stable&(v[:,m,0,0]!=v[:,m,0,1])
            desc[f'{study}/{bench}/{name}']=dict(n=len(ix),complete_normal=int(complete[ix,m].sum()),
                invalid_votes=int(np.isnan(v[ix,m]).sum()),truncated_votes=int((~stopped[ix,m]).sum()),
                scores={k:float(val[ix,m].mean()) for k,val in d.items() if k!='jury'},
                stable_order_locked=int(locked[ix].sum()),both_orders_stable=int(same_stable[ix].sum()),
                stable_order_locked_among_valid=float(locked[ix].sum()/valid[ix].sum()),
                mean_tokens=float(lengths[ix,m].mean()),shortest_tokens=float(lengths[ix,m].min(1).mean()),
                longest_tokens=float(lengths[ix,m].max(1).mean()))
            if bench=='helpsteer' and np.isfinite(support[ix]).all():
                gain=d['four'][:,m]-d['two'][:,m]
                add('H8',name,gain,gain,ma=support==1,mb=np.isfinite(support)&(support<1))
        if len(models)==3:
            add('H3','jury',d['jury'],d['mixed3'][:,0])
            add('H3','jury',d['jury'],d['mixed3'][:,0],variant='complete_normal',ma=complete.all(1),mb=complete.all(1))
        for w in range(1,len(models)):
            add('H6',models[w],None,None,z=alarm_components(v,w,gold),kind='auc')
        x=np.stack(xx,axis=1)
        seed=int(hashlib.sha256(('E27|'+study+'|'+bench).encode()).hexdigest()[:8],16)
        results.extend(bootstrap(x,metas,seed))
        # Sufficient statistics retain question IDs and every within-question comparison.
        np.savez_compressed(HERE/(study+'-'+bench+'-sufficient.npz'),x=x,ids=np.array([pairs[i]['id'] for i in ix]),metric_ids=np.array([m['id'] for m in metas]))
        print(study,bench,'computed',len(metas),'contrasts',flush=True)
    category=[]
    for bench in ['rb2','judgebench']:
        cats=sorted({p.get('category','') for p in pairs if p['bench']==bench})
        for cat in cats:
            ix=[i for i,p in enumerate(pairs) if p['bench']==bench and p.get('category')==cat]
            for m,name in enumerate(models):
                category.append(dict(study=study,bench=bench,category=cat,model=name,n=len(ix),
                                     scores={k:float(val[ix,m].mean()) for k,val in d.items() if k!='jury'}))
    np.savez_compressed(HERE/(study+'-arrays.npz'),votes=v,strict=strict,lengths=lengths,stopped=stopped,
                        ids=np.array([p['id'] for p in pairs]),gold=gold,human_support=support,
                        benchmarks=np.array([p['bench'] for p in pairs]))
    return results,desc,category,hashes


def main():
    checks()
    freeze=json.loads((HERE/'analysis-freeze.json').read_text())
    assert freeze['protocol_sha256']==digest(HERE/'PROTOCOL.md')
    all_results=[];descriptive={};categories=[];inputs={}
    for study in ['E26','E22']:
        rr,dd,cc,hh=analyze(study)
        all_results.extend(rr);descriptive.update(dd);categories.extend(cc);inputs[study]=hh
    holm(all_results)
    # Stored corpora were independently selected in the original studies.
    a=np.load(HERE/'E26-arrays.npz');b=np.load(HERE/'E22-arrays.npz')
    assert not set(a['ids']) & set(b['ids'])
    output=dict(status='Exploratory secondary analyses, not fresh confirmation',bootstrap=B,primary_tests=48,
                new_model_calls=0,new_model_cost_usd=0,results=all_results,descriptive=descriptive,categories=categories,
                source_sha256=inputs,protocol_sha256=digest(HERE/'PROTOCOL.md'),analysis_sha256=digest(Path(__file__)),
                checks=['binary synthetic cases','candidate-ID invariance','order invariance','two-vote algebra',
                        'exact E26 baseline and review reproduction','full request coverage','E22/E26 disjoint question IDs'])
    (HERE/'results.json').write_text(json.dumps(output,indent=2,allow_nan=False))
    for r in all_results:
        if r['primary']:
            print(r['id'],round(100*r['effect'],2),'CI',np.round(100*np.array(r['ci95']),2).tolist(),
                  'Holm',round(r.get('p_holm',1),4),flush=True)


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='check':checks()
    else:main()
