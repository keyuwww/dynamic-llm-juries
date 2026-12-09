"""Cached confidence-weighted disagreement; no model calls or remote dependencies.

Primary directional risk per order: d*c + (1-d)*(1-c), c=confidence/100.
Controls: disagreement, uncertainty, disagreement*c, and the target's own signals.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from analyze_confidence_panel import auc
from analyze_confidence_review import FOLDS, BUDGETS, folds_for, evaluate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE/'results/weighted_disagreement'
SEED = 20261123
BOOTSTRAPS = 2000
RIDGE = 1.


def weighted_risk(disagree, confidence):
    return disagree*confidence + (1-disagree)*(1-confidence)


def fit_logistic(x, y):
    """Fixed ridge strength on standardized training features; intercept unpenalized."""
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-12] = 1.
    z = np.column_stack([np.ones(len(x)), (x-mean)/scale])
    beta = np.zeros(z.shape[1])
    beta[0] = np.log((y.sum()+.5)/(len(y)-y.sum()+.5))
    penalty = np.diag([0.]+[RIDGE]*(z.shape[1]-1))
    def objective(b):
        t = z@b
        return float(np.sum(np.logaddexp(0, t)-y*t)+.5*b@penalty@b)
    converged = False
    for _ in range(100):
        p = 1/(1+np.exp(-np.clip(z@beta, -35, 35)))
        grad = z.T@(p-y)+penalty@beta
        hess = (z.T*(p*(1-p)))@z+penalty
        step = np.linalg.solve(hess+1e-10*np.eye(len(beta)), grad)
        old = objective(beta)
        factor = 1.
        while objective(beta-factor*step) > old+1e-10:
            factor *= .5
            assert factor > 1e-10
        beta -= factor*step
        if np.max(np.abs(factor*step)) < 1e-8:
            converged = True
            break
    assert converged and np.all(np.isfinite(beta))
    return dict(mean=mean.tolist(), scale=scale.tolist(), beta=beta.tolist())


def predict(model, x):
    z = np.column_stack([np.ones(len(x)), (x-np.array(model['mean']))/np.array(model['scale'])])
    return 1/(1+np.exp(-np.clip(z@np.array(model['beta']), -35, 35)))


def bootstrap_metrics(y, specs, weights):
    """Review recall and within-fold AUROC, using cached score-bin membership."""
    n_scores = len(specs[0][1])
    caught, concordant = np.zeros((n_scores, len(BUDGETS))), np.zeros(n_scores)
    denominator = 0.
    for mask, inverses in specs:
        w, target = weights[mask], y[mask]
        positive = w*target
        denominator += positive.sum()*(w.sum()-positive.sum())
        capacity = np.array(BUDGETS)*w.sum()
        for i, inverse in enumerate(inverses):
            mass = np.bincount(inverse, weights=w)
            errors = np.bincount(inverse, weights=positive)
            negative = mass-errors
            higher = np.cumsum(mass[::-1])[::-1]-mass
            available = np.clip(capacity[:, None]-higher, 0, mass)
            probability = np.divide(available, mass, out=np.zeros_like(available), where=mass > 0)
            caught[i] += probability@errors
            concordant[i] += np.sum(errors*(np.cumsum(negative)-.5*negative))
    return caught/np.dot(y, weights), concordant/denominator


def self_check():
    assert np.allclose(weighted_risk(np.array([0,1,0,1]), np.array([.9,.9,.5,.5])), [.1,.9,.5,.5])
    y = np.array([0.,0.,0.,1.])
    model = fit_logistic(np.zeros((4,2)), y)
    assert np.allclose(predict(model, np.zeros((4,2))), .25, atol=1e-6)
    x = np.array([[-2.],[-1.],[1.],[2.]])
    model = fit_logistic(x, np.array([0.,0.,1.,1.]))
    p = predict(model,x)
    assert np.all(np.diff(p)>0) and np.allclose(p+p[::-1],1)


def read_calls(path, bench):
    calls = defaultdict(dict)
    for line in path.open():
        r = json.loads(line)
        if bench == 'rb2':
            pair, order = r['item_id'], 'single'
        else:
            pair, suffix = r['item_id'].rsplit('|',1)
            order = {'ab':'0','ba':'1','o0':'0','o1':'1'}[suffix]
        key = (pair, r['judge'])
        assert order not in calls[key]
        calls[key][order] = r
    return calls


def main():
    self_check()
    OUT.mkdir(parents=True, exist_ok=True)
    plan = dict(date='2026-11-23', seed=SEED, folds=FOLDS, bootstraps=BOOTSTRAPS,
        primary='Recall of fixed target errors at 20% review; weighted vs disagreement, full vs fitted baseline, full vs fitted strong-only, full vs flip-first strong-only',
        weighted_formula='mean_over_orders(d*c+(1-d)*(1-c)); c=stated confidence/100, d=verdict disagreement in the SAME order',
        product_sensitivity='mean_over_orders(d*c)',
        fitted_baseline=['target uncertainty','target order flip','observer disagreement'],
        fitted_full=['target uncertainty','target order flip','observer disagreement','observer uncertainty','confidence-weighted disagreement'],
        fit='Fixed L2=1 on standardized features; unpenalized intercept; no tuning or model selection on test labels',
        pool='Equal average across seven observers BEFORE fitting or evaluating; no hindsight observer selection',
        intervals='2000 source-group bootstraps within frozen folds; fitted models not refitted; simultaneous intervals across 160 primary contrasts',
        audit_extension='After the first result inspection, added a direct flip-first target-only control: the any-order endpoint makes every canonical target flip a known error without gold labels.',
        limits='Reused complete-case cohort and historical targets; one five-fold partition; no new-data confirmation; raw stated scores are not assumed calibrated probabilities.')
    (OUT/'analysis_plan.json').write_text(json.dumps(plan, indent=2))
    panel_path = HERE/'results/confidence_panel/summary.json'
    cohort_path = HERE/'results/confidence_panel/shared_cohort.csv'
    previous_path = HERE/'results/confidence_review/predictions.csv'
    panel = json.loads(panel_path.read_text())
    for name, value in panel['input_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == value, name
    cohort = list(csv.DictReader(cohort_path.open()))
    prev_folds = {(r['bench'],r['pair_id']):int(r['fold']) for r in csv.DictReader(previous_path.open())}
    results, features, predictions, flat, families = [], [], [], [], []
    inputs = [panel_path, cohort_path, previous_path, Path(__file__), OUT/'analysis_plan.json']
    for bi, previous in enumerate(panel['results']):
        bench, target, judges = previous['bench'], previous['target'], previous['judges']
        source = HERE/f'results/confidence/{bench}/judgments.jsonl'
        inputs.append(source)
        calls = read_calls(source, bench)
        rows = [r for r in cohort if r['bench']==bench]
        ids = [r['pair_id'] for r in rows]
        y = np.array([int(r['target_error']) for r in rows])
        groups = np.array([r['group'] for r in rows])
        folds = folds_for(groups, SEED+bi)
        assert all(folds[i]==prev_folds[bench,pair] for i,pair in enumerate(ids))
        orders = ['single'] if bench=='rb2' else ['0','1']
        strong = np.array([[calls[p,target][o]['verdict'] for o in orders] for p in ids])
        gold = np.array([[calls[p,target][o]['gold'] for o in orders] for p in ids])
        assert np.array_equal(y, np.any(strong!=gold,axis=1))
        # In reversed order, canonical A/B labels invert. Opposite canonical choices imply an error.
        flip = np.zeros(len(y)) if bench=='rb2' else (strong[:,0]==strong[:,1]).astype(float)
        assert np.all(y[flip.astype(bool)]==1)
        strong_doubt = np.array([float(r['target_own'])/100 for r in rows])
        vectors = {}
        below50 = 0
        for j in judges:
            verdict = np.array([[calls[p,j][o]['verdict'] for o in orders] for p in ids])
            c = np.array([[calls[p,j][o]['conf']/100 for o in orders] for p in ids])
            assert np.all((c>=0)&(c<=1))
            assert all(calls[p,j][o]['gold']==calls[p,target][o]['gold'] for p in ids for o in orders)
            d = (verdict!=strong).astype(float)
            below50 += int((c<.5).sum())
            vectors[j] = dict(uncertainty=np.mean(1-c,axis=1), disagreement=d.mean(axis=1),
                weighted=weighted_risk(d,c).mean(axis=1), product=(d*c).mean(axis=1))
            assert np.allclose(vectors[j]['uncertainty'], [float(r[j])/100 for r in rows])
        vectors['pool'] = {k:np.mean([vectors[j][k] for j in judges],axis=0) for k in vectors[judges[0]]}
        scores = {'target_own':strong_doubt, 'target_flip_first':2*flip+strong_doubt}
        for j,v in vectors.items():
            for k, x in v.items(): scores[k+'__'+j] = x
        fitted, audits = {}, []
        for f in range(FOLDS):
            train, test = folds!=f, folds==f
            assert not set(groups[train])&set(groups[test])
            strong_x = np.column_stack([strong_doubt, flip])
            matrices = {'fit_strong':strong_x}
            for j,v in vectors.items():
                matrices['fit_base__'+j] = np.column_stack([strong_x,v['disagreement']])
                matrices['fit_full__'+j] = np.column_stack([strong_x,v['disagreement'],v['uncertainty'],v['weighted']])
            fits = {}
            for key,x in matrices.items():
                model = fit_logistic(x[train], y[train])
                if key not in fitted: fitted[key] = np.zeros(len(y))
                fitted[key][test] = predict(model,x[test])
                fits[key] = model
            audits.append(dict(fold=f, train_items=int(train.sum()), test_items=int(test.sum()),
                test_errors=int(y[test].sum()), fitted_models=fits))
        scores.update(fitted)
        keys = list(scores)
        recall, roc = evaluate(y,scores,folds)
        specs = [(folds==f,[np.unique(s[folds==f],return_inverse=True)[1] for s in scores.values()]) for f in range(FOLDS)]
        br, ba = bootstrap_metrics(y,specs,np.ones(len(y)))
        assert np.allclose(br,recall) and np.allclose(ba,roc)
        # Calibrated probability quality is only evaluated for the fitted predictors.
        fitted_keys = list(fitted)
        prob = np.array([fitted[k] for k in fitted_keys])
        square_loss = (prob-y)**2
        clipped = np.clip(prob,1e-12,1-1e-12)
        log_loss = -(y*np.log(clipped)+(1-y)*np.log1p(-clipped))
        unique, inverse = np.unique(groups,return_inverse=True)
        gf = np.array([folds[np.flatnonzero(groups==g)[0]] for g in unique])
        rng = np.random.default_rng(SEED+300+bi)
        boots_r = np.empty((BOOTSTRAPS,len(keys),len(BUDGETS)))
        boots_a = np.empty((BOOTSTRAPS,len(keys)))
        boots_b = np.empty((BOOTSTRAPS,len(fitted_keys)))
        boots_l = np.empty_like(boots_b)
        for z in range(BOOTSTRAPS):
            gw = np.zeros(len(unique))
            for f in range(FOLDS):
                ix = np.flatnonzero(gf==f)
                gw[ix] = rng.multinomial(len(ix), np.full(len(ix),1/len(ix)))
            w = gw[inverse]
            boots_r[z],boots_a[z] = bootstrap_metrics(y,specs,w)
            boots_b[z] = square_loss@w/w.sum()
            boots_l[z] = log_loss@w/w.sum()
        metrics = {}
        stable = flip==0
        for i,k in enumerate(keys):
            metrics[k] = dict(auc=float(roc[i]), auc_ci=np.nanquantile(boots_a[:,i],[.025,.975]).tolist(),
                stable_target_auc=auc(y[stable],scores[k][stable]),
                review=[dict(budget=b,recall=float(recall[i,q]),ci=np.nanquantile(boots_r[:,i,q],[.025,.975]).tolist()) for q,b in enumerate(BUDGETS)])
            if k in fitted:
                fi = fitted_keys.index(k)
                metrics[k].update(brier=float(square_loss[fi].mean()),log_loss=float(log_loss[fi].mean()))
            flat.append(dict(bench=bench,signal=k,auc=float(roc[i]),recall20=float(recall[i,1]),
                brier=metrics[k].get('brier',''),log_loss=metrics[k].get('log_loss','')))
        contrasts = {}
        for j in vectors:
            pairs = [('weighted_vs_disagreement','weighted__'+j,'disagreement__'+j),
                     ('disagreement_vs_target','disagreement__'+j,'target_own'),
                     ('weighted_vs_uncertainty','weighted__'+j,'uncertainty__'+j),
                     ('weighted_vs_target','weighted__'+j,'target_own'),
                     ('weighted_vs_flip_first','weighted__'+j,'target_flip_first'),
                     ('full_vs_base','fit_full__'+j,'fit_base__'+j),
                     ('base_vs_strong','fit_base__'+j,'fit_strong'),
                     ('full_vs_strong','fit_full__'+j,'fit_strong'),
                     ('full_vs_flip_first','fit_full__'+j,'target_flip_first'),
                     ('product_vs_disagreement','product__'+j,'disagreement__'+j)]
            for name,a,b in pairs:
                ai, bj = keys.index(a),keys.index(b)
                dr = boots_r[:,ai]-boots_r[:,bj]
                da = boots_a[:,ai]-boots_a[:,bj]
                contrast = dict(a=a,b=b,auc_gain=float(roc[ai]-roc[bj]),
                    auc_gain_ci=np.nanquantile(da,[.025,.975]).tolist(),
                    review=[dict(budget=budget,gain=float(recall[ai,q]-recall[bj,q]),
                        ci=np.nanquantile(dr[:,q],[.025,.975]).tolist()) for q,budget in enumerate(BUDGETS)])
                if a in fitted and b in fitted:
                    af,bf = fitted_keys.index(a),fitted_keys.index(b)
                    contrast.update(brier_change=float(square_loss[af].mean()-square_loss[bf].mean()),
                        brier_change_ci=np.nanquantile(boots_b[:,af]-boots_b[:,bf],[.025,.975]).tolist(),
                        log_loss_change=float(log_loss[af].mean()-log_loss[bf].mean()),
                        log_loss_change_ci=np.nanquantile(boots_l[:,af]-boots_l[:,bf],[.025,.975]).tolist())
                contrasts[name+'__'+j] = contrast
                if name in ['weighted_vs_disagreement','full_vs_base','full_vs_strong','full_vs_flip_first']:
                    families.append((dr[:,1],contrast['review'][1]))
        for i,pair in enumerate(ids):
            for j,v in vectors.items():
                features.append(dict(bench=bench,pair_id=pair,group=groups[i],fold=int(folds[i]),observer=j,
                    target_error=int(y[i]),target_flip=int(flip[i]),target_uncertainty=float(strong_doubt[i]),
                    **{k:float(x[i]) for k,x in v.items()}))
            predictions.append(dict(bench=bench,pair_id=pair,group=groups[i],fold=int(folds[i]),
                target_error=int(y[i]),**{k:float(x[i]) for k,x in scores.items()}))
        results.append(dict(bench=bench,target=target,judges=judges,n=len(y),groups=len(unique),errors=int(y.sum()),
            target_flips=int(flip.sum()),stable_items=int(stable.sum()),stable_errors=int(y[stable].sum()),
            observer_calls_below50=below50,policies=metrics,contrasts=contrasts,folds=audits))
        print(bench,'pool AUC',[round(metrics[k+'__pool']['auc'],3) for k in ['uncertainty','disagreement','weighted']],
              'pool recall20',[round(metrics[k+'__pool']['review'][1]['recall'],3) for k in ['uncertainty','disagreement','weighted']],
              'full-base',round(contrasts['full_vs_base__pool']['review'][1]['gain'],3),flush=True)
    assert len(families)==160
    standardized = []
    for draws,point in families:
        sd = np.nanstd(draws,ddof=1)
        standardized.append(np.abs((draws-point['gain'])/sd) if sd>1e-12 else np.zeros(BOOTSTRAPS))
    critical = float(np.nanquantile(np.nanmax(standardized,axis=0),.95))
    for draws,point in families:
        width = critical*float(np.nanstd(draws,ddof=1))
        point['simultaneous_ci'] = [max(-1.,point['gain']-width),min(1.,point['gain']+width)]
    result = dict(plan=plan,simultaneous_family=160,critical=critical,
        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},results=results)
    (OUT/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for name,rows in [('features.csv',features),('predictions.csv',predictions),('policy_summary.csv',flat)]:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        with (OUT/name).open('w',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print('Saved',OUT,flush=True)


if __name__=='__main__': main()
