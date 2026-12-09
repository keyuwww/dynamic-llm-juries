"""Panel-size curves and per-observer macro averages for the confidence report."""
import matplotlib.pyplot as plt
import numpy as np


def build_extension(data, names, short, save, fig_html, table):
    purple, orange, blue = '#8b2f97', '#bf5b16', '#1c5aa6'
    fig, axes = plt.subplots(3, 2, figsize=(12, 10.3), layout='constrained', sharex=True, sharey=True)
    for i, ax in enumerate(axes.flat):
        aggregate = i == 5
        rows = data['macro_by_size'] if aggregate else data['results'][i]['sizes']
        x = [r['size'] for r in rows]
        ax.plot(x, [r['weak_mean'] for r in rows], color=purple, marker='o', lw=2,
            label='Weak-panel confidence')
        if not aggregate:
            ax.fill_between(x, [r['weak_min'] for r in rows], [r['weak_max'] for r in rows],
                color=purple, alpha=.12, label='Range across panel compositions')
        ax.plot(x, [r['combined_mean'] for r in rows], color=blue, marker='s', lw=1.7,
            markersize=4, label='Strong + weak panel (50/50)')
        ax.axhline(rows[0]['target_auc'], color=orange, ls='--', lw=1.8,
            label='Strong judge confidence alone')
        ax.axhline(.5, color='#a4aeb9', ls=':', lw=1)
        ax.set_title('Equal-weight mean across five benchmarks' if aggregate else names[data['results'][i]['bench']],
            fontsize=12)
        ax.set_xticks(range(1, 8)); ax.set_ylim(.47, .94); ax.grid(alpha=.12)
        if i % 2 == 0:
            ax.set_ylabel('Target-error detection AUROC')
        if i >= 4:
            ax.set_xlabel('Number of weak judges')
        if aggregate:
            ax.text(.05, .08, 'Means over every possible panel.\nNo best-panel selection.',
                transform=ax.transAxes, fontsize=10, color='#546378')
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='outside upper center', ncol=2, frameon=False, fontsize=10)
    save(fig, '14-panel-size-auroc')

    means = data['individual_means']
    y = np.arange(len(means), dtype=float)
    y[[r['benchmark_count'] < 5 for r in means]] += .65
    fig, ax = plt.subplots(figsize=(11.7, 6.7), layout='constrained')
    values = np.array([r['mean_auc'] for r in means])
    cis = np.array([r['ci'] for r in means])
    targets = np.array([r['matched_target_mean'] for r in means])
    for yi, a, b in zip(y, values, targets):
        ax.plot([a, b], [yi, yi], color='#cbd3dc', lw=1.3, zorder=1)
    ax.errorbar(values, y, xerr=[values-cis[:, 0], cis[:, 1]-values], fmt='o',
        c=purple, capsize=4, label='Weak judge mean ± 95% interval', zorder=3)
    ax.scatter(targets, y, marker='^', color=orange, s=50,
        label='Strong confidence: same benchmarks', zorder=3)
    labels = [f'{short[r["judge"]]}  ·  {r["benchmark_count"]}/5 benchmarks' for r in means]
    ax.set_yticks(y, labels); ax.invert_yaxis(); ax.set_xlim(.48, .91)
    ax.axvline(.5, color='#9ca8b4', ls=':', lw=1)
    ax.axhline(4.8, color='#9ca8b4', ls='--', lw=1)
    ax.text(.895, 4.7, 'Below: different benchmark coverage', ha='right', va='bottom', fontsize=9, color='#697789')
    for yi, r in zip(y, means):
        ax.text(.90, yi, f'{r["mean_auc"]:.3f}', va='center', ha='right', weight='bold', fontsize=11)
    ax.grid(axis='x', alpha=.15)
    ax.set_xlabel('Mean target-error detection AUROC · equal weight per eligible benchmark')
    ax.legend(loc='upper center', bbox_to_anchor=(.5, 1.16), frameon=False, ncol=1, fontsize=10)
    save(fig, '15-average-individual-auroc')

    sizes_table = table(['Weak judges', 'Panels per benchmark', 'Mean weak-panel AUROC',
        'Mean strong + panel AUROC', 'Strong alone', 'Combination − strong'], [
        [str(r['size']), str(data['results'][0]['sizes'][i]['subset_count']), f'{r["weak_mean"]:.3f}',
         f'{r["combined_mean"]:.3f}', f'{r["target_auc"]:.3f}',
         f'{r["combined_mean"]-r["target_auc"]:+.3f}'] for i, r in enumerate(data['macro_by_size'])])
    avg_table = table(['Weak observer', 'Eligible benchmarks', 'Mean AUROC [95% CI]',
        'Strong confidence: same benchmarks', 'Weak − strong [95% CI]'], [
        [short[r['judge']], str(r['benchmark_count'])+'/5',
         f'{r["mean_auc"]:.3f} <small>[{r["ci"][0]:.3f}, {r["ci"][1]:.3f}]</small>',
         f'{r["matched_target_mean"]:.3f}',
         f'{r["gap"]:+.3f} <small>[{r["gap_ci"][0]:+.3f}, {r["gap_ci"][1]:+.3f}]</small>'] for r in means])
    individual_table = table(['Observer'] + [names[r['bench']] for r in data['results']] + ['Mean'], [
        [short[r['judge']]] + [f'{r["per_benchmark"][b["bench"]]:.3f}'
            if b['bench'] in r['per_benchmark'] else 'Target — excluded' for b in data['results']]
        + [f'{r["mean_auc"]:.3f}'] for r in means])
    per_bench = ''.join('<h3>'+names[r['bench']]+'</h3>'+table(
        ['Weak judges', 'Mean AUROC', 'Panel-composition range', 'Mean strong + panel', 'Panels above strong'],
        [[str(z['size']), f'{z["weak_mean"]:.3f}', f'{z["weak_min"]:.3f}–{z["weak_max"]:.3f}',
          f'{z["combined_mean"]:.3f}', f'{100*z["weak_fraction_above_target"]:.1f}%'] for z in r['sizes']])
        for r in data['results'])
    first, last = data['macro_by_size'][0], data['macro_by_size'][-1]
    full = [r for r in means if r['benchmark_count'] == 5]
    best = max(full, key=lambda r: r['mean_auc'])
    three = data['macro_by_size'][2]
    gain_share = (three['weak_mean']-first['weak_mean'])/(last['weak_mean']-first['weak_mean'])
    return f'''
<section id="panel-size"><p class="eyebrow">New cached analysis · 635 panel evaluations · $0 new model calls</p>
<h2>How does detection change as we add weak judges?</h2>
<div class="two"><div class="mini"><h3>More judges improve the average warning</h3>
<p>Mean AUROC rises from <b>{first['weak_mean']:.3f} with one</b> to <b>{last['weak_mean']:.3f} with seven</b>.
Three observers capture about <b>{100*gain_share:.0f}%</b> of that average gain. The remaining gains are smaller.</p></div>
<div class="mini"><h3>The strong baseline still matters</h3><p>The strong judge’s own confidence averages
<b>{last['target_auc']:.3f}</b>. Combining it with all seven observers reaches <b>{last['combined_mean']:.3f}</b>:
a descriptive gain of <b>{last['combined_mean']-last['target_auc']:+.3f}</b>, not a demonstrated gain at a fixed human-review budget.</p></div></div>
<p>For each benchmark, evaluate <b>all 127 nonempty subsets</b> of its seven observers: 7 singletons, 21 pairs,
35 triples, 35 groups of four, 21 groups of five, 7 groups of six, and the full panel.
Every subset uses exactly the same items. Each observer’s uncertainty is converted to a percentile rank;
the panel averages those ranks. <b>No best-performing subset is selected.</b></p>
{fig_html('14-panel-size-auroc', 'Figure 14. Purple: mean AUROC across every panel of each size. Shading: the full minimum–maximum range across panel compositions, NOT a confidence interval. Blue: mean AUROC after a fixed 50/50 combination of target and panel percentile scores. Orange dashed line: target confidence alone. The bottom-right panel averages the five benchmark means equally; it does not pool their items. Chance AUROC is 0.50.')}
<div class="take"><b>Interpretation:</b> larger panels average away some observer-specific variation, but this pattern does not prove the mechanism or guarantee that adding any particular judge helps.
The seven-judge panel remains below strong confidence on four of five benchmarks. Panel size alone is not evidence of an improved escalation policy.</div>
<details><summary>Exact averages by panel size</summary>{sizes_table}<p>All are retrospective point estimates.
The blue combination curve uses full-cohort rank normalization, matching the earlier one-versus-seven analysis;
it is not the separate five-fold review-budget experiment.</p></details>

<h3>What is each weak judge’s average detection AUROC?</h3>
<p>Average each model’s AUROC equally across the benchmarks on which it is an observer.
<b>{short[best['judge']]} has the highest point estimate among the five models evaluated as observers on all five benchmarks</b>
({best['mean_auc']:.3f}). This is a descriptive ranking, not a tested superiority claim.</p>
{fig_html('15-average-individual-auroc', 'Figure 15. Purple dots: each weak observer’s mean AUROC; whiskers: pointwise 95% source-question-group bootstrap intervals across its eligible benchmarks. Orange triangles: the strong target’s mean on exactly those same benchmarks; gray connectors show the comparison, not uncertainty. Models below the dashed divider have partial benchmark coverage and must not be ranked directly against the five-benchmark group. Values on the right label the purple dots.')}
{avg_table}
<details><summary>Each observer’s benchmark-level AUROCs</summary>{individual_table}
<p>GPT-OSS 120B is the target on BFF, MT-Bench and RewardBench 2, so its observer mean uses only JudgeBench and AlpacaFarm.
DeepSeek V3.1 is excluded on AlpacaFarm; Qwen 3.6 35B is excluded on JudgeBench. The remaining five models share all five benchmarks.</p></details>
<details><summary>Panel-size results for each benchmark</summary>{per_bench}</details>
<details><summary>Reproducibility and limits</summary><p>These are the existing complete-case cohorts: BFF 380 items,
JudgeBench 220, AlpacaFarm 489, MT-Bench 305 and RewardBench 2 934. The target-error definition is unchanged:
wrong in at least one presentation order for pairwise data; a single wrong verdict for RewardBench 2.</p>
<p>Individual-model mean intervals use 2,000 source-group bootstrap replicates, seed 20261123 plus benchmark index.
Resampling is paired across models within each benchmark and independent between benchmarks. Benchmarks themselves
are fixed, so these intervals do not establish transfer to new benchmarks. They are not multiplicity-adjusted.
Panel-size bands describe composition variability only; the subsets overlap heavily and are not independent experimental replications.</p>
<p>Targets were chosen historically, cohorts exclude invalid outputs, and percentile ranks use the full unlabeled cohort.
No new model calls, labels, learned weights or deployment validation were introduced. Exact one- and seven-observer
endpoints reproduce the existing report. No significance claim is made for the size trend or the macro combination gain.</p></details>
<p class="source"><a href="../experiments/cross_benchmark/results/confidence_panel_size/summary.json">Summary + source hashes</a> ·
<a href="../experiments/cross_benchmark/results/confidence_panel_size/all_subsets.csv">All 635 panels</a> ·
<a href="../experiments/cross_benchmark/results/confidence_panel_size/individual_means.csv">Individual means</a> ·
<a href="../experiments/cross_benchmark/analyze_confidence_panel_size.py">Reproducible analysis</a></p></section>
'''
