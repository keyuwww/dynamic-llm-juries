"""Compare seven observers, their pool, and target confidence on one shared cohort.
No inference. Read the matched same-call observations from compare_confidence_correctness.py.
All signals and human-review results are descriptive, not a frozen deployment test.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'results/confidence_panel'
BASE = HERE / 'results/confidence_correctness'
SEED = 20261123
B = 2000


def rank(x):
    vals, inv, counts = np.unique(x, return_inverse=True, return_counts=True)
    return ((np.cumsum(counts) - (counts - 1) / 2) / len(x))[inv]


def auc(y, x, weights=None):
    if weights is None:
        weights = np.ones(len(y))
    _, inv = np.unique(x, return_inverse=True)
    pos = np.bincount(inv, weights=weights * y)
    neg = np.bincount(inv, weights=weights * (1-y))
    if not pos.sum() or not neg.sum():
        return np.nan
    return float(np.sum(pos * (np.cumsum(neg)-.5*neg)) / (pos.sum()*neg.sum()))


def review(y, score, fraction):
    """Fractional boundary ties = expected random allocation, no gold-based tie-break."""
    keep = np.zeros(len(y))
    left = fraction*len(y)
    for v in sorted(set(score), reverse=True):
        m = score == v
        take = min(left, m.sum())
        keep[m] = take/m.sum()
        left -= take
        if left <= 1e-9:
            break
    caught = float(np.dot(y, keep))
    return dict(review_fraction=fraction, recall=caught/float(y.sum()),
                precision=caught/float(keep.sum()),
                retained_error_rate=float((y.sum()-caught)/(len(y)-keep.sum())),
                errors_remaining_per_100=100*float(y.sum()-caught)/len(y))


def main():
    source = BASE/'matched_items.csv'
    rows = list(csv.DictReader(source.open()))
    prior = json.loads((BASE/'summary.json').read_text())
    out, saved, inputs = [], [], [source, BASE/'summary.json']
    for bi, (bench, audit) in enumerate(prior['audit'].items()):
        target = audit['target']; judges = audit['judges']
        cells = defaultdict(dict)
        for r in rows:
            if r['bench'] == bench:
                cells[r['pair_id']][r['judge']] = r
        ids = sorted(k for k,v in cells.items() if set(v) == set(judges))
        assert ids
        conf, costs = defaultdict(list), defaultdict(float)
        rawpath = HERE/f'results/confidence/{bench}/judgments.jsonl'
        inputs.append(rawpath)
        for line in rawpath.open():
            r=json.loads(line); pair=r['item_id'] if bench=='rb2' else r['item_id'].rsplit('|',1)[0]
            if pair not in cells:
                continue
            costs[pair,r['judge']] += r['cost']
            if r['judge']==target and r['conf'] is not None:
                conf[pair].append(r['conf'])
        for p in ids:
            assert len({cells[p][j]['target_error'] for j in judges})==1
            assert len({cells[p][j]['group'] for j in judges})==1
            assert len(conf[p])==(1 if bench=='rb2' else 2)
        y=np.array([int(cells[p][judges[0]]['target_error']) for p in ids])
        group=np.array([cells[p][judges[0]]['group'] for p in ids])
        scores={j:np.array([float(cells[p][j]['doubt']) for p in ids]) for j in judges}
        scores['pool_rank']=np.mean([rank(scores[j]) for j in judges],axis=0)
        scores['pool_raw']=np.mean([scores[j] for j in judges],axis=0)
        scores['target_own']=np.array([100-np.mean(conf[p]) for p in ids])
        scores['own_plus_pool']=.5*(rank(scores['target_own'])+rank(scores['pool_rank']))
        keys=list(scores)
        point={k:auc(y,x) for k,x in scores.items()}
        ug, gi=np.unique(group,return_inverse=True)
        rng=np.random.default_rng(SEED+bi)
        boots=np.empty((B,len(keys)))
        for z in range(B):
            weights=rng.multinomial(len(ug),np.ones(len(ug))/len(ug))[gi]
            boots[z]=[auc(y,scores[k],weights) for k in keys]
        sig={}
        for i,k in enumerate(keys):
            sig[k]=dict(auc=point[k],ci=np.nanquantile(boots[:,i],[.025,.975]).tolist(),
                        review=[review(y,scores[k],f) for f in [.1,.2,.3]],
                        logged_extra_cost_per_1000_items=(1000*np.mean([sum(costs[p,j] for j in judges) for p in ids])
                            if k in ['pool_rank','pool_raw','own_plus_pool'] else
                            0 if k=='target_own' else 1000*np.mean([costs[p,k] for p in ids])))
        contrasts={}
        for a,b in [('pool_rank','qwen3.5-4b'),('pool_rank','gpt-oss-20b'),
                    ('pool_rank','target_own'),('own_plus_pool','target_own'),('pool_raw','pool_rank')]:
            delta=boots[:,keys.index(a)]-boots[:,keys.index(b)]
            contrasts[f'{a}_minus_{b}']=dict(gain=point[a]-point[b],ci=np.nanquantile(delta,[.025,.975]).tolist())
        s=dict(bench=bench,target=target,n=len(ids),groups=len(ug),errors=int(y.sum()),error_rate=float(y.mean()),
               judges=judges,signals=sig,contrasts=contrasts,
               target_logged_cost_per_1000_items=1000*np.mean([costs[p,target] for p in ids]),
               best_individual_hindsight=max(judges,key=lambda j:point[j]),
               mean_individual_auc=float(np.mean([point[j] for j in judges])))
        out.append(s)
        for i,p in enumerate(ids):
            saved.append(dict(bench=bench,pair_id=p,group=group[i],target_error=int(y[i]),
                              **{k:float(v[i]) for k,v in scores.items()}))
        print(bench,len(ids),'AUC',{k:round(point[k],3) for k in ['qwen3.5-4b','gpt-oss-20b','pool_rank','pool_raw','target_own','own_plus_pool']},
              'recall20',{k:round(sig[k]['review'][1]['recall'],3) for k in ['qwen3.5-4b','gpt-oss-20b','pool_rank','target_own']},flush=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'summary.json').write_text(json.dumps(dict(seed=SEED,bootstrap_replicates=B,
        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},results=out),indent=2))
    fields=list(dict.fromkeys(k for r in saved for k in r))
    with (OUT/'shared_cohort.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(saved)


if __name__=='__main__':
    assert auc(np.array([0,1]),np.array([0,1]))==1
    assert auc(np.array([0,1]),np.array([1,1]))==.5
    assert np.allclose(rank(np.array([1,1,2])),[.5,.5,1.])
    assert abs(review(np.array([0,1,0,1]),np.ones(4),.2)['recall']-.2)<1e-10
    main()
