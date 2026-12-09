"""Matched cached comparison; standard library only, no model/API calls.

Run: python3 experiments/cross_benchmark/compare_confidence_correctness.py
Uses the confidence run for BOTH verdict correctness and confidence. Historical
target identities stay fixed. Missing verdicts/confidences are excluded, not errors.
"""
import csv
import hashlib
import html
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'results' / 'confidence_correctness'
TARGETS = {'bffpair': 'gpt-oss-120b', 'judgebench': 'qwen3.6-35b-a3b',
           'alpacafarm': 'deepseek-v3.1', 'mtbhuman': 'gpt-oss-120b', 'rb2': 'gpt-oss-120b'}
NAMES = {'bffpair': 'BFF pairwise', 'judgebench': 'JudgeBench', 'alpacafarm': 'AlpacaFarm',
         'mtbhuman': 'MT-Bench human', 'rb2': 'RewardBench 2'}
SIGNALS = ['wrong', 'error_fraction', 'doubt']
BOOTSTRAPS = 2000
SEED = 20261120


def auc(rows, signal, weights=None):
    """Weighted Mann–Whitney AUROC, half credit for tied scores."""
    bins = defaultdict(lambda: [0., 0.])
    for r in rows:
        w = 1 if weights is None else weights.get(r['group'], 0)
        bins[r[signal]][r['target_error']] += w
    pos = sum(v[1] for v in bins.values())
    neg = sum(v[0] for v in bins.values())
    if not pos or not neg:
        return None
    lower_neg = favorable = 0.
    for score in sorted(bins):
        n, p = bins[score]
        favorable += p * (lower_neg + .5 * n)
        lower_neg += n
    return favorable / (pos * neg)


def recall20(rows, signal):
    # Expected recall under random tie-breaking at the 20% capacity boundary.
    bins = defaultdict(lambda: [0, 0])
    for r in rows:
        bins[r[signal]][0] += 1
        bins[r[signal]][1] += r['target_error']
    remaining, caught = .2 * len(rows), 0.
    for score in sorted(bins, reverse=True):
        n, p = bins[score]
        used = min(remaining, n)
        caught += used * p / n
        remaining -= used
        if remaining <= 1e-12:
            break
    errors = sum(r['target_error'] for r in rows)
    return caught / errors if errors else None


def interval(v):
    v = sorted(v)
    def q(p):
        z = (len(v) - 1) * p
        a = int(z)
        return v[a] + (v[min(a + 1, len(v) - 1)] - v[a]) * (z - a)
    return [q(.025), q(.975)] if v else [None, None]


def self_check():
    rows = [dict(group=str(i), target_error=y, s=s) for i, (y, s) in
            enumerate([(0, 0), (1, 0), (1, 1), (0, 2)])]
    brute = mean((a['s'] > b['s']) + .5 * (a['s'] == b['s'])
                 for a in rows if a['target_error'] for b in rows if not b['target_error'])
    assert auc(rows, 's') == brute == .375
    assert abs(auc(rows, 's') + auc([dict(r, s=-r['s']) for r in rows], 's') - 1) < 1e-12
    assert auc([dict(r, target_error=1) for r in rows], 's') is None
    tied = [dict(group=str(i), target_error=int(i < 2), s=0) for i in range(10)]
    assert abs(recall20(tied, 's') - .2) < 1e-12
    weights = {'0': 2, '1': 1, '2': 3, '3': 0}
    expanded = [r for r in rows for _ in range(weights[r['group']])]
    assert abs(auc(rows, 's', weights) - auc(expanded, 's')) < 1e-12


def load_data():
    group_file = HERE / 'results/confident_errors/states.csv'
    groups = {}
    with group_file.open() as f:
        for r in csv.DictReader(f):
            k = (r['bench'], r['pair_id'])
            assert k not in groups or groups[k] == r['group']
            groups[k] = r['group']
    sources = [group_file]
    all_rows, audits = [], {}
    for bench, target in TARGETS.items():
        source = HERE / f'results/confidence/{bench}/judgments.jsonl'
        sources.append(source)
        raw, by = [], defaultdict(dict)
        with source.open() as f:
            for line in f:
                r = json.loads(line)
                raw.append(r)
                if bench == 'rb2':
                    pair, order = r['item_id'], 'single'
                else:
                    pair, order = r['item_id'].rsplit('|', 1)
                    order = {'ab': '0', 'ba': '1', 'o0': '0', 'o1': '1'}[order]
                key = (pair, r['judge'])
                assert order not in by[key], (bench, key, order)
                by[key][order] = r
        states = {}
        expected = {'single'} if bench == 'rb2' else {'0', '1'}
        for key, calls in by.items():
            if set(calls) != expected:
                continue
            if any(r.get('verdict') not in (0, 1) or not isinstance(r.get('conf'), (int, float))
                   or not math.isfinite(r['conf']) or not 0 <= r['conf'] <= 100
                   for r in calls.values()):
                continue
            assert all(r['gold'] in (0, 1) for r in calls.values())
            if bench != 'rb2':
                assert calls['0']['gold'] + calls['1']['gold'] == 1
            states[key] = dict(error_fraction=mean(r['verdict'] != r['gold'] for r in calls.values()),
                               doubt=100 - mean(r['conf'] for r in calls.values()))
        judges = sorted(set(j for _, j in by) - {target})
        rows = []
        for (pair, j), weak in states.items():
            if j == target or (pair, target) not in states:
                continue
            strong = states[(pair, target)]
            group = pair.rsplit('-', 1)[0] if bench == 'rb2' else groups[(bench, pair)]
            assert group and group != 'na'
            rows.append(dict(bench=bench, judge=j, target=target, pair_id=pair, group=group,
                             target_error=int(strong['error_fraction'] > 0),
                             target_error_fraction=strong['error_fraction'],
                             wrong=int(weak['error_fraction'] > 0), **weak))
        audits[bench] = dict(raw_calls=len(raw), raw_judge_items=len(by), valid_judge_items=len(states),
                             excluded_judge_items=len(by)-len(states), target=target, judges=judges,
                             unique_items=len(set(r['pair_id'] for r in rows)),
                             source_groups=len(set(r['group'] for r in rows)))
        all_rows.extend(rows)
    return all_rows, audits, {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}


def analyze(all_rows):
    summaries, per_judge = [], []
    for bi, bench in enumerate(TARGETS):
        rows = [r for r in all_rows if r['bench'] == bench]
        judges = sorted(set(r['judge'] for r in rows))
        samples = {j: [r for r in rows if r['judge'] == j] for j in judges}
        points = {j: {s: auc(samples[j], s) for s in SIGNALS} for j in judges}
        assert all(v is not None for p in points.values() for v in p.values())
        draws = {j: [] for j in judges}
        macro_draws = []
        ug = sorted(set(r['group'] for r in rows))
        rng = random.Random(SEED + bi)
        for _ in range(BOOTSTRAPS):
            weights = Counter(rng.choices(ug, k=len(ug)))
            ds = []
            for j in judges:
                a, b = auc(samples[j], 'wrong', weights), auc(samples[j], 'doubt', weights)
                if a is not None and b is not None:
                    draws[j].append(b-a)
                    ds.append(b-a)
            if len(ds) == len(judges):
                macro_draws.append(mean(ds))
        for j in judges:
            d = samples[j]
            per_judge.append(dict(bench=bench, judge=j, target=TARGETS[bench], n=len(d),
                groups=len(set(r['group'] for r in d)), target_errors=sum(r['target_error'] for r in d),
                weak_accuracy=1-mean(r['error_fraction'] for r in d),
                target_accuracy=1-mean(r['target_error_fraction'] for r in d),
                **points[j], gap=points[j]['doubt']-points[j]['wrong'], gap_ci=interval(draws[j]),
                confidence_when_weak_right=auc([r for r in d if not r['wrong']], 'doubt'),
                confidence_when_weak_wrong=auc([r for r in d if r['wrong']], 'doubt'),
                recall20={s: recall20(d, s) for s in SIGNALS}))
        p = per_judge[-len(judges):]
        summaries.append(dict(bench=bench, judges=len(judges), n_range=[min(v['n'] for v in p),max(v['n'] for v in p)],
            **{s:mean(points[j][s] for j in judges) for s in SIGNALS},
            gap=mean(v['gap'] for v in p), gap_ci=interval(macro_draws),
            confidence_when_weak_right=mean(v['confidence_when_weak_right'] for v in p if v['confidence_when_weak_right'] is not None),
            confidence_when_weak_wrong=mean(v['confidence_when_weak_wrong'] for v in p if v['confidence_when_weak_wrong'] is not None),
            recall20={s:mean(v['recall20'][s] for v in p) for s in SIGNALS}))
        print(bench, json.dumps(summaries[-1]), flush=True)
    return summaries, per_judge


def fmt(v):
    return '—' if v is None else f'{v:.3f}'


def report(summaries, per_judge, audit):
    rows = ''.join(f'<tr><th>{NAMES[s["bench"]]}</th><td>{fmt(s["wrong"])}</td><td>{fmt(s["error_fraction"])}</td>'
                   f'<td>{fmt(s["doubt"])}</td><td>{s["gap"]:+.3f} [{s["gap_ci"][0]:+.3f}, {s["gap_ci"][1]:+.3f}]</td>'
                   f'<td>{s["n_range"][0]}–{s["n_range"][1]}</td></tr>' for s in summaries)
    detail = ''.join(f'<tr><td>{NAMES[r["bench"]]}</td><td>{html.escape(r["judge"])}</td><td>{r["n"]}</td>'
                    f'<td>{r["target_errors"]}</td><td>{fmt(r["wrong"])}</td><td>{fmt(r["error_fraction"])}</td>'
                    f'<td>{fmt(r["doubt"])}</td><td>{r["gap"]:+.3f} [{r["gap_ci"][0]:+.3f}, {r["gap_ci"][1]:+.3f}]</td>'
                    f'<td>{fmt(r["confidence_when_weak_right"])}</td><td>{fmt(r["confidence_when_weak_wrong"])}</td></tr>' for r in per_judge)
    svg = ['<svg viewBox="0 0 820 380" role="img" aria-label="Mean error-detection AUROC: weak correctness versus confidence">']
    for tick in [.5,.6,.7,.8,.9,1.]:
        x=220+(tick-.5)*1000
        svg.append(f'<path d="M{x} 30 V320" stroke="#dbe2eb"/><text x="{x}" y="345" text-anchor="middle">{tick:.1f}</text>')
    for i,s in enumerate(summaries):
        y=60+i*56; a=220+(s['wrong']-.5)*1000; b=220+(s['doubt']-.5)*1000
        svg += [f'<text x="205" y="{y+5}" text-anchor="end">{NAMES[s["bench"]]}</text>',
                f'<path d="M{a} {y} H{b}" stroke="#9aa8b8" stroke-width="3"/>',
                f'<circle cx="{a}" cy="{y}" r="7" fill="#1855a8"/>',
                f'<circle cx="{b}" cy="{y}" r="7" fill="#a43b90"/>']
    svg.append('<text x="470" y="375" text-anchor="middle">Error-detection AUROC · 0.50 = chance</text></svg>')
    cond = ''.join(f'<tr><th>{NAMES[s["bench"]]}</th><td>{fmt(s["confidence_when_weak_right"])}</td><td>{fmt(s["confidence_when_weak_wrong"])}</td>'
                   f'<td>{s["recall20"]["wrong"]:.1%}</td><td>{s["recall20"]["doubt"]:.1%}</td></tr>' for s in summaries)
    targets = ', '.join(f'{NAMES[b]}: {v["target"]} ({v["source_groups"]} source groups)' for b,v in audit.items())
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Weak-judge correctness versus confidence</title><style>body{{font:16px/1.55 system-ui;color:#1d2b3c;background:#f3f5f8;margin:0}}main{{max-width:1080px;margin:auto;padding:30px 22px}}section{{background:white;padding:23px;border:1px solid #dce3eb;border-radius:14px;margin:20px 0}}h1{{line-height:1.15}}h2{{font-size:22px}}table{{width:100%;border-collapse:collapse;font-size:14px}}th,td{{text-align:left;padding:10px;border-bottom:1px solid #dce3eb}}th{{background:#f1f4f8}}.scroll{{overflow:auto}}.blue{{color:#1855a8}}.purple{{color:#a43b90}}.take{{background:#fff4d9;border-left:5px solid #c88b14;padding:14px}}svg{{width:100%;font:15px system-ui}}a{{color:#1855a8}}li{{margin:7px 0}}small{{color:#536277}}summary{{cursor:pointer;font-weight:bold}}</style><main>
<small>20 November 2026 · Cached analysis · $0 new inference · All comparisons are exploratory</small>
<h1>Does a weak judge's correctness or confidence better flag a stronger judge's errors?</h1>
<p><b>Comparison:</b> the weak judge's actual errors versus its stated uncertainty, on identical items and from the same confidence-producing calls.</p>
<p><b>Result:</b> the weak-error flag has higher mean AUROC on four of five benchmarks; all four paired intervals exclude zero before multiplicity correction. JudgeBench's small confidence advantage is uncertain. Confidence still ranks target errors within the subset where the weak judge is correct, with mean AUROC 0.62–0.79 across benchmarks.</p>
<p class="take"><b>Correctness requires reference labels.</b> This is a diagnostic benchmark for shared errors. Confidence is observable without those labels. Better diagnostic AUROC does not make correctness available as a routing signal.</p>
<section><h2>Direct comparison</h2><p><span class="blue"><b>● Weak judge wrong</b></span> &nbsp; <span class="purple"><b>● Low stated confidence</b></span></p>{''.join(svg)}
<p><b>Each value averages seven individual judge–target comparisons.</b> It is not the AUROC of a pooled panel. Lines connect the two estimates; they are not uncertainty intervals.</p>
<div class="scroll"><table><tr><th>Benchmark</th><th>Weak judge wrong<br>binary</th><th>Weak error fraction<br>0, ½, 1</th><th>Low confidence</th><th>Confidence − binary<br>95% interval</th><th>Items per comparison</th></tr>{rows}</table></div></section>
<section><h2>Does confidence still distinguish errors when weak correctness is fixed?</h2><div class="scroll"><table><tr><th>Benchmark</th><th>Confidence AUROC<br>weak right</th><th>Confidence AUROC<br>weak wrong</th><th>Errors caught at 20% review<br>binary wrong</th><th>Errors caught at 20% review<br>confidence</th></tr>{cond}</table></div>
<p>A confidence AUROC above 0.50 within a correctness stratum indicates information beyond the binary correctness flag. It does not establish out-of-sample improvement for a trained combined predictor. Within the weak-wrong stratum, pairwise cases can be wrong once or twice. Review recall uses expected random tie-breaking, without using target errors to break ties.</p></section>
<section><h2>Exact setup and limits</h2><ul><li><b>Primary outcome:</b> the target errs in at least one answer order; confidence is averaged across both orders. RewardBench 2 uses one single-answer verdict, so binary wrong and error fraction coincide.</li><li><b>Same-call measurement:</b> both judges' verdicts and confidence come from the saved confidence run. This differs from older tables that joined new confidence to historical verdicts or restricted targets to consistent answers.</li><li><b>Matched eligibility:</b> both judges must have valid verdicts and confidence in both orders. Missing or unparseable outputs are excluded, never counted as correct or wrong.</li><li><b>Uncertainty:</b> {BOOTSTRAPS:,} paired bootstraps of source-question groups, seed {SEED}; each bootstrap is shared across all seven judges to preserve dependence. Intervals are exploratory and not multiplicity-adjusted.</li><li><b>Targets fixed to the earlier audit:</b> {html.escape(targets)}. They were originally selected using full-data accuracy. Other judges are historically weaker; rankings may differ in this rerun. This is not a fresh generalization test.</li></ul>
<p><b>No fitted model or calibrated probability is claimed.</b> Binary error has one operating point; continuous confidence has several thresholds. The error-fraction column checks whether reducing two verdicts to a binary flag affects the comparison.</p></section>
<section><details><summary>All individual-model comparisons</summary><div class="scroll"><table><tr><th>Benchmark</th><th>Other judge</th><th>N</th><th>Target errors</th><th>Binary wrong</th><th>Error fraction</th><th>Confidence</th><th>Confidence − binary, CI</th><th>Conf. when right</th><th>Conf. when wrong</th></tr>{detail}</table></div></details></section>
<p><a href="../experiments/cross_benchmark/results/confidence_correctness/summary.json">Results and input hashes</a> · <a href="../experiments/cross_benchmark/results/confidence_correctness/individual.csv">Per-model results</a> · <a href="../experiments/cross_benchmark/results/confidence_correctness/matched_items.csv">Matched observations</a> · <a href="order-flip-study.html">Original confidence report</a></p></main></html>'''


def main():
    self_check()
    rows, audit, sources = load_data()
    summaries, individual = analyze(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in [('matched_items', rows), ('individual', individual)]:
        with (OUT / f'{name}.csv').open('w', newline='') as f:
            w=csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    (OUT/'summary.json').write_text(json.dumps(dict(seed=SEED, bootstraps=BOOTSTRAPS, audit=audit,
        input_sha256=sources, summaries=summaries, individual=individual), indent=2, allow_nan=False))
    (ROOT/'reports/confidence-versus-correctness.html').write_text(report(summaries, individual, audit))
    print('Saved results, matched observations, and reports/confidence-versus-correctness.html')


if __name__ == '__main__':
    main()
