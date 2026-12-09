"""Render the all-observer extension inside the confidence synthesis report."""
from collections import Counter

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


def build_extension(data, names, short, save, fig_html, table):
    results = data['results']
    order = list(short) + ['pool']
    labels = [short[j] for j in short] + ['Seven-observer pool']
    matrix = np.full((len(order), len(results)), np.nan)
    for col, r in enumerate(results):
        for row, observer in enumerate(order):
            key = 'plus__'+observer
            if key in r['policies']:
                matrix[row, col] = 100*r['policies'][key]['review'][1]['gain']
    fig, ax = plt.subplots(figsize=(11.3, 6.2), layout='constrained')
    cmap = LinearSegmentedColormap.from_list('review_gain', ['#ba5b1a', '#fffaf6', '#f7f1fa', '#7b2990'])
    cmap.set_bad('#e7ebf0')
    im = ax.imshow(matrix, cmap=cmap, vmin=-24, vmax=24, aspect='auto')
    for i in range(len(order)):
        for j in range(len(results)):
            value = matrix[i, j]
            ax.text(j, i, 'Target' if np.isnan(value) else f'{value:+.1f}', ha='center', va='center',
                    fontsize=11, color='white' if abs(value) > 17 else '#253448')
    ax.set_yticks(range(len(order)), labels)
    ax.set_xticks(range(len(results)), ['BFF', 'JudgeBench', 'AlpacaFarm', 'MT-Bench', 'RewardBench 2'])
    ax.tick_params(length=0)
    fig.colorbar(im, ax=ax, shrink=.8, label='Change in errors caught (percentage points) · review 20%')
    save(fig, '09-all-combinations-review-gain')

    fig, axes = plt.subplots(1, 5, figsize=(13.4, 3.9), layout='constrained', sharex=True, sharey=True)
    for ax, r in zip(axes, results):
        for key, label, color, marker, style in [
            ('target_own', 'Strong confidence only', '#bf5b16', '^', '-'),
            ('train_selected', 'Policy chosen on training data', '#8b2f97', 'o', '-'),
            ('plus__pool', 'Strong + seven-observer pool', '#697789', 's', '--')]:
            ax.plot([10,20,30], [100*x['recall'] for x in r['policies'][key]['review']],
                    marker=marker, c=color, ls=style, label=label, lw=1.8, markersize=5)
        ax.set_title(names[r['bench']].replace(' pairwise','').replace(' human',''), fontsize=11)
        ax.set_xticks([10,20,30]); ax.set_ylim(0,90); ax.grid(alpha=.14)
        ax.axvspan(19,21,color='#dfe5ef',alpha=.4,zorder=0)
        ax.set_xlabel('Items reviewed (%)')
    axes[0].set_ylabel('Strong-judge errors caught (%)')
    fig.legend(*axes[0].get_legend_handles_labels(), loc='outside lower center', ncol=3, frameon=False, fontsize=10)
    save(fig, '10-review-budget-sensitivity')

    def pct(v): return f'{v*100:.1f}%'
    def gain(v): return f'{v*100:+.1f}'
    def interval(v): return f'{gain(v[0])}, {gain(v[1])}'
    def policy(k):
        if k == 'target_own': return 'Strong only'
        return 'Strong + '+('seven-observer pool' if k == 'plus__pool' else short[k.removeprefix('plus__')])
    main_rows = []
    fold_rows = []
    details = []
    nominal_positive = sum(p['review'][1]['gain_ci'][0] > 0 for r in results
        for k,p in r['policies'].items() if k.startswith('plus__'))
    for r in results:
        p = r['policies']; selected = p['train_selected']['review'][1]
        eligible = [k for k in p if k.startswith('plus__')]
        best = max(eligible, key=lambda k: p[k]['review'][1]['recall'])
        counts = Counter(z['selected'] for z in r['folds'])
        main_rows.append([names[r['bench']], pct(p['target_own']['review'][1]['recall']),
            pct(selected['recall']), f'{gain(selected["gain"])} pp <small>[{interval(selected["gain_ci"])}]</small>',
            '<br>'.join(f'{policy(k)}: {n}/5 folds' for k,n in counts.items())])
        fold_rows.extend([[names[r['bench']], str(z['fold']+1), f'{z["train_items"]} / {z["test_items"]}',
            f'{z["train_groups"]} / {z["test_groups"]}', str(z['test_errors']), policy(z['selected'])] for z in r['folds']])
        rows = []
        for j in r['judges']+['pool']:
            alone = p[j]; combined = p['plus__'+j]; v = combined['review'][1]
            rows.append([short.get(j, 'Seven-observer pool'), pct(alone['review'][1]['recall']),
                pct(v['recall']), f'{gain(v["gain"])} <small>[{interval(v["gain_ci"])}]</small>',
                f'[{interval(v["gain_simultaneous_ci"])}]',
                f'{alone["auc_within_fold"]:.3f} / {combined["auc_within_fold"]:.3f}',
                f'${combined["logged_extra_cost_per_1000"]:.2f}'])
        t = table(['Observer','Observer alone: errors caught','Strong + observer: errors caught',
            'Gain vs strong only, pp [95% CI]','Simultaneous 95% CI, pp',
            'AUROC: alone / combined','Extra observer $ / 1,000 items'], rows)
        sensitivity = table(['Policy','10% review','20% review · primary','30% review'],[
            [policy(k)]+[pct(v['recall']) for v in p[k]['review']] for k in ['target_own']+eligible])
        details.append(f'<details><summary>{names[r["bench"]]} · all observers, combinations and budgets</summary>'
            f'<p>Target: <b>{short[r["target"]]}</b>. {r["n"]} items, {r["groups"]} source groups, '
            f'{r["errors"]} target errors. Strong-only AUROC: {p["target_own"]["auc_within_fold"]:.3f}. '
            f'Strong-only errors caught at 20% review: {pct(p["target_own"]["review"][1]["recall"])}.</p>{t}'
            f'<p><b>Best combination in hindsight:</b> {policy(best)} ({pct(p[best]["review"][1]["recall"])} errors caught). '
            'This is a descriptive winner, not an independently selected deployment policy.</p>'
            f'<h3>Review-budget sensitivity</h3>{sensitivity}</details>')
    maintable = table(['Benchmark','Strong confidence only','Training-selected policy',
        'Held-out gain, pp [95% CI]','What training selected'], main_rows)
    foldtable = table(['Benchmark','Fold','Items: train / test','Groups: train / test','Test errors','Training choice'], fold_rows)
    assert nominal_positive == 0, 'Update narrative if rerunning with different results.'
    return f'''<section id="all-observers" style="border-top:5px solid #8b2f97">
<p class="eyebrow">New cached test · all models · 23 November 2026</p>
<h2>Does any observer help at a fixed human-review budget?</h2>
<p class="lead"><b>Some combinations look better, but added review value remains uncertain.</b> We tested every available observer instead of fixing one small model. None of the <b>40 combination–benchmark comparisons</b> has a positive gain whose ordinary 95% interval excludes zero at the primary 20% review budget.</p>
<div class="two"><div class="mini"><h3>What we compared</h3><p>Strong confidence alone; each of seven observers alone; strong confidence + each observer; the seven-observer pool alone and combined with the strong judge. All use the <b>same eligible items</b> in each benchmark.</p></div>
<div class="mini"><h3>What the number means</h3><p><b>+5 points</b> means catching 5 more out of every 100 strong-judge errors at the <b>same 20% review workload</b>. It is not a 5-point gain in judging accuracy. No humans have corrected these items yet.</p></div></div>
<div class="flow"><div class="blue"><b>Four training folds</b><small>Learn each model’s confidence scale.<br>Optional: choose which combination to use.</small></div><span>→</span>
<div class="purple"><b>Freeze the risk score</b><small>50% strong uncertainty percentile<br>+ 50% observer uncertainty percentile.</small></div><span>→</span>
<div><b>One held-out fold</b><small>Review the top 20% by risk.<br>Use its labels only to count caught errors.</small></div></div>
<p>Repeat across five folds so every item is evaluated outside the fold used to fit its score mapping or choose its policy. Related source questions and candidate answers stay together. The <b>10% and 30% budgets are sensitivity checks</b>; selection always targets 20%.</p>
{fig_html('09-all-combinations-review-gain','Figure 9. Strong-plus-observer minus strong-only error recall at 20% review. Purple is better; orange is worse. Every number is a percentage-point change, not AUROC. Gray “Target” cells are not eligible observers. No positive cell has an ordinary 95% gain interval excluding zero; all 40 simultaneous intervals include zero. Exact values and intervals appear below.')}
<div class="take"><b>Interesting leads, not selected winners:</b> the DeepSeek combination gains approximately +4.7 pp on BFF, +4.3 pp on JudgeBench and +5.1 pp on MT-Bench. Qwen 4B gains +4.1 pp on BFF but loses on the other four benchmarks. The strongest combination differs by dataset, and these gains remain uncertain.</div>
<h3>Can training data choose a useful combination?</h3>
<p>This second test chooses among <b>strong-only, the seven individual combinations, and the pooled combination</b> using training error recall only. It then applies that frozen choice to the held-out fold. Ties favor lower extra cost. Choosing the best observer after looking at all test scores is reported separately as hindsight.</p>
{maintable}
<p><b>No consistent held-out improvement:</b> the selected policy changes recall by −2.0, −1.6, 0.0, +1.3 and +1.2 pp across the five benchmarks. AlpacaFarm selects strong-only in all five folds; its zero difference is the same policy, not evidence that adding an observer is equivalent.</p>
{fig_html('10-review-budget-sensitivity','Figure 10. Error recall at three human-review capacities. The highlighted 20% column is primary. Training-selected choices are reused at 10% and 30%; they are not reselected for those budgets. Point estimates only; intervals are in the saved results.')}
<p><b>Budget matters:</b> RewardBench 2’s strong-plus-pool AUROC remains higher descriptively (0.646 versus 0.606 within folds), but its 20%-review gain is only +0.1 pp. Better ranking overall does not ensure more errors at one particular cutoff. At 30%, the Qwen 35B combination shows a nominal positive gain of about +8.9 pp; this sensitivity result is unadjusted across budgets and needs confirmation.</p>
<h3>Every model, with exact scores and costs</h3>
{''.join(details)}
<details><summary>Exact folds, selection rule and uncertainty</summary>{foldtable}
<p><b>Splits:</b> five group-disjoint folds, seed 20261123 plus benchmark index; group assignment balances item counts without using labels. There is one five-fold partition per benchmark, not five independent experiments. The strong targets are unchanged from the historical audit.</p>
<p><b>Normalization:</b> score = 100 − stated confidence. Each observer and target score is converted to a percentile using only the four training folds. The pool averages the seven observer percentiles and is itself mapped to its training percentile before blending with the target. These are rank mappings, not calibrated error probabilities. Combination weights stay 50/50; they are not optimized.</p>
<p><b>Budgets:</b> apply the same review fraction within each held-out fold. Rank scores without looking at labels. Ties at the cutoff receive expected random allocation. Aggregate caught errors over all folds, weighted by their error counts. AUROC is secondary and averages within-fold concordant error–correct pairs.</p>
<p><b>Intervals:</b> 2,000 paired source-group bootstrap draws within the fixed folds. Pointwise intervals compare each policy with strong confidence on the same draws. Approximate simultaneous intervals use the maximum standardized bootstrap deviation over all 40 combination–benchmark contrasts at 20%. They include model-choice multiplicity but not all historical analyses or all budgets. Scores, training choices and folds remain frozen during resampling, so these intervals do not capture full training or split variability.</p>
<p><b>Existing-data limitation:</b> this is out-of-fold evaluation within a repeatedly inspected cache, not a new untouched confirmation dataset. Invalid calls remain excluded by the earlier common-cohort rule. Grouping uses stored source IDs; semantic-duplicate auditing is not newly performed here. Logged costs are historical observer-call costs, including both orders for pairwise tasks, and exclude human review and the already-required target calls.</p></details>
<div class="notice"><b>Why these numbers differ from the earlier full-cohort table:</b> we now normalize on training folds and allocate the review budget separately within each held-out fold. The old table ranks the entire sample together. Both analyses use the same complete-case items, but they evaluate different review procedures.</div>
<p><b>Practical conclusion:</b> comparing all cached models was worthwhile. It identifies model-specific leads, but the 50/50 confidence combination has not yet demonstrated a reliable improvement in human-review efficiency. A learned combination is a separate next experiment and must be selected inside training data.</p>
<p class="source"><a href="../experiments/cross_benchmark/results/confidence_review/analysis_plan.json">Analysis specification</a> · <a href="../experiments/cross_benchmark/results/confidence_review/summary.json">All estimates, intervals and hashes</a> · <a href="../experiments/cross_benchmark/results/confidence_review/policy_summary.csv">Policy comparison CSV</a> · <a href="../experiments/cross_benchmark/results/confidence_review/predictions.csv">Held-out scores and fold assignments</a> · <a href="../experiments/cross_benchmark/analyze_confidence_review.py">Reproduce the analysis</a>. New model calls: <b>0</b>.</p>
</section>'''
