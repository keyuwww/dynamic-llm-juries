"""E28 visual report from the complete, frozen twenty-hypothesis screen."""
import html,json,os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e28-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
HERE=Path(__file__).resolve().parent;REPORTS=HERE.parents[1]/'reports';FIG=REPORTS/'figures'
NAMES={'qwen':'Qwen 4B','llama':'Llama 3B','nano':'Nemotron Nano','jury':'Cross-model'}
COLORS={'qwen':'#2563b5','llama':'#c26012','nano':'#843da3','jury':'#52636c'}
BENCH={'helpsteer':'HelpSteer2','rb2':'RewardBench 2','judgebench':'JudgeBench','ppe':'PPE knowledge'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.labelcolor':'#1b333d','text.color':'#1b333d','xtick.color':'#536872','ytick.color':'#1b333d','svg.fonttype':'none','savefig.facecolor':'white'})

def save(fig,name):
    for ext in ['svg','png']:fig.savefig(FIG/(name+'.'+ext),bbox_inches='tight',dpi=160)
    plt.close(fig)

def num(x):return '—' if x is None else f'{x:+.3f}'
def prob(x):return '—' if x is None else f'{x:.4f}'
def image(name,caption):return f'<figure><a href="figures/{name}.svg"><img src="figures/{name}.svg" alt="{html.escape(caption)}"></a><figcaption>{caption}</figcaption></figure>'

def figures(r):
    primary=r['studies'][0]['primary'];by={(x['hypothesis'],x['model']):x for x in primary}
    cmap=LinearSegmentedColormap.from_list('correlation',['#ca697e','#faf9f5','#498a8e']);cmap.set_bad('#e7ebed')
    short=['Question numerals → order flips','Question negation → voting gain','Question lists → verdict only','Question capitals → first position','Question backticks → format error','Answer similarity → certainty','Answer length gap → output length','Answer list gap → order flips','Answer URLs → model disagreement','Question echo gap → jury gain','Hedging → future accuracy','Certainty → future accuracy','Balanced mentions → future accuracy','Contrast words → future voting gain','Copied words → future accuracy','Explanation similarity → future flips','New numbers → future accuracy','Explanation length gap → future accuracy','Human support → order flips','Meaningless ID → voting gain']
    arr=np.full((20,4),np.nan)
    for i in range(20):
        for j,m in enumerate(NAMES):
            x=by.get((f'H{i+1:02d}',m));arr[i,j]=x['r'] if x and x['r'] is not None else np.nan
    fig,ax=plt.subplots(figsize=(11.8,10.2))
    im=ax.imshow(arr,cmap=cmap,vmin=-.25,vmax=.25,aspect='auto')
    for i in range(20):
        for j,m in enumerate(NAMES):
            x=by.get((f'H{i+1:02d}',m));text='—' if not x else 'sparse' if x['r'] is None else f"{x['r']:+.2f}"+(' ★' if x['holm']<.05 else '')
            ax.text(j,i,text,ha='center',va='center',fontsize=10,fontweight='bold' if x and x['holm']<.05 else 'normal')
    ax.set_yticks(range(20),[f'H{i+1:02d}  {s}' for i,s in enumerate(short)],fontsize=10)
    ax.set_xticks(range(4),list(NAMES.values()));ax.xaxis.tick_top();ax.tick_params(length=0,pad=10)
    ax.set_yticks(np.arange(-.5,20,1),minor=True);ax.grid(which='minor',axis='y',color='white',lw=2)
    for y in [4.5,9.5,14.5]:ax.axhline(y,color='white',lw=7)
    cb=fig.colorbar(im,ax=ax,orientation='horizontal',fraction=.035,pad=.03,shrink=.8)
    cb.set_label('Adjusted rank correlation ρ · negative ← 0 → positive')
    fig.tight_layout();save(fig,'e28-all-correlations')

    fig,axs=plt.subplots(1,2,figsize=(11.5,3.8))
    for ax,h,m,title in [(axs[0],'H16','qwen','Similar explanations → fewer later flips'),(axs[1],'H07','nano','Unequal answer lengths → shorter judgments')]:
        rr=[next((x for x in s['primary'] if x['hypothesis']==h and x['model']==m),None) for s in r['studies']]
        rr=[x for x in rr if x and x['r'] is not None]
        for y,x in enumerate(rr):
            lo,hi=x['ci95'];ax.plot([lo,hi],[y,y],color=COLORS[m],lw=3)
            ax.scatter(x['r'],y,s=65,color=COLORS[m]);ax.text(.02,y,f"{x['r']:+.3f}",va='center',fontweight='bold',fontsize=11)
        ax.set_yticks(range(len(rr)),[f"{x['study']} · n={x['n']:,}" for x in rr]);ax.invert_yaxis();ax.set_ylim(len(rr)-.5,-.5)
        ax.axvline(0,color='#9dadb2',ls='--');ax.set_xlim(-.32,.12);ax.set_xticks([-.3,-.2,-.1,0]);ax.grid(axis='x',color='#e7edef');ax.tick_params(length=0)
        ax.set_xlabel('Adjusted rank correlation ρ');ax.set_title(NAMES[m]+'\n'+title,fontsize=12,fontweight='bold',color=COLORS[m],pad=15)
    fig.tight_layout();save(fig,'e28-transport')

    fig,axs=plt.subplots(1,2,figsize=(11.5,3.7))
    for ax,h,m in [(axs[0],'H16','qwen'),(axs[1],'H07','nano')]:
        rows=[x for x in r['studies'][0]['sensitivities'] if x['hypothesis']==h and x['model']==m and x['variant']=='benchmark']
        vals=[x['r'] for x in rows];labels=[BENCH[x['benchmark']] for x in rows]
        ax.barh(range(len(rows)),vals,color=COLORS[m],height=.55);ax.set_yticks(range(len(rows)),labels);ax.invert_yaxis()
        for y,v in enumerate(vals):ax.text(.012,y,num(v),va='center',fontsize=11)
        ax.axvline(0,color='#98acb3',lw=1);ax.set_xlim(-.32,.10);ax.set_xticks([-.3,-.2,-.1,0]);ax.grid(axis='x',color='#e7edef');ax.set_axisbelow(True);ax.tick_params(length=0)
        ax.set_xlabel('Adjusted rank correlation ρ');ax.set_title(h+' · '+NAMES[m],fontweight='bold',color=COLORS[m])
    fig.tight_layout();save(fig,'e28-benchmark-breakdown')

TAKE=[
 'No strict support. Nano’s weak secondary association is negative, opposite to the prediction.',
 'Negation does not reliably identify questions where extra votes help less.',
 'Only a weak Nano signal under the looser discovery threshold. Qwen’s outcome is constant here.',
 'No reliable capital-letter / first-position association after the planned controls.',
 'Too few questions contain backticks for the fixed minimum-support rule. This is untested, not disproved.',
 'No strict support. The small positive Qwen association misses both correction thresholds.',
 'Supported for Nano in the primary data. The relationship is small and weaker in older data.',
 'Uneven bullet formatting does not reliably predict later preference instability.',
 'Candidate URLs do not reliably predict agreement between the model families.',
 'Uneven question-word reuse does not reliably predict when a diverse jury helps or harms.',
 'Hedging is not a reliable positive signal of accuracy on independent saved runs.',
 'Certainty words do not reliably predict worse later accuracy under these controls.',
 'No primary support. Older E21 Qwen data show the opposite sign; it does not recur in E26.',
 'Contrast words do not reliably identify questions that extra votes cannot repair.',
 'Copying answer phrases does not reliably predict poorer accuracy on independent runs.',
 'Opposite result for Qwen: similar explanations predict fewer later flips. Recurs in both older samples.',
 'No reliable benefit from new numbers. Llama has too few nonzero examples to assess this.',
 'Different explanation lengths across answer orders do not reliably predict better future accuracy.',
 'Human agreement does not reliably predict more order flips; all three primary estimates are negative.',
 'The meaningless ID signal is inconclusive for every model, as hoped. This is one sanity check, not proof of validity.'
]

def main():
    r=json.loads((HERE/'results.json').read_text());figures(r);primary=r['studies'][0]['primary']
    css='''*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f3f5f4;color:#1b333d;font:16px/1.55 system-ui,-apple-system,sans-serif}main{max-width:1180px;margin:auto;padding:22px 28px 60px}header,section{background:white;border:1px solid #d5dfe0;border-radius:15px;padding:28px 32px;margin:20px 0}header{border-top:6px solid #843da3;background:linear-gradient(125deg,#f1ebf8,#fff)}h1{font:600 clamp(34px,5vw,57px)/1.08 Georgia,serif;letter-spacing:-.035em;margin:.3em 0}h2{font-size:27px;line-height:1.2;margin:0 0 13px}h3{font-size:19px;line-height:1.3;margin:8px 0}p{margin:9px 0}a{color:#245979;text-underline-offset:3px}.eyebrow{font-size:12px;letter-spacing:.12em;font-weight:800;color:#70468b}.dek{font-size:21px;max-width:900px}.small,figcaption{font-size:13px;color:#536872}.tags,.chips{display:flex;gap:7px;flex-wrap:wrap;margin:12px 0}.tag,.chip{font-size:12px;font-weight:700;border-radius:15px;padding:4px 9px;background:#dcebf9;color:#164b82}.rb{background:#ece1f6;color:#643d81}.jb{background:#f7ead5;color:#885012}.ppe{background:#deefea;color:#276652}.stats{display:flex;gap:28px;flex-wrap:wrap;margin-top:20px}.stat b{display:block;font-size:28px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.card{border:1px solid #d4dfe0;border-radius:10px;padding:17px;display:flex;flex-direction:column;min-width:0}.card:last-child:nth-child(odd){grid-column:1/-1}.take{background:#edf3f6;border-left:4px solid #567e91;padding:11px 14px;font-size:14px;margin-top:auto}.badge{font-size:12px;font-weight:800;color:#536872}.leadblue{border-top:5px solid #2563b5}.leadpurple{border-top:5px solid #843da3}.caution{background:#fff5e7;border-color:#b8751a}.flow{display:grid;grid-template-columns:1fr 26px 1fr 26px 1fr;gap:7px;align-items:center;margin:20px 0}.step{border:1px solid #cbd8db;border-radius:10px;padding:15px;background:#f4f7f8}.step b{display:block}.step span{font-size:14px;color:#536872}.arrow{text-align:center;font-size:25px;color:#84959c}figure{margin:22px 0 12px;border:1px solid #d7e0e1;padding:14px;border-radius:10px}figure img{width:100%;height:auto;display:block}figcaption{margin-top:10px}details{border-top:1px solid #d4dfe0;margin-top:14px;padding-top:5px}summary{font-weight:700;cursor:pointer;padding:8px 0;color:#365e71}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:8px 9px;border-bottom:1px solid #dae2e4}th{background:#f0f4f5}.scroll{overflow:auto}li{margin:6px 0}ul,ol{padding-left:22px}.code{font-family:monospace;font-size:12px;overflow-wrap:anywhere}nav{display:flex;gap:16px;flex-wrap:wrap;font-size:14px;margin-top:20px}@media(max-width:650px){main{padding:10px 12px 35px}header,section{padding:21px 17px}.grid{grid-template-columns:1fr}.flow{grid-template-columns:1fr}.arrow{transform:rotate(90deg)}figure{padding:5px}.dek{font-size:18px}.stats{gap:16px}.stat b{font-size:24px}h2{font-size:23px}}@media print{body{background:white}header,section{break-inside:avoid;border:0}details{display:block}main{padding:0;max-width:none}}'''
    body=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>E28 · Twenty unexpected correlations</title><style>{css}</style></head><body><main>
    <header><div class="eyebrow">E28 · EXPLORATORY RESULTS · 20 NOVEMBER 2026</div><h1>Twenty odd hypotheses.<br>Two signals. No accuracy fix yet.</h1><p class="dek">Most speculative correlations failed. <b>Qwen’s explanation similarity predicts stability</b>, and <b>Nano explains less when candidate lengths differ</b>. Neither establishes a way to improve judging accuracy.</p>
    <div class="tags"><span class="tag">HelpSteer2</span><span class="tag rb">RewardBench 2 · derived pairs</span><span class="tag jb">JudgeBench</span><span class="tag ppe">PPE · historical check</span></div>
    <div class="stats"><div class="stat"><b>20</b>fixed hypotheses</div><div class="stat"><b>3,498</b>distinct questions</div><div class="stat"><b>55,764</b>saved judgments</div><div class="stat"><b>$0</b>new inference</div></div>
    <nav><a href="#findings">Two findings</a><a href="#all">All 20</a><a href="#method">How tested</a><a href="#evidence">Full evidence</a><a href="index.html">Report index</a></nav></header>
    <section id="findings"><div class="eyebrow">WHAT SURVIVED THE SCREEN</div><h2>One supported prediction; one reversal</h2><div class="grid">
    <article class="card leadblue"><div class="badge">↩️ H16 · OPPOSITE TO OUR PREDICTION</div><h3>Similar explanations → fewer future flips</h3><p><b>Qwen: ρ = −0.211</b><br><span class="small">95% interval [−0.268, −0.158]; Holm p = 0.0056.</span></p><p>We predicted that similar wording might conceal contradictory choices. Instead, Qwen’s wording similarity across A/B and B/A predicts more stable verdicts in <u>different saved runs</u>.</p><div class="take"><b>Best recurring signal.</b> Older E21 and E22 estimates are −0.131 and −0.205 and survive their own corrections. Stable does not necessarily mean correct.</div></article>
    <article class="card leadpurple"><div class="badge">✅ H07 · SUPPORTED IN THE PRIMARY DATA</div><h3>Unequal answer lengths → shorter judgments</h3><p><b>Nano: ρ = −0.118</b><br><span class="small">95% interval [−0.173, −0.065]; Holm p = 0.0056.</span></p><p>When one candidate is much longer than the other, Nano tends to produce fewer tokens, even after adjusting for total answer length, question length and category.</p><div class="take"><b>Small effect; weaker transport.</b> Older E21 estimate: −0.088, nominal p = 0.0036 but corrected p = 0.187. This could reflect task difficulty or a length shortcut.</div></article></div>
    {image('e28-transport','Dots: adjusted rank correlations. Lines: nominal question-bootstrap 95% intervals. E26 is the primary screen; E21 and E22 are older, disjoint question samples with a lower output cap. These are retrospective transport checks, not fresh confirmation. Nano was not run in E22.')}
    <div class="take caution"><b>Two of 56 planned model-specific tests survive Holm correction.</b> Five tests cannot support an estimate because a feature is sparse or an outcome is constant; they remain in the correction denominator. The weaker BH discovery screen flags five cells, but only the two above meet the stricter rule.</div>
    </section>
    <section><h2>The strongest relationship is not equally large everywhere</h2>
    {image('e28-benchmark-breakdown','E26 benchmark-specific point estimates, adjusted within benchmark. Qwen’s explanation-similarity association is strongest on HelpSteer2 and weaker on JudgeBench. Nano’s length association has the same sign on all three. No per-benchmark significance claim is made from these descriptive bars.')}
    <details><summary>Checks that reduce—but do not remove—alternative explanations</summary><ul><li><b>Readable, normally stopped outputs only:</b> Qwen H16 = −0.224; Nano H07 = −0.120.</li><li><b>Change which seed supplies the explanation signal:</b> Qwen H16 = −0.153 and −0.209, versus −0.211 initially.</li><li><b>Remove one benchmark at a time:</b> both relationships keep the same sign.</li><li><b>Meaningless-ID negative control:</b> no corrected relationship in any study/model.</li><li><b>Remaining limits:</b> shared question difficulty, lexical proxies, caps, and reuse of previously inspected experiments. Controls cannot establish causality.</li></ul></details></section>
    <section id="all"><div class="eyebrow">COMPLETE SCREEN · NOTHING DROPPED</div><h2>All 20 correlations at a glance</h2><p>Positive numbers mean X and Y rise together; negative numbers mean they move in opposite directions. <b>These are correlations, not percentage-point accuracy gains.</b></p>
    {image('e28-all-correlations','Each row is a fixed hypothesis; columns separate judges. ★ = Holm-adjusted p < 0.05 across all 56 primary tests. “Sparse” includes insufficient feature support or a constant outcome. Gray dashes mean the hypothesis is not defined for that column. Colors encode correlation sign, not model identity.')}
    <p class="small">✅ strict support in the predicted direction · ↩️ strict result in the opposite direction · ❌ no clear support · ⏸️ insufficient data · 🧪 negative control. “No clear support” does not prove an effect is zero.</p></section>'''
    group_titles=['1 · Strange question features','2 · Candidate-answer features','3 · What explanations say','4 · Explanation structure and controls']
    for group in range(4):
        body+=f'<section><h2>{group_titles[group]}</h2><div class="grid">'
        for i in range(group*5,group*5+5):
            spec=r['specifications'][i];h,xk,yk,expected,title=spec;rows=[x for x in primary if x['hypothesis']==h]
            emoji='✅' if h=='H07' else '↩️' if h=='H16' else '⏸️' if h=='H05' else '🧪' if h=='H20' else '❌'
            chips=''.join(f'<span class="chip" style="color:{COLORS[x["model"]]};background:#f0f3f4">{NAMES[x["model"]]} {num(x["r"])}'+(' ★' if x['holm']<.05 else '')+'</span>' for x in rows)
            expected_text='no association' if expected==0 else 'positive association' if expected>0 else 'negative association'
            history=[]
            for s in r['studies'][1:]:
                rr=[x for x in s['primary'] if x['hypothesis']==h]
                history.append(s['study']+': '+('; '.join(NAMES[x['model']]+' '+num(x['r'])+(' ★' if x['holm']<.05 else '') for x in rr) or 'models not available'))
            body+=f'''<article class="card" id="{h}"><div class="badge">{emoji} {h} · predicted {expected_text}</div><h3>{html.escape(title)}</h3><div class="chips">{chips}</div><div class="take">{TAKE[i]}</div><details><summary>Definition + historical checks</summary><p class="small">X: <span class="code">{xk}</span><br>Y: <span class="code">{yk}</span>. Exact units and lexicons are in the <a href="../experiments/e28_unexpected_correlations/PROTOCOL.md">protocol</a> and <a href="../experiments/e28_unexpected_correlations/features.py">feature definitions</a>.</p><p class="small">{html.escape(history[0])}<br>{html.escape(history[1])}</p><p class="small">Historical stars use a separate within-study correction; they do not upgrade a failed primary prediction to confirmation.</p></details></article>'''
        body+='</div></section>'
    body+='''<section id="method"><div class="eyebrow">HOW THE TEST WORKS</div><h2>Measure a signal; test it on separate saved runs</h2><div class="flow"><div class="step"><b>① Define 20 ideas</b><span>Freeze feature, outcome and direction. Keep every failure and reversal.</span></div><div class="arrow">→</div><div class="step"><b>② Read cached outputs</b><span>For explanation hypotheses, seed 1 supplies the signal. Seeds 2 and 3 supply outcomes.</span></div><div class="arrow">→</div><div class="step"><b>③ Check robustness</b><span>Adjust length/category, correct 56 tests, then inspect older question samples.</span></div></div>
    <p><b>Example, H16:</b> compare the content words in Qwen’s seed-1 explanations for A/B versus B/A. Separately measure how often its seed-2 and seed-3 verdicts switch the preferred underlying answer after the swap. Ask whether those two quantities are correlated across questions.</p>
    <div class="scroll"><table><thead><tr><th>Saved study</th><th>Questions</th><th>Models</th><th>Output cap</th><th>Role</th></tr></thead><tbody><tr><td>E26</td><td>600 HelpSteer2 + 517 RewardBench 2 + 175 JudgeBench</td><td>All three</td><td>4,096 tokens</td><td>Primary screen</td></tr><tr><td>E21</td><td>512 HelpSteer2 + 494 PPE knowledge</td><td>All three</td><td>1,024 tokens</td><td>Historical transport</td></tr><tr><td>E22</td><td>1,200 HelpSteer2</td><td>Qwen + Llama</td><td>1,024 tokens</td><td>Historical transport</td></tr></tbody></table></div>
    <p class="small">Models: Qwen3.5-4B, Llama-3.2-3B-Instruct, Nemotron-3-Nano-30B-A3B. Temperature 0.7; thinking disabled in the source runs. Six saved judgments per model/question: three seeds × two answer orders. RewardBench 2 uses derived binary pairs, not its official multi-candidate metric.</p>
    <details><summary>Statistical details and limits</summary><ul><li><b>One observation per question/model:</b> six outputs are not treated as six independent questions. Exact and whitespace/case-normalized question hashes have no cross-study overlap.</li><li><b>Partial Spearman:</b> rank X and Y, remove benchmark/category and length effects, correlate the residuals. Controls include question length, combined answer length, length asymmetry and randomized winner side. H07 omits asymmetry because it is X. Explanation tests also adjust signal length, readability and normal termination.</li><li><b>Uncertainty:</b> 10,000 whole-question bootstrap samples per group, stratified by benchmark; nuisance coefficients refitted each time. Ranks remain fixed. Intervals are approximate and nominal; two-sided centered-bootstrap p-values receive Holm correction across 56 planned primary tests. Historical families have 56 and 36 tests.</li><li><b>Missing verdicts:</b> abstain from voting. Tied or empty aggregate decisions receive 0.5 credit. Flip rates use readable paired votes. Format-failure analysis excludes truncated calls.</li><li><b>Exploratory scope:</b> earlier aggregates were already seen. The twenty definitions were fixed before calculating these correlations, but this is not fresh preregistration. Speculative ideas were chosen deliberately, not randomly drawn from a statistical population.</li></ul></details></section>
    <section><div class="eyebrow">RESEARCH IMPLICATION</div><h2>Keep one diagnostic lead; do not claim a new judge method</h2><p><b>H16 is the most repeatable lead, but it predicts stability—not accuracy or the value of review.</b> Before spending inference budget, test whether explanation similarity adds information beyond the simpler signal already available: whether the first two verdicts agree. That incremental comparison has <u>not</u> been run in E28.</p><p><b>H07 is a secondary mechanism question:</b> is Nano taking a length shortcut, or are unequal-length pairs easier to distinguish? Changing candidate length while preserving content would be needed to separate those explanations.</p>
    <div class="take caution"><b>No strong contradiction of prior research established.</b> The attempted “hedging helps” and “confidence hurts” hypotheses did not survive. Reversing our own speculative prediction is not the same as overturning a published result.</div>
    <details><summary>Verified prior work and the novelty boundary</summary><div class="scroll"><table><thead><tr><th>Published study</th><th>What it establishes</th><th>What E28 adds or does not establish</th></tr></thead><tbody>
    <tr><td><a href="https://www.nature.com/articles/s41598-026-55000-2">Lexical hints of accuracy in LLM reasoning chains</a><br>Scientific Reports, 2026</td><td>Lexical uncertainty cues can indicate errors in reasoning-model outputs; usefulness of length depends on task.</td><td>Our fixed judge-explanation lexicons show little independent-run accuracy signal. Different models, tasks and lexical definitions prevent a direct contradiction claim.</td></tr>
    <tr><td><a href="https://aclanthology.org/2024.emnlp-main.443/">Can Large Language Models Faithfully Express Their Intrinsic Uncertainty in Words?</a><br>EMNLP 2024</td><td>Verbal decisiveness can poorly reflect a model’s underlying uncertainty.</td><td>Our hedging/certainty nulls are compatible with this concern; they are not novel by themselves.</td></tr>
    <tr><td><a href="https://aclanthology.org/2024.acl-long.511/">Large Language Models are not Fair Evaluators / FairEval</a><br>ACL 2024</td><td>Candidate order can change judgments; calibration can reduce position bias.</td><td>H16 examines whether explanation wording predicts later order sensitivity. It does not demonstrate a new mitigation or improved accuracy.</td></tr></tbody></table></div></details></section>
    <section id="evidence"><h2>Complete results and reproducibility</h2><p class="small">All planned cells appear below. ★ marks each study’s Holm threshold; historical discoveries remain secondary. Intervals are nominal 95%. A blank estimate means insufficient support, not a zero correlation.</p>'''
    for s in r['studies']:
        body+=f'<details><summary>{s["study"]} · {len(s["primary"])} planned tests</summary><div class="scroll"><table><thead><tr><th>ID / model</th><th>n</th><th>Adjusted ρ [95% interval]</th><th>Raw ρ</th><th>p</th><th>Holm p</th><th>BH q</th></tr></thead><tbody>'
        for x in s['primary']:
            estimate=f"{num(x['r'])} [{num(x['ci95'][0])}, {num(x['ci95'][1])}]" if x['r'] is not None else x['reason']
            body+=f"<tr><td>{x['hypothesis']} · {NAMES[x['model']]}{' ★' if x['holm']<.05 else ''}</td><td>{x['n']}</td><td>{estimate}</td><td>{num(x.get('raw_r'))}</td><td>{prob(x.get('p'))}</td><td>{prob(x.get('holm'))}</td><td>{prob(x.get('bh_q'))}</td></tr>"
        body+='</tbody></table></div></details>'
    body+='''<p><a href="../experiments/e28_unexpected_correlations/PROTOCOL.md">Twenty fixed definitions</a> · <a href="../experiments/e28_unexpected_correlations/README.md">Reproduce + chronology</a> · <a href="../experiments/e28_unexpected_correlations/results.json">All results + sensitivity checks</a> · <a href="../experiments/e28_unexpected_correlations/verification.json">Verification</a> · <a href="../experiments/e28_unexpected_correlations/source-audit.json">Source hashes</a></p><p class="small">Checks: scalar vote outcomes versus cached features on 136 question/model cases; 131 independent projection-based correlation checks; weighted bootstrap regression versus literal duplicated-question regression; no cross-study question overlap. Full cached completions remain local.</p><p><a href="e27-surprising-patterns.html">← E27: earlier surprising-pattern screen</a> · <a href="index.html">All reports</a></p></section></main></body></html>'''
    target=REPORTS/'e28-unexpected-correlations.html';target.write_text(body)
    print(str(target))

if __name__=='__main__':main()
