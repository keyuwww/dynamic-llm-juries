"""Render the E19 report after score.py."""
from html import escape
from score import HERE, ROOT, PREV, MODELS, read, pd
def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(str(v))+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def pct(v): return f'{v:.1%}'
def points(v): return f'{100*v:+.1f}'
def band(a): return ' to '.join(map(points,a))
r=read(HERE/'comparisons.json')
s=pd.read_csv(HERE/'scores.csv')
labels=dict(bff='BFF Finance · individual',bffpair='BFF Finance · pairs',alpacafarm='AlpacaFarm · preferences',judgebench='JudgeBench · hard correctness',rb2='RewardBench 2 · four subsets',mtb='Corrected MT-Bench · math/reasoning',mtbhuman='MT-Bench · expert preferences',safety='Safety grading',bbeh='BBEH Mini · reasoning',dpo5k='DPO-5K · diagnostic subset')
h="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E19 · Cross-benchmark judge scores</title><style>
body{max-width:960px;margin:48px auto;padding:0 22px 60px;background:#fffdf8;color:#202e39;font:16px/1.55 system-ui}h1,h2{line-height:1.15}h1{font-size:2.55rem}h2{margin-top:2.3rem}small,footer{color:#506069}a{color:#125c89}aside{background:#eaf3f9;border-left:4px solid #24678e;padding:14px 18px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.94rem}th,td{padding:8px;text-align:right;border-bottom:1px solid #ccd4d5}th{color:#245672}td:first-child,th:first-child{text-align:left}summary{cursor:pointer;color:#145577;font-weight:bold;margin:13px 0}.axis{display:grid;grid-template-columns:76px 1fr 60px;align-items:center;gap:8px}.track{height:9px;background:linear-gradient(90deg,transparent 49.8%,#555 50%,transparent 50.2%);position:relative}.bar{position:absolute;height:9px}footer{margin-top:2rem}</style><main>
<small>E19 · Local replay of archived model outputs</small><h1>When does a second judge help?</h1>""" + (HERE/'research-path.html').read_text() + """
<h2 id="review-results">1 · Review ambiguous pairs</h2><p>Grade both answers independently with the original Qwen3.5-9B rubric. Prefer the answer graded correct. If grades match or a verdict is invalid, ask the reviewer. Independent grading alone gets expected half credit on unresolved pairs.</p>"""
rows=[]
for key in ['BFF / All','RewardBench / original / All','RewardBench / original / hep-python','RewardBench / original / math-prm']:
    v=r[key];rows.append([key.replace(' / original',''),v['n'],pct(v['review']),pct(v['scalar']),pct(v.get('direct',v.get('published'))),pct(v['hybrid']),band(v['scalar_ci'])])
h+=table(['Benchmark','Pairs','Reviewed','9B alone','Reviewer alone','Combined','95% CI vs 9B (pp)'],rows)
h+='<p><b>BFF reviewer.</b> Same 9B judge compares the answers in both positions. We average correctness across positions, giving a split decision half credit when both outputs parse. The combined workflow gains <b>0.9 points</b> over always comparing (95% interval −1.6 to +3.4). All 442 pairs match both independent records by question and exact answer text.</p><p><b>RewardBench reviewer.</b> Starling-RM-7B-alpha ranks the two answers by its released continuous scores. This tests a two-model workflow. We joined the five held-out folds to the published scores by item ID and subset. These 611 pairs cover math-prm and hep-python. The overall score weights each pair equally.</p>'
h+='<h3>Change from reviewing 9B ties</h3><small>Percentage points, common scale from −10 to +10. Center line is zero.</small>'
for name,key in [('BFF','BFF / All'),('Python','RewardBench / original / hep-python'),('Math','RewardBench / original / math-prm')]:
    delta=r[key]['gain_over_scalar']*100
    h+=f'<div class="axis"><span>{name}</span><div class="track"><span class="bar" style="left:{50+min(delta,0)*5}%;width:{abs(delta)*5}%;background:{"#16735d" if delta>0 else "#b45b23"}"></span></div><b>{delta:+.1f}</b></div>'
h+='<details><summary>RewardBench results for all four evolution strategies</summary>'+table(['9B starting grade','Pairs','Independent','With Starling on ties'],[[k.split(' / ')[1],v['n'],pct(v['scalar']),pct(v['hybrid'])] for k,v in r.items() if k.startswith('RewardBench') and k.endswith('All')])+'</details><p>Intervals resample question groups with replacement 4,000 times. These are retrospective comparisons on previously examined benchmarks. The category results can guide a fresh test of selective review.</p>'
h+='<h2>2 · Compare with published judges</h2><ul><li><b>JudgeBench, 350 GPT-4o response pairs.</b> With a correct decision required in both positions, our direct 9B scores <b>75.14%</b> and GPT-OSS-120B <b>79.43%</b>. Table 1 reports <b>56.57%</b> for the GPT-4o Arena-Hard judge. Our protocol requests a binary choice. The paper also accepts one tie and one correct decision. Differences include model, prompt and serving setup. <a href="https://proceedings.iclr.cc/paper_files/paper/2025/file/9e720fce64f91114c49cfd640d821da3-Paper-Conference.pdf">JudgeBench, ICLR 2025</a></li><li><b>RewardBench.</b> Starling scores <b>46.64%</b> across our 611 pairs. Python and math differ sharply (78.66% and 34.90%). This is one published 7B comparator on matched items. <a href="https://huggingface.co/datasets/allenai/reward-bench-results/blob/main/eval-set-scores/berkeley-nest/Starling-RM-7B-alpha.json">Released Starling predictions</a> · <a href="https://arxiv.org/abs/2403.13787">RewardBench paper</a></li></ul>'
st=read(PREV/'stopping/analysis.json'); proc=read(PREV/'procedure/analysis.json')
h+='<p><b>HANNA story evaluation.</b> Four released ChatGPT prompt variants, rescored in E17–E18 on the same 384 stories across 96 prompts. Values are average within-prompt Spearman correlations with human ratings. The three dimensions share the prompts. <a href="https://aclanthology.org/2024.tacl-1.62/">TACL paper</a> · <a href="https://github.com/dig-team/hanna-benchmark-asg">Data release</a></p>'
rows=[]
for name,rec,policy in [('Relevance',proc['hanna'],'adaptive'),('Coherence',st['Coherence'],'policy'),('Engagement',st['Engagement'],'policy')]:
    m=rec['means'];rows.append([name,*[f'{m[k]:.3f}' for k in ['original',policy,*[f'ChatGPT {i}' for i in range(1,5)]]]])
h+=table(['Dimension','Original 9B','Evolved review','ChatGPT 1','ChatGPT 2','ChatGPT 3','ChatGPT 4'],rows)
h+='<p>Coherence has the highest point estimate for evolved review. Its advantage over the designated ChatGPT 1 comparator is +.032 (95% interval −.083 to +.154). Relevance favors the original 9B. The E18 stop-capable policy took both reviews on every coherence and engagement case.</p>'
h+='<h2>3 · Direct judging across the original benchmarks</h2><p>Locally rescored reference-free archived verdicts. Pairs use mean accuracy across both orders. Individual answers use balanced accuracy (mean recall across the two labels). Invalid verdicts count as errors. Each row compares the same items for both judges.</p>'
rows=[]
for k,label in labels.items():
    z=s[(s.benchmark==k)&(s.category=='All')].set_index('judge').loc[MODELS]
    pair=z.both.notna().all(); metric='Both orders averaged' if pair else 'Balanced accuracy'
    rows.append([label,int(z.units.iloc[0]),metric,*map(pct,z.accuracy if pair else z.balanced)])
h+=table(['Task','Pairs or answers','Metric','Qwen3.5-9B','GPT-OSS-120B'],rows)
h+='<details><summary>Inspect results by question category</summary>'
for k,label in labels.items():
    sub=s[(s.benchmark==k)&(s.category!='All')]
    rows=[]
    for category,z in sub.groupby('category'):
        z=z.set_index('judge').reindex(MODELS)
        metric=z.accuracy if z.both.notna().all() else z.balanced
        rows.append([category,int(z.units.iloc[0]),*[pct(v) if pd.notna(v) else '—' for v in metric]])
    h+='<details><summary>'+escape(label)+'</summary>'+table(['Category','Units','9B','120B'],rows)+'</details>'
h+='</details>'
h+='<p>The AlpacaFarm ordering changes under the stricter both-orders-correct rule (9B 60.5%, 120B 63.3%). Its archived decisions support the direct comparison only. DPO-5K contributes 15 diagnostic pairs. RewardBench 2 contributes 960 individual answers from 240 prompts and uses a different task from RewardBench v1.</p>'
ex=read(PREV/'expert/analysis.json'); ac=read(PREV/'ties/paper_control.json')
h+='<details><summary>Earlier scalar and review results on dialogue, summaries and data-to-text</summary><p>Archived E15 scores, mean within-source Spearman correlation. The AutoCalibrate column uses our reduced same-item reproduction with a 9B judge. <a href="e12-repair-groups.html">Experiment and protocol</a></p>'+table(['Task','9B original','Fixed tie review','Evolved tie review','120B original','Reduced AutoCalibrate alone'],[[label,*[f"{ex[k]['means'][m]:.3f}" for m in ['original','fixed','evolved','expert']],f"{ac[k]['means']['auto']:.3f}" if k in ac else '—'] for k,label in [('tc','USR Topical-Chat'),('pc','USR PersonaChat'),('newsroom','NewsRoom'),('summeval','SummEval'),('webnlg','WebNLG')]])+'</details>'
h+='<footer><b>Reproduce locally</b> · Run score.py, then report.py with pandas, NumPy and PyArrow. All inference outputs predate E19. No paid calls. '
for file,title in [('score.py','Scoring code'),('scores.csv','All category scores'),('comparisons.json','Effects and intervals'),('finance_pairs.csv','BFF pair results'),('reward_pairs.csv','RewardBench pair results')]:
    h+=f'<a href="../experiments/e19_benchmark_scorecard/{file}">{title}</a> · '
h+='</footer></main></html>'
(ROOT/'reports/e19-benchmark-scorecard.html').write_text(h)
