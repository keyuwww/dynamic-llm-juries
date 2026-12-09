"""Visual extension for cached confidence-weighted disagreement results."""
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


def build_extension(data, names, short, save, fig_html, table):
    results = data['results']
    labels = [names[r['bench']] for r in results]
    y = np.arange(len(results))
    series = [('target_own','Strong confidence','#bf5b16',-.27,'^'),
              ('uncertainty__pool','Weak-panel uncertainty (raw mean)','#697789',-.09,'s'),
              ('disagreement__pool','Plain panel disagreement','#1c5aa6',.09,'o'),
              ('weighted__pool','Confidence-weighted disagreement','#8b2f97',.27,'D')]
    fig, ax = plt.subplots(figsize=(11.4,4.8),layout='constrained')
    for key,label,color,offset,marker in series:
        ax.scatter([100*r['policies'][key]['review'][1]['recall'] for r in results],y+offset,
                   c=color,label=label,marker=marker,s=50,zorder=3)
    ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlim(15,80)
    ax.set_xlabel('Strong-judge errors caught (%) · separate 20% quota within each fold')
    ax.grid(axis='x',alpha=.15);ax.legend(loc='upper center',bbox_to_anchor=(.5,1.25),ncol=2,frameon=False,fontsize=10)
    save(fig,'11-weighted-disagreement-review')

    order = list(short)+['pool']
    matrix = np.full((len(order),len(results)),np.nan)
    matrix_auc = matrix.copy()
    for j,r in enumerate(results):
        for i,m in enumerate(order):
            key = 'weighted_vs_disagreement__'+m
            if key in r['contrasts']:
                matrix[i,j] = 100*r['contrasts'][key]['review'][1]['gain']
                matrix_auc[i,j] = r['contrasts'][key]['auc_gain']
    fig,axes = plt.subplots(1,2,figsize=(14.8,6.5),layout='constrained')
    cmap = LinearSegmentedColormap.from_list('confidence_increment',['#b7601e','#fffaf6','#8b2f97'])
    cmap.set_bad('#e7ebf0')
    for ax,mat,title,unit,precision in [(axes[0],matrix_auc,'Overall error ranking','AUROC gain',2),
            (axes[1],matrix,'At 20% human review','Error recall gain (percentage points)',1)]:
        extent = max(.1 if precision==2 else 10,float(np.nanmax(np.abs(mat))))
        im = ax.imshow(mat,cmap=cmap,vmin=-extent,vmax=extent,aspect='auto')
        for i in range(len(order)):
            for j in range(len(results)):
                v = mat[i,j]
                value = 0 if abs(v)<(.005 if precision==2 else .05) else v
                text = 'Target' if np.isnan(v) else f'{value:+.{precision}f}'
                ax.text(j,i,text,ha='center',va='center',fontsize=10,color='white' if abs(v)>.7*extent else '#253448')
        ax.set_yticks(range(len(order)),[short.get(m,'Seven-observer pool') for m in order] if ax==axes[0] else ['']*len(order))
        ax.set_xticks(range(len(results)),['BFF','JudgeB.','Alpaca','MT','RB2'])
        ax.set_title(title,fontsize=12);ax.tick_params(length=0)
        fig.colorbar(im,ax=ax,shrink=.6,location='bottom',label=unit)
    save(fig,'12-confidence-weighting-all-models')

    fig,axes = plt.subplots(1,2,figsize=(12.4,4.8),layout='constrained')
    for ax,key,title in zip(axes,['weighted_vs_disagreement__pool','full_vs_base__pool'],
                           ['Direct scores: add confidence weights','Fitted predictors: add confidence features']):
        values = np.array([100*r['contrasts'][key]['review'][1]['gain'] for r in results])
        ci = np.array([[100*z for z in r['contrasts'][key]['review'][1]['ci']] for r in results])
        ax.errorbar(values,y,xerr=[values-ci[:,0],ci[:,1]-values],fmt='o',color='#8b2f97',capsize=4)
        ax.axvline(0,color='#697789',ls='--');ax.set_xlim(-12,13)
        ax.set_yticks(y,labels if ax==axes[0] else ['']*len(labels));ax.invert_yaxis()
        ax.set_title(title,fontsize=11);ax.grid(axis='x',alpha=.15)
        ax.set_xlabel('Change in errors caught at 20% review (pp)')
    save(fig,'13-confidence-incremental-value')

    def pct(v):return f'{100*v:.1f}%'
    def change(v):return f'{0 if abs(100*v)<.05 else 100*v:+.1f}'
    def interval(v):return f'{change(v[0])}, {change(v[1])}'
    direct = table(['Benchmark','Strong confidence','Weak uncertainty','Plain disagreement',
        'Weighted disagreement','Weighted − plain, pp [95% CI]'],[
        [names[r['bench']]]+[pct(r['policies'][k]['review'][1]['recall']) for k,_,_,_,_ in series]+
        [f'{change(r["contrasts"]["weighted_vs_disagreement__pool"]["review"][1]["gain"])} '
         f'<small>[{interval(r["contrasts"]["weighted_vs_disagreement__pool"]["review"][1]["ci"])}]</small>'] for r in results])
    trained = table(['Benchmark','Strong-only fitted','+ disagreement','+ confidence features',
        'Confidence increment, pp [95% CI]'],[
        [names[r['bench']]]+[pct(r['policies'][k]['review'][1]['recall']) for k in ['fit_strong','fit_base__pool','fit_full__pool']]+
        [f'{change(r["contrasts"]["full_vs_base__pool"]["review"][1]["gain"])} '
         f'<small>[{interval(r["contrasts"]["full_vs_base__pool"]["review"][1]["ci"])}]</small>'] for r in results])
    roc = table(['Benchmark','Strong confidence AUROC','Plain disagreement AUROC','Weighted AUROC',
        'Weighted − plain AUROC [95% CI]'],[
        [names[r['bench']]]+[f'{r["policies"][k]["auc"]:.3f}' for k in ['target_own','disagreement__pool','weighted__pool']]+
        [f'{r["contrasts"]["weighted_vs_disagreement__pool"]["auc_gain"]:+.3f} '
         f'<small>[{r["contrasts"]["weighted_vs_disagreement__pool"]["auc_gain_ci"][0]:+.3f}, '
         f'{r["contrasts"]["weighted_vs_disagreement__pool"]["auc_gain_ci"][1]:+.3f}]</small>'] for r in results])
    calibration = table(['Benchmark','Brier change: full − baseline','Log-loss change: full − baseline','Brier change 95% CI'],[
        [names[r['bench']],f'{r["contrasts"]["full_vs_base__pool"]["brier_change"]:+.4f}',
         f'{r["contrasts"]["full_vs_base__pool"]["log_loss_change"]:+.4f}',
         '['+', '.join(f'{x:+.4f}' for x in r['contrasts']['full_vs_base__pool']['brier_change_ci'])+']'] for r in results])
    flips = table(['Benchmark','Target errors','Target order flips','Strong flip-first: errors caught','Weighted panel: errors caught'],[
        [names[r['bench']],str(r['errors']),str(r['target_flips']),pct(r['policies']['target_flip_first']['review'][1]['recall']),
         pct(r['policies']['weighted__pool']['review'][1]['recall'])] for r in results])
    details = []
    for r in results:
        rows = []
        for j in r['judges']+['pool']:
            p = r['policies'];c = r['contrasts']['weighted_vs_disagreement__'+j];t = r['contrasts']['full_vs_base__'+j]
            rows.append([short.get(j,'Seven-observer pool')]+[pct(p[k+'__'+j]['review'][1]['recall']) for k in ['uncertainty','disagreement','weighted','product']]+
                [f'{change(c["review"][1]["gain"])} <small>[{interval(c["review"][1]["ci"])}]</small>',
                 f'{change(t["review"][1]["gain"])} <small>[{interval(t["review"][1]["ci"])}]</small>'])
        scores = table(['Observer','Uncertainty','Plain disagreement','Weighted risk','Product-only sensitivity',
                       'Weighted − plain, pp [CI]','Fitted confidence increment, pp [CI]'],rows)
        ranking = table(['Observer','Uncertainty AUROC','Disagreement AUROC','Weighted AUROC','Weighted − disagreement [95% CI]'],[
            [short.get(j,'Seven-observer pool')]+[f'{r["policies"][k+"__"+j]["auc"]:.3f}' for k in ['uncertainty','disagreement','weighted']]+
            [f'{r["contrasts"]["weighted_vs_disagreement__"+j]["auc_gain"]:+.3f} <small>['+
             ', '.join(f'{x:+.3f}' for x in r['contrasts']['weighted_vs_disagreement__'+j]['auc_gain_ci'])+']</small>']
            for j in r['judges']+['pool']])
        stable = table(['Observer','Stable-target disagreement AUROC','Stable-target weighted AUROC'],[
            [short.get(j,'Seven-observer pool')]+[f'{r["policies"][k+"__"+j]["stable_target_auc"]:.3f}' for k in ['disagreement','weighted']]
            for j in r['judges']+['pool']])
        details.append(f'<details><summary>{names[r["bench"]]} · every observer and sensitivity check</summary>'
            f'<p>Target: <b>{short[r["target"]]}</b>. {r["n"]} items; {r["groups"]} source groups; {r["errors"]} errors. '
            'Percentages in the first table are error recall at 20% review.</p>'+scores+
            '<h3>Overall error ranking</h3>'+ranking+
            f'<h3>Exclude target order flips</h3><p>{r["stable_items"]} items with {r["stable_errors"]} errors remain. '
            'These descriptive AUROCs pool the stable-target items; they are not within-fold estimates or newly calibrated policies. '
            'RewardBench 2 has no paired orders, so this subset is its full cohort.</p>'+stable+'</details>')
    primary_positive = sum(c['review'][1].get('simultaneous_ci',[-1])[0]>0 for r in results for c in r['contrasts'].values())
    nominal_weights = sum(r['contrasts']['weighted_vs_disagreement__'+j]['review'][1]['ci'][0]>0
                          for r in results for j in r['judges'])
    return f'''<section id="weighted-disagreement" style="border-top:5px solid #1c5aa6">
<p class="eyebrow">New test · verdict direction + confidence · no new calls</p>
<h2>Does confidence-weighted disagreement identify strong-judge errors?</h2>
<p class="lead"><b>Confidence improves individual error ranking; the pooled panel gains much less.</b> Qwen 4B, Qwen 9B and GPT-OSS 20B each improve AUROC over plain disagreement on all five benchmarks, with pointwise intervals above zero. At the specific 20% review cutoff, gains are less consistent. Neither raw weighting nor the fitted confidence extension has a clearly positive increment for the pooled panel on any benchmark.</p>
<h3>Exactly what changed</h3><p>The earlier uncertainty score only asked whether the weak judge was unsure. We now also use <b>whether its verdict agrees with the target</b>. The weak judge did not see the strong verdict during its original call; the cached-data scoring step compares them afterward.</p>
<div class="flow"><div class="blue"><b>Strong says A · weak says A</b><small>Weak confidence: 90%<br>Target-error warning score: <b>10%</b></small></div>
<div class="purple"><b>Strong says A · weak says B</b><small>Weak confidence: 90%<br>Target-error warning score: <b>90%</b></small></div>
<div><b>Strong says A · weak says B</b><small>Weak confidence: 55%<br>Target-error warning score: <b>55%</b></small></div></div>
<p><code>weighted risk = disagreement × confidence + agreement × (1 − confidence)</code>, with confidence scaled to 0–1. These are <b>scores, not calibrated target-error probabilities</b>. We compute them within the same answer order, then average orders. The panel averages seven observer scores. A second sensitivity score uses only <code>disagreement × confidence</code>, leaving agreements at zero.</p>
<h3>Five-fold screening · confidence versus disagreement</h3>
{fig_html('11-weighted-disagreement-review','Figure 11. Each of five held-out folds receives its own 20% quota. All panel scores use seven observers. Gray: raw mean uncertainty; blue: verdict disagreement; purple: confidence-weighted disagreement. The orange baseline uses only strong confidence, without controlling for order flips; stricter comparisons follow below. This differs from Figure 5’s single whole-benchmark quota and rank-normalized confidence pool.')}
<details><summary>Why are Figures 5 and 11 different?</summary><p><b>Different signals:</b> Figure 5’s purple diamond averages weak confidence percentile ranks; Figure 11’s purple diamond combines confidence with disagreement. Its gray square is confidence-only, but averages raw uncertainty rather than percentile ranks.</p><p><b>Different quotas:</b> Figure 5 picks the riskiest 20% across the whole benchmark. Figure 11 allocates 20% separately within each fold. This can select different items even with identical scores. On JudgeBench, the orange strong-confidence baseline therefore catches 69.0% versus 62.8% of errors. Neither is an accuracy percentage.</p><p>Use comparisons within each figure. Figure 11’s stronger panel results largely reflect disagreement information, not a contradiction of the confidence-only findings.</p></details>
{direct}
<div class="take"><b>RewardBench 2 example:</b> strong confidence catches 33.0% of errors; plain disagreement catches 45.0%; confidence-weighted disagreement also catches about 45.0%. The useful information is largely the verdict difference. This benchmark uses single-answer grading, so this effect cannot be explained by target order flips.</div>
<h3>Does weighting help individual observers?</h3>
{fig_html('12-confidence-weighting-all-models','Figure 12. Weighted minus plain disagreement. Left: AUROC gain across all thresholds. Right: error-recall gain in percentage points at 20% review. Each row uses one observer, except the pooled final row. Purple favors weighting. These point estimates use identical eligible items and folds; the two panels have different units. Exact pointwise intervals appear below.')}
<div class="take"><b>Single-observer lead:</b> GPT-OSS 20B’s AUROC gains are +0.133, +0.083, +0.067, +0.158 and +0.049 across the five benchmarks. Its 20%-review gains are nominally positive on AlpacaFarm (+4.4 pp), MT-Bench (+10.3 pp) and RewardBench 2 (+5.4 pp), but uncertain on BFF and JudgeBench. These are secondary, retrospectively highlighted comparisons; the AUROC intervals are not multiplicity-adjusted.</div>
<p><b>One plausible explanation:</b> a single observer’s disagreement score has only two levels, or three after averaging two orders. Confidence adds detail within those ties. A seven-observer disagreement fraction already has more levels, so confidence may add less resolution. This explains a possible source of the pattern; it is not yet a causal or mediation result.</p>
<p>Across the 35 individual comparisons, <b>{nominal_weights}</b> have a nominally positive weighting gain with a pointwise 95% interval above zero. Across the full family of 160 primary review contrasts, <b>{primary_positive}</b> remain positive under the simultaneous bootstrap intervals. These are exploratory intervals on reused data, not independent confirmations.</p>
<h3>Can a trained combination use confidence better?</h3>
<p>We fit three small logistic predictors on four folds and evaluate on the fifth. The target outcome is unchanged. All standardization and fitting use training items only; there is no tuning on held-out labels.</p>
<div class="flow"><div class="orange"><b>Strong-only fitted predictor</b><small>Strong uncertainty<br>+ strong answer-order flip</small></div><span>→</span>
<div class="blue"><b>Add disagreement</b><small>All strong-only features<br>+ observer disagreement</small></div><span>→</span>
<div class="purple"><b>Add confidence features</b><small>All preceding features<br>+ weak uncertainty + weighted risk</small></div></div>
{trained}
{fig_html('13-confidence-incremental-value','Figure 13. Additional error recall attributable to confidence, for the seven-observer pool. Left: raw weighted versus unweighted disagreement. Right: fitted predictor with versus without weak-confidence features. Lines are paired 95% source-group bootstrap intervals, conditional on the frozen fitted folds. All plotted intervals include zero.')}
<p>The full fitted pool reaches <b>48.7% error recall on RewardBench 2</b>, versus 46.7% after adding disagreement alone and 33.0% for the strong-only fitted predictor. The confidence-specific increment is <b>+2.0 pp [−1.1, +6.7]</b>. The larger improvement over strong-only is mostly already available from disagreement.</p>
<details><summary>Overall ranking and probability quality</summary>{roc}
<p>The raw weighted pool improves BFF AUROC over disagreement by about +0.033, with a nominal interval above zero. It is slightly worse on RewardBench 2. In fitted predictors, adding confidence improves AUROC nominally on BFF and RewardBench 2, but does not demonstrate a clear gain at the primary 20% cutoff. These AUROC intervals are not adjusted for the many secondary comparisons.</p>
<p>Brier score and log loss assess held-out predicted error probabilities; <b>negative changes are better</b>. They are computed only for trained probability predictors, not for raw confidence scores.</p>{calibration}
<p>The pooled confidence extension has no clearly improved Brier score in these pointwise intervals. The fixed penalty and linear feature form are one tested method, not an exhaustive search over predictors.</p></details>
<h3>A stricter strong-only control: review its contradictions first</h3>
<p>For pairwise tasks, our endpoint is “wrong in at least one order.” A target that selects different underlying answers in the two orders therefore has an error <b>by definition</b>. This warning is available from the target’s own outputs. We added an explicit control that reviews all such flips before ranking remaining items by strong uncertainty.</p>
{flips}
<p>This control was added after inspecting the initial results and is labeled as an audit extension in the saved specification. It prevents us from crediting observers for rediscovering contradictions already visible in the target. The fitted comparisons also include the flip indicator. Stable-target-only descriptive results are available below.</p>
<h3>All observers and reproducibility</h3>{''.join(details)}
<details><summary>Exact protocol and limitations</summary><ul>
<li><b>Same cohort and folds:</b> identical complete-case items, historical target identities and five source-group folds as the all-model confidence test above. Invalid outputs remain excluded; this is not a fresh dataset.</li>
<li><b>Fixed labels:</b> targets, weak verdicts and confidence all come from the same saved confidence run. Pairwise labels are compared within the same presentation order. RewardBench 2 is single-answer.</li>
<li><b>Fixed fitting:</b> L2-penalized logistic regression, penalty 1 on standardized features and an unpenalized intercept. No class reweighting, hyperparameter search or hindsight observer selection. Pooling precedes fitting. Domain/length controls and latent-difficulty models were not added in this comparison.</li>
<li><b>Uncertainty:</b> 2,000 paired source-group bootstrap draws within fixed folds. Learned predictors are not refitted in those draws. Simultaneous review intervals cover 160 prespecified-in-code comparisons across the five benchmarks, but do not account for all earlier analyses, secondary AUROCs or budget choices.</li>
<li><b>Interpretation:</b> confidence-weighted disagreement uses the strong verdict; it is a different signal from an observer’s independent uncertainty. Greater error recall does not measure completed human correction, and a nonsignificant increment is not proof that confidence contains no additional information.</li>
</ul><p>Raw panel uncertainty here is the arithmetic average of <code>1 − confidence/100</code>, not the percentile-ranked pool used in some earlier sections. Main AUROCs compare error–correct pairs within held-out folds. Review ties receive expected random allocation; labels never break ties.</p></details>
<p class="source"><a href="../experiments/cross_benchmark/results/weighted_disagreement/analysis_plan.json">Specification</a> · <a href="../experiments/cross_benchmark/results/weighted_disagreement/summary.json">Estimates, intervals, fitted coefficients and hashes</a> · <a href="../experiments/cross_benchmark/results/weighted_disagreement/features.csv">Matched features</a> · <a href="../experiments/cross_benchmark/results/weighted_disagreement/predictions.csv">Held-out predictions</a> · <a href="../experiments/cross_benchmark/results/weighted_disagreement/policy_summary.csv">Comparison CSV</a> · <a href="../experiments/cross_benchmark/analyze_weighted_disagreement.py">Reproduce analysis</a>. New model calls: <b>0</b>.</p>
</section>'''
