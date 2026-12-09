"""Offline comparison on exactly the first slide's shared eight-model cohort."""
import csv
import hashlib
import json
from pathlib import Path

from compare_confidence_correctness import auc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    paths = [HERE/'results/confidence_correctness/matched_items.csv',
             HERE/'results/confidence_panel/shared_cohort.csv',
             HERE/'results/confidence_panel/summary.json']
    matched = list(csv.DictReader(paths[0].open()))
    lookup = {(r['bench'], r['pair_id'], r['judge']): r for r in matched}
    assert len(lookup) == len(matched)
    shared = list(csv.DictReader(paths[1].open()))
    prior = json.loads(paths[2].read_text())
    results = []
    for benchmark in prior['results']:
        cohort = [r for r in shared if r['bench'] == benchmark['bench']]
        assert len(cohort) == benchmark['n']
        rows = []
        for r in cohort:
            row = dict(group=r['group'], target_error=int(r['target_error']),
                       pool_confidence=float(r['pool_rank']))
            for judge in benchmark['judges']:
                old = lookup[r['bench'], r['pair_id'], judge]
                assert old['target_error'] == r['target_error'] and old['group'] == r['group']
                assert float(old['doubt']) == float(r[judge])
                row[judge+'_wrong'] = int(old['wrong'])
                row[judge+'_confidence'] = float(old['doubt'])
            row['pool_wrong'] = sum(row[j+'_wrong'] for j in benchmark['judges'])/7
            rows.append(row)
        signals = {}
        for judge in benchmark['judges']:
            correctness_auc = auc(rows, judge+'_wrong')
            positives = [r for r in rows if r['target_error']]
            negatives = [r for r in rows if not r['target_error']]
            binary_auc = .5*(sum(r[judge+'_wrong'] for r in positives)/len(positives)
                             + sum(1-r[judge+'_wrong'] for r in negatives)/len(negatives))
            assert abs(correctness_auc-binary_auc) < 1e-12
            confidence_auc = auc(rows, judge+'_confidence')
            assert abs(confidence_auc-benchmark['signals'][judge]['auc']) < 1e-12
            signals[judge] = dict(confidence_auc=confidence_auc, correctness_auc=correctness_auc,
                                  confidence_minus_correctness=confidence_auc-correctness_auc)
        pool_confidence = auc(rows, 'pool_confidence')
        assert abs(pool_confidence-benchmark['signals']['pool_rank']['auc']) < 1e-12
        pool_correctness = auc(rows, 'pool_wrong')
        signals['pool'] = dict(confidence_auc=pool_confidence, correctness_auc=pool_correctness,
                               confidence_minus_correctness=pool_confidence-pool_correctness)
        results.append(dict(bench=benchmark['bench'], target=benchmark['target'], n=len(rows),
                            signals=signals))
    out = HERE/'results/confidence_panel/correctness_comparison.json'
    out.write_text(json.dumps(dict(
        method='AUROC for strong-judge error, matched all-eight-valid item cohort. Point estimates only.',
        correctness='Single weak judge: wrong=1, right=0. Seven-judge pool: fraction of weak judges wrong.',
        confidence='Single judge: 100 minus stated confidence. Pool: mean within-judge uncertainty percentile rank.',
        pairwise='Error means wrong in at least one answer order; confidence averaged across orders.',
        caution='Correctness requires reference labels: an oracle diagnostic, not a label-free deployment signal.',
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        results=results), indent=2)+'\n')
    print(json.dumps([dict(bench=r['bench'],n=r['n'],signals={k:r['signals'][k] for k in
                     ['qwen3.5-4b','gpt-oss-20b','pool']}) for r in results]))


if __name__ == '__main__':
    main()
