import json
import os
from html import escape
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e25-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
NAMES={'baseline':'Qwen alone','cached':'Qwen + cached Llama prediction','fresh':'Qwen + fresh Llama prediction','repeated':'Qwen repeated'}
COLORS=['#a95626','#684ca5','#176c69','#63717d']

def main():
    result=json.loads((HERE/'results.json').read_text())
    pairs=json.loads((HERE/'pairs.json').read_text())
    cost=json.loads((HERE/'billing.json').read_text())
    items=json.loads((HERE/'items.json').read_text())
    teachers=json.loads((HERE/'teacher-prompts.json').read_text())
    judges=json.loads((HERE/'qwen-prompts.json').read_text())
    example=pairs[0]
    examples='<details><summary>Exact example prompts: '+escape(example['id'])+'</summary>'
    examples+='<h3>Llama prediction</h3><pre>'+escape(teachers[items[0]['teacher_hash']])+'</pre>'
    for arm in ['baseline','cached','fresh']:
        examples+='<h3>'+NAMES[arm]+'</h3><pre>'+escape(judges[example['hashes'][arm][0]])+'</pre>'
    examples+='</details>'
    means=result['all']['accuracy']
    fig,ax=plt.subplots(figsize=(9,3.2),layout='constrained')
    for i,(key,label) in enumerate(NAMES.items()):
        val=100*means[key]
        ax.barh(i,val,color=COLORS[i],height=.57)
        ax.text(val+1,i,f'{val:.1f}%',va='center',fontsize=11)
    ax.set_yticks(range(4),list(NAMES.values()))
    ax.set_xlim(0,105);ax.invert_yaxis();ax.set_xlabel('Accuracy on the same 91 functions (%)')
    ax.spines[['top','right','left']].set_visible(False)
    fig.savefig(ROOT/'reports/figures/e25-no-execution.svg',bbox_inches='tight',metadata={'Date':None})
    fig.savefig('/private/tmp/e25-no-execution.png',bbox_inches='tight',dpi=120)
    plt.close(fig)
    def delta(key,group='all'):
        d=result[group]['contrasts'][key]
        return f'{100*d["mean"]:+.2f} [{100*d["ci"][0]:+.2f}, {100*d["ci"][1]:+.2f}]'
    rows=''.join(f'<tr><th>{NAMES[k]}</th><td>{means[k]*100:.2f}%</td><td>{delta(k+"-baseline") if k in ["cached","fresh"] else "—"}</td></tr>' for k in NAMES)
    seeds=''.join('<tr><th>'+s+'</th>'+''.join(f'<td>{v[k]*100:.1f}%</td>' for k in NAMES)+'</tr>' for s,v in result['seeds'].items())
    fresh=sum(r['fresh_advice'] is not None for r in pairs)
    edits=''.join(f'<tr><th>{name}</th><td>{result["changes"][arm]["improved"]}</td><td>{result["changes"][arm]["worsened"]}</td><td>{result["changes"][arm]["missing_vote_rounds"]}/273</td></tr>' for arm,name in [('cached','Cached prediction'),('fresh','Fresh prediction')])
    body=f'''<nav><a href="e23-e25-evidence-review.html">E24–E25 report</a> · <a href="index.html">Experiment index</a></nav>
<p class="tag">E25.1 · 19 November 2026 · Completed matched follow-up</p>
<h1>Does Llama’s proposed answer help Qwen?</h1>
<p class="lead">Qwen sees the specification, two programs and one input. It receives <b>no observed execution results</b>. The treatment adds an unverified expected-output prediction.</p>
<div class="flow"><div><b>Qwen alone</b><p>Specification + programs + input</p></div><span>→</span><div><b>Add one prediction</b><p>Same information + Llama’s expected output</p></div><span>→</span><div><b>Measure the change</b><p>Same 91 functions, three seeds, both program orders</p></div></div>
<figure><img src="figures/e25-no-execution.svg" alt="Accuracy for Qwen alone, Qwen with two sources of Llama advice, and repeated Qwen judgments."><figcaption>Percent of available accuracy credit. Tied or entirely unreadable aggregates earn half credit. Results average three order-balanced rounds per function.</figcaption></figure>
<table><thead><tr><th>Condition</th><th>Accuracy</th><th>Gain over Qwen alone, points [95% interval]</th></tr></thead><tbody>{rows}</tbody></table>
<div class="callout"><b>🟡 Small positive signal, not a demonstrated improvement.</b> Adding cached Llama predictions changed Qwen’s accuracy by {delta('cached-baseline')} percentage points. Fresh predictions made from specification and input alone changed it by {delta('fresh-baseline')} points. Both intervals include zero; neither establishes our +2-point target.</div>
<p><b>Parsing matters.</b> On the 66 functions with readable votes in every condition and seed, the average advice gain is zero. The full-sample net gain therefore comes from the remaining functions with at least one unreadable vote. This selected-subset check cannot isolate causality, but it cautions against claiming better reasoning. Across all unique Qwen responses, 68 reached the 1,024-token limit.</p>
<h2>What information did Llama have?</h2>
<ul><li><b>Cached prediction.</b> Earlier E25 calls asked Llama to choose between two actual program outputs. It made 47 usable choices and abstained on 44. Only the selected predicted value is shown to Qwen. The other observed value and match labels are withheld.</li>
<li><b>Fresh prediction.</b> We asked Llama to infer an expected result from just the specification and input, without code, output choices or tools. It supplied {fresh}/91 usable predictions. Qwen receives the same wrapper as for cached advice.</li>
<li><b>Abstention.</b> Use the identical baseline prompt and exact cached response. Every condition is scored on all 91 functions.</li></ul>
<h2>Does the direction repeat?</h2>
<table><thead><tr><th>Sampling seed</th>{''.join('<th>'+n+'</th>' for n in NAMES.values())}</tr></thead><tbody>{seeds}</tbody></table>
<p>These seeds repeat judgment on the same functions. They supply sampling sensitivity. The dataset remains one previously examined cohort.</p>
<table><thead><tr><th>Advice</th><th>Improved decisions</th><th>Worsened decisions</th><th>Rounds with ≥1 unreadable vote</th></tr></thead><tbody>{edits}</tbody></table>
<p>Counts cover 273 function–seed rounds and include changes between half credit and a decisive verdict. All three rounds from a function remain together in confidence-interval resampling.</p>
<details><summary>Repeated Qwen and parser checks</summary><p>Combining four Qwen votes supplies an additional-compute comparator. Each treatment round has two Qwen votes. Its teacher requires two cached Llama calls or one fresh Llama call. Four-vote Qwen combines each seed with each other seed and averages those possibilities. The request counts differ for the fresh-advice condition. Input and output token counts are saved for cost interpretation.</p>
<p>Cached advice minus repeated Qwen {delta('cached-repeated')} points. Fresh advice minus repeated Qwen {delta('fresh-repeated')}.</p>
<p>Under strict last-line parsing, cached advice minus baseline {delta('cached-baseline','strict')}, fresh advice {delta('fresh-baseline','strict')}. Requiring readable votes in all three conditions and all three seeds leaves {result['complete']['n']} functions, with corresponding differences {delta('cached-baseline','complete')} and {delta('fresh-baseline','complete')}.</p></details>
<h2>What this test establishes</h2>
<p>The matched contrast isolates adding the predicted expected result to Qwen’s input. The fresh teacher receives no observed outputs. Both arms still use an input that the earlier E25 experiment selected after executing programs. This follow-up therefore evaluates advice under a preselected input, and does not establish performance for an end-to-end system that generates tests without execution.</p>
<p>These are 91 selected public HumanEval+ problems, with paired programs and labels inherited from E25’s finite hidden-test sample. Labels are used only for evaluation. The cohort was previously examined, and the intervals condition on one teacher proposal per function and fixed prompts. Public pretraining overlap is unknown. Nominal 95% intervals use 10,000 function-level paired bootstrap resamples. Primary and secondary analyses were frozen before these judgments.</p>
<p><b>Settings.</b> Qwen3.5-4B and Llama-3.2-3B-Instruct, pinned BF16 revisions, temperature 0.7, 1,024 output tokens, thinking disabled. Qwen seeds 25101–25103. Fresh Llama seed 25100.</p>
{examples}
<p><b>Resources.</b> {result['calls']['qwen']:,} new Qwen responses and 91 new Llama responses. New estimated spend ${cost['new_estimate_usd']:.2f}; shared cumulative estimate ${cost['total_estimate_usd']:.2f} of $20, including E26 and the failed startup. Model inference ran on Modal. All new responses and exact prompts are saved locally.</p>
<p><a href="../experiments/e25_no_execution/PROTOCOL.md">Frozen protocol and audit notes</a> · <a href="../experiments/e25_no_execution/results.json">All results</a> · <a href="../experiments/e25_no_execution/decisions.csv">Per-question decisions</a> · <a href="../experiments/e25_no_execution/billing.json">Cost ledger</a> · <a href="../experiments/e25_no_execution/README.md">Reproduction</a></p>'''
    css='''body{font:17px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#203a43;background:#f6f7f4;margin:0}main{max-width:960px;margin:auto;padding:30px}h1{font:600 48px/1.08 Georgia,serif;margin:18px 0}h2{font-size:25px;margin-top:32px}.tag{color:#176c69;font-size:13px;font-weight:700;text-transform:uppercase}.lead{font-size:21px}.flow{display:flex;gap:14px;align-items:center;margin:25px 0}.flow div{background:white;border:1px solid #d3dfdd;padding:16px;border-radius:8px;flex:1}.flow p{font-size:15px;margin:6px 0}.callout{background:#e7f1ee;border-left:4px solid #176c69;padding:15px;margin-top:20px}figure{margin:24px 0;background:white;padding:12px;border:1px solid #d3dfdd;border-radius:8px}img{width:100%}figcaption{font-size:14px;color:#52666d}table{width:100%;border-collapse:collapse;background:white;font-size:15px}th,td{padding:11px;text-align:left;border-bottom:1px solid #d3dfdd}thead{background:#eaf0ee}a,summary{color:#176c69}summary{cursor:pointer;font-weight:650}details{margin-top:25px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#fff;padding:15px;font-size:13px;border:1px solid #d3dfdd}li{margin:.5em 0}@media(max-width:650px){main{padding:18px}h1{font-size:34px}.flow{display:block}.flow span{display:block;text-align:center}table{font-size:12px}th,td{padding:5px}}'''
    (ROOT/'reports/e25-no-execution.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>E25.1 · Qwen with unverified Llama advice</title><style>'+css+'</style></head><body><main>'+body+'</main></body></html>')
if __name__=='__main__':main()
