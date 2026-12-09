"""Offline descriptive analysis. Frozen primary parser remains unchanged."""
import collections,itertools,json,re,sqlite3,html,hashlib
from pathlib import Path
HERE=Path(__file__).parent;OUT=HERE/'results/v1';ROOT=HERE.parents[1]
m=json.loads((OUT/'manifest.json').read_text());status=json.loads((OUT/'status.json').read_text());rows=json.loads((OUT/'parsed_results.json').read_text());byhash={r['hash']:r for r in rows};db=sqlite3.connect(OUT/'cache.sqlite')
assert status['complete'] and len(rows)==2240 and len(byhash)==2240
assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0
assert abs(db.execute('select sum(cost) from calls').fetchone()[0]-status['cost'])<1e-8
assert m['code_sha256']==hashlib.sha256((HERE/'run.py').read_bytes()).hexdigest()
secondary={};diag=collections.Counter()
for payload, in db.execute('select payload from calls'):
 rec=json.loads(payload);r=byhash[rec['hash']];model=r['model'];cond=r['condition'];text=rec['response']['outputs'][0]['text']
 if cond=='original_reference':
  diag[model,'reference_valid']+=r['valid'];diag[model,'reference_capped']+=rec['response']['n_out']>=512
 else:
  match=re.match(r'^\s*\{\s*"verdict"\s*:\s*"(Correct|Incorrect)"\s*,',text)
  usable=bool(match) and len(re.findall(r'"verdict"\s*:',text))==1
  secondary[r['hash']]=dict(valid=usable,pred=int(match[1]=='Correct') if usable else None)
  diag[model,'first_field_usable']+=usable
summary=[];sensitivity=[]
for model in m['models']:
 primary=[r for r in rows if r['model']==model and r['condition']!='original_reference']
 lookup={(r['condition'],r['item']):r for r in primary}
 for cond in m['rubrics']:
  group=[r for r in primary if r['condition']==cond];scores={};post={}
  for cat in ['finance','math','code']:
   rs=[r for r in group if r['category']==cat]
   scores[cat]=sum(r['correct'] for r in rs)/len(rs)
   post[cat]=sum(secondary[r['hash']]['valid'] and secondary[r['hash']]['pred']==r['gold'] for r in rs)/len(rs)
  summary.append(dict(model=model,condition=cond,finance=scores['finance'],math=scores['math'],code=scores['code'],rewardbench=(scores['math']+scores['code'])/2,posthoc_finance=post['finance'],posthoc_rewardbench=(post['math']+post['code'])/2))
 for name,cs in [('all_six',list(m['rubrics'])),('paraphrases',['D_published','P1_paraphrase','P2_paraphrase'])]:
  n=flips=0
  for a,b in itertools.combinations(cs,2):
   for x in m['items']:
    ra,rb=lookup[a,x['key']],lookup[b,x['key']]
    if ra['valid'] and rb['valid']:n+=1;flips+=ra['pred']!=rb['pred']
  sensitivity.append(dict(model=model,comparison=name,flips=flips,valid_paired_comparisons=n,rate=flips/n))
 diag[model,'primary_valid']=sum(r['valid'] for r in primary);diag[model,'primary_full_json']=sum(r['full_json'] for r in primary);diag[model,'primary_total']=len(primary)
result=dict(audit_passed=True,complete=True,cost=status['cost'],accuracy=summary,sensitivity=sensitivity,diagnostics={f'{a}/{b}':v for (a,b),v in diag.items()},secondary_policy='Post hoc: accept a unique, completed first verdict field even when the rest of JSON is malformed; not the frozen primary parser. No calls rerun.')
(OUT/'comparative_analysis.json').write_text(json.dumps(result,indent=2))
fmt=lambda v:f'{100*v:.1f}%'
parts=['<section id="comparative-analysis"><h2>Main findings · offline analysis</h2><p><b>Complete: 2,240 saved calls, $0.8475 total, zero pending requests.</b> These are training-only exploratory results on 80 finance and 80 RewardBench responses (40 math, 40 code), not held-out generalization or evolution results.</p><ul><li><b>4B is more prompt-sensitive descriptively:</b> valid-pair disagreement is 4.71% versus 2.62% for 9B; for the published rubric and its two paraphrases, 4.24% versus 1.78%. These dependent pairwise comparisons are descriptive, not independent trials or a significance test.</li><li><b>Published instructions do not win:</b> task-only A beats D for 4B finance by 6.25 points and RewardBench by 2.5 points under the frozen parser. For 9B, B beats D finance by 5 points; RewardBench is partly confounded by JSON failures.</li><li><b>Size does not guarantee higher score:</b> 4B matches or exceeds 9B in most conditions on this sample, especially code. This does not establish a general model ranking.</li></ul><h3>Primary balanced accuracy · invalid outputs count as incorrect</h3><table><tr><th>Start</th><th>4B finance</th><th>9B finance</th><th>4B RewardBench</th><th>9B RewardBench</th></tr>']
for cond in m['rubrics']:
 a=next(r for r in summary if r['model']=='4b' and r['condition']==cond);b=next(r for r in summary if r['model']=='9b' and r['condition']==cond)
 parts.append('<tr><td>'+html.escape(cond)+'</td>'+''.join('<td>'+fmt(v)+'</td>' for v in [a['finance'],b['finance'],a['rewardbench'],b['rewardbench']])+'</tr>')
parts.append('</table><p>RewardBench is the equal mean of math and Python balanced accuracy. This sampled dataset is class-balanced within each category. One finance judgment is 1.25 points; one math/code judgment is 2.5 category points.</p><h3>Output assumptions: partly supported, not fully met</h3><ul><li><b>Usable primary verdicts:</b> 4B 949/960 (98.9%); 9B 920/960 (95.8%). Complete valid JSON: 935/960 (97.4%) and 908/960 (94.6%).</li><li><b>Math remains problematic:</b> usable primary rates are 95.4% for 4B and 86.3% for 9B. Some responses have malformed endings despite a readable first verdict. A requested short reason does not guarantee valid syntax or length.</li><li><b>Post-hoc first-field extraction:</b> a unique completed first verdict is readable in 956/960 4B and 960/960 9B primary outputs. This was not the frozen parser; do not silently substitute these results.</li><li><b>Legacy reference is cap-limited:</b> 128/160 4B and 124/160 9B original-message responses hit the 512-token cap. Only 32/160 and 36/160 have a parsed final marker. Do not interpret their 15–25% end-to-end scores as cognitive accuracy or evidence that JSON improves reasoning. The predeclared model gate based on this reference is inconclusive because of format/cap failure.</li></ul><details><summary>Post-hoc sensitivity to the parser: first-verdict extraction</summary><table><tr><th>Start</th><th>4B finance</th><th>9B finance</th><th>4B RewardBench</th><th>9B RewardBench</th></tr>')
for cond in m['rubrics']:
 a=next(r for r in summary if r['model']=='4b' and r['condition']==cond);b=next(r for r in summary if r['model']=='9b' and r['condition']==cond)
 parts.append('<tr><td>'+html.escape(cond)+'</td>'+''.join('<td>'+fmt(v)+'</td>' for v in [a['posthoc_finance'],b['posthoc_finance'],a['posthoc_rewardbench'],b['posthoc_rewardbench']])+'</tr>')
parts.append('</table><p>Notably 9B RewardBench is 66.25% for both A and D under this diagnostic parser, versus a 1.25-point difference under the primary parser. Some apparent initialization effects are output-format effects.</p></details><h3>Decision for the proposed search</h3><p>4B is a reasonable primary candidate: competent on this sample and more responsive to instructions. Retain 9B as the matched comparator if testing a model-size interaction. First freeze a safer output policy (prefer constrained JSON if supported, or a strict standalone verdict first line plus separate short reason), and verify it without selecting prompts on test performance. Do not launch evolution or change the frozen screen parser based on these results without a new versioned protocol. The original hypothesis about smaller-model sensitivity is descriptively supported; the hypothesis that sensitivity yields greater evolutionary gains remains untested.</p></section>')
p=ROOT/'reports/judge-initialization-screen.html';text=p.read_text();text=re.sub(r'<section id="comparative-analysis">.*?</section>','',text,flags=re.S);text=text.replace('<h1>Judge initialization: sensitivity screen</h1>','<h1>Judge initialization: sensitivity screen</h1>'+''.join(parts));p.write_text(text)
print(json.dumps(dict(audit_passed=True,completed=2240,cost=status['cost'],sensitivity=sensitivity)))
