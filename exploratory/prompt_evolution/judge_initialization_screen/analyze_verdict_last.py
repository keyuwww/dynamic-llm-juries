"""Apply the predeclared continuation gate; never makes model calls."""
from pathlib import Path
import json,sqlite3,hashlib
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).parent/'results/v2_verdict_last'
def analyze():
 m=json.loads((OUT/'manifest.json').read_text());status=json.loads((OUT/'summary.json').read_text())
 if not status['complete']:return dict(complete=False,completed=status['completed'])
 rows=json.loads((OUT/'parsed_results.json').read_text());assert len(rows)==2240 and len({r['hash'] for r in rows})==2240
 db=sqlite3.connect(OUT/'cache.sqlite');assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0
 assert abs(db.execute('select sum(cost) from calls').fetchone()[0]-status['cost'])<1e-8
 assert hashlib.sha256((Path(__file__).parent/'run_verdict_last.py').read_bytes()).hexdigest()==m['code_sha256']
 def ba(rs):return sum(sum(r['correct'] for r in rs if r['gold']==g)/sum(r['gold']==g for r in rs) for g in (0,1))/2
 result=[]
 for model in m['models']:
  for condition in m['conditions']:
   z=[r for r in rows if r['model']==model and r['condition']==condition];scores={cat:ba([r for r in z if r['category']==cat]) for cat in ['finance','math','code']}
   scores['rewardbench']=(scores['math']+scores['code'])/2
   result.append(dict(model=model,condition=condition,**scores,valid_by_category={cat:sum(r['valid'] for r in z if r['category']==cat)/sum(r['category']==cat for r in z) for cat in ['finance','math','code']}))
 lookup={(r['model'],r['condition']):r for r in result}
 ref=lookup['9b','original_reference'];baseline_ok=abs(ref['finance']-.75)<=.05 and abs(ref['rewardbench']-.9625)<=.05
 gates={}
 for model in m['models']:
  d=lookup[model,'D_published'];comparisons={f'{metric}_D_minus_{c}':d[metric]-lookup[model,c][metric] for metric in ['finance','rewardbench'] for c in ['A_empty','B_minimal']}
  valid=all(v>=.95 for v in d['valid_by_category'].values())
  gates[model]=dict(passed=baseline_ok and valid and all(v>1e-10 for v in comparisons.values()),baseline_reference_matches=baseline_ok,published_verdict_validity_passed=valid,contrasts=comparisons)
 final=dict(complete=True,audit_passed=True,paid_cost=status['cost'],matched_items=160,baseline_reference_matches=baseline_ok,results=result,gates=gates,eligible_models=[k for k,v in gates.items() if v['passed']],rule=m['continuation_gate'],next_step='Proceed to authorized evolution only for eligible models; otherwise do not launch evolution under this conditional instruction.')
 (OUT/'gate_analysis.json').write_text(json.dumps(final,indent=2))
 p=ROOT/'reports/judge-initialization-screen-verdict-last.html';text=p.read_text();table='<section id="gate-analysis"><h2>Continuation decision</h2><p><b>Eligible models: '+(', '.join(final['eligible_models']) or 'none')+'</b>. Training-only predeclared gate; no test outcomes used.</p><pre>'+json.dumps(gates,indent=2)+'</pre><table><tr><th>Condition</th><th>4B finance</th><th>9B finance</th><th>4B math/Python</th><th>9B math/Python</th></tr>'
 for c in m['conditions']:
  table+='<tr><td>'+c+'</td>'+''.join('<td>'+f'{100*lookup[model,c][metric]:.2f}%'+'</td>' for metric in ['finance','rewardbench'] for model in ['4b','9b'])+'</tr>'
 table+='</table><p>All scores count invalids as incorrect. Three search seeds and a held-out evaluation are only part of the later evolution stage, not this screen. A failure to find the expected ordering is a result, not permission to tune the screen until it passes.</p></section>'
 import re
 text=re.sub(r'<section id="gate-analysis">.*?</section>','',text,flags=re.S);text=text.replace('<h1>Judge initialization: sensitivity screen</h1>','<h1>Judge initialization: sensitivity screen</h1>'+table);p.write_text(text)
 return final
if __name__=='__main__':print(json.dumps(analyze(),indent=2))
