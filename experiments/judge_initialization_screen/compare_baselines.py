"""Offline matched-item comparison to the prior original-prompt baseline."""
import collections,json,sqlite3,statistics,zlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];screen=ROOT/'experiments/judge_initialization_screen/results/v1';old=ROOT/'experiments/judge_evolution_published/results/train_fit_rewardbench_v2'
m=json.loads((screen/'manifest.json').read_text());cats={x['key']:x['category'] for x in m['items']};rows=[]
for p in (old/'evaluations').glob('*__baseline/original_test_qwen3.5-9b.json'):rows+=json.loads(p.read_text())
assert len({r['item'] for r in rows})==len(rows)==2021
matched=[r for r in rows if r['item'] in cats];assert len(matched)==160
allcats={x['key']:x['category'] for x in json.loads((old/'manifest.json').read_text())['items']}
def metrics(rs):
 scores={}
 for cat in ['finance','math','code']:
  xs=[r for r in rs if allcats[r['item']]==cat]
  scores[cat]=sum(sum(r['correct'] for r in xs if r['gold']==g)/sum(r['gold']==g for r in xs) for g in (0,1))/2
 scores['rewardbench']=(scores['math']+scores['code'])/2;return scores
c=sqlite3.connect('file:'+str(old/'cache.sqlite')+'?mode=ro',uri=True);tokens=collections.defaultdict(list)
for r in matched:
 rec=json.loads(zlib.decompress(c.execute('select payload from calls where hash=?',(r['hash'],)).fetchone()[0]));tokens[cats[r['item']]].append(rec['response']['n_out'])
result=dict(model='Qwen/Qwen3.5-9B',prior_all=metrics(rows),prior_matched=metrics(matched),matched_valid=all(r['valid'] for r in matched),prior_max_tokens=8192,screen_max_tokens=512,prior_output_tokens={k:dict(mean=statistics.mean(v),over512=sum(n>512 for n in v),n=len(v)) for k,v in tokens.items()},note='Screen changes harness, output order, requested explanation length and token cap; cannot attribute score differences to initialization or model size.')
(screen/'baseline_comparison.json').write_text(json.dumps(result,indent=2))
p=ROOT/'reports/judge-initialization-screen.html';text=p.read_text();text=re.sub(r'<section id="baseline-comparison">.*?</section>','',text,flags=re.S)
section='''<section id="baseline-comparison"><h2>Important: the prior published baseline does not replicate</h2><p style="background:#fff7ed;border-left:5px solid #ea580c;padding:18px"><b>Do not select a model for the next search from this screen alone.</b> The short verdict-first format and lower output cap materially change the evaluation. The screen measures responsiveness under that new contract; it is not a replication of the previous baseline.</p><table><tr><th>9B setting</th><th>Finance</th><th>Math / Python macro</th></tr><tr><td>Prior original prompt, full corpus</td><td>75.6%</td><td>91.5%</td></tr><tr><td>Prior original prompt, exact same screen items</td><td>75.0%</td><td>96.3%</td></tr><tr><td>New D published rubric + short verdict-first JSON</td><td>65.0%</td><td>61.3%</td></tr></table><p>The prior run and screen both use the non-thinking 9B renderer, temperature 0 and seed 0. The prior cap is 8,192 tokens; the screen cap is 512. Prior responses on these same items average 1,262 output tokens for finance, 1,026 for math and 738 for code. Output length, verdict order, format and harness are confounded; longer reasoning may matter, but this comparison does not isolate its causal effect. Even post-hoc extraction of the new first verdict gives only 66.3% math/code accuracy for D, so malformed JSON alone does not explain the gap.</p><p><b>Next diagnostic, not yet run:</b> restore the prior original baseline on matched items; separately vary the cap, verdict order and explanation constraints. Do not interpret cap-limited legacy scores as an accurate model capability estimate or claim that 4B is generally stronger.</p></section>'''
text=text.replace('<h1>Judge initialization: sensitivity screen</h1>','<h1>Judge initialization: sensitivity screen</h1>'+section)
text=text.replace('4B is a reasonable primary candidate: competent on this sample and more responsive to instructions.','4B is responsive under this short-output contract, but the matched prior-baseline discrepancy must be resolved before selecting it as the main search model.')
p.write_text(text);print(json.dumps(result))
