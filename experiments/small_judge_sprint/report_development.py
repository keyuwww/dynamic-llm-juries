"""Offline readable development reports; source-group bootstrap, no locked test."""
import json,html
from pathlib import Path
import pandas as pd,numpy as np
from eligibility import frame
H=Path(__file__).parent;R=H.parents[1]/'reports/small-judge-sprint';R.mkdir(exist_ok=True)
def read(p):return [json.loads(x) for x in p.open()] if p.exists() else []
CSS='''body{font:16px/1.55 system-ui;color:#203247;background:#f4f7fb;margin:0}main{max-width:1100px;margin:auto;padding:36px 24px}h1{font-size:36px;line-height:1.15}h2{margin-top:35px}a{color:#175bb5}.card{background:white;border:1px solid #dbe4ee;border-radius:14px;padding:20px;margin:18px 0}.warn{border-left:6px solid #c47b16;background:#fff5de}.good{color:#087e62}.bad{color:#b24143}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:9px;border-bottom:1px solid #e1e7ee}.scroll{overflow:auto}.tag{color:#83540f;font-weight:bold}small{color:#52657a}svg{width:100%;height:auto}details{margin:15px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.5 ui-monospace}'''
CSS+='''*{box-sizing:border-box}img{max-width:100%;height:auto}pre{max-width:100%}table{max-width:100%}@media(max-width:700px){main{padding:24px 16px}h1{font-size:29px}td,th{padding:8px}.scroll{max-width:100%}}'''
def interval(d,base=None):
 d=d.copy()
 if base is not None:
  d=d.merge(base[['item_key','correct']],on='item_key',suffixes=('','_base'));d['value']=d.correct.astype(float)-d.correct_base.astype(float)
 else:d['value']=d.correct.astype(float)
 g=d.groupby('group').value.agg(['sum','count']);rng=np.random.default_rng(42);ids=rng.integers(0,len(g),(10000,len(g)));a=g['sum'].to_numpy();n=g['count'].to_numpy();v=a[ids].sum(1)/n[ids].sum(1);return d.value.mean(),*np.quantile(v,[.025,.975])
def scatter(rows):
 out=['<svg viewBox="0 0 1040 360" role="img" aria-label="Cost versus accuracy by model and procedure">']
 for i,b in enumerate(['bffpair','alpacafarm']):
  q=[x for x in rows if x['bench']==b];left=65+i*510;mx=max(x['cost'] for x in q)*1.1
  out.append(f'<text x="{left}" y="22" font-size="19">{b}</text>')
  for a in [.5,.6,.7,.8,.9]:
   y=300-(a-.5)*550;out.append(f'<path d="M {left} {y} h 400" stroke="#dce4ed"/><text x="{left-8}" y="{y+4}" text-anchor="end" font-size="12">{a:.0%}</text>')
  for x in q:
   px=left+400*x['cost']/mx;py=300-(x['acc']-.5)*550;col='#087e62' if 'lora' in x['model'] else '#b17a16' if '120' in x['model'] else '#2966b5';name=html.escape(x['label']);out.append(f'<circle cx="{px}" cy="{py}" r="6" fill="{col}" opacity=".8"><title>{name}: {x["acc"]:.2%}; ${x["cost"]:.3f}/1,000</title></circle>')
  out.append(f'<text x="{left}" y="335" font-size="12">Runtime $/1,000: 0 → {mx:.2f} · hover for details</text>')
 return ''.join(out)+'</svg>'
def build(kind):
 if kind=='playbook':
  d=pd.DataFrame([x for x in read(H/'inference/evaluations.jsonl') if x['phase']=='playbook_validation']);d['mode']=d['candidate'];d['n_out']=d.output_tokens;title='Can cached failures become a useful judging playbook?';intro='Compact lessons did not reliably fix finance judging. Preference judging showed a modest 9B gain, while the same constrained memory hurt 4B. Transfer across model sizes cannot be assumed.';base_mode='standard';outname='02-playbooks.html'
 else:
  d=pd.DataFrame(read(H/'distillation/validation_predictions.jsonl'));title='Can a 4B judge learn from cached labels and teachers?';intro='The first label-only checkpoint improves finance agreement over the same base 4B prompt. Longer training reduces that gain. Teacher explanations do not yet beat the label-only control. Expanded-data checkpoints are evaluated as they become available.';base_mode='normal';outname='03-distillation.html'
 d=frame(d)
 if d.empty:return
 rows=[];tables=[]
 for b in ['bffpair','alpacafarm']:
  base=d[(d.bench==b)&(d.model=='qwen3.5-4b')&(d['mode']==base_mode)];table=['<h2>'+b+'</h2><div class="scroll"><table><tr><th>Model / condition</th><th>Accuracy [group 95% CI]</th><th>Δ vs base 4B [CI]</th><th>Runtime $/1,000</th><th>Output tokens</th><th>Valid decision</th></tr>']
  for (model,mode),z in d[d.bench==b].groupby(['model','mode'],sort=False):
   acc,lo,hi=interval(z);delta,dl,dh=interval(z,base);cost=z.cost.mean()*1000;label=model+' · '+mode;rows.append(dict(bench=b,model=model,label=label,acc=acc,lo=lo,hi=hi,delta=delta,delta_lo=dl,delta_hi=dh,cost=cost,n=len(z),groups=z.group.nunique()));col='good' if dl>0 else 'bad' if dh<0 else '';table.append(f'<tr><td><b>{html.escape(label)}</b><br><small>{len(z)} presentations / {z.group.nunique()} groups</small></td><td>{acc:.1%} [{lo:.1%}, {hi:.1%}]</td><td class="{col}">{100*delta:+.1f} pp [{100*dl:+.1f}, {100*dh:+.1f}]</td><td>${cost:.3f}</td><td>{z.n_out.mean():.0f}</td><td>{z.valid.mean():.1%}</td></tr>')
  tables.append(''.join(table)+'</table></div>')
 text=f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{CSS}</style><main><p class="tag">Development evidence · locked test not scored</p><h1>{title}</h1><div class="card"><b>{intro}</b></div><div class="card warn"><u>These are validation results used to choose methods.</u> Confidence intervals resample source-question groups, retaining all response pairs and both orders. They are unadjusted for multiple exploratory comparisons. After canonical-question overlap exclusions, Alpaca has fifty-six validation instructions. BFF has only twelve validation questions: presentation counts greatly overstate independent sample size. A point-estimate win is not proof of matching the larger judge.</div><h2>Accuracy and deployment cost</h2><p>Green: trained 4B; blue: base small models; gold: 120B. Runtime prices use recorded input/output tokens and current configured API rates. Training costs are separate.</p><div class="card">{scatter(rows)}</div>'+''.join(tables)
 if kind=='playbook':
  text+='<h2>Method and risks</h2><ul><li>One 120B curator reads training examples with correct and incorrect cached rationales; creates two compact memories.</li><li>A second constrained rewrite removes example constants, unsupported fixed rules, and extra task objectives.</li><li>Same-model ablations compare standard, manual checklist, raw principles, raw checks and constrained actions.</li><li><b>Raw memories contained copied numerical rules and objective drift.</b> Any accuracy gain from them needs separate factual review.</li><li>This is a compact memory pilot inspired by reflective methods; it is not a reproduction of ACE or GEPA.</li></ul>'
  for p in sorted((H/'playbook').glob('*_constrained.json')):text+='<details><summary>'+p.stem+'</summary><pre>'+html.escape(json.dumps(json.loads(p.read_text())['artifact'],indent=2))+'</pre></details>'
 else:
  led=read(H/'distillation/training_ledger.jsonl');text+='<h2>What changes in the model?</h2><ul><li><b>Real weight adaptation:</b> rank-sixteen LoRA, Qwen 4B, assistant-only supervised loss, learning rate 0.0001; checkpoints after each of two epochs.</li><li><b>Matched 230-example comparison:</b> labels versus correct cached teacher rationale, same source questions and prompt. Label targets include an empty rationale; teacher targets include an abbreviated explanation.</li><li><b>Expanded control:</b> 1,202 labeled presentations outside the frozen validation and locked test groups.</li><li>Teacher verdict correctness does not certify its explanation. The answer token precedes the rationale, so this is auxiliary explanation learning, not reasoning-before-decision.</li><li>Shorter outputs explain part of the saving. The prompted verdict-only base model still generates explanations; a forced-short control is needed before attributing the full efficiency gain to training.</li><li>Training API prices count the full processed sequence, including masked input. Reserved training spend so far: <b>$'+f'{sum(x["cost_upper"] for x in led):.4f}'+'</b>; this excludes future steps and storage.</li></ul>'
 text+='<h2>Reproducibility</h2><p>All prompts, tokens, parsed decisions, private checkpoint paths, split IDs and cost records remain under <code>experiments/small_judge_sprint/</code>. Gold labels are scored locally and never sent with current validation questions. No locked-test selection is performed by this report.</p><p><a href="01-cached-audit.html">Cached audit</a> · <a href="02-playbooks.html">Playbooks</a> · <a href="03-distillation.html">Distillation</a></p></main>'
 (R/outname).write_text(text);(H/(kind+'_development_metrics.json')).write_text(json.dumps(rows,indent=2));print(outname,len(rows))
if __name__=='__main__':
 for kind in ['playbook','distillation']:build(kind)
