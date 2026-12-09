"""Exhaustive, descriptive panel-size audit from cached same-call confidence.

No model inference or best-subset selection. All sizes use the same complete-case
items. Full-cohort percentile ranks match analyze_confidence_panel.py: this is
retrospective, not a held-out policy-selection experiment.
"""
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

from analyze_confidence_panel import auc, rank

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'results/confidence_panel_size'
SEED = 20261123
B = 2000


def bootstrap_auc(y, score, weights):
    """Weighted AUROC with half credit for ties; resamples source groups."""
    order = np.argsort(score, kind='stable')
    starts = np.r_[0, 1 + np.flatnonzero(np.diff(score[order]))]
    answer = []
    for block in np.array_split(weights, 8):
        w = block[:, order]
        pos = np.add.reduceat(w * y[order], starts, axis=1)
        neg = np.add.reduceat(w * (1-y[order]), starts, axis=1)
        numerator = np.sum(pos * (np.cumsum(neg, axis=1) - .5*neg), axis=1)
        denominator = pos.sum(axis=1) * neg.sum(axis=1)
        answer.extend(np.divide(numerator, denominator,
            out=np.full(len(block), np.nan), where=denominator > 0))
    return np.asarray(answer)


def interval(x):
    return np.nanquantile(x, [.025, .975]).tolist()


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    source = HERE / 'results/confidence_panel/shared_cohort.csv'
    previous = HERE / 'results/confidence_panel/summary.json'
    prior = json.loads(previous.read_text())['results']
    rows = list(csv.DictReader(source.open()))
    all_subsets, size_rows, results, per_model = [], [], [], {}
    for bi, baseline in enumerate(prior):
        bench, judges = baseline['bench'], baseline['judges']
        items = [r for r in rows if r['bench'] == bench]
        assert len(items) == baseline['n'] and len(judges) == 7
        assert len({r['pair_id'] for r in items}) == len(items)
        y = np.array([int(r['target_error']) for r in items])
        raw = {j: np.array([float(r[j]) for r in items]) for j in judges}
        ranks = {j: rank(raw[j]) for j in judges}
        strong = np.array([float(r['target_own']) for r in items])
        strong_rank = rank(strong)
        strong_auc = auc(y, strong)
        assert np.isclose(strong_auc, baseline['signals']['target_own']['auc'])
        sizes = []
        for k in range(1, 8):
            subset_rows = []
            for subset in itertools.combinations(judges, k):
                score = np.mean([ranks[j] for j in subset], axis=0)
                # Same fixed 50/50 rule as the earlier full-cohort panel analysis.
                blend = .5 * (strong_rank + rank(score))
                a, combined = auc(y, score), auc(y, blend)
                if k == 1:
                    assert np.isclose(a, baseline['signals'][subset[0]]['auc'])
                if k == 7:
                    assert np.isclose(a, baseline['signals']['pool_rank']['auc'])
                    assert np.isclose(combined, baseline['signals']['own_plus_pool']['auc'])
                subset_rows.append(dict(bench=bench, size=k, judges=';'.join(subset),
                    weak_auc=a, combined_auc=combined, target_auc=strong_auc))
            assert len(subset_rows) == math.comb(7, k)
            all_subsets.extend(subset_rows)
            weak = np.array([r['weak_auc'] for r in subset_rows])
            mixed = np.array([r['combined_auc'] for r in subset_rows])
            sizes.append(dict(bench=bench, size=k, subset_count=len(weak),
                weak_mean=float(weak.mean()), weak_min=float(weak.min()),
                weak_max=float(weak.max()), weak_sd=float(weak.std()),
                combined_mean=float(mixed.mean()), combined_min=float(mixed.min()),
                combined_max=float(mixed.max()), target_auc=strong_auc,
                weak_fraction_above_target=float(np.mean(weak > strong_auc)),
                combined_fraction_above_target=float(np.mean(mixed > strong_auc))))
        size_rows.extend(sizes)
        # Resample all observers and target together, independently by benchmark.
        groups, inverse = np.unique([r['group'] for r in items], return_inverse=True)
        rng = np.random.default_rng(SEED + bi)
        weights = rng.multinomial(len(groups), np.ones(len(groups))/len(groups), size=B)[:, inverse]
        target_boot = bootstrap_auc(y, strong, weights)
        for j in judges:
            boot = bootstrap_auc(y, raw[j], weights)
            # Independent scalar implementation checks ties and weighted counts.
            for z in [0, 17, B-1]:
                assert np.isclose(boot[z], auc(y, raw[j], weights[z]), equal_nan=True)
            per_model.setdefault(j, []).append(dict(bench=bench,
                auc=auc(y, raw[j]), target_auc=strong_auc, boot=boot, target_boot=target_boot))
        results.append(dict(bench=bench, target=baseline['target'], judges=judges,
            n=len(items), groups=len(groups), errors=int(y.sum()), sizes=sizes))
        print(bench, 'mean single → seven:', round(sizes[0]['weak_mean'], 3),
            round(sizes[-1]['weak_mean'], 3), 'strong:', round(strong_auc, 3), flush=True)

    individuals = []
    for j, records in per_model.items():
        boot = np.mean([r['boot'] for r in records], axis=0)
        target_boot = np.mean([r['target_boot'] for r in records], axis=0)
        avg = float(np.mean([r['auc'] for r in records]))
        target_avg = float(np.mean([r['target_auc'] for r in records]))
        individuals.append(dict(judge=j, benchmark_count=len(records),
            benchmarks=[r['bench'] for r in records], mean_auc=avg, ci=interval(boot),
            matched_target_mean=target_avg, gap=avg-target_avg,
            gap_ci=interval(boot-target_boot),
            per_benchmark={r['bench']: r['auc'] for r in records}))
    # Shared-five-benchmark models first; partial-coverage models form a separate block.
    individuals.sort(key=lambda r: (r['benchmark_count'] != 5, -r['mean_auc']))
    macro = []
    for k in range(1, 8):
        subset = [r for r in size_rows if r['size'] == k]
        macro.append(dict(size=k, weak_mean=float(np.mean([r['weak_mean'] for r in subset])),
            combined_mean=float(np.mean([r['combined_mean'] for r in subset])),
            target_auc=float(np.mean([r['target_auc'] for r in subset]))))
    assert len(all_subsets) == 5*127
    assert np.isclose(macro[0]['weak_mean'], np.mean([r['mean_individual_auc'] for r in prior]))
    OUT.mkdir(parents=True, exist_ok=True)
    payload = dict(plan=dict(date='2026-11-23', new_model_calls=0,
        aggregation='Mean within-observer full-cohort uncertainty percentile rank',
        combinations='All 127 nonempty subsets per benchmark; no label-based subset selection',
        combination='Fixed 50/50 target uncertainty percentile + panel-score percentile',
        size_bands='Minimum–maximum over compositions, NOT confidence intervals',
        model_average='Equal-weight mean of per-benchmark AUROCs; exclude benchmark where observer is target',
        bootstrap_replicates=B, seed=SEED,
        intervals='Individual macro means and paired gaps: unadjusted source-group bootstrap, independent across benchmarks; no generalization to unseen benchmarks',
        limitations='Historical targets; complete-case reused data; full-cohort ranks; no new confirmation or significance tests for size curves'),
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [source, previous, Path(__file__), HERE/'analyze_confidence_panel.py']},
        results=results, macro_by_size=macro, individual_means=individuals)
    (OUT/'summary.json').write_text(json.dumps(payload, indent=2))
    write_csv(OUT/'all_subsets.csv', all_subsets)
    write_csv(OUT/'by_size.csv', size_rows)
    write_csv(OUT/'individual_means.csv', [dict(judge=r['judge'], benchmarks=';'.join(r['benchmarks']),
        benchmark_count=r['benchmark_count'], mean_auc=r['mean_auc'],
        ci_low=r['ci'][0], ci_high=r['ci'][1], matched_target_mean=r['matched_target_mean'],
        gap=r['gap'], gap_ci_low=r['gap_ci'][0], gap_ci_high=r['gap_ci'][1]) for r in individuals])
    print('Macro curve:', json.dumps(macro), flush=True)


if __name__ == '__main__':
    main()
