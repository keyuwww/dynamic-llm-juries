"""Matched AUROC overview; keep the distinct probe endpoint in a separate plot."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def build_extension(weighted, review, layers, names, short, save, fig_html, table):
    results = weighted['results']
    prior = {r['bench']: r for r in review['results']}
    # W = same-fold raw/fitted scores; R = training-CDF confidence combinations.
    methods = [
        ('strong', 'Strong stated confidence', 'W', 'target_own', 'Strong baseline'),
        ('q4', 'One Qwen 4B: stated confidence', 'W', 'uncertainty__qwen3.5-4b', 'Confidence only'),
        ('oss20', 'One GPT-OSS 20B: stated confidence', 'W', 'uncertainty__gpt-oss-20b', 'Confidence only'),
        ('single_mean', 'One observer: mean of seven individual AUROCs', 'WM', 'uncertainty__', 'Confidence only'),
        ('raw_pool', 'Seven observers: raw uncertainty mean', 'W', 'uncertainty__pool', 'Confidence only'),
        ('rank_pool', 'Seven observers: uncertainty rank mean', 'R', 'pool', 'Confidence only'),
        ('blend_single', '50/50 strong + one: mean of seven combinations', 'RM', 'plus__', 'Confidence combinations'),
        ('blend_pool', '50/50 strong + seven-observer pool', 'R', 'plus__pool', 'Confidence combinations'),
        ('selected', 'Training-selected confidence policy', 'R', 'train_selected', 'Confidence combinations'),
        ('disagreement', 'Seven observers: plain verdict disagreement', 'W', 'disagreement__pool', 'Disagreement'),
        ('weighted', 'Seven observers: confidence-weighted disagreement', 'W', 'weighted__pool', 'Disagreement'),
        ('product', 'Seven observers: disagreement × confidence only', 'W', 'product__pool', 'Disagreement'),
        ('flip', 'Strong order flips first, then own uncertainty', 'W', 'target_flip_first', 'Order-aware / fitted'),
        ('fit_strong', 'Fitted: strong confidence + order flip', 'W', 'fit_strong', 'Order-aware / fitted'),
        ('fit_base', 'Fitted: strong signals + panel disagreement', 'W', 'fit_base__pool', 'Order-aware / fitted'),
        ('fit_full', 'Fitted: above + weak confidence features', 'W', 'fit_full__pool', 'Order-aware / fitted'),
    ]
    matrix = np.empty((len(methods), len(results)+1))
    exported = []
    for j, r in enumerate(results):
        old = prior[r['bench']]
        assert r['n'] == old['n'] and r['errors'] == old['errors'] and r['target'] == old['target']
        assert np.isclose(r['policies']['target_own']['auc'], old['policies']['target_own']['auc_within_fold'])
        for i, (key, label, source, policy, family) in enumerate(methods):
            if source == 'W':
                value = r['policies'][policy]['auc']
            elif source == 'R':
                value = old['policies'][policy]['auc_within_fold']
            elif source == 'WM':
                value = np.mean([r['policies'][policy+m]['auc'] for m in r['judges']])
            else:
                value = np.mean([old['policies'][policy+m]['auc_within_fold'] for m in r['judges']])
            matrix[i,j] = value
            exported.append(dict(method=key, label=label, family=family, benchmark=r['bench'],
                auroc=float(value), target=r['target'], n=r['n'], errors=r['errors']))
    matrix[:, -1] = matrix[:, :-1].mean(axis=1)
    fig, ax = plt.subplots(figsize=(14.2, 9.6), layout='constrained')
    im = ax.imshow(matrix, cmap='Purples', vmin=.5, vmax=.95, aspect='auto')
    for i in range(len(methods)):
        for j in range(matrix.shape[1]):
            ax.text(j, i, f'{matrix[i,j]:.3f}', ha='center', va='center', fontsize=11,
                weight='bold' if j == 5 else 'normal', color='white' if matrix[i,j]>.80 else '#203146')
    ax.set_yticks(range(len(methods)), [r[1] for r in methods], fontsize=10)
    ax.set_xticks(range(6), ['BFF', 'JudgeBench', 'AlpacaFarm', 'MT-Bench', 'RewardBench 2', 'Mean (5)'])
    ax.tick_params(length=0)
    for at in [.5, 5.5, 8.5, 11.5]: ax.axhline(at, color='white', lw=4)
    ax.axvline(4.5, color='#8a95a2', lw=1.5)
    ax.get_yticklabels()[0].set_color('#bf5b16'); ax.get_yticklabels()[0].set_weight('bold')
    ax.set_title('Predicting the strongest judge’s errors · same items and five folds', pad=18, fontsize=14)
    fig.colorbar(im, ax=ax, shrink=.65, label='Error-detection AUROC · 0.50 = chance')
    save(fig, '16-all-methods-auroc')

    models = list(layers)
    probe_matrix=[]
    for model in models:
        r=layers[model]; layer=r['L5']['layer']
        standalone=next(v for v in r['L1'] if v['position']=='verdict' and v['level']=='high')
        probe_matrix.append([r['L5']['conf_auc'], standalone['massmean'][layer], r['L5']['combined'][layer]])
    probe_matrix=np.array(probe_matrix)
    fig, ax=plt.subplots(figsize=(10.7, 4.1), layout='constrained')
    y=np.arange(len(models))
    for i, (label,color,marker,offset) in enumerate([
        ('Output confidence alone','#bf5b16','^',-.18),
        ('Hidden-state probe alone','#00786c','s',0),
        ('Output confidence + probe','#1c5aa6','o',.18)]):
        ax.scatter(probe_matrix[:,i], y+offset, c=color, marker=marker, s=55, label=label)
    ax.set_yticks(y, [short[m] for m in models]); ax.invert_yaxis(); ax.set_xlim(.5,.85)
    ax.grid(axis='x',alpha=.15); ax.set_xlabel('Own-error detection AUROC · high-confidence, order-consistent subset')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,1.28),ncol=2,frameon=False,fontsize=10)
    save(fig, '17-probe-alone-auroc')

    here=Path(__file__).resolve().parent
    out=here/'results/confidence_overview'; out.mkdir(exist_ok=True)
    with (out/'matched_methods.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(exported[0]));w.writeheader();w.writerows(exported)
    files=[here/'results/weighted_disagreement/summary.json',here/'results/confidence_review/summary.json',Path(__file__)]
    files += [here/f'results/confident_errors/probes/layers_{m}.json' for m in models]
    root=here.parents[1]
    (out/'summary.json').write_text(json.dumps(dict(
        endpoint='Target any-order error (pairwise); single-answer error (RB2)',
        auroc='Within-fold concordance, weighted by positive-negative pair counts; benchmark means equally weighted',
        new_model_calls=0, methods=[dict(method=m[0],label=m[1],family=m[4],macro_auc=float(matrix[i,-1])) for i,m in enumerate(methods)],
        probes=dict(models=models,columns=['output_confidence','probe_alone','combined'],auroc=probe_matrix.tolist(),
            endpoint='Own high-confidence, consistent forced-verdict errors; NOT directly comparable to target-error methods'),
        input_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}),indent=2))
    definitions = table(['Family', 'What the score uses'], [
        ['Confidence only', 'Stated uncertainty from the target or observers. Single-observer means average seven separate AUROCs; pool rows average scores before computing AUROC.'],
        ['Confidence combinations', '50/50 mixture of training-CDF target and observer/panel ranks. Training-selected policy chooses strong alone or a mixture using training recall at 20%, not AUROC.'],
        ['Disagreement', 'Plain: share of observers disagreeing with the target. Weighted: d×c + (1−d)×(1−c). Product-only: d×c. c is confidence/100; scores average orders and observers.'],
        ['Order-aware / fitted', 'Controls include the target’s own order flip. Fitted predictors train on four folds and evaluate on the fifth. The final row adds observer uncertainty and confidence-weighted disagreement.'],
    ])
    probe_table=table(['Judge','Output confidence','Probe alone','Combined'],[
        [short[m]]+[f'{v:.3f}' for v in probe_matrix[i]] for i,m in enumerate(models)])
    macro_table=table(['Method','Mean AUROC','Difference from strong confidence'],[
        [m[1],f'{matrix[i,-1]:.3f}',f'{matrix[i,-1]-matrix[0,-1]:+.3f}'] for i,m in enumerate(methods)])
    return f'''
<section id="all-methods"><p class="eyebrow">Overall comparison · matched protocols first</p>
<h2>Which warning methods rank strong-judge errors best?</h2>
<p><b>Read down each column to compare methods on the same items.</b> All rows below use the same target,
complete-case cohort and five source-group folds within each benchmark. Mean gives each benchmark equal weight.
These are AUROCs, not judging accuracies or percentages of errors caught at 20% review.</p>
<p class="source"><b>Protocol note:</b> the strong-confidence mean here is 0.749, versus 0.755 in the whole-cohort panel-size analysis.
Here AUROC compares error–correct pairs within folds; the earlier analysis also compares pairs across folds.
The underlying judgments and error labels are unchanged. Compare methods within a shared protocol.</p>
{fig_html('16-all-methods-auroc', 'Figure 16. Sixteen matched method summaries. AUROC compares error–correct pairs within each fold and aggregates concordant pairs; it is not a pooled ranking across differently fitted folds. Confidence-rank policies use training-fold normalization. Values are point estimates: color or a higher cell does not establish significant superiority. The target identity changes by benchmark. The single-observer average rows are averages of seven predictors, not deployable ensemble scores.')}
<div class="notice"><b>Important baseline:</b> compare the final fitted confidence row against the fitted disagreement row immediately above it, not only against raw strong confidence.
For pairwise data, a strong judge changing its canonical answer across orders guarantees at least one error under our endpoint.
Order-aware methods exploit that fact. RewardBench 2 has one order, so this feature is absent there.</div>
<details><summary>What each family uses</summary>{definitions}</details>
<details><summary>Exact five-benchmark means and differences</summary>{macro_table}<p>These are descriptive differences, not new significance tests. See the weighted-disagreement section for paired intervals and multiple-comparison controls.</p></details>
<h3>Hidden-state probes: a separate, matched comparison</h3>
<p>These probes predict <b>their own model’s errors</b> in immediate-verdict runs, on high-confidence,
order-consistent items. Their AUROCs must not be ranked against Figure 16’s weak-to-strong results.
Within this panel, compare output confidence, the 75%-depth difference-of-means probe alone, and their learned combination.</p>
{fig_html('17-probe-alone-auroc', 'Figure 17. Same own-error subset within each model, with question-grouped out-of-fold scores. Output confidence is derived from verdict probabilities, not stated 0–100 confidence. These are fixed-layer point estimates; standalone superiority is not established by the plot. Figure 8 reports uncertainty in the incremental combined-model gain.')}
{probe_table}
<details><summary>Other methods already tried, but not directly comparable here</summary>
<p><b>Explicit predictions:</b> question-only and question-plus-answers prompts appear in Figure 4 on historical cohorts, with different presentation counts. <b>Post-reasoning token probabilities:</b> the older comparison uses stable-error cohorts and a limited top-token extraction; see the logits section. <b>Other layers, logit lenses, PCA + logistic probes and order-flip probes:</b> these have separate targets or layer-selection procedures; see the linked probe audit. <b>Repeated-sampling confidence:</b> only a small three-sample pilot exists.</p>
<p>The new one-to-seven panel-size sweep uses full-cohort percentile ranks and remains in its own figure.
None of these unmatched estimates is silently mixed into the main comparison. A single unified leaderboard including them would require matched re-evaluation.</p></details>
<p class="source"><a href="../experiments/cross_benchmark/results/confidence_overview/matched_methods.csv">All matched AUROCs</a> ·
<a href="../experiments/cross_benchmark/results/confidence_overview/summary.json">Means, probe values and source hashes</a> ·
<a href="#weighted-disagreement">Uncertainty and review-budget results</a> · <a href="../docs/findings/results_confident_errors.md">Full probe audit</a></p></section>
'''
