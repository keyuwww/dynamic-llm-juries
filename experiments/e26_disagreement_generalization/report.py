"""Render the E26 evidence from saved results, without model calls."""
import gzip,html,json,os,re
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e26-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1];OUT=ROOT/'reports';FIG=OUT/'figures';FIG.mkdir(exist_ok=True)
NAMES={'qwen':'Qwen 4B','llama':'Llama 3B','nano':'Nemotron Nano'}
COLORS={'qwen':'#2563b5','llama':'#c26012','nano':'#843da3'}
BENCH={'helpsteer':'HelpSteer2','rb2':'RewardBench 2','judgebench':'JudgeBench'}
ORDER=[(b,m) for b in BENCH for m in NAMES]
INK='#1b333d';MUTED='#52636b'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#ccd7d8','axes.labelcolor':INK,'text.color':INK,'xtick.color':MUTED,'ytick.color':INK,'svg.fonttype':'none','figure.facecolor':'white','savefig.facecolor':'white'})

def save(fig,name):
    fig.savefig(FIG/(name+'.svg'),bbox_inches='tight');fig.savefig(FIG/(name+'.png'),bbox_inches='tight',dpi=160);plt.close(fig)
def dot(ax,y,r,color,offset=0):
    if r['mean'] is None or r['ci95'] is None:return
    x=100*r['mean'];lo,hi=np.array(r['ci95'])*100
    if r.get('ci_adjusted') is not None:
        ax.plot(np.array(r['ci_adjusted'])*100,[y+offset]*2,color=color,lw=1.3,alpha=.55,zorder=2)
    ax.plot([lo,hi],[y+offset]*2,color=color,lw=4,alpha=.85,zorder=3)
    ax.scatter(x,y+offset,s=45,color=color,zorder=4)
def frame(ax,ys,labels):
    ax.axvline(0,color='#8c9b9e',ls='--',lw=1);ax.grid(axis='x',color='#e7eded',zorder=0)
    ax.set_yticks(ys,labels);ax.tick_params(axis='y',length=0,pad=8);ax.set_ylim(-.7,max(ys)+.7);ax.invert_yaxis()

def figures(r,old):
    ys=[i+i//3*.75 for i in range(9)];labels=[NAMES[m] for b,m in ORDER]
    fig,axs=plt.subplots(1,2,figsize=(12.6,6.8),sharey=True,gridspec_kw={'wspace':.15})
    for col,(metric,title,xlab) in enumerate([('risk','A · Does disagreement flag errors?','Excess independent error risk (percentage points)'),('value','B · Does it flag greater review benefit?','Excess review benefit (percentage points)')]):
        ax=axs[col];frame(ax,ys,labels);ax.set_title(title,loc='left',pad=25,fontsize=13,fontweight='bold')
        for y,(b,m) in zip(ys,ORDER):dot(ax,y,r['cells'][m+'/'+b][metric],COLORS[m])
        ax.set_xlabel(xlab,labelpad=12,fontsize=11)
    for i,b in enumerate(BENCH):
        axs[0].text(-.04,ys[i*3]-.55,BENCH[b]+' · n='+str(r['cells']['qwen/'+b]['n']),transform=axs[0].get_yaxis_transform(),ha='right',va='center',fontweight='bold',fontsize=11)
    axs[0].set_xlim(min(-10,axs[0].get_xlim()[0]),axs[0].get_xlim()[1]);axs[1].tick_params(labelleft=False)
    fig.subplots_adjust(left=.22,bottom=.12,top=.88)
    save(fig,'e26-risk-and-review')

    fig,ax=plt.subplots(figsize=(10,6.7));frame(ax,ys,labels)
    for y,(b,m) in zip(ys,ORDER):
        v=r['cells'][m+'/'+b]['value'];c=COLORS[m]
        for group,shift,fill in [('agree',-.14,'white'),('split',.14,c)]:
            val=v[group];lo,hi=np.array(val['ci95'])*100;x=100*val['mean']
            ax.plot([lo,hi],[y+shift]*2,color=c,lw=2)
            ax.scatter(x,y+shift,s=48,facecolor=fill,edgecolor=c,linewidth=1.7,zorder=4)
    for i,b in enumerate(BENCH):ax.text(-.04,ys[i*3]-.55,BENCH[b],transform=ax.get_yaxis_transform(),ha='right',fontweight='bold')
    ax.set_xlabel('Accuracy change from adding two votes (percentage points)',labelpad=12)
    ax.legend(handles=[Line2D([0],[0],marker='o',color=INK,mfc='white',label='Signal agreed'),Line2D([0],[0],marker='o',color=INK,mfc=INK,label='Signal disagreed')],loc='lower center',bbox_to_anchor=(.52,1.01),ncol=2,frameon=False)
    fig.subplots_adjust(left=.25,bottom=.13,top=.88);save(fig,'e26-absolute-review-benefit')

    cats=['Factuality','Focus','Math','Precise IF'];fig,axs=plt.subplots(1,2,figsize=(11.6,4.3),gridspec_kw={'wspace':.55})
    for ax,metric,title in zip(axs,['risk','value'],['Excess independent error risk','Excess review benefit']):
        data=np.array([[100*r['categories'][m+'/rb2/'+c][metric]['mean'] for m in NAMES] for c in cats])
        scale=max(abs(data).max(),5);im=ax.imshow(data,cmap='RdBu_r',vmin=-scale,vmax=scale,aspect='auto')
        ax.set_xticks(range(3),list(NAMES.values()),fontsize=10);ax.set_yticks(range(4),[c+' (n='+str(r['categories']['qwen/rb2/'+c]['n'])+')' for c in cats]);ax.tick_params(length=0)
        for i,c in enumerate(cats):
            for j,m in enumerate(NAMES):
                d=r['categories'][m+'/rb2/'+c][metric];ci=d['ci95'];sig=ci is not None and(ci[0]>0 or ci[1]<0)
                ax.text(j,i,f'{data[i,j]:+.1f}'+(' *' if sig else ''),ha='center',va='center',color='white' if abs(data[i,j])>.62*scale else INK,fontweight='bold')
        ax.set_title(title,fontsize=12,pad=12);cb=fig.colorbar(im,ax=ax,fraction=.045,pad=.04);cb.set_label('Percentage points',fontsize=10)
    fig.subplots_adjust(left=.16,right=.95,bottom=.15,top=.85);save(fig,'e26-rb2-categories')

    keys=list(old);ys=list(range(len(keys)));fig,axs=plt.subplots(1,2,figsize=(12,6),sharey=True)
    labels=[f"{v['study']} · {NAMES[v['model']]} · {'PPE knowledge' if v['bench']=='ppe' else 'HelpSteer2'}" for v in old.values()]
    for ax,metric in zip(axs,['risk','value']):
        frame(ax,ys,labels)
        for y,key in zip(ys,keys):
            d=dict(old[key][metric]);d.pop('ci_adjusted');dot(ax,y,d,COLORS[old[key]['model']])
        ax.set_xlabel(('Excess error risk' if metric=='risk' else 'Excess review benefit')+' (percentage points)',labelpad=12)
    axs[1].tick_params(labelleft=False);fig.subplots_adjust(left=.32,bottom=.15,wspace=.15);save(fig,'e26-earlier-replay')

    overall=json.loads((HERE/'overall-review.json').read_text())
    fig,axs=plt.subplots(1,3,figsize=(11.8,4.3),sharey=True)
    for ax,b in zip(axs,BENCH):
        for j,m in enumerate(NAMES):
            d=overall['cells'][m+'/'+b];v=100*d['mean'];lo,hi=np.array(d['ci95'])*100
            ax.bar(j,v,color=COLORS[m],width=.58,zorder=2)
            ax.errorbar(j,v,yerr=[[v-lo],[hi-v]],color=INK,capsize=4,fmt='none',lw=1.4,zorder=3)
            ax.text(j,hi+.13,f'+{v:.1f}',ha='center',fontweight='bold',fontsize=11)
        ax.set_xticks(range(3),['Qwen 4B','Llama 3B','Nemotron\nNano'],fontsize=10)
        ax.axhline(0,color='#839597',lw=1);ax.grid(axis='y',color='#e4ebec',zorder=0);ax.set_title(BENCH[b],fontweight='bold',pad=12)
        ax.set_ylim(-1.7,6.7);ax.tick_params(length=0)
    axs[0].set_ylabel('Accuracy gain (percentage points)',labelpad=10)
    fig.subplots_adjust(left=.08,right=.98,bottom=.18,top=.85,wspace=.16);save(fig,'e26-overall-review')

FLOW='''<svg viewBox="0 0 1000 370" role="img" aria-label="Three independent rounds separate the signal from the baseline decision and the extra review votes. All roles are rotated over three seeds.">
<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="none" stroke="#64858c"/></marker></defs>
<g fill="none" stroke="#64858c" stroke-width="2" marker-end="url(#arrow)"><path d="M195 165H225V69H258"/><path d="M195 165H258"/><path d="M195 165H225V262H258"/><path d="M565 69H640V130H685"/><path d="M565 165H685"/><path d="M565 262H640V198H685"/></g>
<g fill="#f1f6f6" stroke="#a8bec2"><rect x="12" y="98" width="184" height="132" rx="12"/><rect x="265" y="16" width="308" height="82" rx="8"/><rect x="258" y="23" width="308" height="82" rx="8"/><rect x="265" y="118" width="308" height="82" rx="8"/><rect x="258" y="125" width="308" height="82" rx="8"/><rect x="265" y="220" width="308" height="82" rx="8"/><rect x="258" y="227" width="308" height="82" rx="8"/><rect x="685" y="85" width="300" height="156" rx="12" fill="#eef6f0"/></g>
<g font-family="system-ui,sans-serif" fill="#1b333d" font-size="16"><text x="28" y="130" font-weight="700">One fixed question</text><text x="28" y="158" font-size="14">Two candidate answers</text><text x="28" y="187" font-size="14">Same judge throughout</text><text x="28" y="211" font-size="12">Reference hidden from judge</text>
<text x="278" y="49" font-weight="700">① Signal round · 2 calls</text><text x="278" y="75">Compare A/B, then B/A</text><text x="278" y="95" font-size="13">Did the underlying winner change?</text>
<text x="278" y="151" font-weight="700">② Baseline round · 2 fresh calls</text><text x="278" y="177">A separate seed chooses a winner</text><text x="278" y="197" font-size="13">Score this decision against the reference</text>
<text x="278" y="253" font-weight="700">③ Review round · 2 fresh calls</text><text x="278" y="279">Add these votes to the baseline votes</text><text x="278" y="299" font-size="13">Score the combined four-vote decision</text>
<text x="705" y="116" font-weight="700">Compare two signal groups</text><text x="705" y="145">Disagreement versus agreement</text><text x="705" y="178">• Difference in baseline errors</text><text x="705" y="207">• Difference in review gains</text>
<text x="500" y="350" text-anchor="middle" fill="#52636b">Rotate the three roles in all six ways. Resample whole questions for uncertainty.</text></g></svg>'''

def pp(x):return '—' if x is None else f'{100*x:+.1f}'
def fmt(d,ci='ci95'):
    c=d[ci];return pp(d['mean'])+(' ['+pp(c[0])+', '+pp(c[1])+']' if c else ' [insufficient support]')
def img(name,caption):return f'<figure><a href="figures/{name}.svg"><img src="figures/{name}.svg" alt="{html.escape(caption)}"></a><figcaption>{caption}</figcaption></figure>'

def main():
    r=json.loads((HERE/'results.json').read_text());old=json.loads((HERE/'retrospective-results.json').read_text());a=json.loads((HERE/'audit.json').read_text());text=json.loads((HERE/'interpretation.json').read_text())
    figures(r,old)
    billing=json.loads((HERE/'billing.json').read_text()) if (HERE/'billing.json').exists() else {}
    npos=sum(v['risk']['ci95'][0]>0 for v in r['cells'].values());nadj=sum(v['risk_adjusted_positive'] for v in r['cells'].values())
    inter=sum(v['ci_adjusted'] is not None and(v['ci_adjusted'][0]>0 or v['ci_adjusted'][1]<0) for v in r['interactions'].values())
    body=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E26 · Disagreement, errors and review benefit</title><style>
    :root{{--ink:#1b333d;--muted:#52636b;--line:#d4dfe0;--accent:#185e64}}*{{box-sizing:border-box}}body{{margin:0;background:#f4f6f3;color:var(--ink);font:17px/1.55 system-ui,-apple-system,sans-serif}}main{{max-width:1120px;margin:auto;padding:24px 28px 70px}}header,section{{background:white;border:1px solid var(--line);border-radius:15px;padding:30px 36px;margin:20px 0}}header{{border-top:5px solid var(--accent);background:linear-gradient(120deg,#eef6f4,white)}}h1{{font:600 clamp(40px,5.8vw,68px)/1.05 Georgia,serif;letter-spacing:-.04em;margin:.2em 0 .4em}}h2{{font-size:29px;line-height:1.15;margin:.2em 0 .5em;letter-spacing:-.025em}}h3{{font-size:20px}}p{{margin:.55em 0}}a{{color:var(--accent);text-underline-offset:3px}}nav,.small,figcaption{{font-size:14px;color:var(--muted)}}.eyebrow{{font-size:12px;letter-spacing:.1em;color:var(--accent);font-weight:750}}.dek{{font-size:20px;max-width:860px}}.cards{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-top:22px}}.card{{background:white;border:1px solid var(--line);border-radius:10px;padding:17px}}.big{{font-size:30px;font-weight:750;display:block}}.take{{background:#edf5f2;border-left:4px solid var(--accent);padding:14px 18px;margin:18px 0 0}}.caution{{background:#fff6e8;border-left-color:#a96817}}.tags{{display:flex;gap:9px;flex-wrap:wrap;margin:13px 0}}.tag{{font-size:13px;border-radius:20px;padding:5px 10px;background:#dcebf9;color:#164b82;font-weight:650}}.tag.rb{{background:#e9e2f5;color:#61378a}}.tag.jb{{background:#f7ead5;color:#885012}}figure{{margin:22px 0 12px;border:1px solid var(--line);border-radius:9px;padding:12px}}figure img,figure svg{{display:block;width:100%;height:auto}}figcaption{{margin:10px 4px 3px}}summary{{cursor:pointer;font-weight:700;color:var(--accent);padding:12px 0}}details{{border-top:1px solid var(--line);margin-top:17px}}.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;line-height:1.4;margin:15px 0}}th,td{{padding:10px 9px;text-align:left;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}}th{{background:#f1f5f4;font-weight:650}}ul{{padding-left:23px}}li{{margin:7px 0}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f4;padding:16px;font-size:13px}}.links{{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:14px}}.model{{font-weight:700}}@media(max-width:700px){{main{{padding:12px}}header,section{{padding:20px 15px}}.cards{{grid-template-columns:1fr}}.card{{padding:12px}}.big{{font-size:24px}}figure{{padding:3px}}table{{min-width:650px}}.flow{{overflow-x:auto}}.flow svg{{min-width:780px}}}}@media print{{body{{background:white}}main{{max-width:none}}section,header{{border:0;padding:16px 0}}figure,.cards{{break-inside:avoid}}nav{{display:none}}}}
    </style></head><body><main><nav><a href="index.html">Research index</a> / <a href="e22-independent-review.html">E22 · Earlier confirmation</a> / E26</nav>
    <header><p class="eyebrow">E26 · NEW GENERALIZATION TEST · NOVEMBER 19–20, 2026</p><h1>Does disagreement tell us<br>when review will help?</h1><p class="dek">{text['headline']}</p>
    <div class="tags"><span class="tag">HelpSteer2 · 600 questions</span><span class="tag rb">RewardBench 2 · 517</span><span class="tag jb">JudgeBench · 175</span></div>
    <div class="cards"><div class="card"><span class="big">{nadj}/9</span><b>Error-risk contrasts confirmed</b><p class="small">Positive after correction across nine model × benchmark tests.</p></div><div class="card"><span class="big">{inter}/9</span><b>Differences in targeting signal confirmed</b><p class="small">Between-model contrasts in the extra review gain associated with disagreement.</p></div><div class="card"><span class="big">23,256</span><b>New judgments saved</b><p class="small">Three model families, three seeds, two response orders.</p></div></div><p class="take"><b>Main takeaway.</b> {text['takeaway']}</p></header>
    <section><p class="eyebrow">WHY THIS FOLLOW-UP?</p><h2>Separate a warning sign from a useful intervention</h2><p>E22 found more independent errors after disagreement for Qwen and Llama on HelpSteer2. Their review-benefit estimates differed. E26 keeps that measurement design and asks whether it transfers to a third model family and other tasks.</p><div class="cards"><div class="card"><b>① Earlier evidence</b><p>Two models, one fresh preference benchmark; shorter outputs.</p></div><div class="card"><b>② This test</b><p>Three families, three new samples; a common 4,096-token limit.</p></div><div class="card"><b>③ Decision</b><p>Use error risk and review benefit as separate quantities when allocating extra calls.</p></div></div>
    <figure class="flow">{FLOW}<figcaption><b>Six calls per question per model.</b> “Disagreement” is within one model across the two response orders. “Review” means two additional independent votes added to the baseline decision. The model sees neither earlier votes nor reference labels. No training or prompt evolution occurs.</figcaption></figure><p class="small">Judges: Qwen3.5-4B, Llama-3.2-3B-Instruct, and NVIDIA Nemotron-3-Nano-30B-A3B-BF16 (30B total / 3B active). All use BF16, temperature 0.7, thinking disabled, and fixed revisions.</p></section>
    <section><p class="eyebrow">PRIMARY RESULTS</p><h2>Where the two signals generalize</h2><p>{text['primary_intro']}</p>
    {img('e26-risk-and-review','Dots are percentage-point differences between disagreement and agreement groups. Thick lines: ordinary 95% intervals. Thin extensions: 99.44% intervals, giving a conservative 95% simultaneous interval family across nine comparisons. Zero means no difference. Each bootstrap resamples whole questions.')}
    <p class="take">{text['primary_take']}</p><details><summary>Exact effects, reference accuracies and parsing coverage</summary><div class="scroll"><table><thead><tr><th>Benchmark / model</th><th>Independent error-risk gap<br>points [95% CI]</th><th>Review-benefit gap<br>points [95% CI]</th><th>Baseline → four-vote accuracy</th><th>Unreadable votes / calls</th></tr></thead><tbody>'''
    for b,m in ORDER:
        c=r['cells'][m+'/'+b]
        body+=f'<tr><td>{BENCH[b]}<br><span class="model" style="color:{COLORS[m]}">{NAMES[m]}</span></td><td>{fmt(c["risk"])}</td><td>{fmt(c["value"])}</td><td>{100*c["base_accuracy"]:.1f}% → {100*c["review_accuracy"]:.1f}%</td><td>{c["missing_votes"]} / {c["calls"]}<br>{c["truncated_votes"]} hit token limit</td></tr>'
    body+='''</tbody></table></div><p class="small">Accuracy is agreement with the benchmark reference, averaged over independent rounds. Ties and entirely unreadable aggregates receive half credit; a sole readable vote counts. Missing signal rounds do not enter the disagreement/agree contrasts.</p></details></section>'''
    body+=f'''<section><p class="eyebrow">EXPLORATORY CLARIFICATION · REVIEW EVERY QUESTION</p><h2>Extra voting helps some judges more</h2><p>This is a different question: how much does each judge gain when <b>every question gets two extra votes</b>? It measures the value of more computation, without a disagreement-based selection rule.</p>
    {img('e26-overall-review','Overall accuracy gain from two votes to four, on the same question sets. Bars use the same model colors throughout; error bars are nominal paired 95% intervals. These between-model gain comparisons were added after seeing the primary results and are exploratory.')}
    <p class="take">{text['review_take']}</p><p class="small">Nano still scores below Qwen on RewardBench 2: 74.7% after review versus Qwen’s 82.3% two-vote baseline. The larger Nano gain is not a win over the strongest tested judge.</p>
    <details><summary>Review gains separately after signal agreement and disagreement</summary>{img('e26-absolute-review-benefit','Accuracy gained or lost by adding two votes to a separate two-vote decision. Filled dots: the signal round disagreed. Open dots: it agreed. Lines are ordinary 95% intervals. Both can be positive even if the disagreement-minus-agreement gap is negative.')}<p>A positive review-benefit gap means the disagreement group benefits <i>more</i>. Nano gains +4.78 points after disagreement and +4.93 after agreement on RewardBench 2, so disagreement gives little separation despite a positive overall review gain.</p></details>
    <details><summary>Primary matched tests: does the targeting signal differ between models?</summary><p class="small">Each contrast compares the two models’ disagreement-minus-agreement review-benefit gaps on identical questions. These tests evaluate model differences directly; one significant effect and one nonsignificant effect alone would not establish a difference.</p><div class="scroll"><table><thead><tr><th>Benchmark</th><th>Model contrast</th><th>Difference [95% CI], points</th><th>Adjusted interval</th></tr></thead><tbody>'''
    for key,c in r['interactions'].items():
        b,mods=key.split('/');aa,bb=mods.split('−');body+=f'<tr><td>{BENCH[b]}</td><td>{NAMES[aa]} − {NAMES[bb]}</td><td>{fmt(c)}</td><td>{fmt(c,"ci_adjusted")}</td></tr>'
    body+='''</tbody></table></div></details><details><summary>Why uncertainty need not predict the benefit of another vote</summary><p>Consider an illustration in which each vote independently has probability <i>p</i> of being correct, with no position bias. A two-vote majority with random ties has expected accuracy <i>p</i>. Four votes have expected accuracy 3<i>p</i>² − 2<i>p</i>³. Their gain is <i>p</i>(1−<i>p</i>)(2<i>p</i>−1).</p><div class="scroll"><table><thead><tr><th>Per-vote correctness</th><th>Two votes disagree</th><th>Gain from two to four votes</th></tr></thead><tbody><tr><td>55%</td><td>49.5%</td><td>+2.5 points</td></tr><tr><td>80%</td><td>32.0%</td><td>+9.6 points</td></tr><tr><td>99%</td><td>2.0%</td><td>+1.0 point</td></tr></tbody></table></div><p class="small">This is a simple binomial calculation, not a fitted explanation of our results. Real judge votes have item-dependent accuracy, shared errors and position effects. The example only shows why a warning signal cannot automatically be treated as a measure of review value.</p></details></section>'''
    body+=f'''<section><p class="eyebrow">EXPLORATORY TASK BREAKDOWN</p><h2>Does the pattern change within RewardBench 2?</h2><p>{text['category_take']}</p>{img('e26-rb2-categories','Cells show percentage-point gaps. An asterisk marks a nominal 95% interval excluding zero, without adjustment for these exploratory category comparisons. The two panels use separate color scales. Small subgroups have wider uncertainty.')}<details><summary>Earlier data replayed with the same independent-round analysis</summary><p>All six older model × benchmark cells have positive nominal error-risk intervals. These were already observed datasets, use a 1,024-token cap, and are separate from the prospective E26 results.</p>{img('e26-earlier-replay','Retrospective E21 and E22 evidence, with nominal 95% whole-question intervals. PPE is the multiple-choice knowledge subset. This replay reproduces E22 point estimates exactly.')}</details></section>
    <section><p class="eyebrow">WHAT WE CAN CLAIM</p><h2>{text['claim_title']}</h2><ul>'''
    body+=''.join('<li>'+v+'</li>' for v in text['claims'])
    body+=f'''</ul><p class="take caution"><b>Next research step.</b> {text['next_step']}</p>
    <details><summary>How this relates to published work</summary><p><a href="https://aclanthology.org/2026.aacl-long.207/">Kumar et al., AACL-IJCNLP 2026</a> already audit reproducibility, order sensitivity and correctness. <a href="https://proceedings.mlr.press/v300/saha26a.html">Saha et al., AISTATS 2026</a> allocate judge calls using score variance to reduce score-estimation error. <a href="https://proceedings.iclr.cc/paper_files/paper/2025/file/ff414825df833edb8b1839e3d5d495e9-Paper-Conference.pdf">Damani et al., ICLR 2025</a> learn the marginal benefit of added computation for generation. Our narrower test separates an independent disagreement signal from subsequent reference accuracy and the marginal accuracy gain from extra judging. It does not establish novelty of disagreement-based uncertainty or superiority over those papers’ allocation algorithms.</p></details></section>
    <section><p class="eyebrow">DESIGN, SOURCES & REPRODUCTION</p><h2>All new questions were reserved for evaluation</h2><p>No training/validation split is needed here because no model, rubric, or selection rule is fitted. New questions and normalized answer texts were screened against the earlier cross-benchmark source tables and E21/E22; near-duplicate questions were also excluded. This does not establish absence from model pretraining.</p>
    <details><summary>Benchmarks and scope of generalization</summary><ul><li><b>HelpSteer2-Preference:</b> directional human preferences; 600 new questions. <a href="https://huggingface.co/datasets/nvidia/HelpSteer2/tree/990b2711a36180dd19d9c94b8627844866f8982a/preference">Pinned official source</a>.</li><li><b>RewardBench 2:</b> four categories, one chosen response versus one hash-selected rejected response per question. <u>This derived pairwise task is not the official multi-response aggregate.</u> <a href="https://huggingface.co/datasets/allenai/reward-bench-2/tree/7ff08853b0d5686e79b13fda8677024f566a104a">Pinned official source</a>.</li><li><b>JudgeBench:</b> 175 eligible previously unused questions from the Claude-response split: 110 knowledge, 26 code, 23 math and 16 reasoning. <a href="https://huggingface.co/datasets/ScalerLab/JudgeBench/tree/57dd5e0b9817d07f05ec8f45a91b2ce1e310e308">Pinned official source</a>.</li><li><b>Generalization:</b> three fixed model versions, three sampling seeds, a common prompt, and selected question populations. Bootstrap intervals capture question variation conditional on those draws. Category analyses are exploratory. A nonsignificant review effect is not proof of no useful effect.</li></ul></details>
    <details><summary>Statistical checks and parser sensitivity</summary><p>20,000 whole-question bootstrap resamples; paired across models. The nine risk tests, nine review tests and nine pairwise model tests form separate correction families. Individual 95% intervals are descriptive; simultaneous intervals use Bonferroni within each family. Equivalence within ±2 percentage points requires the full 90% interval inside those bounds.</p><p>{text['sensitivity']}</p><p>The observed risk association is not a causal effect of disagreement. Review gains compare the same baseline votes with and without two extra independent votes. This design also pays for a separate diagnostic round; it does not establish a cost-saving deployed policy.</p></details>
    <details><summary>Exact prompt used for every new judgment</summary><pre>'''
    import sys
    sys.path.insert(0,str(HERE.parent/'cross_benchmark'))
    from run_xb_judges import PAIR_JUDGE
    body+=html.escape(PAIR_JUDGE)+'''</pre><p class="small">The three placeholders contain the real question and the two responses. Their order is reversed in the second call. Labels and earlier verdicts are absent.</p></details>'''
    if billing:body+=f'<p><b>Conservative compute estimate: ${billing["new_usd"]:.2f} new; ${billing["total_usd"]:.2f} cumulative of $20.</b> Includes a $0.25 buffer. The provider invoice can differ.</p>'
    links={'Frozen protocol':'PROTOCOL.md','Reproduction guide':'README.md','Primary results':'results.json','Overall review gains (exploratory)':'overall-review.json','Sampling audit':'audit.json','Cost ledger':'billing.json','Per-question parsed votes':'item-results.json.gz','Analysis decisions':'ANALYSIS_NOTES.md','Source/output audit':'output-audit.json','Human-reference sensitivity':'human-reference-sensitivity.json'}
    body+='<div class="links">'+''.join(f'<a href="../experiments/e26_disagreement_generalization/{path}">{name}</a>' for name,path in links.items())+'</div></section></main></body></html>'
    if (HERE/'notion.json').exists():
        url=json.loads((HERE/'notion.json').read_text())['url']
        body=body.replace(' / E26</nav>',' / <a href="'+html.escape(url,quote=True)+'">Notion record</a> / E26</nav>')
    (OUT/'e26-disagreement-generalization.html').write_text(body)
    # Self-contained copy for the Notion record. Local navigation/data links stay in the local report.
    portable=re.sub(r'<nav>.*?</nav>','<nav>E26 · AC297r ideas · Completed research report</nav>',body)
    portable=re.sub(r'<div class="links">.*?</div>','<p class="small">Reproduction code, frozen protocol and raw outputs are saved in the project repository under experiments/e26_disagreement_generalization.</p>',portable)
    def inline(match):
        svg=(OUT/match.group(1)).read_text();return svg[svg.index('<svg'):]
    portable=re.sub(r'<a href="(figures/e26-[^"]+\.svg)"><img[^>]+></a>',inline,portable)
    portable=re.sub(r'<a href="e22-independent-review.html">(.*?)</a>',r'\1',portable)
    assert 'src="figures/' not in portable and 'href="../experiments/' not in portable
    (HERE/'e26-report-portable.html').write_text(portable)
    print('Wrote',OUT/'e26-disagreement-generalization.html')
if __name__=='__main__':main()
