"""Build the E27 graphic report entirely from saved local analyses."""
import html
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e27-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent
REPORTS=HERE.parents[1]/'reports';FIG=REPORTS/'figures'
MODELS=['qwen','llama','nano'];NAMES={'qwen':'Qwen 4B','llama':'Llama 3B','nano':'Nemotron Nano'}
COLORS={'qwen':'#2563b5','llama':'#c26012','nano':'#843da3'}
BENCH={'helpsteer':'HelpSteer2','rb2':'RewardBench 2','judgebench':'JudgeBench','ppe':'PPE knowledge'}
INK='#1b333d';MUTED='#536872'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,
 'axes.spines.left':False,'axes.edgecolor':'#d6dfe2','axes.labelcolor':INK,'text.color':INK,
 'xtick.color':MUTED,'ytick.color':INK,'svg.fonttype':'none','figure.facecolor':'white','savefig.facecolor':'white'})


def read(name):return json.loads((HERE/name).read_text())
def save(fig,name):
    FIG.mkdir(exist_ok=True)
    for ext in ['svg','png']:fig.savefig(FIG/(name+'.'+ext),bbox_inches='tight',dpi=160)
    plt.close(fig)
def pc(x):return f'{100*x:.1f}%'
def pp(x):return f'{100*x:+.2f}'
def ci(r):return f"{pp(r['effect'])} [{pp(r['ci95'][0])}, {pp(r['ci95'][1])}]"
def image(name,caption):return f'<figure><a href="figures/{name}.svg"><img src="figures/{name}.svg" alt="{html.escape(caption)}"></a><figcaption>{caption}</figcaption></figure>'


def figures(r,f,t,s):
    allr=r['results']+f['results']+t['results']+s['results']
    byid={x['id']:x for x in allr}
    # One pre-specified selector, two task regimes, with its most important sensitivity checks.
    keys=['E26/rb2/H2/nano/short_vs_long','E26/rb2/H2/nano/short_long_complete',
          'E26/rb2/H2/nano/short_long_all_explained','E21/ppe/H2/nano/short_vs_long',
          'E21/ppe/H2/nano/short_vs_long_complete_normal']
    labels=['RewardBench 2 · all 517','RewardBench 2 · complete 511','RewardBench 2 · all explain 255',
            'PPE knowledge · all 494','PPE knowledge · complete 470']
    fig,ax=plt.subplots(figsize=(10.5,4.4))
    for y,k in enumerate(keys):
        q=byid[k];point=-100*q['effect'];lo,hi=-100*np.array(q['ci95'])[::-1]
        ax.plot([lo,hi],[y,y],color=COLORS['nano'],lw=3)
        ax.scatter(point,y,color=COLORS['nano'],s=65,zorder=3)
        ax.text(13.2,y,f'{point:+.1f} [{lo:+.1f}, {hi:+.1f}]',va='center',fontsize=10)
    ax.axvline(0,color='#9caeb5',ls='--');ax.set_yticks(range(5),labels);ax.invert_yaxis();ax.set_xlim(-2,20)
    ax.set_xticks([0,4,8,12]);ax.grid(axis='x',color='#e8edef');ax.tick_params(length=0)
    ax.set_xlabel('Accuracy difference: longest − shortest judge explanation (percentage points)',labelpad=12)
    fig.tight_layout();save(fig,'e27-explanation-length')

    fig,axs=plt.subplots(1,3,figsize=(12,4.2),sharey=True)
    for ax,b in zip(axs,['helpsteer','rb2','judgebench']):
        d=f['descriptive'][b];vals=[100*d[k] for k in ['jury','gated','qwen3']]
        bars=ax.bar(range(3),vals,color=['#a4afb6','#795b36',COLORS['qwen']],width=.65,zorder=2)
        for bar,value in zip(bars,vals):ax.text(bar.get_x()+bar.get_width()/2,value+1,f'{value:.1f}',ha='center',fontweight='bold')
        ax.set_xticks(range(3),['Diverse\njury','Restricted\njury','Repeat\nQwen']);ax.set_title(BENCH[b],fontweight='bold',pad=12)
        ax.set_ylim(0,100);ax.grid(axis='y',color='#e8edef');ax.tick_params(length=0)
    axs[0].set_ylabel('Reference-label accuracy (%)');fig.tight_layout();save(fig,'e27-jury-controls')

    fig,axs=plt.subplots(1,3,figsize=(12,4.1),sharey=True)
    for ax,b in zip(axs,['helpsteer','rb2','judgebench']):
        for m,name in enumerate(MODELS):
            q=byid[f'E26/{b}/H5/{name}/primary'];a,bv=100*q['arm_a'],100*q['arm_b']
            ax.plot([bv,a],[m,m],color=COLORS[name],lw=2)
            ax.scatter(bv,m,s=65,facecolor='white',edgecolor=COLORS[name],lw=2,zorder=3)
            ax.scatter(a,m,s=65,color=COLORS[name],zorder=3)
        ax.set_title(BENCH[b],fontweight='bold');ax.set_xlim(0,85);ax.set_xticks([0,20,40,60,80]);ax.grid(axis='x',color='#e8edef')
        ax.set_xlabel('Verdict disagreement (%)',labelpad=10);ax.tick_params(length=0)
    axs[0].set_yticks(range(3),list(NAMES.values()));axs[0].invert_yaxis()
    fig.text(.5,1.03,'○ Repeat the same order       ● Reverse the order',ha='center',fontsize=12)
    fig.tight_layout();save(fig,'e27-position-vs-noise')

    fig,axs=plt.subplots(1,3,figsize=(12,3.8),sharey=True)
    categories=['Factuality','Focus','Math','Precise IF']
    for ax,name in zip(axs,MODELS):
        rows={c['category']:c for c in r['categories'] if c['bench']=='rb2' and c['model']==name}
        for i,(key,marker,label) in enumerate([('shortest','v','Shortest'),('same3','o','Majority'),('longest','^','Longest')]):
            vals=[100*rows[c]['scores'][key] for c in categories]
            ax.plot(range(4),vals,color=COLORS[name],marker=marker,ls=[':','-','--'][i],label=label,lw=1.8)
        ax.set_title(NAMES[name],fontweight='bold',color=COLORS[name]);ax.set_xticks(range(4),['Facts','Focus','Math','Precise IF'],fontsize=10)
        ax.set_ylim(40,100);ax.grid(axis='y',color='#e8edef');ax.tick_params(length=0)
    axs[0].set_ylabel('Reference-label accuracy (%)');axs[1].legend(frameon=False,ncol=3,loc='lower center',bbox_to_anchor=(.5,1.15))
    fig.tight_layout();save(fig,'e27-categories')


def main():
    r,f,t,s=read('results.json'),read('counter-position.json'),read('historical-transport.json'),read('length-sensitivity.json')
    figures(r,f,t,s)
    allr=r['results']+f['results']+t['results']+s['results'];count=len(allr)
    results={x['id']:x for x in allr}
    rb=results['E26/rb2/H2/nano/short_vs_long'];ppe=results['E21/ppe/H2/nano/short_vs_long']
    full_mult=min(1,rb['p']*count)
    css='''*{box-sizing:border-box}body{margin:0;background:#f3f5f4;color:#1b333d;font:17px/1.55 system-ui,-apple-system,sans-serif}main{max-width:1160px;margin:auto;padding:24px 28px 70px}header,section{background:#fff;border:1px solid #d5dfe0;border-radius:16px;padding:28px 34px;margin:20px 0}header{border-top:6px solid #843da3;background:linear-gradient(120deg,#f3edf8,#fff)}h1{font:600 clamp(35px,5vw,59px)/1.06 Georgia,serif;letter-spacing:-.035em;margin:.3em 0}h2{font-size:28px;line-height:1.18;margin:0 0 14px}h3{font-size:19px;line-height:1.25;margin:8px 0}p{margin:10px 0}a{color:#245979;text-underline-offset:3px}.eyebrow{font-size:12px;letter-spacing:.12em;font-weight:800;color:#70468b}.dek{font-size:21px;max-width:900px}.small,figcaption{font-size:13px;color:#536872}.tags{display:flex;gap:7px;flex-wrap:wrap;margin:15px 0}.tag{font-size:12px;font-weight:700;border-radius:16px;padding:4px 9px;background:#dcebf9;color:#164b82}.rb{background:#ece1f6;color:#643d81}.jb{background:#f7ead5;color:#885012}.ppe{background:#deefea;color:#276652}.stats{display:flex;gap:26px;flex-wrap:wrap;margin-top:20px}.stat b{display:block;font-size:28px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.card{border:1px solid #d4dfe0;border-radius:10px;padding:18px;display:flex;flex-direction:column}.card .take{margin-top:auto}.take{background:#edf3f6;border-left:4px solid #567e91;padding:12px 15px;font-size:15px;margin:15px 0 0}.lead{background:#f2ebf7;border-color:#843da3}.caution{background:#fff5e7;border-color:#b8751a}.badge{font-size:12px;font-weight:800;color:#536872}.flow{display:grid;grid-template-columns:1fr 28px 1fr 28px 1fr;gap:8px;align-items:center;margin:20px 0}.step{border:1px solid #cbd8db;border-radius:10px;padding:16px;min-height:110px;background:#f4f7f8}.arrow{text-align:center;font-size:25px;color:#84959c}.step b{display:block}.step span{font-size:14px;color:#536872}figure{margin:22px 0 12px;border:1px solid #d7e0e1;padding:14px;border-radius:10px}figure img{width:100%;height:auto;display:block}figcaption{margin-top:12px}details{border-top:1px solid #d4dfe0;margin-top:18px;padding-top:6px}summary{font-weight:700;cursor:pointer;padding:10px 0;color:#365e71}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #dae2e4}th{background:#f0f4f5}.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f5;padding:14px;font-size:12px;max-height:430px;overflow:auto}li{margin:7px 0}ul,ol{padding-left:23px}.split{display:grid;grid-template-columns:1fr 1fr;gap:18px}.next{background:#f8f2fa;border-top:5px solid #843da3}@media(max-width:720px){main{padding:10px}header,section{padding:22px 16px}.grid,.split{grid-template-columns:1fr}.flow{grid-template-columns:1fr}.arrow{transform:rotate(90deg)}.step{min-height:0}h2{font-size:25px}.dek{font-size:18px}figure{padding:5px}.scroll table{min-width:750px}}@media print{body{background:white}main{max-width:none}details{display:none}section{break-inside:avoid}}'''
    body=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E27 · Surprising patterns in saved judge experiments</title><style>{css}</style></head><body><main>
    <nav class="small"><a href="index.html">All reports</a> · <a href="e26-disagreement-generalization.html">E26 source experiment</a> · <a href="../experiments/e27_surprising_patterns/README.md">Reproduce the analysis</a></nav>
    <header><div class="eyebrow">E27 · EXPLORATORY RESEARCH SCREEN · 20 NOVEMBER 2026</div><h1>Which intuitions survive<br>the judge data?</h1>
    <p class="dek"><b>The strongest new lead concerns skipped explanations.</b> Nemotron often does better when we select its longer judgment. Short explanations sometimes contain no comparison at all. A universal “shorter is better” rule would fail here.</p>
    <div class="tags"><span class="tag">HelpSteer2 · preferences</span><span class="tag rb">RewardBench 2 · derived A/B</span><span class="tag jb">JudgeBench · A/B</span><span class="tag ppe">PPE knowledge · derived A/B</span></div>
    <div class="stats"><div class="stat"><b>9</b><span class="small">hypotheses / checks, including one adaptive follow-up</span></div><div class="stat"><b>55,764</b><span class="small">cached judgments reused</span></div><div class="stat"><b>$0</b><span class="small">new model calls</span></div></div>
    <p class="take caution"><b>Discovery, not confirmation.</b> These data were already collected and earlier aggregate results were known. We retained failed hypotheses and checked multiple comparisons. No new paper-level novelty is established.</p></header>
    <section><h2>Why we changed direction</h2><div class="flow"><div class="step"><b>Earlier result</b><span>More votes sometimes help. Disagreement flags errors but did not reliably identify larger review benefits.</span></div><div class="arrow">→</div><div class="step"><b>New question</b><span>Which kind of variation matters: answer order, model family, or the judge’s explanation?</span></div><div class="arrow">→</div><div class="step"><b>Current lead</b><span>Test whether a judge skips the decisive comparison—not whether it simply writes more words.</span></div></div>
    <p class="small">E26 supplies 1,292 questions, three models and six judgments per model/question. E22 adds 1,200 older HelpSteer2 questions for Qwen and Llama. E21 adds 1,006 older HelpSteer2/PPE questions for all three models. Question IDs are disjoint; all replays use fixed rules. E21/E22 used a 1,024-token cap; E26 used 4,096. No prompt evolution or model training ran.</p></section>
    <section><div class="eyebrow">MOST USEFUL LEAD · H2 / H7</div><h2>The shortest judgment can be the worse judgment</h2>
    <p>Take three completions of the <b>exact same question, answer order and prompt</b>. Select the verdict from the shortest or longest completion. Repeat for the other order. Here “length” means <u>the judge’s output</u>, not the candidate answer being graded.</p>
    <div class="grid"><div class="card"><span class="badge">🟣 NEMOTRON · REWARDBENCH 2</span><h3>{pc(rb['arm_a'])} shortest → {pc(rb['arm_b'])} longest</h3><p><b>+{-100*rb['effect']:.1f} percentage points</b>; paired 95% interval +{(-100*rb['ci95'][1]):.1f} to +{(-100*rb['ci95'][0]):.1f}.</p><div class="take lead">The longer selector leads in all four categories. Majority of three scores 72.2%; longest scores 73.2%, an <b>inconclusive</b> +0.95 points over majority.</div></div>
    <div class="card"><span class="badge">🟣 NEMOTRON · OLDER PPE KNOWLEDGE</span><h3>{pc(ppe['arm_a'])} shortest → {pc(ppe['arm_b'])} longest</h3><p><b>+{-100*ppe['effect']:.1f} points</b> on 494 different questions; interval +{(-100*ppe['ci95'][1]):.1f} to +{(-100*ppe['ci95'][0]):.1f}.</p><div class="take lead">Direction carries to a second knowledge-oriented dataset and remains after removing incomplete or unreadable outputs.</div></div></div>
    {image('e27-explanation-length','Nemotron only. Positive values favor the longest sampled judge explanation. Dots: paired accuracy differences; lines: nominal whole-question bootstrap 95% intervals. “Complete” requires all six outputs to parse and terminate normally. “All explain” additionally excludes every verdict-only completion. Subset comparisons change the evaluated population; they are not causal estimates.')}
    <p><b>Why this is interesting:</b> <a href="https://arxiv.org/html/2506.04178v2#A9.SS3">OpenThoughts, Appendix I.3</a> reports that shortest-sample selection often beats longest-sample selection in general reasoning. Our Nemotron judge reverses that trend. Different models and tasks make this a <b>boundary condition</b>, not a direct replication failure. The paper also acknowledges exceptions. Its <a href="https://reasoning-workshop.github.io/contributed/">FoRLM@NeurIPS 2025 presentation</a> is verified; no main-conference acceptance is inferred.</p>
    <div class="take caution"><b>The clue is explanation presence.</b> Around 20% of Nano’s parseable RewardBench outputs are just a verdict. Among 414 question/order groups containing both modes, explanatory samples score 71.5% versus 58.5% for verdict-only samples. This is descriptive and may reflect latent uncertainty or sampling state. When all six samples explain, the long-versus-short advantage shrinks to <b>+3.5 points [−0.7, +7.8]</b>.</div>
    <details><summary>Category plot and an important truncation trap</summary>
    {image('e27-categories','RewardBench 2 categories, descriptive only: Factuality n=150, Focus n=150, Math n=121, Precise IF n=96. Every selector uses the same three generated samples in a given order. Models retain blue/orange/purple colors; markers and line styles distinguish selectors.')}
    <p><b>Qwen shows why these checks matter.</b> On older PPE, shortest beats longest by +7.1 points overall. On the 189 questions where all six outputs are readable and finish normally, the direction flips: shortest trails by 2.9 points. The old token cap and the changed subset confound a simple “Qwen prefers short reasoning” explanation. This is a robustness failure, not proof that length caused the difference.</p>
    <p class="small">The Nano RewardBench and PPE short/long contrasts remain nonzero under a conservative Bonferroni check across all {count} computed contrasts (adjusted p={full_mult:.4f} for RewardBench). This correction cannot undo post-hoc hypothesis choice or replace fresh data.</p></details></section>
    <section><div class="eyebrow">FOLLOW-UP THAT FAILED · H3 → E27.1 / H9</div><h2>A better jury still loses to repeating Qwen</h2><p>The diverse jury gives one vote each to Qwen, Llama and Nano. The restricted jury keeps Qwen unless both weaker models disagree with it <b>and Llama votes against its usual position preference</b>. That preference is estimated from other question folds without reference labels.</p>
    {image('e27-jury-controls','Same-order, three-call comparison; average both orders and all available seed combinations inside each question. Restricted voting improves the naive jury on RewardBench 2 and JudgeBench, but trails three Qwen votes on all three benchmarks after the 54-test correction. Call counts match; token and GPU costs do not.')}
    <div class="take"><b>Decision: do not pursue this rule as the next method.</b> It removes some harmful overrides but adds no benefit over the strongest matched-call baseline. It also trails one Qwen vote in point estimates. The three-model panel is not a reproduction of <a href="https://arxiv.org/abs/2404.18796">PoLL</a>; our result limits a broad interpretation that diversity alone guarantees better judging.</div></section>
    <section><div class="eyebrow">STRIKING BUT ESTABLISHED FAILURE MODE · H5</div><h2>Reproducible can still mean position-dependent</h2><p>On <b>96 of 175 JudgeBench questions</b>, Llama unanimously chooses one candidate across three A/B runs, then unanimously chooses the other across three B/A runs. The within-order repetition looks reliable while the underlying preference changes.</p>
    {image('e27-position-vs-noise','Compare canonical candidate identities, not the letters A/B. Hollow dots: disagreement across seeds in the same order. Filled dots: disagreement across different seeds with reversed order. Missing vote pairs are excluded from each rate. These are descriptive point estimates; H5 paired differences are in the full table.')}
    <p class="small"><a href="https://aclanthology.org/2024.acl-long.511/">FairEval (ACL 2024)</a> and <a href="https://aclanthology.org/2026.aacl-long.207/">All Verdicts are Not Equal (AACL 2026)</a> already study order dependence and reproducibility. This is useful diagnosis, not an unclaimed new discovery.</p></section>
    <section><h2>All hypotheses—including the ones that failed</h2><div class="grid">'''
    cards=[
      ('H1','🟡','How votes differ matters more than their count','Three votes with mixed A/B order versus three repeats of one order.','Nano gains +2.33 points on RewardBench 2 (corrected); eight other cells are inconclusive.','Some support; order balancing is established prior art.'),
      ('H2','❌','The shortest explanation beats majority voting','Select the shortest of three existing completions.','No reliable win. Nano loses 6.45 points to majority on RewardBench 2.','Reject the universal shortest-selector idea; study why it fails.'),
      ('H3','✅','A diverse panel can dilute the stronger judge','One vote per family versus three Qwen votes; matched 2+1 order mixture.','Panel loses 8.33 points on RewardBench 2 and 12.24 on JudgeBench after correction.','Supported in this panel; a useful boundary, not a general refutation of PoLL.'),
      ('H4','❌','Repeated votes amplify mistakes overall','Three same-order votes versus a random single sample.','Point estimates improve in all nine benchmark/model cells. Tiny category regressions are descriptive.','No benchmark-level support for this adverse hypothesis.'),
      ('H5','✅','Stable repetition can conceal order dependence','Compare same-order noise with swapped-order disagreement.','Llama’s excess disagreement is +32.4, +42.7 and +63.1 points across the three benchmarks.','Strong diagnosis, but low novelty given position-bias literature.'),
      ('H6','❌','A weaker judge is a better alarm than another self-vote','Predict independent Qwen errors from cross-model versus self disagreement.','No corrected improvement. Llama alarm AUROC is 0.514 versus 0.606 for self-disagreement on RewardBench.','Do not build a router on this signal yet.'),
      ('H7','🟡','The length effect survives format controls','Retest on normal, parseable completions and on explanation-only samples.','Nano’s long-over-short gain survives completion controls, but weakens on explanation-only RewardBench items.','Explanation engagement is a plausible mechanism; causal effect remains untested.'),
      ('H8','🟡','Clear human preferences also benefit from extra votes','Compare gains on 446 unanimous versus 154 non-unanimous HelpSteer2 references.','Qwen gains +2.58 versus −0.32 points. The +2.90 interaction does not survive correction.','A candidate pattern, not a reliable subgroup difference.'),
      ('H9','❌','Trust a weak judge when it resists its default position','One fixed cross-fitted restriction on weak-model overrides.','Restricted jury improves naive voting on two tasks, but loses to repeated Qwen on all three.','Reject as an improvement method; no further rule sweep.')]
    for h,emoji,title,method,result,take in cards:
        body+=f'<article class="card"><span class="badge">{emoji} {h}</span><h3>{title}</h3><p class="small">{method}</p><p>{result}</p><div class="take"><b>Takeaway</b> · {take}</div></article>'
    body+='''</div><p class="small">✅ Supported pattern; ❌ proposed advantage failed; 🟡 mixed or uncertain. A supported hypothesis is not automatically novel. H7 is a mechanism/sensitivity check; H9 was added after the first screen.</p></section>
    <section class="next"><div class="eyebrow">RECOMMENDED NEXT EXPERIMENT · PLANNED, NOT RUN</div><h2>Test decisive evidence, rather than more words</h2><p><b>Hypothesis:</b> Nano’s early verdicts omit the step that distinguishes the two answers. Requiring one explicit, question-specific comparison could help; adding generic explanation could merely add tokens.</p>
    <div class="flow"><div class="step"><b>A · Current judging</b><span>Use the existing brief-explanation prompt unchanged.</span></div><div class="arrow">↔</div><div class="step"><b>B · One decisive check</b><span>Identify a claim or requirement on which A and B differ; verify that difference, then judge.</span></div><div class="arrow">↔</div><div class="step"><b>C · Explanation control</b><span>Restate the task and judging criteria before deciding, with the same output-token cap.</span></div></div>
    <ul><li><b>First model:</b> Nemotron Nano; include Qwen as a mechanism control if the first test supports the hypothesis.</li><li><b>Data:</b> fresh, deduplicated RewardBench 2 and PPE questions; freeze the items and prompts before collecting outcomes.</li><li><b>Success:</b> B improves accuracy over both A and C at comparable measured cost; it should also compete with repeated A at a matched compute budget.</li><li><b>Novelty requirement:</b> establish the failure mechanism and a transferable intervention. “Reason before answering” alone is already well studied.</li></ul><p class="take caution">No new-generation budget was spent. These replays identify a testable lead; they do not yet demonstrate an improved judge or a publishable new method.</p></section>
    <section><h2>Evidence, references and reproduction</h2><div class="split"><div><h3>What is verified</h3><ul><li>Original E26 baseline/review scores reproduced exactly.</li><li>Source hashes match the original output audit.</li><li>Independent scalar checks match vectorized vote calculations.</li><li>All seeds and orders stay inside a question during bootstrap.</li><li>All explored results remain available, including failed rules.</li></ul></div><div><h3>What remains uncertain</h3><ul><li>Fresh-data generalization of the explanation effect.</li><li>Whether prompting causes the observational length association.</li><li>Dependence on three seeds, checkpoints and generation caps.</li><li>Unseen pretraining overlap with public benchmarks.</li><li>Novelty beyond existing reasoning and calibration methods.</li></ul></div></div>
    <details><summary>Full results: every contrast, baseline and interval</summary><p class="small">All differences are arm A minus arm B. Accuracy is shown in percentage points; H6 is AUROC ×100; H5 is disagreement-rate difference. Intervals are nominal 95%. “Holm54” covers the main screen plus H9, not the descriptive sensitivities. The Bonferroni column conservatively covers all computed contrasts, including retrospective and subset checks.</p><div class="scroll"><table><thead><tr><th>Study / benchmark</th><th>Hypothesis · model · variant</th><th>Arm A / B (%)</th><th>Difference [95% CI]</th><th>Holm54</th><th>All-contrast Bonferroni</th></tr></thead><tbody>'''
    for x in allr:
        adj=f['holm54'].get(x['id']);bonf=min(1,count*x['p']) if x['p'] is not None else None
        body+=f"<tr><td>{x['study']} · {BENCH[x['bench']]}</td><td>{x['hypothesis']} · {x['model']} · {x['variant']}</td><td>{pc(x['arm_a'])} / {pc(x['arm_b'])}</td><td>{ci(x)}</td><td>{'—' if adj is None else f'{adj:.4f}'}</td><td>{'—' if bonf is None else f'{bonf:.4f}'}</td></tr>"
    body+='''</tbody></table></div></details><details><summary>Four exact examples: longer wins twice and loses twice</summary><p class="small">Selected by a fixed hash from two groups, not hand-picked for a compelling story. “Correct” means agreement with the benchmark winner. A correct verdict does not certify the rationale’s factual claims.</p>'''
    for e in read('examples.json'):
        body+=f"<details><summary>{html.escape(e['category'])} · longer {'matches' if e['longer_correct'] else 'misses'} the reference · {e['short']['n_out']} vs {e['long']['n_out']} tokens</summary><p><b>Question:</b> {html.escape(e['question'])}</p><div class='split'><div><b>Shortest judge output</b><pre>{html.escape(e['short']['text'])}</pre></div><div><b>Longest judge output</b><pre>{html.escape(e['long']['text'])}</pre></div></div><details><summary>Candidate answers and orientation</summary><p>Reference winner is displayed as {'A' if bool(e['gold']) != bool(e['order']) else 'B'}.</p><b>Reference-preferred answer</b><pre>{html.escape(e['winner'])}</pre><b>Other answer</b><pre>{html.escape(e['loser'])}</pre></details><p class='small'>Question ID: {e['id']}</p></details>"
    body+='''</details><details><summary>Previous studies: what they do and what our replay does not establish</summary><table><thead><tr><th>Study</th><th>Relevant finding</th><th>Relationship to E27</th></tr></thead><tbody>
    <tr><td><a href="https://aclanthology.org/2025.findings-emnlp.1361/">Rating Roulette · Findings EMNLP 2025</a></td><td>Repeated judge outputs vary; aggregation can help.</td><td>Our repeated-vote gains agree with this. Repetition alone is not a novelty claim.</td></tr>
    <tr><td><a href="https://arxiv.org/abs/2404.18796">Replacing Judges with Juries / PoLL · 2024</a></td><td>A chosen diverse panel beats a large single judge in its tested settings.</td><td>Our weaker mixed panel fails against repeated Qwen on different data and models. This is a boundary condition.</td></tr>
    <tr><td><a href="https://aclanthology.org/2024.acl-long.511/">FairEval · ACL 2024</a></td><td>Answer order can bias judges; calibration reduces the effect.</td><td>Order sensitivity is already established. Our small restricted-vote rule is not a FairEval replication.</td></tr>
    <tr><td><a href="https://aclanthology.org/2025.acl-long.808/">CalibraEval · ACL 2025</a></td><td>Calibrates selection probabilities without gold labels.</td><td>Any future position-based weighting must compare against existing calibration approaches.</td></tr>
    <tr><td><a href="https://arxiv.org/html/2506.04178v2#A9.SS3">OpenThoughts · Appendix I.3</a></td><td>Shorter sampled reasoning often beats longer reasoning, with exceptions.</td><td>Our Nano judge reverses the tendency on two datasets. We do not reproduce its models, tasks or sample counts.</td></tr>
    <tr><td><a href="https://aclanthology.org/2026.aacl-long.207/">All Verdicts are Not Equal · AACL 2026</a></td><td>Audits consistency, order dependence and accuracy jointly.</td><td>Stable but wrong or position-dependent judgments are not a new discovery by themselves.</td></tr>
    </tbody></table></details>
    <p><a href="../experiments/e27_surprising_patterns/PROTOCOL.md">Initial hypothesis specification</a> · <a href="../experiments/e27_surprising_patterns/FOLLOWUP.md">Adaptive follow-up</a> · <a href="../experiments/e27_surprising_patterns/ANALYSIS_NOTES.md">Reasoning and chronology</a> · <a href="../experiments/e27_surprising_patterns/results.json">Main JSON</a> · <a href="../experiments/e27_surprising_patterns/verification.json">Verification</a></p></section></main></body></html>'''
    path=REPORTS/'e27-surprising-patterns.html';path.write_text(body)
    # Portable report keeps figures inline and the local primary records linked.
    portable=body
    import base64
    for name in ['e27-explanation-length','e27-jury-controls','e27-position-vs-noise','e27-categories']:
        src='data:image/svg+xml;base64,'+base64.b64encode((FIG/(name+'.svg')).read_bytes()).decode()
        portable=portable.replace(f'src="figures/{name}.svg"',f'src="{src}"')
    (HERE/'e27-report-portable.html').write_text(portable)
    print('Built',path,'with',count,'fully disclosed contrasts.')


if __name__=='__main__':main()
