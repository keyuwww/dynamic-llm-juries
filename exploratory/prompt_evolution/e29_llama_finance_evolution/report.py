"""Offline report from saved E29 artifacts; never calls a model."""
import html,json,time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from prepare import HERE,ROOT,read,save
from run import metric,RATE,base,parse_json

OUT=ROOT/'reports/e29-llama-finance-evolution.html'
FIG=ROOT/'reports/figures';FIG.mkdir(exist_ok=True)
COLORS={'original':'#687581','grammar':'#c96a08','error':'#7b3fa0'}
LABELS={'grammar':'Grammar-inspired','error':'Error-guided'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','figure.facecolor':'white'})
def pct(x):return f'{100*x:.1f}%'
def esc(x):return html.escape(str(x))
def fig(name,caption):return f'<figure><img src="figures/e29-{name}.svg" alt="{esc(caption)}"><figcaption>{caption}</figcaption></figure>'
def boot(a,b,bench):
 assert [r['item'] for r in a]==[r['item'] for r in b]
 groups=sorted({r['group'] for r in a});rng=np.random.default_rng(29021)
 # Sum correct and total per class within each independent group.
 def stats(rows):
  z=np.zeros((len(groups),2,2));ix={g:i for i,g in enumerate(groups)}
  for r in rows:
   c=int(r['gold']) if bench=='bff' else 0
   z[ix[r['group']],c]+=[float(r['correct']),1]
  return z
 aa,bb=stats(a),stats(b);idx=rng.integers(len(groups),size=(5000,len(groups)))
 def score(z):
  q=z[idx].sum(axis=1)
  with np.errstate(invalid='ignore',divide='ignore'):v=q[:,:,0]/q[:,:,1]
  return v.mean(axis=1) if bench=='bff' else v[:,0]
 d=score(bb)-score(aa);d=d[np.isfinite(d)]
 return list(np.quantile(d,[.025,.975]))
def main():
 m=read(HERE/'manifest.json');states=[read(p) for p in sorted((HERE/'searches').glob('*.json'))] if (HERE/'searches').exists() else []
 status=read(HERE/'status.json') if (HERE/'status.json').exists() else {'state':'running' if (HERE/'run_start.json').exists() else 'prepared'}
 complete=status['state']=='primary_complete';frozen=(HERE/'freeze.json').exists();rows=[]
 for s in states:
  p=HERE/'evaluations'/s['run']/'final-test.json'
  if not p.exists():continue
  assert frozen
  rr=read(p);a=rr['original'];b=rr[s['frozen']['id']];ci=boot(a,b,s['bench']);ba=metric(a,s['bench']);bs=metric(b,s['bench'])
  rows.append(dict(run=s['run'],bench=s['bench'],method=s['method'],seed=s['seed'],original=ba,searched=bs,delta=bs-ba,ci=ci,ordinary_original=sum(x['correct'] for x in a)/len(a),ordinary_searched=sum(x['correct'] for x in b)/len(b),invalid_original=sum(not x['valid'] for x in a),invalid_searched=sum(not x['valid'] for x in b),repaired=sum(not x['correct'] and y['correct'] for x,y in zip(a,b)),spoiled=sum(x['correct'] and not y['correct'] for x,y in zip(a,b)),n=len(a),groups=len({x['group'] for x in a}),winner=s['frozen']['id']))
  rows[-1].update(fixed_unparseable=sum(not x['valid'] and y['correct'] for x,y in zip(a,b)),fixed_wrong=sum(x['valid'] and not x['correct'] and y['correct'] for x,y in zip(a,b)),new_unparseable=sum(x['correct'] and not y['valid'] for x,y in zip(a,b)),new_wrong=sum(x['correct'] and y['valid'] and not y['correct'] for x,y in zip(a,b)))
  weight=lambda x:1/(2*sum(z['gold']==x['gold'] for z in a)) if s['bench']=='bff' else 1/len(a)
  fmt=sum(weight(x)*(int(not x['valid'] and y['correct'])-int(x['correct'] and not y['valid'])) for x,y in zip(a,b))
  rows[-1].update(format_contribution=fmt,readable_verdict_contribution=bs-ba-fmt)
 rows.sort(key=lambda r: (0 if r['bench']=='convfinqa' else 1,0 if r['method']=='grammar' else 1,r['seed']))
 direct=[]
 for seed in m['seeds']:
  pair=[r for r in rows if r['bench']=='bff' and r['seed']==seed]
  if len(pair)!=2:continue
  g,e=sorted(pair,key=lambda r:r['method']=='error')
  gr=read(HERE/'evaluations'/g['run']/'final-test.json')[g['winner']];er=read(HERE/'evaluations'/e['run']/'final-test.json')[e['winner']]
  direct.append(dict(seed=seed,delta=metric(er,'bff')-metric(gr,'bff'),ci=boot(gr,er,'bff')))
 calls=[]
 if (HERE/'calls.jsonl').exists():
  with (HERE/'calls.jsonl').open() as f:
   for line in f:
    try:calls.append(json.loads(line))
    except json.JSONDecodeError:pass # Last line may be in flight.
 billing=read(HERE/'billing.json') if (HERE/'billing.json').exists() else {}
 proposal_audit={'calls':0,'wrong_child_count':0,'eligible_children':0,'missing_or_invalid_children':0,'truncated_calls':0}
 for r in calls:
  if 'cost' not in r:continue
  proposal_audit['calls']+=1
  proposal_audit['truncated_calls']+=int(not r['response']['outputs'][0]['clean'])
  try:
   children=parse_json(r['text'])['children']
   if len(children)!=7:proposal_audit['wrong_child_count']+=1;children=[]
  except (ValueError,KeyError,TypeError):children=[]
  good=0
  for c in children:
   good+=all(isinstance(c.get(k),str) and 0<len(c[k])<=6000 and '[[Correct]]' in c[k] and '[[Incorrect]]' in c[k] for k in ['turn1','turn2'])
  proposal_audit['eligible_children']+=good;proposal_audit['missing_or_invalid_children']+=7-good
 estimate=billing.get('total_estimate',0)
 if status['state']=='running' and (HERE/'run_start.json').exists():
  cloud=(HERE/'cloud_started.json').exists()
  start=read(HERE/'cloud_started.json')['time'] if cloud else read(HERE/'run_start.json')['start']
  prior=read(HERE/'budget_reconciliation.json')['prior_modal_estimate'] if cloud else 0
  estimate=max(estimate,prior+(time.time()-start)*RATE+sum(x.get('cost',0) for x in calls))
 summary=dict(status=status,held_out=rows,method_comparison=direct,finished_generations=sum(len(s['rounds']) for s in states),planned_generations=120,cached_requests=len(calls),estimated_usd=estimate,proposal_audit=proposal_audit,updated=time.time())
 save(HERE/'summary.json',summary)

 # Split chart uses counts, not performance, and is available before selection.
 f,axs=plt.subplots(2,1,figsize=(10,2.7));splitcolors=['#28649a','#b66b13','#75559d']
 for ax,(b,parts) in zip(axs,m['parts'].items()):
  total=sum(map(len,parts.values()));left=0
  for (p,xs),c in zip(parts.items(),splitcolors):
   w=len(xs)/total*100;ax.barh([0],[w],left=left,color=c,height=.45);left+=w
  ax.set_xlim(0,100);ax.set_yticks([]);ax.set_xticks([0,25,50,75,100]);ax.set_xticklabels(['0%','25%','50%','75%','100%']);ax.set_title(('ConvFinQA' if b=='convfinqa' else 'BFF Finance')+' · '+ ' / '.join(f'{p}: {len(xs):,} ({len(xs)/total:.0%})' for p,xs in parts.items()),loc='left',fontsize=10)
 f.tight_layout();f.savefig(FIG/'e29-splits.svg',bbox_inches='tight');plt.close(f)

 curves=''
 if states:
  f,axs=plt.subplots(1,2,figsize=(11,4.4))
  for ax,b in zip(axs,['convfinqa','bff']):
   for s in states:
    if s['bench']!=b or not s['rounds']:continue
    rr=s['rounds'];p=HERE/'evaluations'/s['run']/'original-validation.json';v0=metric(read(p)['original'],b)
    ax.plot([0]+[r['generation'] for r in rr],[100*v0]+[100*r['best_validation'] for r in rr],color=COLORS[s['method']],linestyle='-' if s['seed']==2811 else '--',marker='.',label=LABELS[s['method']]+f" · {s['seed']}")
    ax.axhline(100*v0,color=COLORS['original'],ls=':',lw=1)
   ax.set_title('ConvFinQA' if b=='convfinqa' else 'BFF Finance');ax.set_xlim(0,20);ax.set_xticks([0,5,10,15,20]);ax.set_xlabel('Generation');ax.set_ylabel('Validation accuracy (%)' if b=='convfinqa' else 'Validation balanced accuracy (%)');ax.grid(alpha=.15);handles,_=ax.get_legend_handles_labels()
   if handles:ax.legend(fontsize=8,loc='upper center',bbox_to_anchor=(.5,-.23),ncol=2)
  f.tight_layout();f.savefig(FIG/'e29-validation.svg',bbox_inches='tight');f.savefig(HERE/'validation-preview.png',dpi=130,bbox_inches='tight');plt.close(f)
  curves=fig('validation','Best validation score retained so far. Orange = grammar-inspired; purple = error-guided. Solid/dashed distinguish search seeds. Gray dotted = original prompt. This selected curve can improve through validation overfitting; it is not test evidence.')
 results='<div class="take caution"><b>Held-out results pending.</b> All six searches must finish and freeze before any test call.</div>'
 if rows:
  f,axs=plt.subplots(1,2,figsize=(11,4))
  for ax,b in zip(axs,['convfinqa','bff']):
   z=[r for r in rows if r['bench']==b];pos=np.arange(len(z));ax.bar(pos-.17,[100*r['original'] for r in z],width=.34,color=COLORS['original'],label='Original');ax.bar(pos+.17,[100*r['searched'] for r in z],width=.34,color=[COLORS[r['method']] for r in z],label='Selected')
   for i,r in enumerate(z):
    ax.text(i-.17,100*r['original']+1,pct(r['original']),ha='center',fontsize=8);ax.text(i+.17,100*r['searched']+1,pct(r['searched']),ha='center',fontsize=8)
   ax.set_xticks(pos);ax.set_xticklabels([LABELS[r['method']]+f"\nseed {r['seed']}" for r in z],fontsize=8);ax.set_ylim(0,105);ax.set_ylabel('Execution accuracy (%)' if b=='convfinqa' else 'Balanced accuracy (%)');ax.set_title('ConvFinQA' if b=='convfinqa' else 'BFF Finance');ax.grid(axis='y',alpha=.15)
  f.legend(handles=[Patch(facecolor=COLORS[k],label=label) for k,label in [('original','Original prompt'),('grammar','Selected: grammar-inspired'),('error','Selected: error-guided')]],loc='upper center',bbox_to_anchor=(.5,1.06),ncol=3,frameon=False,fontsize=9)
  f.tight_layout();f.savefig(FIG/'e29-test.svg',bbox_inches='tight');f.savefig(HERE/'test-preview.png',dpi=130,bbox_inches='tight');plt.close(f)
  results=fig('test','Held-out original versus selected prompt. Gray = original; orange = grammar-inspired; purple = error-guided. The same original outputs are reused within each benchmark. Seeds share the same test questions and are not independent datasets.')
  results+='<div class="scroll"><table><tr><th>Benchmark / search</th><th>Seed</th><th>Original → selected</th><th>Change (95% interval), pp</th><th>Repairs / spoils</th><th>Invalid outputs, before → after</th></tr>'
  for r in rows:results+=f"<tr><td>{r['bench']} · {LABELS[r['method']]}</td><td>{r['seed']}</td><td>{pct(r['original'])} → <b>{pct(r['searched'])}</b></td><td>{r['delta']*100:+.1f} [{r['ci'][0]*100:+.1f}, {r['ci'][1]*100:+.1f}]</td><td>{r['repaired']} / {r['spoiled']}</td><td>{r['invalid_original']} → {r['invalid_searched']}</td></tr>"
  results+='</table></div><p class="small">Paired bootstrap: 5,000 resamples of whole source pages (ConvFinQA) or duplicate-connected components (BFF). Nominal intervals; no correction for six comparisons. Repairs/spoils count individual items; BFF primary scores weight the two gold classes equally.</p>'
  results+='<details><summary>Are gains only from output-format fixes?</summary><p>These counts separate newly readable/correct outputs from corrections to previously readable wrong answers. Both contribute to the primary score; neither alone proves improved financial reasoning.</p><div class="scroll"><table><tr><th>Search / seed</th><th>Unreadable → correct</th><th>Readable wrong → correct</th><th>Correct → unreadable</th><th>Correct → readable wrong</th></tr>'
  for r in rows:results+=f'<tr><td>{r["bench"]} · {LABELS[r["method"]]} · {r["seed"]}</td><td>{r["fixed_unparseable"]}</td><td>{r["fixed_wrong"]}</td><td>{r["new_unparseable"]}</td><td>{r["new_wrong"]}</td></tr>'
  results+='</table></div></details>'
  if complete:
   results+='<div class="take caution"><b>A substantial part of the BFF gain is output reliability.</b> For grammar-inspired search, transitions involving unreadable outputs account for <b>10.7–12.0 percentage points</b>; changes between readable wrong/correct verdicts account for the remaining <b>1.5–5.7 points</b>. For error-guided search, the corresponding contributions are <b>6.6–7.2</b> and <b>3.5–7.5 points</b>. This is a descriptive decomposition of the same balanced-accuracy gains, not an independent causal test.</div>'
  if direct:
   results+='<div class="take"><b>Direct BFF comparison: error-guided minus grammar-inspired.</b><ul>'
   for r in direct:results+=f'<li>Seed {r["seed"]}: <b>{r["delta"]*100:+.1f} pp</b>, paired 95% interval [{r["ci"][0]*100:+.1f}, {r["ci"][1]*100:+.1f}].</li>'
   results+='</ul><span class="small">Secondary, exploratory comparisons. Positive values favor error-guided search. Same items and group bootstrap; no multiplicity correction.</span></div>'
 prompts=''
 for b in ['convfinqa','bff']:
  prompts+=f'<details><summary>Original · {esc(b)}</summary><pre>{esc(json.dumps(base(m,b),indent=2,ensure_ascii=False))}</pre></details>'
 for s in states:
  if s.get('frozen'):prompts+=f'<details><summary>Selected · {esc(s["run"])} · {esc(s["frozen"]["id"])}</summary><pre>{esc(json.dumps(s["frozen"],indent=2,ensure_ascii=False))}</pre></details>'
 progress=''.join(f'<tr><td>{esc(s["run"])}</td><td>{len(s["rounds"])}/20</td><td>{pct(s["best_validation"])}</td><td>{"Frozen" if s.get("frozen") else "Searching"}</td></tr>' for s in states)
 lead='All six searches and their held-out evaluations are complete.' if complete else ('The run stopped before completion; see the status below.' if status['state']=='stopped' else 'Remote searches are in progress. Held-out results will appear after selection is frozen.')
 if frozen and not complete and status['state']=='running':lead='All six prompts are frozen. Held-out evaluation is in progress.'
 if complete:lead='BFF improves with both search methods and both seeds. The ConvFinQA positive control remains unconfirmed.'
 html_text='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E29 · Llama finance prompt evolution</title><style>
 *{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#20313f;font:16px/1.55 system-ui,sans-serif}main{max-width:1140px;margin:auto;padding:25px}header,section{background:white;border:1px solid #d9dfe5;border-radius:16px;padding:28px;margin-bottom:20px}header{border-top:6px solid #c96a08}h1{font:600 clamp(32px,5vw,52px)/1.1 Georgia,serif;max-width:900px;margin:10px 0}h2{font-size:25px;margin:0 0 14px}.eyebrow,.tag{font-size:12px;font-weight:800}.eyebrow{letter-spacing:.1em;color:#8e4a0a}.tag{display:inline-block;padding:4px 10px;border-radius:16px;background:#e5eef8;margin:4px}.finance{background:#f8e9d2}.stats,.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}.stat b{display:block;font-size:29px}.small,figcaption{font-size:13px;color:#526575}.card{padding:18px;border:1px solid #d8dfe5;border-radius:12px}.card h3{margin:3px 0 10px}.take{background:#eef3f7;border-left:4px solid #366d98;padding:12px 15px;margin-top:16px}.caution{background:#fff5e7;border-color:#bf7416}.flow{display:grid;grid-template-columns:1fr 35px 1fr 35px 1fr;align-items:center;gap:7px;margin:18px 0}.step{border:1px solid #ccd6e0;background:#f7f9fb;border-radius:10px;padding:16px}.step b{display:block}.arrow{text-align:center;font-size:25px;color:#7b8c9a}.grammar{border-top:5px solid #c96a08}.error{border-top:5px solid #7b3fa0}.original{border-top:5px solid #687581}figure{margin:20px 0}figure img{width:100%;height:auto}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid #dde3e8;text-align:left;padding:10px}th{background:#f1f5f8}.scroll{overflow:auto}details{border-top:1px solid #dbe2e8;margin-top:10px}summary{cursor:pointer;font-weight:700;padding:12px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f5f8;padding:16px;font-size:12px;max-height:500px;overflow:auto}a{color:#245c90}li{margin:7px 0}ul{padding-left:22px}@media(max-width:720px){main{padding:10px}header,section{padding:20px}.grid,.stats,.flow{grid-template-columns:1fr}.arrow{transform:rotate(90deg)}}
 </style><main>'''
 html_text+=f'<nav><a href="index.html">Report index</a> · <a href="../experiments/e29_llama_finance_evolution/PROTOCOL.md">Protocol</a> · <a href="../experiments/e29_llama_finance_evolution/summary.json">Saved summary</a></nav><header><div class="eyebrow">E29 · FINANCIAL PROMPT EVOLUTION · {esc({"primary_complete":"Complete","running":"In progress","stopped":"Stopped"}.get(status["state"],status["state"]))}</div><h1>Can a smaller Llama learn a better finance prompt?</h1><p><b>{lead}</b></p><span class="tag finance">ConvFinQA · numerical QA</span><span class="tag">BFF Finance · correctness judging</span><span class="tag">Llama 3.2 · 3B</span><div class="stats"><div class="stat"><b>{summary["finished_generations"]}/120</b><span class="small">completed generations, six searches</span></div><div class="stat"><b>{len(calls):,}</b><span class="small">cached remote requests</span></div><div class="stat"><b>${estimate:.2f} / $20</b><span class="small">conservative estimate / new cap</span></div></div><div class="take caution"><b>Method-inspired pilot.</b> The paper used 50 candidates per generation; we use eight. This can test plausibility, but is not an exact replication or a cross-split confirmation.</div></header>'
 if status['state']=='stopped':html_text+=f'<section><h2>Run status</h2><pre>{esc(json.dumps(status,indent=2))}</pre></section>'
 if complete:
  html_text+='<section><h2>The finding in three lines</h2><ul><li>✅ <b>BFF:</b> original balanced accuracy <b>47.2%</b> → <b>60.7–63.6%</b> with grammar-inspired search, and <b>57.9–61.2%</b> with error-guided search. All four nominal paired 95% intervals exclude zero.</li><li>🟡 <b>No clear winning search method:</b> the direct method comparison is inconclusive in both seeds. Many error-guided proposals were rejected.</li><li>⚠️ <b>ConvFinQA:</b> <b>7.3% → 8.3–10.2%</b>; both intervals include zero. Our original-prompt baseline also falls far below the paper’s reported 34.5%, so this is not a validated replication.</li></ul><p class="take"><b>Next useful control:</b> compare against a shortened original prompt with a fixed verdict format on new grouped splits. This would separate output-format robustness from a stronger judging procedure. Two search seeds on one split do not establish cross-split generalization.</p><p class="small"><a href="../experiments/e29_llama_finance_evolution/verification.json">Final artifact verification</a>: all 120 generations, all six frozen selections, and all 1,420 unique held-out requests checked against their raw outputs.</p></section>'
 html_text+='''<section><h2>Why this experiment comes next</h2><div class="flow"><div class="step"><b>Earlier Qwen results</b>Rubric evolution did not reliably improve our finance judge.</div><div class="arrow">→</div><div class="step"><b>Check model + task</b>Try a smaller Llama on a financial answering task where the paper reported gains.</div><div class="arrow">→</div><div class="step"><b>Test transfer to judging</b>Compare grammar-inspired and error-guided evolution on the same Llama–BFF setup.</div></div><p class="take"><b>Question:</b> does evolution improve judging, or does its benefit depend on answering from supplied financial evidence?</p><p class="small">Inspiration: <a href="https://journals.sagepub.com/doi/10.3233/FAIA251378">Grammar-Guided Evolutionary Search for Discrete Prompt Optimisation (ECAI 2025)</a>. It evolves constrained prompt edits and selects on labeled examples. We borrow the search structure; see <a href="https://arxiv.org/html/2507.10326v1">the paper and appendices</a> for the full published method.</p></section>'''
 html_text+='''<section><h2>Three comparisons</h2><div class="grid"><div class="card grammar"><span class="tag finance">ConvFinQA</span><h3>1 · Positive-control attempt</h3><ul><li>Original paper prompt + five retrieved training demonstrations.</li><li>Grammar-inspired edits; Llama paraphrases text.</li></ul><div class="take">Score: executed numerical answer accuracy.</div></div><div class="card grammar"><span class="tag">BFF</span><h3>2 · Grammar-inspired judge</h3><ul><li>Original BFF judge instructions; no reference answers.</li><li>Reorder, shorten, paraphrase, remove, duplicate or cross over prompt sections.</li></ul><div class="take">Score: balanced correctness accuracy.</div></div><div class="card error"><span class="tag">BFF</span><h3>3 · Error-guided judge</h3><ul><li>Same original instructions, data and judging model.</li><li>120B proposes edits from up to four training failures and two successes.</li></ul><div class="take">Same candidate-evaluation budget; different editor.</div></div></div></section>'''
 html_text+='''<section><h2>The search loop</h2><div class="flow"><div class="step"><b>📚 Propose eight prompts</b>Keep the validation elite; create seven children. Two seeds per condition.</div><div class="arrow">→</div><div class="step"><b>Score 20 training examples</b>Same sampled batch for every candidate in this generation. Select its best candidate.</div><div class="arrow">→</div><div class="step"><b>Check full validation set</b>Keep a new elite only for a strict improvement. Repeat for 20 generations.</div></div><div class="take"><b>Then freeze all six winners → evaluate original and selected prompts once on test.</b> Test labels never teach the optimizer or select a prompt.</div><p class="small">Parents come from training-score tournaments. Grammar search recombines and edits sections. Error-guided search uses labeled feedback and GPT-OSS-120B at temperature 1. The Llama judge always uses temperature 0 and a 2,048-token output cap. Equal main evaluation budgets do not imply equal optimizer costs.</p>'''+fig('splits','Number of scored items in each fixed partition. Blue = training, orange = validation, purple = test. ConvFinQA groups whole financial report pages; BFF groups connected duplicate conversations/questions/answers.')+'''<p class="small">BFF counts responses, not independent question families: 51 / 12 / 16 groups. ConvFinQA has 1,587 / 109 / 109 page groups. Two search seeds share one split. BFF’s historical test set was seen in previous research; it is held out from this search, not a fresh research-wide confirmation.</p></section>'''
 html_text+='<section><h2>Search and validation progress</h2><p class="take caution"><b>Baseline check:</b> the original ConvFinQA prompt scored 24/216 (11.1%) on this validation split; 73 outputs did not yield a valid executable Formula. This is below the paper’s reported 34.5% test baseline in a different setup. Conversation targeting, retrieval, formatting and splits differ, so this run cannot establish a matched replication.</p>'+curves+'<div class="scroll"><table><tr><th>Search</th><th>Generations</th><th>Best validation</th><th>Status</th></tr>'+progress+'</table></div></section><section><h2>Held-out original versus searched performance</h2>'+results+'</section>'
 if proposal_audit['calls']:
  html_text+=f'<section><h2>Optimizer output audit</h2><p><b>{proposal_audit["eligible_children"]} of {proposal_audit["calls"]*7} requested children passed the count, length and verdict-label requirements.</b> Rejected children retained their parent’s prompt.</p><ul><li>{proposal_audit["wrong_child_count"]}/{proposal_audit["calls"]} calls returned the wrong number of children.</li><li>{proposal_audit["truncated_calls"]}/{proposal_audit["calls"]} optimizer outputs ended incompletely.</li></ul><div class="take caution"><b>This limits the method comparison.</b> Error-guided search used many repeated parents after rejected proposals. Treat its results as this implementation’s outcome, not a clean comparison of the potential of error feedback versus grammar search.</div></section>'
 html_text+='<section><h2>Prompts and reproducibility</h2><details><summary>Exact baseline and selected prompt structures</summary>'+prompts+'</details><details><summary>Reproduction and limitations</summary><p>All request messages, raw outputs, token counts, candidate ancestry and selection records are stored in <a href="../experiments/e29_llama_finance_evolution/">the experiment directory</a>. Rebuild with report.py; it makes no model calls.</p><ul>'+''.join('<li>'+esc(x)+'</li>' for x in m['limitations'])+'</ul><p>Invalid verdicts count as wrong. ConvFinQA uses the pinned official DSL interpreter; the free-text Answer field does not override an incorrect Formula. Cached judgments are reused only when the full request hash matches.</p></details></section>'
 html_text+=f'<footer class="small">Updated {time.strftime("%Y-%m-%d %H:%M:%S %Z")}. Cost is an estimate, not an invoice. Sources: <a href="https://github.com/czyssrs/ConvFinQA">ConvFinQA data and evaluator</a> · <a href="https://arxiv.org/html/2503.05061v4">BFF judging instructions</a> · <a href="../experiments/e29_llama_finance_evolution/sources/provenance.json">Pinned provenance</a>.</footer></main></html>'
 tmp=OUT.with_suffix('.tmp');tmp.write_text(html_text);tmp.replace(OUT)
 print(json.dumps({k:v for k,v in summary.items() if k!='held_out'}))
if __name__=='__main__':main()
