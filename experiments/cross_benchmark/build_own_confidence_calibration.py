"""Own-verdict calibration on the existing slide's all-eight-model cohort.

Offline only. Each cached call contributes its own confidence and correctness;
the two answer orders are not collapsed into an 'either order wrong' event.
Overall means pool calls with equal weight, not equal benchmark weight.
"""
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'results/own_confidence_calibration'
MODELS = [
    ('qwen3.5-4b', 'Qwen3.5-4B', '#4266D5'),
    ('qwen3.5-9b', 'Qwen3.5-9B', '#258396'),
    ('gpt-oss-20b', 'GPT-OSS-20B', '#8643A2'),
    ('gpt-oss-120b', 'GPT-OSS-120B', '#D16D1B'),
    ('nemotron3-nano-30b', 'Nemotron Nano 30B', '#B34562'),
    ('nemotron3-super-120b', 'Nemotron Super 120B', '#6B7730'),
    ('qwen3.6-35b-a3b', 'Qwen3.6-35B-A3B', '#59658B'),
    ('deepseek-v3.1', 'DeepSeek-V3.1', '#986237'),
]


def bin_id(confidence):
    assert isinstance(confidence, (int, float)) and math.isfinite(confidence)
    assert 0 <= confidence <= 100
    return min(int(confidence // 10), 9)


def summarize(rows):
    bins = defaultdict(list)
    for r in rows:
        bins[bin_id(r['confidence'])].append(r)
    out = []
    for b, values in sorted(bins.items()):
        n = len(values)
        out.append(dict(bin_lower=b*10, bin_upper=(b+1)*10, n=n,
                        confidence=sum(r['confidence'] for r in values)/n,
                        correctness=100*sum(r['correct'] for r in values)/n))
    n = len(rows)
    confidence = sum(r['confidence'] for r in rows)/n
    accuracy = 100*sum(r['correct'] for r in rows)/n
    return dict(n=n, confidence=confidence, accuracy=accuracy,
                overconfidence_pp=confidence-accuracy,
                ece_pp=sum(b['n']*abs(b['confidence']-b['correctness']) for b in out)/n,
                bins=out)


def main():
    cohort_path = HERE/'results/confidence_panel/shared_cohort.csv'
    cohorts = defaultdict(set)
    for row in csv.DictReader(cohort_path.open()):
        assert row['pair_id'] not in cohorts[row['bench']]
        cohorts[row['bench']].add(row['pair_id'])
    rows, seen = [], set()
    paths = [cohort_path]
    expected_models = {m[0] for m in MODELS}
    for bench, ids in cohorts.items():
        path = HERE/f'results/confidence/{bench}/judgments.jsonl'
        paths.append(path)
        for line in path.open():
            r = json.loads(line)
            pair_id = r['item_id'] if bench == 'rb2' else r['item_id'].rsplit('|', 1)[0]
            if pair_id not in ids:
                continue
            key = bench, r['item_id'], r['judge']
            assert key not in seen
            seen.add(key)
            assert r['judge'] in expected_models
            assert r['verdict'] in (0, 1) and r['gold'] in (0, 1)
            bin_id(r['conf'])
            rows.append(dict(bench=bench, pair_id=pair_id, item_id=r['item_id'],
                             judge=r['judge'], confidence=r['conf'],
                             correct=int(r['verdict'] == r['gold'])))
    keys_by_model = {m: {(r['bench'], r['item_id']) for r in rows if r['judge'] == m}
                     for m in expected_models}
    assert len({frozenset(v) for v in keys_by_model.values()}) == 1
    expected_n = sum(len(ids)*(1 if bench == 'rb2' else 2) for bench, ids in cohorts.items())
    assert all(len(v) == expected_n for v in keys_by_model.values())
    results = []
    for model, name, color in MODELS:
        data = [r for r in rows if r['judge'] == model]
        result = dict(judge=model, name=name, color=color, **summarize(data),
                      benchmarks={b: summarize([r for r in data if r['bench'] == b]) for b in cohorts})
        assert sum(b['n'] for b in result['bins']) == expected_n
        results.append(result)
    OUT.mkdir(exist_ok=True, parents=True)
    payload = dict(method='Equal-call-weighted pooling on all-eight-valid cohort; own same-call verdict correctness.',
                   binning='[0,10), ..., [80,90), [90,100]; points at within-bin mean confidence.',
                   cautions=['Descriptive, no independence assumption or inferential intervals.',
                             'Two orders of a pair are correlated, not independent questions.',
                             'Pooled calibration can hide benchmark-specific patterns.',
                             'Seven-judge rank pool is not a probability and is not calibrated here.'],
                   benchmark_items={b: len(v) for b, v in cohorts.items()},
                   benchmark_calls_per_judge={b: len(v)*(1 if b == 'rb2' else 2) for b, v in cohorts.items()},
                   input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                   results=results)
    (OUT/'summary.json').write_text(json.dumps(payload, indent=2)+'\n')
    with (OUT/'observations.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    bin_rows = [dict(judge=r['judge'], **b) for r in results for b in r['bins']]
    with (OUT/'bins.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(bin_rows[0]))
        writer.writeheader()
        writer.writerows(bin_rows)
    print(json.dumps({'calls_per_judge':expected_n, 'items':sum(map(len,cohorts.values())),
                      'results':[{k:r[k] for k in ['judge','confidence','accuracy','overconfidence_pp']} for r in results]}, indent=2))


if __name__ == '__main__':
    assert [bin_id(x) for x in [0, 9.9, 10, 90, 100]] == [0, 0, 1, 9, 9]
    assert summarize([dict(confidence=0, correct=0), dict(confidence=100, correct=1)])['ece_pp'] == 0
    main()
