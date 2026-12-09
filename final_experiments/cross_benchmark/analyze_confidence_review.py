"""All cached observers: fixed-budget review with group-disjoint calibration folds.

No inference. The target and complete-case cohort remain those of confidence_panel.
The bootstrap conditions on the five fitted folds, not a rerun of model selection.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from analyze_confidence_panel import auc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'results/confidence_review'
SEED = 20261123
FOLDS = 5
BOOTSTRAPS = 2000
BUDGETS = [.1, .2, .3]


def percentile(train, query):
    """Midpoint empirical CDF, fitted exclusively to training scores (no labels)."""
    ordered = np.sort(train)
    return (np.searchsorted(ordered, query, 'left') +
            np.searchsorted(ordered, query, 'right')) / (2 * len(train))


def folds_for(groups, seed):
    """Randomize groups then balance item counts; do not stratify using test labels."""
    unique, counts = np.unique(groups, return_counts=True)
    rng = np.random.default_rng(seed)
    shuffled = rng.permutation(len(unique))
    order = sorted(shuffled, key=lambda i: -counts[i])
    sizes = np.zeros(FOLDS, dtype=int)
    assignment = {}
    for i in order:
        f = int(np.argmin(sizes))
        assignment[unique[i]] = f
        sizes[f] += counts[i]
    return np.array([assignment[g] for g in groups])


def review_weights(score, budget, weights=None):
    """Expected random allocation for tied risk scores, including bootstrap weights."""
    if weights is None:
        weights = np.ones(len(score))
    _, inverse = np.unique(score, return_inverse=True)
    mass = np.bincount(inverse, weights=weights)
    higher = np.cumsum(mass[::-1])[::-1] - mass
    available = np.clip(budget * weights.sum() - higher, 0, mass)
    probability = np.divide(available, mass, out=np.zeros_like(mass), where=mass > 0)
    return weights * probability[inverse]


def evaluate(y, scores, folds, weights=None):
    if weights is None:
        weights = np.ones(len(y))
    caught = np.zeros((len(scores), len(BUDGETS)))
    roc_numerator = np.zeros(len(scores))
    roc_denominator = 0.
    for f in range(FOLDS):
        mask = folds == f
        fy, fw = y[mask], weights[mask]
        pairs = np.dot(fy, fw) * np.dot(1-fy, fw)
        roc_denominator += pairs
        for i, s in enumerate(scores.values()):
            if pairs:
                roc_numerator[i] += pairs * auc(fy, s[mask], fw)
            for j, budget in enumerate(BUDGETS):
                caught[i, j] += np.dot(fy, review_weights(s[mask], budget, fw))
    errors = np.dot(y, weights)
    recalls = caught / errors if errors else np.full_like(caught, np.nan)
    rocs = roc_numerator / roc_denominator if roc_denominator else np.full(len(scores), np.nan)
    return recalls, rocs


def review_draw(y, specs, weights):
    """Reuse score ordering so bootstrap draws do not repeatedly sort fixed scores."""
    caught = np.zeros((len(specs[0][1]), len(BUDGETS)))
    for mask, inverses in specs:
        w = weights[mask]
        ey = w*y[mask]
        capacities = np.array(BUDGETS)*w.sum()
        for i, inverse in enumerate(inverses):
            mass = np.bincount(inverse, weights=w)
            errors = np.bincount(inverse, weights=ey)
            higher = np.cumsum(mass[::-1])[::-1]-mass
            available = np.clip(capacities[:, None]-higher, 0, mass)
            probability = np.divide(available, mass, out=np.zeros_like(available), where=mass > 0)
            caught[i] += probability @ errors
    errors = np.dot(y, weights)
    return caught/errors if errors else np.full_like(caught, np.nan)


def make_scores(raw, judges, train, query):
    ranks = {j: percentile(raw[j][train], raw[j][query]) for j in judges + ['target_own']}
    train_ranks = {j: percentile(raw[j][train], raw[j][train]) for j in judges}
    pool = np.mean([ranks[j] for j in judges], axis=0)
    train_pool = np.mean(list(train_ranks.values()), axis=0)
    pool_rank = percentile(train_pool, pool)
    scores = {'target_own': raw['target_own'][query]}
    scores.update({j: raw[j][query] for j in judges})
    scores.update({'plus__'+j: .5*(ranks['target_own']+ranks[j]) for j in judges})
    scores['pool'] = pool
    scores['plus__pool'] = .5*(ranks['target_own']+pool_rank)
    return scores


def self_check():
    assert np.allclose(percentile(np.array([0, 0, 2]), np.array([-1, 0, 1, 2, 3])),
                       [0, 1/3, 2/3, 5/6, 1])
    score = np.array([0., 0., 1., 2.])
    weights = np.array([2., 1., 3., 1.])
    assert np.isclose(review_weights(score, .2, weights).sum(), .2*weights.sum())
    assert np.allclose(review_weights(np.ones(5), .2), np.full(5, .2))
    expanded = np.repeat(np.arange(4), weights.astype(int))
    y = np.array([0, 1, 1, 0])
    assert np.isclose(np.dot(y, review_weights(score, .3, weights)),
                      np.dot(y[expanded], review_weights(score[expanded], .3)))
    groups = np.array(['a', 'a', 'b', 'c', 'd', 'e', 'e'])
    f = folds_for(groups, SEED)
    assert f[0] == f[1] and f[-1] == f[-2] and len(set(f)) == FOLDS


def main():
    self_check()
    OUT.mkdir(parents=True, exist_ok=True)
    plan = dict(date='2026-11-23', seed=SEED, folds=FOLDS, bootstrap_replicates=BOOTSTRAPS,
        primary_metric='Target-error recall at 20% review per held-out fold', budgets=BUDGETS,
        combination='Fixed 50/50 training-CDF percentiles, no learned weights',
        selection='Training recall@20 chooses target-only, seven single-observer combinations, or pool combination; ties choose lower logged extra cost then ID',
        inference='Paired source-group bootstrap within folds, frozen scores/selections; 40 simultaneous blend-vs-target intervals at 20%',
        limits='Existing reused benchmarks and historical target selection; not fresh confirmation. Rank normalization is not probability calibration.')
    (OUT/'analysis_plan.json').write_text(json.dumps(plan, indent=2))
    cohort_path = HERE/'results/confidence_panel/shared_cohort.csv'
    panel_path = HERE/'results/confidence_panel/summary.json'
    panel = json.loads(panel_path.read_text())
    for name, expected in panel['input_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
    rows = list(csv.DictReader(cohort_path.open()))
    outputs, predictions, exports, families = [], [], [], []
    for bi, previous in enumerate(panel['results']):
        bench, judges = previous['bench'], previous['judges']
        data = [r for r in rows if r['bench'] == bench]
        y = np.array([int(r['target_error']) for r in data])
        groups = np.array([r['group'] for r in data])
        folds = folds_for(groups, SEED+bi)
        raw = {j: np.array([float(r[j]) for r in data]) for j in judges+['target_own']}
        assert len(data) == previous['n'] and int(y.sum()) == previous['errors']
        costs = {j: previous['signals'][j]['logged_extra_cost_per_1000_items'] for j in judges}
        costs.update({'target_own': 0., 'pool': sum(costs.values())})
        costs.update({'plus__'+j: costs[j] for j in judges+['pool']})
        eligible = ['target_own'] + ['plus__'+j for j in judges+['pool']]
        scores, fold_audit = {}, []
        for f in range(FOLDS):
            train, test = folds != f, folds == f
            assert not set(groups[train]) & set(groups[test])
            assert 0 < y[test].sum() < test.sum(), (bench, f)
            train_scores = make_scores(raw, judges, train, train)
            test_scores = make_scores(raw, judges, train, test)
            train_recall = {k: float(np.dot(y[train], review_weights(train_scores[k], .2)) / y[train].sum()) for k in eligible}
            selected = min(eligible, key=lambda k: (-train_recall[k], costs[k], k))
            test_scores['train_selected'] = test_scores[selected]
            for k, values in test_scores.items():
                if k not in scores:
                    scores[k] = np.zeros(len(y))
                scores[k][test] = values
            fold_audit.append(dict(fold=f, train_items=int(train.sum()), test_items=int(test.sum()),
                train_groups=len(set(groups[train])), test_groups=len(set(groups[test])),
                test_errors=int(y[test].sum()), selected=selected,
                train_recall20=train_recall, selected_cost_per_1000=costs[selected]))
        costs['train_selected'] = sum(z['test_items']*z['selected_cost_per_1000'] for z in fold_audit) / len(y)
        keys = list(scores)
        recalls, rocs = evaluate(y, scores, folds)
        specs = [(folds == f, [np.unique(s[folds == f], return_inverse=True)[1]
                  for s in scores.values()]) for f in range(FOLDS)]
        assert np.allclose(review_draw(y, specs, np.ones(len(y))), recalls)
        # Reuse group resampling across all policies; preserve each fitted fold.
        unique, inverse = np.unique(groups, return_inverse=True)
        group_fold = np.array([folds[np.flatnonzero(groups == g)[0]] for g in unique])
        rng = np.random.default_rng(SEED+100+bi)
        boots = np.empty((BOOTSTRAPS, len(keys), len(BUDGETS)))
        for z in range(BOOTSTRAPS):
            group_weights = np.zeros(len(unique))
            for f in range(FOLDS):
                ix = np.flatnonzero(group_fold == f)
                group_weights[ix] = rng.multinomial(len(ix), np.full(len(ix), 1/len(ix)))
            # Review recall is primary; AUROC is only a descriptive secondary score.
            boots[z] = review_draw(y, specs, group_weights[inverse])
        si = keys.index('target_own')
        metrics = {}
        for i, k in enumerate(keys):
            metrics[k] = dict(auc_within_fold=float(rocs[i]), logged_extra_cost_per_1000=costs[k], review=[])
            for bj, budget in enumerate(BUDGETS):
                delta = boots[:, i, bj]-boots[:, si, bj]
                recall = recalls[i, bj]
                metrics[k]['review'].append(dict(budget=budget, recall=float(recall),
                    caught_errors=float(recall*y.sum()), precision=float(recall*y.sum()/(budget*len(y))),
                    retained_error_rate=float((1-recall)*y.sum()/((1-budget)*len(y))),
                    gain=float(recall-recalls[si, bj]),
                    gain_ci=np.nanquantile(delta, [.025, .975]).tolist()))
            if k.startswith('plus__'):
                families.append((bench, k, boots[:, i, 1]-boots[:, si, 1], metrics[k]['review'][1]))
            exports.append(dict(bench=bench, policy=k, auc_within_fold=float(rocs[i]),
                logged_extra_cost_per_1000=costs[k], **{f'recall_{int(100*b)}': float(recalls[i, j]) for j,b in enumerate(BUDGETS)}))
        outputs.append(dict(bench=bench, target=previous['target'], judges=judges, n=len(y),
            errors=int(y.sum()), groups=len(unique), folds=fold_audit, policies=metrics))
        for i, r in enumerate(data):
            predictions.append(dict(bench=bench, pair_id=r['pair_id'], group=r['group'], fold=int(folds[i]),
                target_error=int(y[i]), **{k: float(v[i]) for k,v in scores.items()}))
        best = max(eligible, key=lambda k: metrics[k]['review'][1]['recall'])
        print(bench, 'baseline', round(recalls[si, 1], 3), 'hindsight best', best,
              round(metrics[best]['review'][1]['gain'], 3), 'train-selected',
              round(metrics['train_selected']['review'][1]['gain'], 3), flush=True)
    assert len(families) == 40
    standardized = []
    for bench, key, boot, metric in families:
        sd = float(np.nanstd(boot, ddof=1))
        standardized.append(np.abs((boot-metric['gain'])/sd) if sd > 1e-12 else np.zeros(BOOTSTRAPS))
    critical = float(np.nanquantile(np.nanmax(standardized, axis=0), .95))
    for bench, key, boot, metric in families:
        half = critical * float(np.nanstd(boot, ddof=1))
        metric['gain_simultaneous_ci'] = [max(-1., metric['gain']-half), min(1., metric['gain']+half)]
    inputs = [cohort_path, panel_path, Path(__file__), OUT/'analysis_plan.json']
    result = dict(plan=plan, simultaneous_family_size=40, simultaneous_critical=critical,
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}, results=outputs)
    (OUT/'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False))
    for name, saved in [('predictions.csv', predictions), ('policy_summary.csv', exports)]:
        fields = list(dict.fromkeys(k for r in saved for k in r))
        with (OUT/name).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(saved)
    print('Saved', OUT, 'simultaneous critical', round(critical, 3), flush=True)


if __name__ == '__main__':
    main()
