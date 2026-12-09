"""Render the self-contained E15/E19 illustrated report from archived results."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / 'experiments/e12_repair_groups/results'
def load(path):
    return json.loads(path.read_text())

expert = load(OLD/'expert/analysis.json')
ties = load(OLD/'ties/analysis.json')
web = load(OLD/'external/analysis.json')
data = load(HERE/'comparisons.json')
groups = [('tc','Topical-Chat'),('pc','PersonaChat'),('webnlg','WebNLG'),('newsroom','NewsRoom'),('summeval','SummEval')]
def table(cols, rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th scope="col">{c}</th>' for c in cols)+'</tr></thead><tbody>'+''.join('<tr><th scope="row">'+row[0]+'</th>'+''.join(f'<td>{v}</td>' for v in row[1:])+'</tr>' for row in rows)+'</tbody></table></div>'

def forest(rows, low, high, ticks, digits, x_title):
    """Common linear scale for every row within the figure."""
    def pos(x):
        return (x-low)/(high-low)*100
    def fmt(x):
        return f'{x:+.{digits}f}'.replace('-', '−')
    output='<div class="forest" role="group" aria-label="Paired effects and 95 percent confidence intervals">'
    for label,delta,(lo,hi) in rows:
        assert low<=lo<=delta<=hi<=high
        output+=f'<div class="fr"><b>{label}</b><div class="track" aria-hidden="true"><i class="zero" style="left:{pos(0)}%"></i><i class="ci" style="left:{pos(lo)}%;width:{pos(hi)-pos(lo)}%"></i><i class="dot" style="left:{pos(delta)}%"></i></div><span>{fmt(delta)} <small>[{fmt(lo)}, {fmt(hi)}]</small></span></div>'
    output+='<div class="fr axis"><span></span><div class="track">'
    for t in ticks:
        output+=f'<small style="left:{pos(t)}%">{t:g}</small>'
    return output+f'</div></div><div class="xlabel">{x_title}</div></div>'

html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>When should a judge compare answers? · E15 and E19</title><style>
*{box-sizing:border-box}body{margin:0;background:#faf9f5;color:#172f3a;font:16px/1.5 system-ui}main{max-width:950px;margin:auto;padding:36px 22px 60px}header{background:#183944;color:white;padding:clamp(22px,4vw,42px);border-radius:14px}h1,h2{font-family:Georgia,serif;line-height:1.1}h1{font-size:clamp(32px,5vw,53px);max-width:750px;margin:.22em 0}header p{max-width:690px}h2{font-size:clamp(25px,3.4vw,36px);margin:8px 0 12px}h3{font-size:18px;margin:14px 0 6px}p{margin:8px 0 14px}section{margin-top:34px}figure{margin:12px 0;background:white;border:1px solid #cfd8d6;padding:16px;border-radius:12px}figcaption,small{color:#455962}.tag{font-size:12px;text-transform:uppercase;letter-spacing:.07em;font-weight:750}.tag.e15{color:#514487}.tag.e19{color:#086150}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,235px),1fr));gap:12px}.card{padding:14px;border:1px solid #cfd8d6;background:white;border-radius:10px}.card b:first-child{display:block}.take{padding:12px 16px;background:#e3efe9;border-left:4px solid #18725e;margin:14px 0}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:right;border-bottom:1px solid #d5dedb;padding:8px;font-variant-numeric:tabular-nums}th:first-child{text-align:left}thead{background:#edf1ef}.example{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:12px 0}.tile{background:#e7ecec;padding:8px 12px;border-radius:6px}.tied{background:#e8e1f6;color:#40336d;border:1px solid #9685b3}.forest{margin:15px 0 8px}.fr{display:grid;grid-template-columns:125px minmax(105px,1fr) 188px;align-items:center;gap:12px;padding:5px 0;font-variant-numeric:tabular-nums}.track{position:relative;height:22px;background:linear-gradient(transparent 48%,#dbe4e1 48% 53%,transparent 53%)}.zero,.ci,.dot{position:absolute;display:block}.zero{height:32px;top:-5px;border-left:1px dashed #71827e}.ci{height:3px;top:10px;background:#397c73}.dot{width:10px;height:10px;top:6px;background:#12594e;border-radius:50%;transform:translateX(-50%)}.axis .track{background:none}.axis small{position:absolute;transform:translateX(-50%)}.axis{font-size:12px}.bars{display:grid;gap:8px}.barrow{display:grid;grid-template-columns:155px 1fr 50px;align-items:center;gap:8px}.rail{height:14px;background:#eef1f0}.fill{display:block;height:100%}.base{background:#66777e}.direct{background:#665492}.hybrid{background:#18725e}nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}a{color:#125774;text-underline-offset:3px}nav a{padding:6px 10px;background:#e9eeed;border-radius:6px}summary{font-weight:650;cursor:pointer;padding:9px 0}footer{margin-top:28px}li{margin:.4em 0}@media(max-width:620px){main{padding:14px}.fr{grid-template-columns:87px 1fr;font-size:13px;gap:0 8px}.fr>span:last-child{grid-column:2}.barrow{grid-template-columns:116px 1fr 47px;font-size:14px}figure{padding:12px}}@media print{body{background:white}header{background:white;color:#183944;padding:0}figure,.card{break-inside:avoid}nav{display:none}}
.xlabel{font-size:14px;font-weight:650;color:#294951}.xlabel{text-align:center;margin-top:6px}.barticks{display:flex;justify-content:space-between;border-top:1px solid #738381;font-size:12px;color:#455962}</style><main><header><span class="tag">Judge evolution · Illustrated results · E15 &amp; E19</span><h1>When should a judge compare answers side by side?</h1><p>A second look helped when dialogue replies received the same grade. On correctness tasks, its value depended on the subject and on who took that second look.</p></header>
<nav aria-label="Sections"><a href="#design">How it works</a><a href="#quality">E15 · Quality</a><a href="#correct">E19 · Correctness</a><a href="#inference">What we learned</a></nav>
<section id="design"><h2>One decision, two ways to ask</h2><p><b>What to judge</b> (quality or correctness) and <b>how to ask</b> (one answer or two) are separate choices. Here is how the same idea led to two experiments.</p>"""
html+=table(['Question for the judge','Grade one answer','Compare two answers'],[['Quality · E15','How coherent is this summary?','Which summary is more coherent?'],['Correctness · E19 Finance','Is this answer correct?','Which answer is correct?']])
html+='''<figure><figcaption><b>Worked example · E15</b> &nbsp; Four candidate replies (A–D), each scored from 1 (very poor) to 5 (excellent)</figcaption><div class="example"><strong>① Grade</strong><span class="tile">A · 5</span><span class="tile tied">B · 4</span><span class="tile tied">C · 4</span><span class="tile">D · 2</span></div><div class="grid"><div class="card"><b>② Review only B and C</b>Show both replies to the same 9B judge. Ask once as B/C and once as C/B to check whether the winner changes with position.</div><div class="card"><b>③ Update the ranking</b>If both votes favor C, the order becomes A &gt; C &gt; B &gt; D. Split votes can leave B and C tied. A and D keep their positions.</div></div></figure>
<p><b>Why preserve the first ordering?</b> Earlier rubric edits sometimes fixed one judgment and broke another. Restricting the edit to ties protects strict preferences. It also leaves a confidently wrong ordering untouched.</p></section>
<section id="quality"><span class="tag e15">E15 · Human-rated quality</span><h2>Did the review help, or did the evolved wording help?</h2><p>Four outputs per source had human ratings. The judge graded them independently. We compared its original rankings with rankings after a tie-break using either fixed instructions or instructions edited through evolution. A separate 120B judge graded the same outputs independently.</p>'''
effects=[]
rows=[]
for key,name in groups:
    m=expert[key]['means']
    fx=web['contrasts']['fixed vs original']['source'] if key=='webnlg' else ties[key]['effects']['fixed vs original']
    effects.append((name,fx['delta'],fx['ci']))
    rows.append([name,*[f'{m[method]:.3f}' for method in ['original','fixed','evolved','expert']]])
html+='<figure><figcaption><b>Gain from adding fixed review to the original 9B judge.</b> Dots show the change in mean within-source Spearman correlation with human ratings. Lines are paired 95% bootstrap intervals. Zero means unchanged agreement.</figcaption>'+forest(effects,-.12,.32,[-.1,0,.1,.2,.3],3,'Change in Spearman ρ vs. independent grading')+'</figure>'
html+=table(['Held-out benchmark','Original 9B','Fixed review','Evolved review','Direct 120B'],rows)
html+='''<div class="take"><b>Where the gain came from.</b> Fixed review improved both dialogue datasets and WebNLG. Evolving the wording added no consistent gain across the five tasks. On NewsRoom and SummEval, the direct 120B judge had the highest point estimate.</div>
<details><summary>What did a tie look like in the actual Topical-Chat data?</summary><p>The 9B judge tied 120 of 342 possible reply pairs across 57 conversations. Humans gave different average ratings to 109 of those 120 pairs. Fixed review correctly ordered 69 previously tied pairs and ordered 18 against the human preference. Individual human raters could still disagree.</p></details></section>
<section id="correct"><span class="tag e19">E19 · Correctness · Local replay</span><h2>Would the same idea work when one answer is right?</h2><p>Each pair has a labeled winner. First, grade each answer correct or incorrect. Keep a clear preference. If the two grades match or one is missing, use a reviewer. Independent grading alone earns half credit on unresolved pairs, equivalent to guessing in expectation.</p>
<div class="grid"><div class="card"><b>Finance · Same judge reviews</b>For 442 pairs we had both independent verdicts and direct A/B verdicts from the 9B judge in both orders. We could replay selective review and compare it with reviewing every pair.</div><div class="card"><b>RewardBench · Different model reviews</b>For 611 pairs we had the held-out 9B grades and published Starling-7B scores for both answers. On unresolved pairs we picked the higher Starling score. This required no side-by-side prompt.</div></div>'''
b=data['BFF / All']
weak=load(HERE/'finance_4b.json')
extra_models=[('llama-3.2-1b','Llama 3.2 1B'),('llama-3.2-3b','Llama 3.2 3B'),('nemotron3-nano-30b','Nemotron 3 Nano 30B-A3B')]
finance_models=[(name,load(path)) for slug,name in extra_models if (path:=HERE/'small_finance'/(slug+'-summary.json')).exists()]
finance_models.extend([('Qwen3.5-4B',weak),('Qwen3.5-9B',b)])
html+='<figure id="bff-model-size"><figcaption><b>BFF Finance · Three judging methods on the same 442 pairs</b></figcaption><div class="grid">'
for model,results in finance_models:
    html+=f'<div><h3>{model}</h3><div class="bars">'
    for label,key,cls in [('Grade separately','scalar','base'),('Direct A/B on all','direct','direct'),('Review unresolved','hybrid','hybrid')]:
        html+=f'<div class="barrow"><span>{label}</span><div class="rail"><i class="fill {cls}" style="width:{results[key]:.3%}"></i></div><b>{results[key]:.1%}</b></div>'
    html+='<div class="barrow"><span></span><div class="barticks"><span>0%</span><span>50%</span><span>100%</span></div></div></div></div>'
html+='</div><div class="xlabel">Pair accuracy (%)</div></figure><p><b>4B:</b> Selective review covered 183 pairs and beat direct A/B by 3.5 points (paired 95% interval +0.6 to +6.2). Its gain over direct A/B exceeded the 9B gain by 2.6 points (−1.3 to +6.2). This exploratory comparison used archived outputs. <a href="../experiments/e19_benchmark_scorecard/finance_4b_pairs.csv">Pair-level 4B results</a></p>'
html+='<p><b>9B:</b> Review triggered on <b>203 of 442 pairs</b>. Compared with independent grades, the gain was <b>+8.0 percentage points</b> (95% interval +4.7 to +11.2). Compared with direct A/B on every pair, it was <b>+0.9 points</b> (−1.6 to +3.4). Reviewing fewer pairs does not by itself establish lower total inference cost because the first pass also requires judgments.</p>'
small_rows=[]
position_rows=[]
for slug,name in extra_models:
    path=HERE/'small_finance'/(slug+'-summary.json')
    if path.exists():
        rec=load(path)
        if 'position_conflicts' in rec:
            position_rows.append([name,f"{rec['fraction_choose_first']:.1%}",f"{rec['position_conflicts']} / {rec['n']}"])
        diff=rec['vs_direct']
        small_rows.append([name,str(rec['reviewed']),*[f"{rec[key]:.1%}" for key in ('scalar','direct','hybrid')],
                           f"{100*diff['delta']:+.1f} [{100*diff['ci'][0]:+.1f}, {100*diff['ci'][1]:+.1f}]"])
if small_rows:
    html+='<h3 id="bff-small-models">Smaller Llama judges and Nemotron Nano</h3><p>All available rows use the same 442 pairs and question-group bootstrap. Llama uses local Q4_K_M weights and forced verdict-only output at temperature zero. Nemotron reuses the original cached judgments. Its mixture-of-experts architecture has 30B total parameters and approximately 3B active. Within-model contrasts share the protocol; across-model differences also reflect decoding and quantization.</p>'
    html+=table(['Judge','Pairs reviewed','Independent','Direct A/B','Review unresolved','Gain over direct, pp [95% CI]'],small_rows)
    html+='<p><a href="../experiments/e19_benchmark_scorecard/small_finance.py">Small-model scoring script</a> · <a href="../experiments/e19_benchmark_scorecard/small_finance/llama-prompts.json.gz">Saved Llama prompts and pair mapping</a></p>'
if position_rows:
    html+='<details><summary>Did Llama pick the same answer after swapping its position?</summary><p>A judge that always picks the first position earns exactly half credit when we average A/B and B/A. A conflict means the winning answer changed after the swap.</p>'
    html+=table(['Judge','Chose the first position','Pairs with a conflict'],position_rows)+'</details>'
# Verify review-set counts from item records, not rounded percentages.
assert round(b['review']*b['n'])==203
with (HERE/'reward_pairs.csv').open() as f:
    reviewed=[r for r in csv.DictReader(f) if r['arm']=='original' and r['review']=='True']
effects=[];rows=[]
for subset,name in [('hep-python','Python'),('math-prm','Math'),('All','Combined')]:
    d=data['RewardBench / original / '+subset]
    sample=[r for r in reviewed if subset=='All' or r['subset']==subset]
    assert len(sample)==round(d['n']*d['review'])
    points=sum(float(r['hybrid']) for r in sample)
    rows.append([name,str(d['n']),str(len(sample)),f"{d['scalar']:.1%}",f"{d['hybrid']:.1%}",f'{points:g}/{len(sample)}'])
    effects.append((name,100*d['gain_over_scalar'],[100*v for v in d['scalar_ci']]))
html+='<figure><figcaption><b>RewardBench · Change in accuracy from asking Starling to resolve ties.</b> Positive values favor review. The combined estimate weights each pair equally.</figcaption>'+forest(effects,-5,10,[-4,0,4,8],1,'Change in pair accuracy vs. independent grading (percentage points)')+'</figure>'
html+=table(['Subset','Pairs','Reviewed','9B alone','With review','Reviewer credit on reviewed pairs'],rows)
html+='''<div class="take"><b>Why the overall result is small.</b> On Python, Starling earned 27 correct decisions on 34 reviewed pairs, compared with 17 expected from guessing. On math it earned 21 on 56, compared with 28 expected. Across both subsets that leaves three additional correct decisions in expectation across 611 pairs.</div></section>
<section id="inference"><h2>What the experiments answer</h2><div class="grid"><div class="card"><b>Supported on these data</b>A tie can hide a real distinction. Restricting a second review to such cases improved agreement on several quality datasets and improved on the independent finance baseline.</div><div class="card"><b>Still open</b>We used existing human ratings as a reference. No experiment assigned humans to individual versus comparative grading. E19 also used fixed review, so the Python gain cannot establish an effect of prompt evolution.</div></div>
<p class="take"><b>Next test · proposed.</b> Freeze a domain rule before seeing fresh outcomes: review unresolved Python pairs and keep the original math verdicts. Compare with reviewing every unresolved pair and with independent grading alone. Report each domain separately.</p>
<details><summary>Metrics, uncertainty and sources</summary><p>E15 averages rank agreement within source contexts. E19 reports pair accuracy and uses 4,000 paired group-bootstrap draws for its intervals. E19 reuses previously examined benchmarks. Each interval reflects the observed question groups and fitted procedures. The 611 RewardBench pairs cover math-prm and hep-python.</p>
<ul><li><a href="../experiments/e12_repair_groups/E15_PROTOCOL.md">E15 design and tie handling</a> · <a href="../experiments/e12_repair_groups/EXPERT.md">E15.4 matched 120B control</a></li><li><a href="e12-repair-groups.html#research-path">Research path and full E15 results</a></li><li><a href="e19-benchmark-scorecard.html#review-results">E19 detailed scorecard</a> · <a href="../experiments/e19_benchmark_scorecard/comparisons.json">Paired effects and intervals</a></li><li><a href="https://huggingface.co/datasets/allenai/reward-bench-results/blob/main/eval-set-scores/berkeley-nest/Starling-RM-7B-alpha.json">Published Starling item scores</a></li></ul></details></section></main></html>'''
related = '''<section id="prior-work"><span class="tag">Peer-reviewed comparisons</span><h2>How do these results compare with earlier work?</h2><p><b>PAIRS</b> (COLM 2024) uses an LLM to compare candidates and an uncertainty-guided search to construct a ranking. Its comparisons can revise the whole ranking. E15 allows changes only inside a group with equal first-pass scores. <a href="https://openreview.net/pdf?id=9gdZI7c6yr">PAIRS, Table 1</a></p>'''
related += table(['Dataset and criterion','PAIRS paper · Mistral 7B, direct → beam','E15 · 9B, direct → fixed ties'],[['NewsRoom relevance','.39 → .53 (+.14)','.420 → .420 (≈0)'],['SummEval coherence','.23 → .28 (+.05)','.592 → .603 (+.011)']])
related += '<p>Compare the change inside each study. The models, source samples, number of candidates and ranking procedures differ. Our unrestricted all-pairs control uses the same 9B and candidates as our fixed rule.</p>'
related += table(['Matched E15 comparison','Independent 9B','Fixed tie review','All pairs'],[[name,*[f"{v:.3f}" for v in (expert[key]['means']['original'],expert[key]['means']['fixed'],web['means']['full'] if key=='webnlg' else ties[key]['means']['unrestricted'])]] for key,name in groups])
related += '''<p><b>PRePair</b> (BlackboxNLP 2025) combines pointwise reasoning with a final pairwise choice. Its authors found that independent reasoning helped on adversarial LLMBar examples and that the combined protocol beat pointwise judging on MT-Bench. E15 asks whether a first-pass tie should trigger that second comparison at all. <a href="https://aclanthology.org/2025.blackboxnlp-1.5/">PRePair paper</a></p><p><b>Pairwise or Pointwise?</b> (COLM 2025) found that distractors flipped about 35% of pairwise preferences versus 9% under absolute scoring. Our experiments did not manipulate distractors. The result gives a reason to test whether retaining clear first-pass decisions helps. <a href="https://openreview.net/pdf?id=uyX5Vnow3U">Tripathi et al.</a></p><p class="take">Fixed tie review had a higher point estimate than all-pairs judging on both dialogue datasets. All-pairs judging led on WebNLG and the two summary datasets. A same-model, same-item run of PAIRS at a matched review budget would directly test whether our selection rule adds value.</p></section>'''
html = html.replace('</main>',related+'</main>').replace('What we learned</a></nav>','What we learned</a><a href="#prior-work">Prior work</a></nav>')
(ROOT/'reports/why-review-ties.html').write_text(html)
