"""Offline audit; no model calls. Existing held-out results are exploratory evidence."""
import json,sys,re
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).parent/'audit';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'experiments/llm_mediated_router'))
from run import load_data
metrics=json.loads((ROOT/'experiments/judge_evolution/results/baseline_v3/report_metrics.json').read_text())
rows=[]
for b in ['bffpair','alpacafarm']:
 data=load_data(b)
 for model in data[0]['judges']:
  flags=np.array([x['judges'][model]['verdict']==x['gold'] and bool(x['judges'][model]['source_parsed']) for x in data]);costs=np.array([x['judges'][model]['cost'] or 0 for x in data]);rows.append(dict(bench=b,model=model,n=len(data),groups=len({x['group'] for x in data}),accuracy=float(flags.mean()),historical_cost_per_1000=float(costs.mean()*1000),parse_rate=float(np.mean([bool(x['judges'][model]['source_parsed']) for x in data]))))
pd.DataFrame(rows).to_csv(OUT/'historical_full_cache.csv',index=False)
conditions=metrics['conditions'];audit=[]
for b in ['bffpair','alpacafarm']:
 q=[c for c in conditions if c['bench']==b];frontier=[]
 for c in q:
  dominated=any(d['accuracy']>=c['accuracy'] and d['mean_cost']<=c['mean_cost'] and (d['accuracy']>c['accuracy'] or d['mean_cost']<c['mean_cost']) for d in q)
  if not dominated:frontier.append({'model':c['model'],'condition':c['condition'],'accuracy':c['accuracy'],'cost_per_1000':1000*c['mean_cost']})
 audit.append(dict(bench=b,frontier=frontier))
(OUT/'metrics.json').write_text(json.dumps({'historical':rows,'baseline_frontiers':audit,'new_spend':0,'caveats':['Historical costs are original recorded prices, not repriced current deployment cost.','Prior held-out results have been examined and are now development evidence for new directions.','Frontier uses point estimates, not statistically established dominance.']},indent=2))
from html import escape
css=re.search(r'<style>(.*?)</style>',(ROOT/'reports/judge-evolution-baseline.html').read_text(),re.S).group(1)
html=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Small judge sprint — cached audit</title><style>'+css+'</style><main><div class="eyebrow">Sprint direction 01 · no new inference</div><h1>Where is the cost-efficient opportunity?</h1><div class="card banner"><b>Starting recommendation:</b> distinguish a useful verification capability from an expensive swarm. The baseline provides no evidence that rubric mutations beat the manual checklist. Two-call small models can cost more than a direct 120B call. Improve evidence quality and conditional computation before scaling agent count.</div><h2>Previous baseline point-estimate frontiers</h2>']
svg=['<div class="card"><svg viewBox="0 0 1000 330" role="img" aria-label="Cached baseline cost accuracy frontier">']
for i,b in enumerate(['bffpair','alpacafarm']):
 q=[c for c in conditions if c['bench']==b];x0=65+490*i;xmax=max(c['mean_cost'] for c in q)*1200
 svg.append(f'<text x="{x0}" y="25" font-size="17">{b}</text>')
 for y in [.5,.6,.7,.8,.9]:
  yy=270-(y-.5)*500;svg.append(f'<line x1="{x0}" x2="{x0+370}" y1="{yy}" y2="{yy}" stroke="#dce4ed"/><text x="{x0-5}" y="{yy+4}" text-anchor="end" font-size="11">{100*y:.0f}%</text>')
 for c in q:
  col={'qwen3.5-4b':'#087d61','qwen3.5-9b':'#2258b7','gpt-oss-120b':'#b87a18'}[c['model']];xx=x0+c['mean_cost']*1000/xmax*370;yy=270-(c['accuracy']-.5)*500
  svg.append(f'<circle cx="{xx}" cy="{yy}" r="5" fill="{col}"><title>{c["model"]} {c["condition"]}: {100*c["accuracy"]:.1f}%, ${c["mean_cost"]*1000:.2f}/1000</title></circle>')
 svg.append(f'<text x="{x0}" y="300" font-size="12">Runtime cost: $0 → ${xmax:.2f} per 1,000 items</text>')
svg.append('</svg><p>Green: 4B; blue: 9B; gold: 120B. Hover over points for procedure details.</p></div>');html.append(''.join(svg))
for a in audit:
 html.append('<h3>'+a['bench']+'</h3><ul>')
 for c in a['frontier']:html.append(f'<li><b>{c["model"]} · {c["condition"]}</b>: {100*c["accuracy"]:.2f}% at ${c["cost_per_1000"]:.2f}/1,000 items.</li>')
 html.append('</ul>')
html.append('<h2>Full historical cached judge coverage</h2><p>Original recorded cost basis; do not mix with current prices. Missing parsed verdicts count incorrect.</p><div class="scroll"><table><tr><th>Benchmark</th><th>Judge</th><th>Items / groups</th><th>Accuracy</th><th>Parse rate</th><th>Historical $/1,000</th></tr>')
for r in rows:html.append(f'<tr><td>{r["bench"]}</td><td>{r["model"]}</td><td>{r["n"]} / {r["groups"]}</td><td>{100*r["accuracy"]:.1f}%</td><td>{100*r["parse_rate"]:.1f}%</td><td>${r["historical_cost_per_1000"]:.2f}</td></tr>')
html.append('</table></div><h2>Implications for the next experiments</h2><ul><li><b>Constrain numerical assumptions:</b> the evolved BFF workflow introduced an arbitrary 5% discount rate. Test explicit evidence extraction and executed calculations rather than longer unchecked reasoning.</li><li><b>Preserve domain objectives:</b> the AlpacaFarm workflow overweighted factual correctness. Compare preference-aware and correctness-specific playbooks.</li><li><b>Distill collaboration into one call:</b> explore compact cached lessons; any one-call memory method remains context adaptation, not weight training.</li><li><b>Evaluate conditional computation:</b> add a second check only using observable uncertainty, validated with group splits. Never route using evaluation correctness labels.</li></ul><p><u>Exploratory audit.</u> Baseline test sets have now been inspected. Further reuse is development, not confirmation. Grouped resampling and additional disjoint evaluations are required before strong conclusions.</p></main>')
(ROOT/'reports/small-judge-sprint/01-cached-audit.html').write_text('\n'.join(html))
print(json.dumps(audit,indent=2))
