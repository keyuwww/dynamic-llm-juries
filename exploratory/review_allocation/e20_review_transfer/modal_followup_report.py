"""Add completed Modal arms to the E20 report, and expose partial coverage."""
from html import escape
import json
from pathlib import Path
from report import table,effect,pct,bench,here
a=json.loads((here/'analysis.json').read_text())
rows=[];coverage=[]
for model,label in [('nemotron3-nano-30b','Nemotron 3 Nano'),('llama-3b-bf16','Llama 3.2 3B BF16')]:
    for mode in (['mixed','fresh'] if model=='nemotron3-nano-30b' else ['fresh']):
        for b,name in bench.items():
            key='/'.join([model,mode,b]);c=a['cells'].get(key)
            if c:rows.append([label,mode,name,c['n'],pct(c['scalar']),pct(c['direct']),pct(c['hybrid']),effect(c['vs_scalar']),effect(c['vs_direct'])])
            else:
                for v in a['coverage']:
                    if key==v['key']:coverage.append([label,mode,name,f"{v['complete']} / {v['expected']}"])
out=here.parents[1]/'reports/e20-selective-review-transfer.html'
s=out.read_text().replace('Its interrupted GPU run saved 96 responses and completed no benchmark.','Its first GPU run saved 96 responses. The Modal follow-up below reports updated coverage.')
new='<section id="modal"><h2>Modal follow-up · original Nano and Llama 3B</h2><p>Fresh uses BF16 judgments in all four positions. Mixed reuses the original cached judgments wherever the frozen protocol specifies them. The 3B BF16 arm uses the full hosted reasoning prompt. It is separate from the local quantized verdict-only pilot.</p>'
for mode in ['mixed','fresh']:
    cells=[a['cells'].get('nemotron3-nano-30b/'+mode+'/'+b) for b in ['judgebench','rb2']]
    if all(cells):
        passed=all(v[k]['ci'][0]>0 for v in cells for k in ['vs_direct','vs_scalar'])
        new+=f'<p><b>Nano {mode} judgments.</b> The joint two-benchmark criterion '+('passed' if passed else 'was not met')+'. Both gains must have a positive lower confidence bound on both correctness benchmarks.</p>'
new+='<p><b>Llama 3B.</b> Selective review beat two-order direct A/B by 4.6 points on JudgeBench and 6.5 on RewardBench 2. Independent grading alone scored higher on both. Restricting to parseable verdicts reduced the JudgeBench advantage over direct to 1.8 points (95% interval −2.4 to +5.9).</p>'
if rows:new+=table(['Judge','Source','Benchmark','Pairs','Independent','Direct','Selective','Gain vs independent (pp, 95% CI)','Gain vs direct (pp, 95% CI)'],rows)
if coverage:new+='<details><summary>Incomplete cells · scored pairs available</summary>'+table(['Judge','Source','Benchmark','Complete pairs'],coverage)+'</details>'
new+='<p>The original E20 equal-call control collected two additional order-swapped votes per pair for Qwen 4B and Lightning. E21 later collected the missing Nano control on the same E20 pairs. <a href="e21-review-allocation.html#legacy">Nano equal-call follow-up and intervals</a>.</p>'
s=s.replace('<b>Resources.</b>', '<b>First-run resources, before the Modal continuation.</b>')
out.write_text(s.replace('<h2>From discovery to transfer</h2>',new+'</section><h2>From discovery to transfer</h2>'))
