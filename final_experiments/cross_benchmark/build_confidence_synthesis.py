"""Build a cited visual synthesis from saved results; no model calls.
Requires matplotlib. Generates self-contained HTML and standalone SVG/PNG figures.
"""
import ast
import hashlib
import html
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from build_confidence_review import build_extension
from build_weighted_disagreement import build_extension as build_weighted_extension
from build_confidence_panel_size import build_extension as build_size_extension
from build_confidence_overview import build_extension as build_overview_extension

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RESULTS=HERE/'results'
ASSETS=ROOT/'reports/figures/weak-judge-confidence'
ASSETS.mkdir(parents=True,exist_ok=True)
NAMES={'bffpair':'BFF pairwise','judgebench':'JudgeBench','alpacafarm':'AlpacaFarm','mtbhuman':'MT-Bench human','rb2':'RewardBench 2'}
SHORT={'qwen3.5-4b':'Qwen 3.5 4B','qwen3.5-9b':'Qwen 3.5 9B','gpt-oss-20b':'GPT-OSS 20B','gpt-oss-120b':'GPT-OSS 120B','deepseek-v3.1':'DeepSeek V3.1','qwen3.6-35b-a3b':'Qwen 3.6 35B-A3B','nemotron3-super-120b':'Nemotron Super 120B','nemotron3-nano-30b':'Nemotron Nano 30B'}
C={'wrong':'#1c5aa6','doubt':'#8b2f97','q4':'#b76abb','g20':'#5b1d6a','pool':'#8b2f97','own':'#bf5b16','probe':'#00786c','gray':'#697789'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,
    'axes.labelcolor':'#243448','text.color':'#243448','xtick.color':'#435468','ytick.color':'#243448',
    'svg.fonttype':'none','savefig.facecolor':'white','axes.titleweight':'bold','axes.titlesize':13})


def read(p): return json.loads((RESULTS/p).read_text())
M=read('confidence_correctness/summary.json')
P=read('confidence_panel/summary.json')
R=read('confidence_review/summary.json')
W=read('weighted_disagreement/summary.json')
S=read('confidence_panel_size/summary.json')
macro=M['summaries']; panels=P['results']; labs=[NAMES[r['bench']] for r in panels]
legacy={r['bench']:r for r in read('flips/stage_b_confidence.json')}
rb=read('flips/stage_c.json')['c4']
explicit=read('flips/difficulty_prediction.json')
router=read('flips/sensor_router.json')
models=['qwen3.5-4b','qwen3.5-9b','gpt-oss-20b','gpt-oss-120b']
layers={m:read(f'confident_errors/probes/layers_{m}.json') for m in models}
figures=[]


def save(fig,name):
    fig.savefig(ASSETS/f'{name}.svg',bbox_inches='tight')
    fig.savefig(ASSETS/f'{name}.png',dpi=170,bbox_inches='tight')
    plt.close(fig); figures.append(name)


def fig_html(name,caption):
    svg=(ASSETS/f'{name}.svg').read_text(); svg=svg[svg.index('<svg'):]
    ids=re.findall(r'id="([^"]+)"',svg)
    for old in sorted(ids,key=len,reverse=True):
        new=name+'-'+old
        svg=svg.replace(f'id="{old}"',f'id="{new}"').replace(f'href="#{old}"',f'href="#{new}"').replace(f'url(#{old})',f'url(#{new})')
    return f'<figure>{svg}<figcaption>{caption} <a href="figures/weak-judge-confidence/{name}.png">PNG</a> · <a href="figures/weak-judge-confidence/{name}.svg">SVG</a></figcaption></figure>'


def axes(ax,limits=(.45,1),xlabel='Error-detection AUROC · 0.50 = chance'):
    ax.set_xlim(*limits);ax.set_xlabel(xlabel);ax.grid(axis='x',alpha=.16);ax.set_axisbelow(True)
    if limits[0] <= .5 <= limits[1]: ax.axvline(.5,color='#9ca8b4',ls='--',lw=1)


def make_figures():
    y=np.arange(5)
    fig,ax=plt.subplots(figsize=(10.6,4.9),layout='constrained')
    for key,label,color,off,marker in [('qwen3.5-4b','One Qwen 4B',C['q4'],-.24,'o'),('gpt-oss-20b','One GPT-OSS 20B',C['g20'],-.08,'s'),('pool_rank','Seven-judge pool',C['pool'],.08,'D'),('target_own','Strong judge itself',C['own'],.24,'^')]:
        vals=[r['signals'][key]['auc'] for r in panels]
        ax.scatter(vals,y+off,label=label,c=color,s=48,marker=marker,zorder=3)
    ax.set_yticks(y,labs);ax.invert_yaxis();axes(ax,(.48,.95));ax.legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,1.24),frameon=False)
    save(fig,'01-single-panel-strong')

    fig,(a,b)=plt.subplots(1,2,figsize=(13,4.7),layout='constrained',gridspec_kw={'width_ratios':[1.2,1]})
    for i,r in enumerate(macro):
        a.plot([r['wrong'],r['doubt']],[i,i],color='#bcc6d0',lw=2)
    a.scatter([r['wrong'] for r in macro],y,color=C['wrong'],label='Weak judge actually wrong',s=52)
    a.scatter([r['doubt'] for r in macro],y,color=C['doubt'],label='Weak judge states low confidence',s=52)
    a.set_yticks(y,labs);a.invert_yaxis();axes(a,(.48,.88));a.legend(loc='upper center',bbox_to_anchor=(.5,1.2),frameon=False,fontsize=10)
    vals=np.array([r['gap'] for r in macro]);ci=np.array([r['gap_ci'] for r in macro])
    b.errorbar(vals,y,xerr=[vals-ci[:,0],ci[:,1]-vals],fmt='o',color=C['doubt'],capsize=4)
    b.set_yticks(y,['']*5);b.invert_yaxis();b.axvline(0,c='#7c8794',ls='--');b.set_xlim(-.23,.12);b.grid(axis='x',alpha=.16)
    b.set_xlabel('AUROC difference: confidence − actual error flag');b.set_title('Paired 95% question-group intervals')
    save(fig,'02-correctness-versus-confidence')

    fig,ax=plt.subplots(figsize=(10,4.5),layout='constrained')
    for i,r in enumerate(macro):ax.plot([r['confidence_when_weak_wrong'],r['confidence_when_weak_right']],[i,i],c='#d3b4d8',lw=2)
    ax.scatter([r['confidence_when_weak_right'] for r in macro],y,c=C['doubt'],s=65,label='Weak judge correct in both orders')
    ax.scatter([r['confidence_when_weak_wrong'] for r in macro],y,facecolor='white',edgecolor=C['doubt'],s=65,linewidth=2,label='Weak judge wrong in at least one order')
    ax.set_yticks(y,labs);ax.invert_yaxis();axes(ax,(.38,.9));ax.legend(loc='upper center',bbox_to_anchor=(.5,1.23),frameon=False,fontsize=10)
    save(fig,'03-conditional-confidence')

    fig,ax=plt.subplots(figsize=(10.7,4.8),layout='constrained')
    for key,label,color,off,mark in [('qwen3.5-4b','One Qwen 4B',C['q4'],-.24,'o'),('gpt-oss-20b','One GPT-OSS 20B',C['g20'],-.08,'s'),('pool_rank','Weak-confidence rank pool (7)',C['pool'],.08,'D'),('target_own','Strong judge itself',C['own'],.24,'^')]:
        ax.scatter([100*r['signals'][key]['review'][1]['recall'] for r in panels],y+off,label=label,c=color,s=50,marker=mark,zorder=3)
    ax.axvline(20,color='#7d8794',ls='--',label='Random review: 20% expected')
    ax.set_yticks(y,labs);ax.invert_yaxis();ax.set_xlim(10,80);ax.set_xlabel('Strong-judge errors flagged (%) · one 20% quota per whole benchmark');ax.grid(axis='x',alpha=.16)
    ax.legend(loc='upper center',bbox_to_anchor=(.5,1.28),ncol=2,frameon=False,fontsize=10)
    save(fig,'04-human-review')

    order=list(SHORT);names=[SHORT[m] for m in order]+['Seven-judge pool','Strong judge itself']
    mat=np.full((len(names),5),np.nan)
    for j,r in enumerate(panels):
        for i,m in enumerate(order):
            if m in r['signals']:mat[i,j]=r['signals'][m]['auc']
        mat[-2,j]=r['signals']['pool_rank']['auc'];mat[-1,j]=r['signals']['target_own']['auc']
    fig,ax=plt.subplots(figsize=(10.7,6.7),layout='constrained')
    cmap=plt.get_cmap('Purples').copy();cmap.set_bad('#e9edf2')
    im=ax.imshow(mat,vmin=.45,vmax=.9,cmap=cmap,aspect='auto')
    for i in range(mat.shape[0]):
        for j in range(5):
            v=mat[i,j];txt='Target' if np.isnan(v) else f'{v:.3f}'
            ax.text(j,i,txt,ha='center',va='center',color='white' if not np.isnan(v) and v>.76 else '#263447',fontsize=10)
    ax.set_xticks(range(5),['BFF','JudgeBench','AlpacaFarm','MT-Bench','RewardBench 2']);ax.set_yticks(range(len(names)),names)
    ax.tick_params(length=0);fig.colorbar(im,ax=ax,shrink=.75,label='Error-detection AUROC')
    save(fig,'05-all-individual-judges')

    fig,ax=plt.subplots(figsize=(9,3.5),layout='constrained')
    vals=[explicit['summary'][k] for k in ['mean_explicit_q','mean_explicit_qa','mean_implicit']]
    ax.barh([2,1,0],vals,color=['#b0bac7','#64748b',C['doubt']],height=.55)
    ax.set_yticks([2,1,0],['Predict expert: question only','Predict expert: question + answers','Judge answers + state own confidence'])
    for yy,v in zip([2,1,0],vals):ax.text(v+.008,yy,f'{v:.3f}',va='center')
    axes(ax,(0,.86));save(fig,'06-what-the-observer-sees')

    fig,(ax,ax2)=plt.subplots(1,2,figsize=(12,4),layout='constrained')
    for a,typ,title in [(ax,'error','Detecting actual errors'),(ax2,'flip','Predicting answer-order flips')]:
        vs=[];cs=[]
        for m in models:
            r=layers[m]['L5'] if typ=='error' else next(z for z in layers[m]['F2t'] if z['order']=='ab' and z['level']=='high' and z['position']=='verdict')
            vs.append(r['gain']);cs.append(r['gain_ci'])
        vs=np.array(vs);cs=np.array(cs)
        a.errorbar(vs,range(4),xerr=[vs-cs[:,0],cs[:,1]-vs],fmt='o',c=C['probe'],capsize=4)
        a.axvline(0,c='#7d8794',ls='--');a.set_yticks(range(4),[SHORT[m] for m in models] if typ=='error' else ['']*4);a.invert_yaxis();a.set_xlim(-.12,.18);a.grid(axis='x',alpha=.16);a.set_title(title);a.set_xlabel('AUROC gain from adding a hidden-state probe')
    save(fig,'07-probe-incremental-value')

    fig,ax=plt.subplots(figsize=(10.5,4.5),layout='constrained')
    vals=np.array([r['contrasts']['own_plus_pool_minus_target_own']['gain'] for r in panels]);ci=np.array([r['contrasts']['own_plus_pool_minus_target_own']['ci'] for r in panels])
    ax.errorbar(vals,y,xerr=[vals-ci[:,0],ci[:,1]-vals],fmt='o',c=C['pool'],capsize=4)
    ax.axvline(0,c='#7d8794',ls='--');ax.set_yticks(y,labs);ax.invert_yaxis();ax.set_xlim(-.06,.085);ax.grid(axis='x',alpha=.16);ax.set_xlabel('AUROC change: strong confidence + weak pool, versus strong confidence')
    save(fig,'08-adds-beyond-strong-confidence')


def table(headers,rows):
    return '<div class="table-wrap"><table><thead><tr>'+''.join(f'<th>{h}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in r)+'</tr>' for r in rows)+'</tbody></table></div>'


def f(x):return f'{x:.3f}'
def pct(x):return f'{100*x:.1f}%'
def ci(s):return f'{s["auc"]:.3f} <small>[{s["ci"][0]:.3f}, {s["ci"][1]:.3f}]</small>'
def src(n):return f'<a class="cite" href="#s{n}">[S{n}]</a>'


def prompt_constants():
    out={}
    def val(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,str):return n.value
        if isinstance(n,ast.Name):return out[n.id]
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Add):return val(n.left)+val(n.right)
        raise ValueError
    for path in [HERE/'run_confidence.py',HERE/'run_difficulty.py']:
        for node in ast.parse(path.read_text()).body:
            if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
                try:out[node.targets[0].id]=val(node.value)
                except (ValueError,KeyError):pass
    return out


def build():
    make_figures()
    review_extension = build_extension(R, NAMES, SHORT, save, fig_html, table)
    weighted_extension = build_weighted_extension(W, NAMES, SHORT, save, fig_html, table)
    size_extension = build_size_extension(S, NAMES, SHORT, save, fig_html, table)
    overview_extension = build_overview_extension(W, R, layers, NAMES, SHORT, save, fig_html, table)
    probe_rows=[]
    for m in models:
        result=layers[m]; layer=result['L5']['layer']
        standalone=next(r for r in result['L1'] if r['position']=='verdict' and r['level']=='high')
        probe_rows.append([SHORT[m],str(layer),f"{standalone['massmean'][layer]:.3f}",
            f"{result['L5']['conf_auc']:.3f}",f"{result['L5']['combined'][layer]:.3f}"])
    probe_table=table(['Judge','Layer index (75% depth)','Probe alone AUROC','Output confidence alone','Combined AUROC'],probe_rows)
    keytable=table(['Benchmark','One Qwen 4B','One GPT-OSS 20B','Seven-judge pool','Strong judge itself','Shared items / errors'],[
        [NAMES[r['bench']],ci(r['signals']['qwen3.5-4b']),ci(r['signals']['gpt-oss-20b']),ci(r['signals']['pool_rank']),ci(r['signals']['target_own']),f'{r["n"]} / {r["errors"]}'] for r in panels])
    basetable=table(['Benchmark','Weak judge wrong','Weak error fraction','Weak stated uncertainty','Confidence − wrong flag, 95% CI'],[
        [NAMES[r['bench']],f(r['wrong']),f(r['error_fraction']),f(r['doubt']),f'{r["gap"]:+.3f} [{r["gap_ci"][0]:+.3f}, {r["gap_ci"][1]:+.3f}]'] for r in macro])
    conditional=table(['Benchmark','Weak judge correct','Weak judge wrong'],[[NAMES[r['bench']],f(r['confidence_when_weak_right']),f(r['confidence_when_weak_wrong'])] for r in macro])
    reviewtable=table(['Benchmark','Random review','Qwen 4B','GPT-OSS 20B','Seven-judge pool','Strong judge itself'],[
        [NAMES[r['bench']],'20.0%']+[pct(r['signals'][k]['review'][1]['recall']) for k in ['qwen3.5-4b','gpt-oss-20b','pool_rank','target_own']] for r in panels])
    pooltable=table(['Benchmark','Average single-judge AUROC','Average raw confidence','Average within-judge rank','Best individual, hindsight'],[
        [NAMES[r['bench']],f(r['mean_individual_auc']),f(r['signals']['pool_raw']['auc']),f(r['signals']['pool_rank']['auc']),f'{SHORT[r["best_individual_hindsight"]]}: {r["signals"][r["best_individual_hindsight"]]["auc"]:.3f}'] for r in panels])
    costtable=table(['Benchmark','One Qwen 4B','One GPT-OSS 20B','Seven observers','Strong judge, already needed'],[
        [NAMES[r['bench']]]+[f'${r["signals"][k]["logged_extra_cost_per_1000_items"]:.2f}' for k in ['qwen3.5-4b','gpt-oss-20b','pool_rank']]+[f'${r["target_logged_cost_per_1000_items"]:.2f}'] for r in panels])
    legacytable=table(['Benchmark','Weaker judges pooled','Strong judge confidence','Eligible items / errors','Outcome'],[
        [NAMES[b],f(r['B_e']['others_low_stated']),f(r['B_b']['stated'][0]),f'{r["B_b"]["n"]} / {r["B_b"]["errors"]}','Wrong in both orders; target consistent'] for b,r in legacy.items()]+[
        ['RewardBench 2',f(rb['signals']["others' low stated confidence"]['auroc'][0]),f(rb['signals']['own stated confidence (low)']['auroc'][0]),'958 / 158','Single-answer error']])
    cohort=table(['Benchmark / reference target','Task and label source','Recent individual comparisons','Panel comparison: items / source groups'],[
        [f'<b>{NAMES[r["bench"]]}</b><br>{SHORT[r["target"]]}',
         {'bffpair':'Finance answer comparisons; benchmark correctness labels','judgebench':'Reasoning, code and knowledge comparisons; verifiable labels','alpacafarm':'Answer preferences; majority human annotations','mtbhuman':'Conversation preferences; human annotations','rb2':'Single-answer chosen/rejected labels: Factuality, Precise IF, Math, Focus'}[r['bench']],
         f'{macro[i]["n_range"][0]}–{macro[i]["n_range"][1]} items per weak judge',f'{r["n"]} / {r["groups"]}'] for i,r in enumerate(panels)])
    prompts=prompt_constants()
    promptblocks=''.join(f'<details><summary>{title}</summary><pre>{html.escape(prompts[key])}</pre></details>' for key,title in [
        ('CONF_TAIL','Exact added instruction: pairwise verdict + stated confidence'),('SINGLE_TAIL','Exact added instruction: single-answer verdict + stated confidence'),('Q_PROMPT','Explicit prediction: question only'),('QA_PROMPT','Explicit prediction: question and both answers')])
    indiv=table(['Benchmark','Weak observer','AUROC [95% CI]','Errors caught at 20% review'],[
        [NAMES[r['bench']],SHORT[j],ci(r['signals'][j]),pct(r['signals'][j]['review'][1]['recall'])] for r in panels for j in r['judges']])
    token=table(['Benchmark','Strong judge stated confidence','Strong verdict-token probability'],[
        [NAMES[b],f(r['B_b']['stated'][0]),f(r['B_b']['token'][0])] for b,r in legacy.items()]+[['RewardBench 2','0.610','0.471']])
    rtr=table(['Benchmark','Choose by other-judge sensor skill','Use own + other sensor skill','Highest raw confidence'],[
        [NAMES[r['bench']]]+[f'{100*r["gain_vs_best"][k][0]:+.2f} pp [{100*r["gain_vs_best"][k][1]:+.2f}, {100*r["gain_vs_best"][k][2]:+.2f}]' for k in ['skill_others','skill_all','self_conf']] for r in router])
    b=panels[0]; rev=b['signals']['pool_rank']['review'][1]
    body=f'''
<header><p class="eyebrow">Research synthesis · 23 November 2026 · Cached findings + a new matched panel analysis</p>
<h1>Can weaker judges warn us<br>when stronger judges fail?</h1>
<p class="lead">Yes: their <b>stated uncertainty carries a reproducible signal across our benchmark samples</b>. The evidence supports error triage. It does not yet establish a general understanding of model capability or a superior deployment policy.</p>
<div class="hero-grid">
<a href="#q1" class="answer"><span>01 · Prediction</span><strong>One weak judge is enough to carry a signal.</strong><p>Qwen 4B AUROC: 0.583–0.785 on five matched benchmark samples.</p></a>
<a href="#q2" class="answer"><span>02 · Interpretation</span><strong>The strongest evidence is when the weak judge gets it right.</strong><p>Uncertainty can warn of another judge's error despite a correct weak verdict.</p></a>
<a href="#q3" class="answer"><span>03 · Human review</span><strong>20% review can flag 27–55% of target errors.</strong><p>Seven-judge pool; retrospective selection, not a completed human study.</p></a>
<a href="#q4" class="answer"><span>04 · One versus seven</span><strong>Pooling helps, but seven are not required.</strong><p>Compare gains with one observer and with the strong judge's own confidence.</p></a>
</div><div class="notice"><b>New overview:</b> <a href="#all-methods">compare AUROC across 16 matched method summaries</a>, with a separate probe-alone comparison. Also added: <a href="#panel-size">one through seven observers and each judge’s average AUROC</a>. All 127 panels per benchmark are evaluated without selecting a winner.</div>
<p><b>“Unsure” means stated confidence only.</b> Each judge reports 0–100. Our warning score is <code>100 − confidence</code>. Logits, probes, order flips and repeated sampling are separate signals.</p></header>
<nav aria-label="Report sections"><a href="#all-methods">All methods overview</a><a href="#setup">Setup</a><a href="#q1">1 · How predictive?</a><a href="#q2">2 · What does it mean?</a><a href="#q3">3 · Human escalation</a><a href="#q4">4 · One versus seven</a><a href="#panel-size">Panel size & judge averages</a><a href="#all-observers">Confidence combinations</a><a href="#weighted-disagreement">Weighted disagreement</a><a href="#internal">Logits & probes</a><a href="#next">Next experiment</a><a href="#sources">Sources</a></nav>

{overview_extension}

<section id="setup"><p class="eyebrow">Read this once</p><h2>What we measured—and what “stronger” means</h2>
<p>The target is the highest-accuracy judge selected in the earlier benchmark audit. The other seven judges are the observers. <b>“Weak” means lower judging accuracy on this benchmark, not necessarily fewer parameters.</b> The target changes across benchmarks. Full-data target selection is a retrospective choice, not a frozen validation procedure.</p>
<div class="flow"><div><b>Same question + candidate answer(s)</b><small>Pairwise: show A/B and B/A.<br>RewardBench 2: grade one answer.</small></div><span>→</span><div class="purple"><b>Weak observer</b><small>Verdict + stated confidence.<br>Gold labels are not shown.</small></div><span>→</span><div class="purple"><b>Rank target-error risk</b><small>One observer, or average seven.<br>No reference label used in this score.</small></div></div>
<div class="flow secondary"><div class="orange"><b>Strong target</b><small>Produces its own verdict and confidence.</small></div><span>+</span><div class="blue"><b>Reference label</b><small>Used offline to mark weak and strong errors.</small></div><span>→</span><div><b>Evaluate the warning</b><small>AUROC and errors caught at a review budget.</small></div></div>
{cohort}
<div class="two"><div class="mini"><h3>AUROC ≠ judging accuracy</h3><p>AUROC 0.75 means an erroneous target judgment usually receives a higher warning score than a correct one: 75% of randomly chosen error–correct pairs, with half credit for ties. It does <b>not</b> mean the target is 75% accurate, or that a flagged item has a 75% error probability.</p></div><div class="mini"><h3>Ranking ≠ calibration</h3><p>A judge can report 95–100 on almost everything yet rank harder items usefully. To interpret a score as a probability—“this target has a 20% error risk”—we need a separate calibration fit and an independent test.</p></div></div>
<details><summary>Outcome definitions and why some counts differ</summary><p><b>Main matched analyses:</b> a pair is an error if the strong judge is wrong in either presentation order. “Weak judge wrong” uses the same rule. Confidence is averaged over the two orders. RewardBench 2 has one verdict per candidate answer.</p><p><b>Older stable-answer analysis:</b> retain only target judgments that select the same answer in both orders; detect when that answer is wrong. This is a harder, different subset. Older reports sometimes called these “confident errors,” but <u>consistency alone is not high stated confidence</u>.</p><p><b>Latest panel comparison:</b> all eight judges must have valid verdicts and confidence on the same item. The individual correctness comparison only needs the target and one observer. This explains the smaller panel cohort, especially JudgeBench: 220 of the original 350 pairs. Difficult, truncated outputs may be disproportionately excluded.</p><p><b>Source groups:</b> related BFF questions/turns and MT-Bench comparisons stay together for bootstrap uncertainty. RewardBench 2 candidates share their original prompt group. They are not independent answer-level replications.</p></details>
<p class="source">Sources: matched individual analysis {src(1)}; matched panel analysis {src(2)}; benchmark loaders {src(10)}.</p></section>

<section id="q1"><p class="eyebrow">Question 1</p><h2>How well does weak stated confidence predict strong-judge errors?</h2>
<p><b>The signal survives using just one observer.</b> On the shared valid cohort, Qwen 4B and GPT-OSS 20B each have AUROC above 0.50 on all five benchmarks; their individual 95% bootstrap intervals also lie above chance. These are exploratory intervals, not a correction for every analysis we have tried.</p>
{fig_html('01-single-panel-strong','Figure 1. All methods use exactly the same items within each benchmark. Purple symbols are weak stated-confidence signals; orange is the target’s own stated confidence. Point estimates only; intervals are in the table. No inference of equivalence from nearby points.')}
{keytable}
<div class="take"><b>Main finding:</b> observer confidence is informative across finance, verifiable comparisons, human preferences and single-answer grading. <b>Main limitation:</b> the strong judge’s own confidence has a higher point estimate than the seven-judge pool on four of five benchmarks. Similar error detection does not establish an additional benefit.</div>
<p>“Replicates” here means the direction appears across these saved benchmark samples. It does not mean a trained threshold, a selected observer, or a combination has passed a new held-out-benchmark confirmation. Qwen 4B and GPT-OSS 20B are fixed examples reported across all datasets; other individual judges vary substantially.</p>
<details><summary>Earlier result: pooled confidence on stable target judgments</summary>{legacytable}<p>The earlier headline—weak pooled confidence around 0.65–0.83—uses a different target subset and often joins new confidence to older verdicts. The new table above uses correctness and confidence from the same calls and all eligible pairs. It also requires a common cohort for all observers. The numbers should not be averaged together.</p></details>
<p class="source">New matched results {src(2)}. Earlier study {src(3)} and single-answer extension {src(4)}.</p></section>

<section id="q2"><p class="eyebrow">Question 2</p><h2>Does the weak judge understand difficulty beyond its own ability?</h2>
<div class="take"><b>Supported:</b> uncertainty contains information beyond whether the weak judge got this judgment right.<br><b>Not established:</b> a weak judge that cannot solve the underlying problem knows how far that problem lies beyond its own or another model’s capabilities.</div>
<h3>First separate weak correctness from weak uncertainty</h3><p>We compared two warnings on the same questions: <span class="blue-text"><b>the weak judge actually made an error</b></span> and <span class="purple-text"><b>the weak judge reported low confidence</b></span>. Actual error status requires the reference label, so it is a diagnostic comparator unavailable before human/reference evaluation.</p>
{fig_html('02-correctness-versus-confidence','Figure 2. Means of seven individual observer–target comparisons. Left: paired point estimates. Right: confidence minus actual-error AUROC, with 2,000 paired source-group bootstrap intervals. Lines on the left connect estimates; only the right-hand lines represent uncertainty.')}
{basetable}
<p>The actual weak-error flag is stronger on four of five benchmarks. A sensitivity check retains whether the weak judge was wrong in zero, one or two orders; this generally improves the correctness comparator further. JudgeBench’s small confidence advantage over the binary flag is uncertain.</p>
<h3>Then hold weak correctness fixed</h3><p>If confidence only repeated the correct/incorrect label, it would stop ranking target errors within a group where every weak verdict has the same correctness status. Instead, the useful signal persists most clearly when the weak judge was <b>correct</b>.</p>
{fig_html('03-conditional-confidence','Figure 3. Confidence alone, evaluated separately within weak-correct and weak-wrong items. Means across individual observers; no conditional confidence intervals are claimed. “Correct” means correct in both orders for pairwise tasks. RewardBench 2 has one verdict.')}
{conditional}
<div class="two"><div class="mini"><h3>What this supports</h3><ul><li>Judging success and sensing comparative difficulty are partly distinct.</li><li>A correct but uncertain weak judgment can still warn about a stronger judge’s error.</li><li>The information is more than a binary record of shared failures.</li></ul></div><div class="mini"><h3>What it does not support</h3><ul><li>Precise awareness of a capability boundary.</li><li>Knowing whether the original problem is solvable.</li><li>Knowing which alternative model will fix an error.</li></ul></div></div>
<p>When the weak judge itself is wrong, confidence discrimination drops to roughly 0.44–0.54 in these averages. That is weak and sometimes reversed. Thus the proposed interpretation “even when it fails, it knows how difficult this is for the stronger judge” is <b>not the strongest account of our results</b>.</p>
<h3>Judging two answers is different from solving the original question</h3>
<p>In the earlier BFF analysis, weak stated uncertainty predicted whether the strong model could independently solve the finance problem at only about <b>0.54 AUROC</b>, and whether the weak model itself could solve it at about <b>0.50</b>. Those solve labels came from a separate, token-limited answer run with automated grading, so this is limited evidence—not a universal impossibility result. But it does not justify claiming knowledge of how far a task exceeds a model’s capability. {src(5)}</p>
<h3>The answers themselves matter</h3>
{fig_html('06-what-the-observer-sees','Figure 4. Earlier explicit-prediction experiment, mean single-observer AUROC. Question-only and question-plus-answers conditions directly asked about an expert. Own confidence came from judging the answers. These are historical cohorts; explicit predictions used one order whereas implicit confidence averaged two.')}
<p>Question-only predictions were near chance on average. Showing both answers helped. The most defensible interpretation is <b>sensitivity to comparison difficulty and ambiguity</b>, rather than a general forecast of task solvability. An alternative explanation is that models recognize the same confusing answer features or contested labels. We have not causally separated these explanations.</p>
<details><summary>Additional historical evidence and its limits</summary><p>The earlier mixed-run analysis found confidence informative when the weak judge was correct in 26/28 judge–benchmark comparisons, and a positive confidence coefficient in 19/28 regressions controlling for weak correctness. These were nominal significance tests on overlapping data, not 28 independent replications. The current same-call analysis strengthens the qualitative pattern while applying stricter missing-output exclusions. {src(1)} {src(5)}</p><p>Weak confidence correlated with the error share of the six remaining judges (mean Spearman ≈0.42) and, more modestly, human disagreement. Controlled identical-answer pairs lowered confidence sharply for some models and barely at all for others. A single explanation does not describe every model.</p></details></section>

<section id="q3"><p class="eyebrow">Question 3</p><h2>Can a weak observer send strong-judge errors to humans?</h2>
<p><b>Yes, as a prioritization policy worth testing.</b> Rank items by the weak observer’s uncertainty, retain the strong verdict on low-risk items, and ask a human expert to review the highest-risk items. We can already simulate which stored errors this would flag. We have not measured human correction accuracy, reviewer time, or prospective guarantees.</p>
<div class="flow"><div class="orange"><b>Strong judge gives verdict</b><small>Retain its own confidence as the main baseline.</small></div><span>→</span><div class="purple"><b>Weak observer flags risk</b><small>One fixed observer, seven-observer pool, or a calibrated combination.</small></div><span>→</span><div class="blue"><b>Human reviews top-risk items</b><small>Finance expert where needed. Human sees evidence and can disagree.</small></div></div>
<h3>Whole-benchmark screening · confidence scores only</h3>
{fig_html('04-human-review','Figure 5. One 20% review quota across each whole benchmark. Purple diamond: seven observers’ averaged uncertainty percentile ranks, with no disagreement feature. Orange: strong confidence. The dashed line is random-review recall. Ties use expected random allocation. Figure 11 uses a separate 20% quota in each fold and different panel scores, so its points are not numerically interchangeable with these. This is retrospective screening, not measured human correction.')}
{reviewtable}
<div class="mini"><h3>A concrete BFF example</h3><p>The shared cohort contains <b>{b['n']} pairs</b> and <b>{b['errors']} target-error pairs</b>. Reviewing 20% means about <b>{round(.2*b['n'])} pairs</b>. The seven-judge signal flags approximately <b>{b['errors']*rev['recall']:.0f} of the {b['errors']} errors</b>, versus about <b>{.2*b['errors']:.0f}</b> under random selection. Among unreviewed pairs, the observed target-error rate is <b>{pct(rev['retained_error_rate'])}</b>, compared with <b>{pct(b['error_rate'])}</b> before selection. This is a selected-subset statistic; it is not the full pipeline’s achieved accuracy.</p></div>
<h3>The crucial baseline: why not use the strong judge’s own confidence?</h3><p>We tested a simple, fixed 50/50 average of the target-confidence percentile and the weak-pool percentile. It is an exploratory combination, not a trained router.</p>
{fig_html('08-adds-beyond-strong-confidence','Figure 6. Added error-ranking value of the fixed confidence combination. Paired 95% source-group intervals. Only RewardBench 2’s interval is entirely positive in this exploratory five-benchmark comparison; no multiplicity correction or new-data confirmation is claimed.')}
<p><b>RewardBench 2 is the clearest follow-up candidate:</b> AUROC improves from {panels[-1]['signals']['target_own']['auc']:.3f} to {panels[-1]['signals']['own_plus_pool']['auc']:.3f}, a gain of +{panels[-1]['contrasts']['own_plus_pool_minus_target_own']['gain']:.3f} [{panels[-1]['contrasts']['own_plus_pool_minus_target_own']['ci'][0]:+.3f}, {panels[-1]['contrasts']['own_plus_pool_minus_target_own']['ci'][1]:+.3f}]. The other four intervals include zero. <u>Confidence transfer is established more broadly than incremental value.</u></p>
<p><b>Follow-up now completed:</b> the <a href="#all-observers">all-model, group-held-out review test</a> below finds that this AUROC lead does not translate into a clear benefit at a 20% review budget. It compares each observer, each fixed 50/50 combination and a training-selected policy.</p>
<div class="take"><b>Proposed use:</b> prioritize expert review or acquisition of reliable evidence. <b>Unproven use:</b> confidently replace the strong judge with whichever weak model seems most certain.</div>
<details><summary>Why our earlier routing experiment did not automatically solve the problem</summary><p>The sensor-skill router used cross-judge confidence relationships to choose a verdict, with grouped cross-validation. Gains below are accuracy percentage points versus the best single judge; they are a different metric from AUROC.</p>{rtr}<p>There was one small nominally positive result for the own-plus-other skill variant on MT-Bench human (+1.4 pp), but no consistent benefit across benchmarks. Choosing the largest raw confidence value was worse. Absolute confidence scales differ across models, and difficult items often challenge all judges. The hindsight oracle was much higher, but a deployable selector does not know which judge is correct. {src(7)}</p></details>
<details><summary>What must be measured in a real human-escalation study</summary><ul><li>Human agreement/correctness, including ambiguous preference labels and finance expertise.</li><li>Review time and total cost, including all observer calls and retries.</li><li>Error rate among accepted items and across the final human-plus-model pipeline.</li><li>Missed errors in a random audit of unflagged items.</li><li>Threshold calibration on development data; frozen thresholds on a fresh test set.</li></ul><p>Reviewing the highest-risk 20% using a retrospectively chosen cutoff is not a finite-sample risk guarantee. A guarantee requires the calibration procedure and assumptions to be specified, as in <a href="#p1">Trust or Escalate</a>.</p></details></section>

<section id="q4"><p class="eyebrow">Question 4</p><h2>Does the result depend on averaging seven weak judges?</h2>
<p><b>No.</b> Qwen 4B and GPT-OSS 20B each work above chance across the five common-cohort samples. Pooling improves their point estimates, but its margin varies and the pool does not consistently beat the strongest individual observer. “Best individual” below is selected in hindsight and is only a descriptive comparator.</p>
{fig_html('05-all-individual-judges','Figure 7. Every eligible individual observer on identical items within a benchmark. Grey “Target” cells identify the strong judge, excluded from that benchmark’s seven-observer pool. Darker purple means better error ranking. The final row is the strong judge’s own confidence, not an eighth weak observer.')}
<h3>What exactly is averaged?</h3><div class="two"><div class="mini purple"><h3>Raw-confidence average</h3><p>Compute each judge’s <code>100 − confidence</code>, then take the arithmetic mean of seven numbers. Models with wider confidence ranges can dominate.</p></div><div class="mini purple"><h3>Rank-normalized average · main pool</h3><p>Convert each judge’s uncertainty into its percentile rank within the benchmark; then average seven ranks. This reduces differences in how models use the 0–100 scale.</p></div></div>
{pooltable}
<p>The two pooling variants are close here. These percentile ranks use the analysis cohort’s unlabeled score distribution; they are descriptive/transductive. Deployment should estimate the score transformation on calibration data and freeze it.</p>
<h3>Pooling carries a real inference cost</h3><p>Historical logged model cost per 1,000 evaluation items, excluding humans. Pairwise items include both answer orders. These are costs recorded in this cache, not current vendor price quotes. The strong-judge baseline is already required; observer costs are additional.</p>{costtable}
<div class="take"><b>Practical first choice:</b> start with one fixed observer, with GPT-OSS 20B and Qwen 4B as existing baselines. Buy a seven-model panel only if its added recall or accepted-set accuracy justifies its cost. Model size alone does not determine the logged inference bill.</div>
<details><summary>Individual uncertainty intervals and review recall</summary>{indiv}</details>
<p class="source">Shared-cohort analysis and all individual outputs {src(2)}. No model calls were made for this extension.</p></section>

<section id="internal"><p class="eyebrow">Related experiments</p><h2>Can logits or hidden states improve on stated confidence?</h2>
<p>They are plausible alternatives, and several were already tested. <b>“Internal” does not automatically mean “more accurate.”</b> The target, token position, reasoning mode and evaluation metric matter.</p>
<div class="table-wrap"><table><tr><th>Signal</th><th>What it measures</th><th>Current evidence</th></tr>
<tr><td><b>Stated confidence</b></td><td>A generated numerical self-assessment</td><td>Useful cross-judge error ranking; not proven calibrated risk.</td></tr>
<tr><td><b>Verdict logits</b></td><td>Relative probabilities of A and B at a fixed prefix</td><td>Post-reasoning sampled probabilities often saturated; exact forced-verdict probabilities were more informative in a different setup.</td></tr>
<tr><td><b>Hidden-state probe</b></td><td>A small trained classifier reads internal activations</td><td>Some error information, but no consistent added error detection beyond output confidence in our forced-verdict test.</td></tr>
<tr><td><b>Repeated-sample disagreement</b></td><td>How often repeated judgments differ</td><td>Limited three-sample pilot did not consistently beat stated confidence.</td></tr>
<tr><td><b>Order flip</b></td><td>Verdict changes when answer positions swap</td><td>Useful instability signal; some probes predict flips beyond the output. A flip is not the same endpoint as a stable wrong answer.</td></tr></table></div>
<details><summary>Historical stated confidence versus verdict-token probability</summary>{token}<p>These are the strong judge’s own signals predicting its errors, not weak-to-strong probe results. The old extraction used only the five highest-probability tokens. If the alternative verdict was absent, normalization could produce apparent certainty. Single-answer extraction also used initial C/I token prefixes. The claim that logits are intrinsically worse is therefore too strong; exact alternative scoring is an essential control. {src(3)} {src(4)} {src(9)}</p></details>
<h3>The hidden-state result is about a different judging procedure</h3><p>Qwen 4B, Qwen 9B, GPT-OSS 20B and GPT-OSS 120B produced immediate verdicts without reasoning. The plotted added-value test uses a <b>linear difference-of-means probe</b>: standardize hidden activations on training examples, subtract the mean correct-state vector from the mean wrong-state vector, then project new states onto that direction. A logistic regression combines this score with output confidence under nested, source-question-grouped cross-validation. A separate PCA + logistic probe was also tested, but is not the probe used in this gain plot. Confidence strata here come from output probabilities, not the 0–100 stated-confidence run.</p>
<div class="mini"><b>What “gain” means:</b> change in detection AUROC after adding the probe. Left: confidence + probe minus confidence alone, detecting the model’s own errors. Right: output features + text + probe minus output features + text, detecting order flips. It is not a gain in judging accuracy and neither is a weak-to-strong prediction test.</div>
{fig_html('07-probe-incremental-value','Figure 8. High-confidence forced-verdict examples. Left: add a probe at 75% model depth to output confidence to detect the model’s own errors. Right: add the probe to output and text controls to predict an answer-order flip from one presentation. Different endpoints; neither plot is a direct weak-to-strong, post-reasoning probe comparison.')}
<p>There is no clearly positive added error-detection effect in the left panel. The right panel shows a notable GPT-OSS 120B flip-prediction gain around +0.10 AUROC. That is evidence about fragility to answer order, not proof that the model internally knows the correct answer or that weak probes detect strong errors better than stated confidence. {src(8)}</p>
<details><summary>Probe alone, exact layers, and why 75% depth</summary>{probe_table}
<p>These are out-of-fold point estimates for high-output-confidence, order-consistent judgments. A probe score alone can rank errors without being a calibrated error probability. The table does not establish significant superiority of one score over another.</p>
<p>The reported layer is a fixed comparison location at 75% of model depth: indices 24/32, 24/32, 18/24 and 27/36, respectively; index 0 is the embedding state. Activations are read at the verdict position. The study also scanned other layers, but the displayed gain does not select the best observed layer. <b>75% is not an empirically established optimum.</b> A validation-selected layer would require a separate nested selection comparison.</p></details>
<p><b>The still-open comparison:</b> extract weak-model states after it has read the same answers and, separately, after its reasoning; train a probe directly on strong-judge error labels. Compare it against weak stated confidence, exact weak logits, and strong stated confidence under the same held-out split. Training requires reference labels even if inference does not.</p>
<details><summary>Shared high-confidence errors and the label-quality caveat</summary><p>In the earlier same-call study, stable wrong judgments at high stated confidence were shared by about 4 of 7 other judges, versus about 3.1 for low-confidence errors. Other judges’ uncertainty remained informative within high-confidence strata. This is compatible with shared difficulty or shared misconceptions, but does not establish either mechanism by itself.</p><p>A small blind LLM-coding study flagged many high-confidence disagreements as questionable gold labels or near ties. These were <b>model-coded suspicions</b>, not human-verified label corrections or a reliable estimate of benchmark error prevalence. Repeated judge agreement cannot certify that the reference is wrong. {src(8)}</p></details></section>

{review_extension}
{weighted_extension}
{size_extension}

<section id="next"><p class="eyebrow">Where to go next</p><h2>A focused human-escalation study, with an internal-signal extension</h2>
<p><b>Primary research question:</b> can an observer or panel identify strong-judge errors that the target’s own confidence misses, and usefully prioritize human review on new question groups?</p>
<ol class="steps"><li><b>Compare broadly, then freeze the policy.</b> The all-model cached comparison is now complete. Select the strong target, observer or panel, and combination using development data only. Keep source questions, turns and candidate answers together across partitions. Include truncations and invalid outputs in a prespecified fallback policy rather than silently dropping them.</li>
<li><b>Separate confidence from disagreement.</b> The new weighted-disagreement test now includes trained predictors. Keep disagreement alone and strong order consistency as controls. Next compare confidence within difficulty and agreement strata before introducing more flexible predictors; any tuning must stay inside training folds.</li>
<li><b>Calibrate then test transfer.</b> Fit probability mappings and any combination on training/calibration groups only. Evaluate on a frozen unseen benchmark or independently collected source questions. Reserve a confidence-high target subset to test the claimed added information.</li>
<li><b>Measure actual human value.</b> At fixed 10%, 20% and 30% review budgets, report errors caught, residual accepted-set risk, human correction accuracy, review time and total cost. Audit a random set of unflagged items.</li>
<li><b>Add probes only against matched controls.</b> Compare exact A/B logits and weak hidden-state probes with the same inputs, target labels, folds and cost accounting. Select layers inside training folds; test Brier score/log loss as well as AUROC and review recall.</li></ol>
<div class="take"><b>Current finding:</b> verdict disagreement supplies much of the useful error-detection information; confidence weighting and the fitted confidence extension add limited review value. <b>Next methodological question:</b> does confidence contribute beyond shared difficulty and disagreement on fresh, independently grouped data?</div>
<h3>How this differs from previous work</h3>
<div class="table-wrap"><table><tr><th>Verified paper</th><th>Core idea</th><th>What it means for our contribution</th></tr>
<tr id="p1"><td><a href="https://proceedings.iclr.cc/paper_files/paper/2025/hash/08dabd5345b37fffcbe335bd578b15a0-Abstract-Conference.html"><b>Trust or Escalate</b></a><br>ICLR 2025</td><td>Selective judging, simulated annotators, and calibrated escalation to meet human-agreement targets.</td><td>Human escalation and confidence thresholds are established. Our question is whether a weaker observer adds information about a stronger judge beyond the stronger judge’s own signal.</td></tr>
<tr id="p2"><td><a href="https://openreview.net/forum?id=xYSzkg5qPD"><b>A Systematic Assessment of Weak-to-Strong Confidence Prediction in Large Language Models</b></a><br>TMLR 2026 · <a href="https://jmlr.org/tmlr/papers/">venue listing</a></td><td>Train a lightweight predictor on weaker-model question embeddings to estimate a stronger generator’s correctness.</td><td>Weak-to-strong error prediction is not new. Our possible distinction is untrained stated-confidence transfer in judging, conditional on weak correctness, plus operational cost and human-review value.</td></tr>
<tr id="p3"><td><a href="https://aclanthology.org/2026.acl-industry.14/"><b>Calibrating LLM Judges: Linear Probes for Fast and Reliable Uncertainty Estimation</b></a><br>ACL 2026 Industry Track</td><td>Train Brier-loss probes on reasoning-judge states, selecting layers on validation data; evaluate calibration and transfer.</td><td>Our immediate-verdict probe study is not a direct replication. Their method and strong output-confidence baselines should be included before claiming a new probe advantage.</td></tr>
<tr id="p4"><td><a href="https://www.nature.com/articles/s41586-024-07421-0"><b>Detecting hallucinations in large language models using semantic entropy</b></a><br>Nature 2024</td><td>Estimate uncertainty across the meanings of sampled answers.</td><td>Motivates richer sampling signals, but answer generation differs from judging. For binary verdicts, simple vote entropy is a first baseline; rationale-semantic clustering adds a separate untested component.</td></tr></table></div>
<p><b>Publication claim to aim for:</b> “Weak-model uncertainty transfers to stronger judges, but its operational value depends on the information available to the target and the intervention used.” The present results support an empirical study; they do not establish first-use novelty or a universally superior routing method.</p></section>

<section id="limits"><p class="eyebrow">Evidence boundaries</p><h2>Five things the report does not claim</h2><ul><li><b>No calibrated capability meter:</b> AUROC does not quantify how far a task exceeds any model’s ability.</li><li><b>No label-free correctness oracle:</b> the weak-correctness comparator and correctness-conditioned analyses use reference labels.</li><li><b>No proven seven-model necessity:</b> two fixed individual observers show signal across every sample; pooling must justify its cost.</li><li><b>No completed human correction experiment:</b> errors caught in a simulated review queue are not final pipeline gains.</li><li><b>No clean new-data confirmation:</b> benchmark reuse, target selection, many analyses and complete-case exclusions limit confirmatory claims.</li></ul>
<details><summary>Statistical and reproducibility details</summary><p>The two new cached analyses use 2,000 paired question-group bootstrap replicates. All observers share the bootstrap resampling within a benchmark, preserving their dependence. Confidence intervals are pointwise, unadjusted for multiplicity, and conditional on the selected targets and observed benchmark samples. The recent correctness comparison has seed 20261120; the new shared-cohort panel comparison has seed 20261123.</p><p>The correctness comparison averages individual observer AUROCs. The panel comparison first averages confidence-derived scores and then computes one AUROC. These are mathematically different quantities. Review simulations use expected random allocation at tied-score boundaries. No target labels break ranking ties.</p><p>Input hashes for the earlier matched analysis were verified unchanged before this report. The new panel analysis stores exact shared-cohort observations, input hashes, costs, point estimates and bootstrap intervals. Historical results are reproduced from their saved tables, not all rerun end-to-end. This report launches no model inference.</p><p>The confidence runner’s documented defaults are temperature 0.7, a 4,096-token cap, and one sample per call; the separate pilot used three samples. Raw outputs do not constitute a complete immutable manifest of every run-time setting. The older confidence request changed 12–20% of verdicts relative to the historical run, motivating the newer same-call comparisons.</p></details>
<details><summary>Exact confidence and explicit-prediction instructions</summary><p>The first two blocks are appended to the benchmark-specific judging prompt. They are the exact confidence instructions, not the entire benchmark prompt. The latter blocks show the explicit expert-prediction templates; braces mark inserted input content.</p>{promptblocks}</details></section>

<section id="sources"><p class="eyebrow">Trace every result</p><h2>Reports, data and reproducible analyses</h2>
<ol class="sources">
<li id="s1"><b>Matched correctness versus confidence.</b> <a href="confidence-versus-correctness.html">Visual report</a> · <a href="../experiments/cross_benchmark/results/confidence_correctness/summary.json">Estimates + hashes</a> · <a href="../experiments/cross_benchmark/results/confidence_correctness/matched_items.csv">Matched items</a> · <a href="../experiments/cross_benchmark/compare_confidence_correctness.py">Analysis</a>.</li>
<li id="s2"><b>Matched one-versus-seven and review-budget extension.</b> <a href="../experiments/cross_benchmark/results/confidence_panel/summary.json">Estimates + intervals + costs</a> · <a href="../experiments/cross_benchmark/results/confidence_panel/shared_cohort.csv">Exact shared cohort</a> · <a href="../experiments/cross_benchmark/analyze_confidence_panel.py">Analysis</a>.</li>
<li id="s3"><b>Original confidence and order-flip study.</b> <a href="order-flip-study.html">Report</a> · <a href="../experiments/cross_benchmark/results/flips/stage_b_confidence.md">Stage B tables</a> · <a href="../experiments/cross_benchmark/results/flips/stage_b_confidence_pilot.md">Repeated-sampling pilot</a>.</li>
<li id="s4"><b>RewardBench 2 and controlled pairs.</b> <a href="../experiments/cross_benchmark/results/flips/stage_c.md">Stage C results</a>.</li>
<li id="s5"><b>Difficulty awareness.</b> <a href="difficulty-awareness.html">Report</a> · <a href="../docs/findings/results_difficulty_awareness.md">Methods and interpretation</a> · <a href="../experiments/cross_benchmark/results/flips/difficulty_awareness.md">Conditional results</a>.</li>
<li id="s6"><b>Explicit prediction and selective review.</b> <a href="../experiments/cross_benchmark/results/flips/difficulty_prediction.md">Question-only / answers-visible study</a> · <a href="../experiments/cross_benchmark/results/flips/selective_judging.md">Earlier review simulation</a>.</li>
<li id="s7"><b>Sensor-skill routing.</b> <a href="../experiments/cross_benchmark/results/flips/sensor_router.md">Routing results and uncertainty</a>.</li>
<li id="s8"><b>Confident errors, probes and layer analysis.</b> <a href="confident-errors.html">Report</a> · <a href="../docs/findings/results_confident_errors.md">Methods and limitations</a> · <a href="../experiments/judge_confidence/analyze_layers.py">Layer analysis</a>.</li>
<li id="s9"><b>Confidence extraction and prompting.</b> <a href="../experiments/cross_benchmark/run_confidence.py">Confidence runner</a> · <a href="../experiments/cross_benchmark/run_difficulty.py">Explicit predictor prompts</a>.</li>
<li id="s10"><b>Benchmark sources and grouping.</b> <a href="../experiments/cross_benchmark/loaders.py">Dataset loaders</a> · <a href="../experiments/cross_benchmark/results/confidence_correctness/summary.json">Eligibility audit</a>.</li>
</ol><p><a href="acl-paper-candidates.html#p8">Paper candidate P8</a> · <a href="index.html">All experiment reports</a> · <a href="../experiments/cross_benchmark/build_confidence_synthesis.py">Report builder</a> · <a href="figures/weak-judge-confidence/report-manifest.json">Report source manifest</a></p></section>
<footer>Prepared 23 November 2026. Existing model outputs only; new inference cost $0. Main study conditions, exploratory evidence and proposals are distinguished throughout. Figures are downloadable as SVG and PNG.</footer>
'''
    css='''*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:85px}body{margin:0;background:#f2f4f8;color:#203146;font:16px/1.65 system-ui,-apple-system,sans-serif}main{max-width:1190px;margin:auto;padding:34px 24px}h1{font-size:clamp(32px,4.4vw,53px);line-height:1.1;letter-spacing:-.035em;margin:15px 0 24px}h2{font-size:29px;line-height:1.25;margin:8px 0 18px;letter-spacing:-.02em}h3{font-size:19px;line-height:1.3;margin:24px 0 10px}p{margin:12px 0}.lead{font-size:21px;max-width:970px}.eyebrow{font-size:12px;font-weight:750;letter-spacing:.1em;text-transform:uppercase;color:#617087}.hero-grid{display:grid;grid-template-columns:1fr 1fr;gap:15px;margin:28px 0}.answer{display:block;color:inherit;text-decoration:none;background:white;border:1px solid #dce2eb;border-top:4px solid #8b2f97;border-radius:12px;padding:20px}.answer span{display:block;font-size:12px;letter-spacing:.09em;text-transform:uppercase;color:#8b2f97;font-weight:bold}.answer strong{display:block;font-size:20px;line-height:1.4;margin-top:7px}.answer p{font-size:15px;color:#566579;margin-bottom:0}nav{display:flex;flex-wrap:wrap;gap:7px;position:sticky;top:0;z-index:2;background:#f2f4f8ed;backdrop-filter:blur(8px);padding:13px 0;margin-top:20px}nav a{font-size:13px;background:white;border:1px solid #dce2eb;border-radius:20px;padding:6px 11px;color:#37465b;text-decoration:none}section{background:white;border:1px solid #dce2eb;border-radius:16px;margin:25px 0;padding:29px}section[id^=q]{border-top:5px solid #8b2f97}.notice,.take{background:#fff4df;border-left:5px solid #bf5b16;padding:15px 20px;border-radius:5px;margin:20px 0}.take{background:#f6eef8;border-left-color:#8b2f97}.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}.mini{background:#f5f7fa;border-radius:10px;padding:18px 21px;margin:13px 0}.mini h3{margin-top:0}.flow{display:flex;gap:12px;align-items:center;margin:25px 0}.flow div{flex:1;min-width:0;background:#f1f4f8;border:1px solid #dce2eb;border-radius:11px;padding:16px}.flow b,.flow small{display:block}.flow small{margin-top:7px;color:#526177;font-size:13px}.flow>span{font-size:25px;color:#758196}.flow .purple,.purple{background:#f6eef8;border-color:#dabee1}.flow .orange{background:#fff1e5;border-color:#efd0b5}.flow .blue{background:#eef4fc;border-color:#bbd0ec}.secondary{margin-top:-8px}.blue-text{color:#1c5aa6}.purple-text{color:#8b2f97}a{color:#285ca6;text-underline-offset:3px}figure{margin:25px 0;background:white;border:1px solid #e1e6ed;border-radius:10px;padding:14px}figure svg{display:block;width:100%;height:auto}figcaption{font-size:13px;line-height:1.55;color:#546378;padding:10px 5px 0}table{width:100%;border-collapse:collapse;font-size:14px;line-height:1.5}th,td{padding:13px 11px;border-bottom:1px solid #dfe5ec;text-align:left;vertical-align:top}th{background:#eef2f7;font-weight:700}td small{display:block;color:#637188;font-size:12px;white-space:nowrap}.table-wrap{overflow-x:auto;margin:20px 0}details{border:1px solid #dfe5ec;background:#fafbfd;border-radius:9px;padding:14px 18px;margin:17px 0}summary{font-weight:700;cursor:pointer;color:#394b62}details[open]>summary{margin-bottom:14px}details details{background:white}pre{overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#edf0f5;padding:17px;font-size:13px;line-height:1.65;border-radius:7px}code{background:#edf0f5;border-radius:4px;padding:2px 5px}li{margin:8px 0}ul,ol{padding-left:24px}.steps li{padding:9px 0}.sources{font-size:14px}.source,footer{font-size:13px;color:#5d6c80}.cite{font-size:12px;white-space:nowrap}footer{padding:15px 5px 35px}#next{border-top:5px solid #00786c}#internal{border-top:5px solid #00786c}@media(max-width:700px){main{padding:20px 12px}section{padding:21px 16px}.hero-grid,.two{grid-template-columns:1fr}.flow{flex-direction:column;align-items:stretch}.flow>span{text-align:center;transform:rotate(90deg)}.flow div{width:100%}nav{position:static}.lead{font-size:18px}h2{font-size:24px}figure{padding:5px}th,td{padding:10px 8px}.table-wrap table{min-width:650px}}@media print{body{background:white}main{max-width:none;padding:0}nav{display:none}section{break-inside:auto;border-radius:0}figure,.mini,.answer{break-inside:avoid}details{display:block}a{color:inherit}h2,h3{break-after:avoid}}'''
    path=ROOT/'reports/weak-judge-confidence-findings.html'
    path.write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Can weak judges warn us about strong-judge errors?</title><style>'+css+'</style></head><body><main>'+body+'</main></body></html>')
    source_paths=[RESULTS/'confidence_correctness/summary.json',RESULTS/'confidence_panel/summary.json',RESULTS/'confidence_review/summary.json',RESULTS/'weighted_disagreement/summary.json',RESULTS/'confidence_panel_size/summary.json',RESULTS/'confidence_overview/summary.json',RESULTS/'flips/stage_b_confidence.json',RESULTS/'flips/stage_c.json',RESULTS/'flips/difficulty_prediction.json',RESULTS/'flips/sensor_router.json']+[RESULTS/f'confident_errors/probes/layers_{m}.json' for m in models]
    manifest={'date':'2026-11-23','report':str(path.relative_to(ROOT)),'new_model_calls':0,'figures':figures,
              'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}}
    (ASSETS/'report-manifest.json').write_text(json.dumps(manifest,indent=2))
    print(path, len(body.split()),'HTML tokens/words before parsing;',len(figures),'figures')


if __name__=='__main__':build()
