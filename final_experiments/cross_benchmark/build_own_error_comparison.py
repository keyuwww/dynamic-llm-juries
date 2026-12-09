"""Compare stated confidence as a predictor of own versus fixed-target errors.

No model calls, fitting, or threshold selection. Primary metrics match the slide:
mean confidence across orders, error if either order is wrong. Per-call own-error
AUROCs are saved separately to match the reliability diagram's unit of analysis.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from compare_confidence_correctness import auc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    paths = [HERE/'results/confidence_panel/shared_cohort.csv',
             HERE/'results/confidence_panel/summary.json',
             HERE/'results/own_confidence_calibration/observations.csv']
    shared = list(csv.DictReader(paths[0].open()))
    lookup = {(r['bench'], r['pair_id']): r for r in shared}
    assert len(lookup) == len(shared)
    previous = json.loads(paths[1].read_text())['results']
    panel = {r['bench']: r for r in previous}
    observations = list(csv.DictReader(paths[2].open()))
    by_item = defaultdict(list)
    for r in observations:
        by_item[r['bench'], r['judge'], r['pair_id']].append(r)
    rows, calls = defaultdict(list), defaultdict(list)
    for (bench, judge, pair_id), obs in by_item.items():
        item = lookup[bench, pair_id]
        assert len(obs) == (1 if bench == 'rb2' else 2)
        assert len({r['item_id'] for r in obs}) == len(obs)
        own_error = int(any(int(r['correct']) == 0 for r in obs))
        confidence = mean(float(r['confidence']) for r in obs)
        rows[bench, judge].append(dict(group=item['group'], target_error=own_error,
                                      strong_error=int(item['target_error']), risk=100-confidence))
        for r in obs:
            calls[bench, judge].append(dict(group=item['group'], target_error=1-int(r['correct']),
                                            risk=100-float(r['confidence'])))
    results = []
    models = sorted({j for _, j in rows})
    for bench in panel:
        for judge in models:
            data = rows[bench, judge]
            assert len(data) == panel[bench]['n']
            own_auc = auc(data, 'risk')
            strong_auc = auc([dict(r, target_error=r['strong_error']) for r in data], 'risk')
            signal_key = 'target_own' if judge == panel[bench]['target'] else judge
            assert abs(strong_auc-panel[bench]['signals'][signal_key]['auc']) < 1e-12
            if judge == panel[bench]['target']:
                assert abs(own_auc-strong_auc) < 1e-12
            results.append(dict(bench=bench, judge=judge, target=panel[bench]['target'],
                                n=len(data), own_errors=sum(r['target_error'] for r in data),
                                strong_errors=sum(r['strong_error'] for r in data),
                                own_error_auc=own_auc, strong_error_auc=strong_auc,
                                own_minus_strong=own_auc-strong_auc,
                                per_call_own_error_auc=auc(calls[bench,judge], 'risk')))
    averages = [dict(judge=j,
                    mean_own_error_auc=mean(r['own_error_auc'] for r in results if r['judge'] == j),
                    mean_strong_error_auc=mean(r['strong_error_auc'] for r in results if r['judge'] == j))
                for j in models]
    out = HERE/'results/own_confidence_calibration'
    (out/'own_vs_strong.json').write_text(json.dumps(dict(
        method='Same all-eight-valid cohorts; primary AUROC uses mean doubt and any-order error, matching the first slide.',
        average_definition='Equal-weight arithmetic mean of five benchmark AUROCs, not a pooled AUROC.',
        caution='Descriptive point estimates; no confidence intervals or significance tests. Same score, different error endpoints.',
        per_call='Secondary per-call own-error AUROC matches the reliability diagram; do not mix it with the primary any-order endpoint.',
        input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        results=results, averages=averages), indent=2)+'\n')
    with (out/'own_vs_strong.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(json.dumps(dict(results=[r for r in results if r['judge'] in ['qwen3.5-4b','gpt-oss-20b']],
                          averages=[r for r in averages if r['judge'] in ['qwen3.5-4b','gpt-oss-20b']]), indent=2))


if __name__ == '__main__':
    main()
