"""Build an honest live/final HTML report from saved single-answer artifacts."""
from collections import Counter
from datetime import datetime
import html
import importlib
import itertools
import io
import json
import re
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import single_answer_search as s
import study_inspirations
import search_visuals
importlib.reload(search_visuals)
import prompt_annotation
importlib.reload(prompt_annotation)
import split_visual
importlib.reload(split_visual)
import train_trajectories
importlib.reload(train_trajectories)
importlib.reload(study_inspirations)
BLURB, TABLE = study_inspirations.BLURB, study_inspirations.TABLE

OUT = s.DEFAULT_OUT
REPORT = s.ROOT / 'reports/judge-evolution-single-answer.html'
import method_palette
importlib.reload(method_palette)
COLORS = method_palette.COLORS
LABELS = dict(original='Original 9B', greedy='Greedy', beam='Beam-style', pareto='GEPA-style')
SVG_COUNTER = itertools.count()


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def metrics(rows):
    if not rows:
        return None
    neg, pos = [r for r in rows if r['gold'] == 0], [r for r in rows if r['gold'] == 1]
    return dict(balanced_accuracy=s.score(rows)[0], accuracy=np.mean([r['correct'] for r in rows]).item(),
                false_acceptance=sum(r['pred'] == 1 for r in neg)/len(neg),
                false_rejection=sum(r['pred'] == 0 for r in pos)/len(pos),
                invalid=sum(not r['valid'] for r in rows), n=len(rows),
                components=len({r['component'] for r in rows}))


def paired_interval(rows, baseline):
    """Source-component paired bootstrap; exclude resamples lacking either class."""
    by_key = {r['item']: r for r in baseline}
    assert set(by_key) == {r['item'] for r in rows}
    groups = sorted({r['component'] for r in rows})
    rng = np.random.default_rng(20261109)
    deltas = []
    for _ in range(2000):
        chosen = rng.choice(groups, len(groups), replace=True)
        sample = [r for group in chosen for r in rows if r['component'] == group]
        if {r['gold'] for r in sample} != {0, 1}:
            continue
        ref = [by_key[r['item']] for r in sample]
        deltas.append(100*(s.score(sample)[0]-s.score(ref)[0]))
    return dict(delta_pp=100*(s.score(rows)[0]-s.score(baseline)[0]),
                ci95_pp=np.percentile(deltas, [2.5, 97.5]).tolist() if deltas else None,
                valid_bootstrap_replicates=len(deltas),
                rescues=sum(r['correct'] and not by_key[r['item']]['correct'] for r in rows),
                harms=sum(not r['correct'] and by_key[r['item']]['correct'] for r in rows))


def svg(fig):
    f = io.StringIO()
    fig.savefig(f, format='svg', bbox_inches='tight')
    plt.close(fig)
    text = '<svg' + f.getvalue().split('<svg', 1)[1]
    prefix = f'plot{next(SVG_COUNTER)}_'
    for name in set(re.findall(r'\bid="([^"]+)"', text)):
        text = text.replace(f'id="{name}"', f'id="{prefix}{name}"')
        text = text.replace(f'#{name}"', f'#{prefix}{name}"').replace(f'#{name})', f'#{prefix}{name})')
    return text


def live_learning(states):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    progress = {}
    for ax, b, title in zip(axes, s.BENCHES, ['BFF-Bench', 'Corrected MT-Bench']):
        baseline = load(OUT/'evaluations'/f'{b}_greedy_11_original_validation_qwen3.5-9b.json')
        if not baseline:
            ax.text(.5, .5, 'Waiting for original validation judgments', transform=ax.transAxes, ha='center')
            continue
        initial = 100*s.score(baseline)[0]
        ax.axhline(initial, color=COLORS['original'], ls='--', lw=1.5, label=f'Original 9B: {initial:.1f}%')
        progress[b] = dict(original_validation=initial, methods={})
        for method in s.METHODS:
            curves = []
            for seed in s.SEEDS:
                state = states.get(f'{b}_{method}_{seed}')
                if state is None:
                    continue
                values = [initial]
                for attempt in state['attempts']:
                    values.append(max(values[-1], 100*attempt['validation']) if attempt['status']=='evaluated' else values[-1])
                curves.append(values)
                ax.step(range(len(values)), values, where='post', color=COLORS[method], alpha=.3, lw=1)
            if len(curves) == 3:
                n = min(map(len, curves))
                med = np.median(np.array([v[:n] for v in curves]), axis=0)
                ax.step(range(n), med, where='post', color=COLORS[method], lw=2.7,
                        ls={'greedy':'-','beam':'--','pareto':'-.'}[method], label=LABELS[method])
                progress[b]['methods'][method] = dict(common_attempts=n-1,
                    median_best_validation=float(med[-1]), gain_pp=float(med[-1]-initial),
                    seed_best_validation=[v[-1] for v in curves])
        ax.set_title(title)
        ax.set_xlim(0,24)
        ax.set_xticks([0,4,8,12,16,20,24])
        ax.set_ylim(70,100)
        ax.set_xlabel('Mutation attempts completed (0 = original prompt)')
        ax.set_ylabel('Best-so-far VALIDATION balanced accuracy (%)')
        ax.grid(alpha=.15)
        ax.legend(fontsize=8, loc='lower right')
    fig.tight_layout()
    (OUT/'figures').mkdir(exist_ok=True)
    fig.savefig(OUT/'figures/live-validation-curves.png',dpi=160,bbox_inches='tight')
    learning = svg(fig)
    fig, axes = plt.subplots(1,2,figsize=(12,3.4))
    for ax,b,title in zip(axes,s.BENCHES,['BFF-Bench','Corrected MT-Bench']):
        bottom = np.zeros(3)
        for status,color in [('evaluated','#16a34a'),('duplicate','#94a3b8'),('invalid','#d97706')]:
            values = [sum(a['status']==status for run,state in states.items() if run.startswith(b+'_'+method+'_') for a in state['attempts']) for method in s.METHODS]
            ax.bar(range(3),values,bottom=bottom,color=color,label=status.title())
            bottom += np.array(values)
        ax.set_xticks(range(3),['Greedy','Beam','GEPA-style'])
        ax.set_ylim(0,72)
        ax.set_ylabel('Completed attempts across 3 seeds')
        ax.set_title(title)
        ax.legend(fontsize=8,loc='upper left')
        ax.grid(axis='y',alpha=.15)
    fig.tight_layout()
    return learning,svg(fig),progress


def performance_chart(baselines, results, ylabel):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, b, title in zip(axes, [*s.BENCHES, 'overall'], ['BFF-Bench', 'Corrected MT-Bench', 'Overall · equal domain weight']):
        for i, method in enumerate(['original', *s.METHODS]):
            if b == 'overall':
                if method == 'original':
                    values = [100*np.mean([baselines[k]['qwen3.5-9b']['balanced_accuracy'] for k in s.BENCHES])] if all(baselines.get(k, {}).get('qwen3.5-9b') for k in s.BENCHES) else []
                else:
                    values = [100*np.mean([results[f'{k}_{method}_{seed}']['metrics']['balanced_accuracy'] for k in s.BENCHES]) for seed in s.SEEDS if all(f'{k}_{method}_{seed}' in results for k in s.BENCHES)]
            else:
                values = ([100*baselines[b]['qwen3.5-9b']['balanced_accuracy']]
                      if method == 'original' and baselines.get(b, {}).get('qwen3.5-9b') else
                      [100*results[f'{b}_{method}_{seed}']['metrics']['balanced_accuracy']
                       for seed in s.SEEDS if f'{b}_{method}_{seed}' in results])
            if values:
                ax.bar(i, np.median(values), width=.65, color=COLORS[method], alpha=.85)
                ax.scatter(np.linspace(i-.12, i+.12, len(values)), values, c='#172554', s=20, zorder=5)
            else:
                ax.text(i, 40, 'Pending', ha='center', color=COLORS[method], fontsize=9)
        expert = baselines.get(b, {}).get('gpt-oss-120b')
        if b == 'overall' and all(baselines.get(k, {}).get('gpt-oss-120b') for k in s.BENCHES):
            expert = dict(balanced_accuracy=np.mean([baselines[k]['gpt-oss-120b']['balanced_accuracy'] for k in s.BENCHES]))
        if expert:
            ax.axhline(100*expert['balanced_accuracy'], color=COLORS['expert'], ls='--', label='Original 120B')
            ax.legend(fontsize=8)
        ax.set_title(title)
        ax.set_xticks(range(4), ['Original\n9B', 'Greedy', 'Beam', 'GEPA-style'])
        ax.set_xlim(-.6, 3.6)
        ax.set_ylim(0, 100)
        if b == 'bff':
            ax.set_ylabel(ylabel)
        ax.grid(axis='y', alpha=.15)
    fig.tight_layout()
    return svg(fig)


def build():
    m = load(OUT/'manifest.json')
    states = {p.stem: load(p) for p in (OUT/'searches').glob('*.json')} if (OUT/'searches').exists() else {}
    frozen = len(states) == 18 and all(x.get('frozen') for x in states.values())
    calls, cost, usage, invalid = 0, 0., Counter(), Counter()
    if (OUT/'calls.jsonl').exists():
        for line in (OUT/'calls.jsonl').open():
            if not line.endswith('\n'):
                break  # Snapshot taken while the writer is appending its last row.
            r = json.loads(line)
            calls += 1
            cost += r['cost']
            usage[r['model']] += 1
    status = load(OUT/'run_status.json') or {}
    complete = bool(status.get('complete'))
    results, baselines = {}, {}
    if frozen:
        for b in s.BENCHES:
            baselines[b] = {}
            for model in s.MODEL_IDS:
                rows = load(OUT/'evaluations'/f'{b}_baseline_original_test_{model}.json')
                baselines[b][model] = metrics(rows)
            for method in s.METHODS:
                for seed in s.SEEDS:
                    run = f'{b}_{method}_{seed}'
                    c = states[run]['frozen']
                    rows = load(OUT/'evaluations'/f'{run}_{c["id"]}_test_qwen3.5-9b.json')
                    ref = load(OUT/'evaluations'/f'{b}_baseline_original_test_qwen3.5-9b.json')
                    if rows and ref:
                        results[run] = dict(metrics=metrics(rows), paired=paired_interval(rows, ref),
                                            winner=c['id'])
    summary = dict(complete=complete, all_winners_frozen=frozen, calls=calls, cost=cost,
                   calls_by_model=dict(usage), completed_attempts=sum(len(v['attempts']) for v in states.values()),
                   total_attempts=432, baselines=baselines, results=results,
                   manifest_integrity=m['integrity'], generated=datetime.now().isoformat())
    bars = performance_chart(baselines, results, 'Test balanced accuracy (%)')
    development = {}
    development_charts = {}
    if frozen:
        for phase in ('search','validation'):
            phase_baselines, phase_results = {}, {}
            for b in s.BENCHES:
                ref = load(OUT/'evaluations'/f'{b}_greedy_11_original_{phase}_qwen3.5-9b.json')
                expert_rows=load(OUT/'evaluations'/f'{b}_baseline_original_{phase}_gpt-oss-120b.json')
                if expert_rows:
                    assert {r['item']:r['gold'] for r in expert_rows} == {r['item']:r['gold'] for r in ref}
                phase_baselines[b] = {'qwen3.5-9b':metrics(ref), 'gpt-oss-120b':metrics(expert_rows)}
                for method in s.METHODS:
                    for seed in s.SEEDS:
                        run = f'{b}_{method}_{seed}'
                        c = states[run]['frozen']
                        rows = load(OUT/'evaluations'/f'{run}_{c["id"]}_{phase}_qwen3.5-9b.json')
                        if rows and ref:
                            assert {r['item']:r['gold'] for r in rows} == {r['item']:r['gold'] for r in ref}
                            phase_results[run] = dict(metrics=metrics(rows),winner=c['id'])
            development[phase] = dict(baselines=phase_baselines,results=phase_results)
            development_charts[phase] = performance_chart(phase_baselines,phase_results,
                ('Search' if phase=='search' else 'Validation')+' balanced accuracy (%)')
    summary['development_performance'] = development
    learning, proposal_quality, validation_progress = live_learning(states)
    train_charts={}
    if frozen:
        training_records=train_trajectories.calculate(OUT,states)
        for metric in ('accuracy','balanced_accuracy'):
            for mode in ('candidate','incumbent'):
                fig=train_trajectories.plot(training_records,metric,mode)
                fig.savefig(OUT/'figures'/f'train-generations-{metric}-{mode}.png',dpi=160,bbox_inches='tight')
                train_charts[metric,mode]=svg(fig)
    summary['validation_progress'] = validation_progress
    s.dump(OUT/'analysis_summary.json', summary)
    esc = html.escape
    state_label = 'COMPLETE' if complete else 'STOPPED — REVIEW REQUIRED' if status.get('error') else 'RUNNING'
    parts = ['<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Single-answer judge evolution</title><style>body{font:16px/1.6 system-ui;background:#f3f6fb;color:#1e293b;margin:0}main{max-width:1120px;margin:36px auto;padding:28px;background:white;border-radius:18px}h1{font-size:36px;line-height:1.2}h2{margin-top:32px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;border-bottom:1px solid #e2e8f0;text-align:left}th{background:#eff6ff}.banner{background:#e0f2fe;padding:15px;border-left:5px solid #0284c7}.cards{display:flex;gap:18px;flex-wrap:wrap}.card{background:#f1f5f9;border-radius:12px;padding:18px;flex:1}.big{font-size:27px;font-weight:800}svg{width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 ui-monospace;background:#f8fafc;padding:15px}summary{cursor:pointer;font-weight:650;padding:8px}small{color:#64748b}.pill{border-radius:8px;background:#dcfce7;padding:5px 12px;font-weight:700}</style></head><body><main>']
    parts.append(f'<small>AC297r IDEAS · SINGLE-ANSWER CORRECTNESS · {esc(summary["generated"])}</small><h1>Can prompt search improve a small-model judge?</h1><p class="study-summary" style="padding:12px 16px;background:#edf6fa;border-left:4px solid #237a96;border-radius:6px"><strong>tl;dr</strong> — This study attempts to improve judge performance using three evolutionary prompt search strategies, testing whether they help a 9B judge identify correct answers more accurately on BFF-Bench and corrected MT-Bench.</p>' + ('' if state_label == 'COMPLETE' else f'<span class="pill">{state_label}</span>') + '')
    parts.append(BLURB)
    parts.append(TABLE)
    parts.append('<p class="banner"><b>Three strategies, two benchmarks, three search seeds.</b> Every response is graded in one model call. <u>All winners freeze before any test scoring.</u> Pending bars are not measured scores.</p>')
    parts.append(f'<div class="cards"><div class="card">Saved model calls<div class="big">{calls:,}</div></div><div class="card">Estimated token spend<div class="big">${cost:.3f} / $30</div></div><div class="card">Mutation attempts<div class="big">{summary["completed_attempts"]} / 432</div></div></div>')
    if status.get('error'):
        parts.append(f'<p class="banner"><b>Execution stopped:</b> {esc(status.get("detail", ""))}</p>')
    if complete and len(results)==18:
        parts.append('<p class="banner"><b>Final finding:</b> all three search methods have lower median held-out balanced accuracy than the original 9B prompt on both benchmarks. Validation gains did not translate into median test gains in this small exploratory pilot.</p>')
        parts.append('<table><tr><th>Test balanced accuracy</th><th>Original 9B</th>'+''.join(f'<th style="color:{COLORS[k]}">{LABELS[k]}</th>' for k in s.METHODS)+'<th>Original 120B</th></tr>')
        for b,title in [('bff','BFF-Bench'),('mtb','Corrected MT-Bench')]:
            values=[100*baselines[b]['qwen3.5-9b']['balanced_accuracy']]+[float(np.median([100*results[f'{b}_{k}_{seed}']['metrics']['balanced_accuracy'] for seed in s.SEEDS])) for k in s.METHODS]+[100*baselines[b]['gpt-oss-120b']['balanced_accuracy']]
            parts.append('<tr><td>'+title+'</td>'+''.join(f'<td>{v:.2f}%</td>' for v in values)+'</tr>')
        parts.append('</table><p><small>Search columns are medians across three seeds on the same test split. Only 6 BFF and 7 corrected MT-Bench test components were evaluated; interpret this as a plausibility pilot.</small></p>')
    parts.append(search_visuals.render())
    parts.append(split_visual.render(m))
    parts.append(prompt_annotation.render(m))
    parts.append('<h2>Frozen grouped splits</h2><table><tr><th>Benchmark</th><th>Search</th><th>Validation</th><th>Test</th></tr>')
    for b in s.BENCHES:
        cells = []
        for p in s.PHASES:
            xs = [x for x in m['parts'][p] if x['bench'] == b]
            cells.append(f'{len(xs)} responses / {len({x["component"] for x in xs})} groups<br><small>{sum(x["gold"] for x in xs)} correct, {sum(not x["gold"] for x in xs)} incorrect</small>')
        parts.append('<tr><td>'+b+'</td>'+''.join('<td>'+c+'</td>' for c in cells)+'</tr>')
    parts.append('</table><p><b>Leakage audit passed:</b> source conversations, normalized questions, all answer-history turns and available reference texts remain disjoint across search, validation, test and unused pools. All models and both turns stay together. Conservative near-text screening found no additional links; semantic independence is not proven. Labels require at least two of three agreeing experts. Nine otherwise eligible BFF rows have unresolved source IDs and are excluded.</p><p><b>Limit:</b> one data split; seeds vary search only. Few independent conversations and prior aggregate dataset exposure make this exploratory.</p>')
    if train_charts:
        parts.append('<section id="train-generations"><h2>Train accuracy over prompt generations</h2><p><b>Train means the search / feedback set.</b> These are cached scores for each generated candidate, not held-out results. The original prompt is at attempt 0.</p><h3>Each proposed prompt · ordinary accuracy</h3>'+train_charts['accuracy','candidate'])
        parts.append('<p><b>Thin lines:</b> individual seeds. <b>Thick lines:</b> median where all three seeds have a valid score. Invalid proposals leave gaps; duplicate proposals reuse their existing scores. Curves can go down because each point is a different proposed prompt.</p>')
        parts.append('<details><summary>Train accuracy of the best validation prompt available at each step</summary>'+train_charts['accuracy','incumbent']+'<p>This follows the validation-selected incumbent, not the prompt with the highest train accuracy. It can decrease when validation selects a different prompt.</p></details>')
        parts.append('<details><summary>Show balanced train accuracy for both views</summary><h3>Each candidate</h3>'+train_charts['balanced_accuracy','candidate']+'<h3>Validation-selected incumbent</h3>'+train_charts['balanced_accuracy','incumbent']+'</details>')
        parts.append('<p>Beam has <b>6 generations × 4 proposals</b>; greedy and GEPA-style have <b>24 sequential proposals</b>. The shared axis uses proposal attempts for a comparable budget. Exact generation IDs and both accuracy metrics are saved in <code>train_generation_metrics.csv</code> and <code>train_generation_metrics.json</code>. No new model calls or prompt selection changes.</p></section>')
    parts.append('<section id="live-validation"><h2>Live results · validation learning curves</h2><p class="banner"><b>Observed search progress, not held-out performance.</b> Validation chooses prompts, so rising curves can reflect selection overfitting. Compare these development gains with the held-out results below.</p>'+learning+'<p><b>Thick lines:</b> median of three seeds through their shared completed attempt. <b>Thin lines:</b> individual seeds, including any further progress. <b>Gray dashed line:</b> original 9B prompt. <b>Learning-curve axis zooms to 70–100%;</b> held-out bars retain a 0–100% scale. Unfinished attempts are not extrapolated. Invalid and duplicate attempts use budget without adding a new score.</p>'+proposal_quality+'<p>Each method has 72 planned attempts per benchmark (24 × 3 seeds). These charts update from saved artifacts without changing the experiment.</p></section>')
    if development_charts:
        parts.append('<section id="cohort-performance"><h2>Baseline versus searched performance · all data partitions</h2><p><b>The same final, validation-selected prompts appear in every chart.</b> Each method shows the median across its three search seeds, with individual seed scores overlaid. We do not reselect winners on search or test.</p>')
        parts.append('<h3>Search set · examples used for learning</h3>'+development_charts['search'])
        parts.append('<h3>Validation set · used for prompt selection</h3>'+development_charts['validation'])
        parts.append('<p><b>Search and validation scores are development results.</b> They are not independent evidence of generalization. Navy dashed lines show original-120B judgments on the same partition. The supplemental 120B references are reporting controls and do not change prompt selection.</p>')
        parts.append('<h3>Test set: baseline versus searched performance</h3>'+bars)
        parts.append('<table><tr><th>Partition</th><th>Benchmark</th><th>Original 9B</th>'+''.join(f'<th style="color:{COLORS[k]}">{LABELS[k]}</th>' for k in s.METHODS)+'<th>Original 120B</th></tr>')
        for phase,title in [('search','Search / learning'),('validation','Validation / selection'),('test','Held-out test')]:
            phase_b = baselines if phase=='test' else development[phase]['baselines']
            phase_r = results if phase=='test' else development[phase]['results']
            for b in s.BENCHES:
                values=[100*phase_b[b]['qwen3.5-9b']['balanced_accuracy']]+[float(np.median([100*phase_r[f'{b}_{k}_{seed}']['metrics']['balanced_accuracy'] for seed in s.SEEDS])) for k in s.METHODS]
                expert=phase_b[b].get('gpt-oss-120b')
                parts.append('<tr><td>'+title+'</td><td>'+('BFF-Bench' if b=='bff' else 'Corrected MT-Bench')+'</td>'+''.join(f'<td>{v:.2f}%</td>' for v in values)+('<td>'+f'{100*expert["balanced_accuracy"]:.2f}%'+'</td>' if expert else '<td>Not evaluated</td>')+'</tr>')
        parts.append('</table></section>')
    else:
        parts.append('<h2>Test set: baseline versus searched performance</h2>'+bars)
    parts.append('<p>Bars show median held-out balanced accuracy; dots show each search seed. Dashed line: original 120B benchmark. Seeds reuse the same test items and are not independent datasets.</p>')
    parts.append('<p>Overall averages the two benchmark scores within each seed before taking the median. It is descriptive and is never used to select prompts.</p>')
    if results:
        parts.append('<table><tr><th>Run</th><th>Balanced accuracy</th><th>Accuracy</th><th>Δ vs original 9B</th><th>Paired 95% interval</th><th>Rescues / harms</th></tr>')
        for run, r in results.items():
            a, p = r['metrics'], r['paired']
            ci = p['ci95_pp']
            parts.append(f'<tr><td>{run}</td><td>{100*a["balanced_accuracy"]:.2f}%</td><td>{100*a["accuracy"]:.2f}%</td><td>{p["delta_pp"]:+.2f} pp</td><td>{ci[0]:+.2f} to {ci[1]:+.2f}</td><td>{p["rescues"]} / {p["harms"]}</td></tr>')
        parts.append('</table><p>Intervals resample whole source components, retaining replicates with both classes. Small group counts limit precision. False acceptance, false rejection and invalid counts are saved in the machine-readable summary.</p>')
    parts.append('<h2>Search progress and ancestry</h2><table><tr><th>Run</th><th>Attempts</th><th>Unique prompts</th><th>Frozen winner</th><th>Validation balanced accuracy</th></tr>')
    for run, state in sorted(states.items()):
        parts.append(f'<tr><td>{run}</td><td>{len(state["attempts"])}/24</td><td>{len(state["candidates"])}</td><td>{state["frozen"]["id"] if state.get("frozen") else "Pending"}</td><td>{100*state["validation_score"]:.2f}%</td></tr>' if state.get('frozen') else f'<tr><td>{run}</td><td>{len(state["attempts"])}/24</td><td>{len(state["candidates"])}</td><td>Pending</td><td>Selection ongoing</td></tr>')
    parts.append('</table><h2>Exact prompts — expandable</h2>')
    for turn, p in m['original'].items():
        parts.append(f'<details><summary>Original paper prompt · turn {turn}</summary><pre>{esc(json.dumps(p, ensure_ascii=False, indent=2))}</pre></details>')
    parts.append(f'<details><summary>Shared mutation / reflection prompt</summary><pre>{esc(s.MUTATE)}</pre></details>')
    for run, state in sorted(states.items()):
        parts.append(f'<details><summary style="color:{COLORS[run.split("_")[1]]}">{run} · all generated prompts</summary>')
        for c in state['candidates'][1:]:
            parts.append(f'<details><summary style="color:{COLORS[run.split("_")[1]]}">{run} · {c["id"]} ← {c["parent"]}</summary><pre>{esc(json.dumps(c, ensure_ascii=False, indent=2))}</pre></details>')
        parts.append('</details>')
    parts.append('<h2>References and reproducibility</h2><ul><li><a href="https://arxiv.org/html/2503.05061v3#A11.SS3">No Free Labels: datasets and original grading prompts</a></li><li><a href="https://aclanthology.org/2023.emnlp-main.494/">ProTeGi: textual error feedback and beam search</a></li><li><a href="https://arxiv.org/html/2507.19457v2">GEPA: reflective prompt mutation and complementary parents</a></li><li><a href="https://aclanthology.org/2024.lrec-main.237/">AutoCalibrate: judge-specific criteria refinement</a></li><li><a href="https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/">Current Tinker token pricing</a></li><li><a href="https://app.notion.com/p/4130d7b14b7381279317fc7da9d18af2">Experiment plan in AC297r ideas</a></li></ul><p>Saved artifacts: <code>experiments/judge_evolution_published/results/single_answer_v1</code>. Exact requests, raw responses, token IDs, settings, hashes, costs, split manifest, code checks and ancestry are preserved. These controlled adaptations are not official reproductions of the source algorithms.</p></main></body></html>')
    temporary = REPORT.with_suffix('.html.tmp')
    temporary.write_text(''.join(parts))
    temporary.replace(REPORT)
    print(json.dumps({k: summary[k] for k in ['complete','calls','cost','completed_attempts']}))


if __name__ == '__main__':
    build()
