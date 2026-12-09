"""Render the E21–E22 paper brief with a separate panel for each statistical endpoint."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e21-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'e21_review_allocation'
REPORTS=HERE.parents[1]/'reports'
MODELS={'qwen':'Qwen 3.5 4B','llama':'Llama 3.2 3B'}
def read(path):return json.loads(path.read_text())
def pts(x):return f'{x*100:+.2f}' if abs(x)>.00005 else '0.00'
def pct(x):return f'{x*100:.1f}%'
def bounds(x):return f'[{pts(x[0])}, {pts(x[1])}]'
def table(titles,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{v}</th>' for v in titles)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def link(file,label):return f'<a href="../experiments/e22_review_confirmation/{file}">{label}</a>'
def fig(data):
    plt.rcParams.update({'svg.fonttype':'none','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False})
    f,axes=plt.subplots(1,2,figsize=(10,2.8),layout='constrained')
    for ax,col,color,title in zip(axes,['risk','value'],['#b75321','#156d82'],['Error on a fresh decision','Accuracy gained by reviewing it']):
        for y,m in enumerate(MODELS):
            r=data[m]['all'][col];lo,hi=np.array(r['ci90'])*100
            ax.plot([lo,hi],[y,y],c=color,lw=3,solid_capstyle='round')
            ax.scatter(r['mean']*100,y,color=color,s=58,zorder=3)
        if col=='risk':
            ax.axvline(2,c='#626c71',ls='--',lw=1)
            ax.set_xlim(left=min(0,ax.get_xlim()[0]))
        else:
            ax.axvspan(-2,2,color='#d9edeb');ax.axvline(0,c='#626c71',ls=':',lw=1)
            extent=max(3,abs(ax.get_xlim()[0]),abs(ax.get_xlim()[1]))
            ax.set_xlim(-extent,extent)
        ax.set_yticks([0,1],list(MODELS.values()) if col=='risk' else ['', ''])
        ax.set_ylim(1.5,-.6);ax.tick_params(axis='y',length=0)
        ax.set_title(title,loc='left',fontweight='bold');ax.set_xlabel('Earlier split minus agreement (pp)')
        ax.grid(axis='x',alpha=.15)
    f.savefig(REPORTS/'figures/e22-independent-confirmation.svg',bbox_inches='tight',metadata={'Date':None});plt.close(f)

def main():
    d=read(HERE/'results.json');p=read(PREV/'results.json');n=read(PREV/'nano-results.json')
    budget=read(PREV/'billing.json');prov=read(PREV/'provenance.json')
    fig(d)
    joint=all(r['all']['risk_pass'] and r['all']['equivalence_pass'] for r in d.values())
    risk_both=all(r['all']['risk_pass'] for r in d.values())
    risk_message='Both judges cleared the predeclared risk threshold.' if risk_both else 'The predeclared risk threshold did not hold for both judges.'
    if joint:
        title='Disagreement predicted future errors. Another review added little extra value on those questions.'
        test_message='Both judges also passed the equivalence test. A prior split changed the average benefit of reviewing a fresh decision by less than two percentage points in either direction.'
    else:
        title='Which judge errors are worth a second look?'
        passed=[MODELS[m] for m in d if d[m]['all']['equivalence_pass']]
        test_message=('The review-value equivalence test passed for '+', '.join(passed)+'.') if passed else 'Neither judge passed the review-value equivalence test.'
        test_message+=' The joint confirmation criterion was unmet.'
    css='''*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#faf9f5;color:#233847;font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:1010px;margin:auto;padding:42px clamp(18px,4vw,48px) 64px}h1,h2{font-family:Georgia,serif;line-height:1.12}h1{font-size:clamp(2.2rem,5vw,3.9rem);max-width:16em;margin:.28em 0}h2{font-size:clamp(1.45rem,3vw,2.1rem);margin:1.35em 0 .48em}small,figcaption{color:#465a67}a{color:#155e80}p{max-width:82ch}.lead{font-size:1.17rem}.strip,.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(198px,1fr));gap:12px}.card,figure,details,aside{border:1px solid #d8dedc;border-radius:13px;background:white;padding:15px 17px}figure{margin:16px 0}img{width:100%;display:block}aside{background:#ebf4f2;border-left:6px solid #156d82}.card strong{display:block;color:#58468c;font-size:1.06rem}.eyebrow{letter-spacing:.08em;text-transform:uppercase;font-weight:700;font-size:.77rem;color:#5d438c}figcaption{font-size:.9rem}.scroll{overflow:auto}table{font-size:.88rem;border-collapse:collapse;width:100%;background:#fff}td,th{text-align:left;border-bottom:1px solid #d5dfdf;padding:8px 10px;vertical-align:top}th{background:#e8edf0}ul,ol{padding-left:1.45em}li{margin:.5em 0}details{margin:12px 0}summary{cursor:pointer;font-weight:650}.good{color:#166347}.warn{color:#91421c}nav{display:flex;gap:15px;flex-wrap:wrap}code{overflow-wrap:anywhere}@media print{body{background:white}main{padding:0}figure,.card{break-inside:avoid}}'''
    body=f'<p class="eyebrow">E21–E22 · Research brief · November 2026</p><h1>{title}</h1><p class="lead">When a judge picks different winners after two answers swap places, should we spend our next two calls on that question? We tested this on answer correctness and human preference, then reserved fresh questions to check the explanation.</p>'
    a,b=d['qwen']['all'],d['llama']['all']
    body+=f'<aside><strong>What repeated on 1,200 fresh questions?</strong> After an earlier split, fresh decisions missed the human preference {a["risk"]["mean"]*100:.1f} points more often for Qwen and {b["risk"]["mean"]*100:.1f} points more often for Llama. The extra benefit of reviewing those questions was {pts(a["value"]["mean"])} points for Qwen and {pts(b["value"]["mean"])} for Llama.</aside><nav><a href="#design">Experiments</a><a href="#confirm">Confirmation figure</a><a href="#paper">Paper direction</a><a href="#resources">Reproduction</a></nav>'
    body+='<p><b>Why we ran this.</b> E15 found that a fixed comparison prompt could break ties in independently assigned grades and improve agreement with human rankings on several tasks. E19 extended relative review to finance. E20 showed how much of the apparent gain could also come from repeating a direct comparison. E21 therefore fixed both the review action and the budget. <a href="why-review-ties.html">E15–E19 graphic review</a> · <a href="e20-selective-review-transfer.html">E20 transfer study</a>.</p>'
    body+='<h2 id="design">Two experiments, two decisions</h2><div class="cards"><div class="card"><strong>E21 · Which cases get review?</strong>Each judge saw 494 correctness questions from PPE MMLU-Pro and 512 human preferences from HelpSteer2. A fixed rule gave a quarter of each cohort two more votes, prioritizing split decisions. The control spent exactly as many calls on random questions.</div><div class="card"><strong>E22 · Does the difficulty persist?</strong>We froze a second protocol and drew 1,200 disjoint HelpSteer2 questions. Three rounds separated detecting a split, measuring a fresh error, and testing the benefit of review. Qwen and Llama judged the same questions.</div></div>'
    body+='<h2>E21 · What did targeting buy?</h2><p>Each cell gives the accuracy gain over random allocation in percentage points with a paired 95% interval. Qwen was the primary judge. Its predeclared target was a gain of at least two points with a lower bound above zero <b>on each benchmark</b>.</p>'
    rows=[]
    for m,lab in [*MODELS.items(),('nano','Nemotron 3 Nano 30B-A3B')]:
        row=[lab]
        for b in ('ppe','helpsteer'):
            c=n[b+'/0'] if m=='nano' else p[m+'/'+b]['rotation0']
            row.append(pts(c['ci']['mean'])+' '+bounds(c['ci']['ci']))
        rows.append(row)
    body+=table(['Judge','PPE MMLU-Pro · correctness','HelpSteer2 · human preference'],rows)
    body+='<p><b>Qwen missed the target.</b> Llama was a planned replication. The third model was added after Llama’s first results. The complete E21 report includes the longer response limit, alternate answer labels, stronger reviewer, and equal-token controls. <a href="e21-review-allocation.html">E21 graphic report and sensitivity analyses</a>.</p>'
    cap=read(PREV/'cap-sensitivity.json')
    body+=f'<p><b>The output limit mattered for correctness.</b> Qwen lost readable verdicts when its reasoning hit the 1,024-token limit. Re-eliciting those capped votes with up to 4,096 tokens gave {pts(cap["cells"]["ppe/0"]["delta"])} points over random review on PPE and {pts(cap["cells"]["helpsteer/0"]["delta"])} on HelpSteer2. The two-benchmark target still failed in this sensitivity analysis.</p>'
    body+='<h2 id="confirm">E22 · A hard question can remain hard after review</h2><div class="cards"><div class="card"><strong>1 · Screen</strong>Two votes, with answer order reversed. Did the same answer win both times?</div><div class="card"><strong>2 · Start fresh</strong>Two new votes on the same question. The judge sees neither previous vote. How often does it miss the human preference?</div><div class="card"><strong>3 · Review</strong>Add two more votes to the fresh decision. How much does its accuracy change? Compare that gain after an earlier split and after agreement.</div></div>'
    body+='<figure><img src="figures/e22-independent-confirmation.svg" alt="Intervals for excess error and excess review benefit after an earlier split, for two judges on untouched HelpSteer2 questions"><figcaption>Same 1,200 questions in both panels. Points give group differences. Lines are central 90% question-bootstrap intervals. The left threshold is +2 points for excess risk. The shaded right region is the predeclared ±2-point equivalence margin for excess review value. Each panel has its own scale. <a href="figures/e22-independent-confirmation.svg">Vector figure</a>.</figcaption></figure>'
    rows=[]
    for m,lab in MODELS.items():
        c=d[m]['all']
        rows.append([lab,pts(c['risk']['mean'])+' '+bounds(c['risk']['ci90']),
            pts(c['value']['mean'])+' '+bounds(c['value']['ci90']),
            'Passed' if c['risk_pass'] else 'Missed','Passed' if c['equivalence_pass'] else 'Inconclusive'])
    body+=table(['Judge','Excess error risk, pp [90% CI]','Excess benefit of review, pp [90% CI]','Risk >2 pp','Benefit within ±2 pp'],rows)
    body+=f'<p><b>Predeclared decision.</b> {risk_message} {test_message}</p>'
    q=d['qwen']['all']
    body+=f'<p><b>In everyday terms.</b> Qwen’s fresh decision had an error rate of {pct(q["risk"]["split"])} after an earlier split and {pct(q["risk"]["agree"])} after agreement. Adding two votes improved accuracy by {pts(q["value"]["split"])} points in the split group and {pts(q["value"]["agree"])} in the agreement group. That last difference is the quantity a router needs to predict.</p>'
    llama=d['llama']['all']
    if llama['value']['ci'][1]<0:
        body+=f'<p><b>Why Llama matters.</b> Llama gained {pts(llama["value"]["split"])} points from review after a split and {pts(llama["value"]["agree"])} after agreement. The split group gained {abs(llama["value"]["mean"])*100:.2f} points less (95% interval for split minus agreement {bounds(llama["value"]["ci"])}). Both groups improved on average. The direction of the difference shows why error risk alone can spend a review budget poorly.</p>'
    body+='<details><summary>Scoring, readable votes and equal-budget checks</summary><p>All six assignments of the three seeds to the three roles were averaged within the analysis. A whole question and its six assignments stay together in every bootstrap sample. The direction of a readable majority determines the winner. A tie or an entirely unreadable decision receives half credit. A missing screening vote is ineligible to define a split or agreement. The lower endpoint of the central 90% interval is the one-sided 95% lower bound used for the risk test. A question can contribute to both groups across different screening draws. Disagreement is an observed signal. These group comparisons do not estimate what would happen if we forced two votes to disagree.</p>'
    body+=table(['Judge','Unreadable votes / 7,200','Six readable votes','Complete-only excess risk, pp [95% CI]','Complete-only excess review value, pp [95% CI]','Quarter review vs random, pp [95% CI]','Requests saved by stopping on agreement','Stop − four votes, pp [95% CI]'],[[label,d[m]['missing_votes'],d[m]['complete']['n'],pts(d[m]['complete']['risk']['mean'])+' '+bounds(d[m]['complete']['risk']['ci']),pts(d[m]['complete']['value']['mean'])+' '+bounds(d[m]['complete']['value']['ci']),pts(d[m]['quarter_vs_random']['mean'])+' '+bounds(d[m]['quarter_vs_random']['ci']),pct(d[m]['calls_saved']),pts(d[m]['stop_vs_four']['mean'])+' '+bounds(d[m]['stop_vs_four']['ci'])] for m,label in MODELS.items()])+'</details>'
    raters=read(HERE/'reference.json')
    interaction=raters['posthoc_qwen_minus_llama']['value']
    body+=f'<p><b>Did the judges differ?</b> On the same questions, the association between an earlier split and the gain from review was {pts(interaction["mean"])} points greater for Qwen than for Llama (paired 95% interval {bounds(interaction["ci"])}). This cross-model comparison was added after both results were visible and needs independent replication.</p>'
    body+='<details><summary>What if human annotators disagree?</summary>'+f'<p>{raters["unanimous_for_reference"]:,} of 1,200 questions had unanimous raw annotator support for the published winner. The frozen protocol described the aggregate winner as the only available reference. The publisher also released the individual votes. We scored predictions against each rater in an exploratory sensitivity check, then repeated the analysis on the unanimous questions. The original primary scoring is preserved. <a href="../experiments/e22_review_confirmation/reference-note.md">Dated correction and method</a>.</p>'
    body+=table(['Judge','Reference','Excess error risk, pp [95% CI]','Excess review benefit, pp [95% CI]'],[[lab,desc,pts(r['risk']['mean'])+' '+bounds(r['risk']['ci']),pts(r['value']['mean'])+' '+bounds(r['value']['ci'])] for m,lab in MODELS.items() for field,desc in [('individual_raters','A random released rater'),('unanimous','Questions with unanimous raters')] for r in [raters['models'][m][field]]])+'</details>'
    body+='<h2 id="paper">What to build a paper around</h2><ul><li><b>Contribution.</b> Give the screening votes, initial verdict and review distinct roles. The design measures how well a disagreement predicts a future mistake and how well it identifies where a particular intervention pays off. Reusing the original tied verdict can make those look alike.</li><li><b>Practical baseline.</b> Stop when the first two valid votes agree and review all other cases. Under exchangeable two-vote rounds, majority voting with half credit for ties preserves expected reference accuracy compared with always collecting four. Report the observed request and token savings alongside the mathematical identity. <a href="e21-review-allocation.html#mechanism">Argument and empirical results</a>.</li><li><b>Next decisive study.</b> Use fresh code-answer pairs. Compare a repeated judgment with a review that also sees results from a small, separate test suite. Grade the winning program on hidden tests unavailable to either reviewer. Compare disagreement-based selection with random allocation, direct test-suite scoring and the strongest single judge. Match review and execution costs. This would establish whether a useful intervention can be identified before the hidden answer is known.</li></ul>'
    body+='<p><b>Closest precedents.</b> Damani et al. learned to allocate computation by marginal reward in answer generation. Saha et al. allocated repeated sampling to estimate judge scores. Kumar et al. measured reproducibility, position sensitivity and correctness of judges. The contribution to test here is how an independent round separates error prediction from the value of buying another verdict. <a href="https://proceedings.iclr.cc/paper_files/paper/2025/file/ff414825df833edb8b1839e3d5d495e9-Paper-Conference.pdf">Damani et al., ICLR 2025</a> · <a href="https://proceedings.mlr.press/v300/saha26a.html">Saha et al., AISTATS 2026</a> · <a href="https://aclanthology.org/2026.aacl-long.207/">Kumar et al., AACL 2026</a>.</p>'
    body+='<p><b>Scope.</b> E22 uses new questions from the same public human-preference source. All 1,200 are from the publisher’s training split and were held out from our fits and E21 analyses. The two judges share these questions, evaluation prompt, temperature 0.7 and output cap. Public model-training overlap remains unknown. The protocols were frozen locally.</p>'
    counts={};total=prov['total_requests']
    for m in MODELS:
        path=HERE/(m+'.jsonl');rows=[json.loads(s) for s in path.open()]
        counts[m]=dict(requests=len(rows),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            inputs=sum(r['n_in'] for r in rows),outputs=sum(r['n_out'] for r in rows),revision=rows[0]['revision'])
        total+=len(rows)
    (HERE/'provenance.json').write_text(json.dumps(counts,indent=2))
    start=dt.datetime.fromisoformat('2026-11-17T03:56:00+00:00');last=dt.datetime.fromisoformat(budget['timestamp'])
    elapsed=round((last-start).total_seconds()/60)
    body+=f'<h2 id="resources">Reproduction and resources</h2><p><b>{total:,} saved remote generations</b> across E21, its controls, the E20 Nano follow-up and E22. The final resource ledger records a conservative estimate of <b>${budget["upper_estimate_usd"]:.2f}</b> against the $20 cap. Accounting was reconciled {elapsed} minutes after work began. The estimate includes a buffer and uses worker application lifetimes; the billed amount can differ. <a href="../experiments/e21_review_allocation/billing.json">Shared cost ledger</a> · <a href="https://modal.com/pricing">Modal pricing</a>.</p>'
    body+='<p>'+ ' · '.join([link('PROTOCOL.md','E22 frozen protocol'),link('freeze.sha256','Frozen hashes'),link('results.json','Estimates including 95% intervals'),link('audit.json','Sample audit'),link('question-outcomes.csv.gz','Question-level outcomes'),link('reference.json','Individual-rater checks'),link('README.md','Reproduction instructions'),link('provenance.json','Raw-output checksums'),'<a href="e21-review-allocation.html">E21 methods and all controls</a>','<a href="index.html">Experiment index</a>'])+'</p>'
    body+='<p><a href="e23-e25-evidence-review.html">Read the follow-up results on MBPP+ and HumanEval+ (E23–E25)</a>.</p><p><a href="e26-disagreement-generalization.html">E26: fresh generalization test across three judges and three benchmarks</a>.</p>'
    (REPORTS/'e22-independent-review.html').write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E21–E22 · When does reviewing a judge help?</title><style>{css}</style></head><body><main>{body}</main></body></html>')
if __name__=='__main__':main()
