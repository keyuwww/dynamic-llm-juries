"""Label-free verdict disagreement versus confidence, on the slide's same cohort.

No inference or fitting. Labels are only used for the offline target-error AUROC.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from compare_confidence_correctness import auc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def disagreement(weak, strong):
    assert len(weak) == len(strong) and len(weak) in (1, 2)
    assert all(v in (0, 1) for v in weak+strong)
    return sum(a != b for a, b in zip(weak, strong))/len(weak)


def main():
    paths = [HERE/'results/confidence_panel/summary.json',
             HERE/'results/confidence_panel/shared_cohort.csv',
             HERE/'results/weighted_disagreement/features.csv']
    panel = json.loads(paths[0].read_text())
    cohort = list(csv.DictReader(paths[1].open()))
    cached = list(csv.DictReader(paths[2].open()))
    lookup = {(r['bench'], r['pair_id'], r['observer']): r for r in cached}
    assert len(lookup) == len(cached)
    results = []
    for benchmark in panel['results']:
        bench, target, judges = benchmark['bench'], benchmark['target'], benchmark['judges']
        source = HERE/f'results/confidence/{bench}/judgments.jsonl'
        paths.append(source)
        calls = defaultdict(dict)
        for line in source.open():
            r = json.loads(line)
            pair, order = (r['item_id'], 'single') if bench == 'rb2' else r['item_id'].rsplit('|', 1)
            assert order not in calls[pair, r['judge']]
            calls[pair, r['judge']][order] = r
        shared = [r for r in cohort if r['bench'] == bench]
        assert len(shared) == benchmark['n']
        rows = []
        for item in shared:
            pair = item['pair_id']
            target_calls = calls[pair, target]
            orders = sorted(target_calls)
            assert len(orders) == (1 if bench == 'rb2' else 2)
            strong_verdicts = [target_calls[o]['verdict'] for o in orders]
            row = dict(group=item['group'], target_error=int(item['target_error']),
                       pool_confidence=float(item['pool_rank']))
            # Labels verify the evaluation outcome; they never enter disagreement().
            assert row['target_error'] == int(any(target_calls[o]['verdict'] != target_calls[o]['gold'] for o in orders))
            for judge in judges:
                weak_calls = calls[pair, judge]
                assert set(weak_calls) == set(orders)
                d = disagreement([weak_calls[o]['verdict'] for o in orders], strong_verdicts)
                old = lookup[bench, pair, judge]
                assert old['target_error'] == item['target_error'] and old['group'] == item['group']
                assert abs(d-float(old['disagreement'])) < 1e-12
                row[judge+'_disagreement'] = d
                row[judge+'_confidence'] = float(item[judge])
            row['pool_disagreement'] = sum(row[j+'_disagreement'] for j in judges)/7
            assert abs(row['pool_disagreement']-float(lookup[bench,pair,'pool']['disagreement'])) < 1e-12
            rows.append(row)
        signals = {}
        for judge in judges+['pool']:
            conf_auc = auc(rows, judge+'_confidence')
            key = 'pool_rank' if judge == 'pool' else judge
            assert abs(conf_auc-benchmark['signals'][key]['auc']) < 1e-12
            d_auc = auc(rows, judge+'_disagreement')
            signals[judge] = dict(confidence_auc=conf_auc, disagreement_auc=d_auc,
                                  confidence_minus_disagreement=conf_auc-d_auc)
        results.append(dict(bench=bench, target=target, n=len(rows), signals=signals))
    output = dict(
        method='Whole-cohort AUROC on the slide\'s same all-eight-valid items; no fitting or label-dependent predictor.',
        disagreement='Mean of 1[weak verdict differs from strong verdict] across matched answer orders; 0/1 for single-answer items.',
        pool='Equal mean of the seven non-target judges\' disagreement scores.',
        labels='Reference labels define strong-judge errors only for offline evaluation; never used to construct disagreement.',
        limitations='Disagreement is not known weak correctness. Historical targets are fixed retrospectively. Point estimates only. Confidence pool uses percentile ranks.',
        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        results=results)
    (HERE/'results/confidence_panel/label_free_comparison.json').write_text(json.dumps(output, indent=2)+'\n')
    print(json.dumps([dict(bench=r['bench'],n=r['n'],signals={j:r['signals'][j] for j in
                          ['qwen3.5-4b','gpt-oss-20b','pool']}) for r in results]))


if __name__ == '__main__':
    assert disagreement([1,0], [1,0]) == 0
    assert disagreement([1,0], [0,1]) == 1
    assert disagreement([1,1], [1,0]) == .5
    assert disagreement([0], [1]) == 1
    main()
