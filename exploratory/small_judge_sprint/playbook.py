"""Initial one-call playbook PoC; shared sprint budget/cache. Never evaluates locked test."""
import asyncio,importlib.util,json,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('evolution_backend',ROOT/'experiments/judge_evolution/run.py');e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e);e.OUT=HERE/'inference';e.OUT.mkdir(exist_ok=True)
async def main():
 m=json.loads((HERE/'manifest.json').read_text());engine=e.Engine(12.0);await engine.init();borrowed={}
 for origin in ['experiments/judge_evolution/results/baseline_v3/calls.jsonl']:
  for r in e.readjsonl(ROOT/origin):
   if r['hash'] not in engine.saved:engine.saved[r['hash']]=r;borrowed[r['hash']]=origin
 e.dump(HERE/'borrowed_cache_registry.json',borrowed)
 out=HERE/'playbook';out.mkdir(exist_ok=True)
 for b in ['bffpair','alpacafarm']:
  path=out/f'{b}_initial.json'
  if path.exists():continue
  data=m['parts'][b+'/train'];chosen=[];seen=set()
  for x in data:
   if x['group'] in seen:continue
   seen.add(x['group']);gold=x['gold'];js=x['judges'];correct=[j for j,v in js.items() if v['source_parsed'] and v['verdict']==gold];wrong=[j for j,v in js.items() if v['source_parsed'] and v['verdict']!=gold]
   if not correct:continue
   strong=next((j for j in ['gpt-oss-120b','deepseek-v3.1'] if j in correct),correct[0]);bad=wrong[0] if wrong else None
   chosen.append(dict(question=e.itemtext(x),development_label='A' if gold else 'B',correct_rationale=js[strong]['rationale'][:1400],contrasting_rationale=js[bad]['rationale'][:1000] if bad else 'No wrong cached judge on this example.'))
  prompt='Create TWO compact reusable judging playbooks from DEVELOPMENT examples and contrasting cached judge traces. Preserve the benchmark objective. One playbook must state domain principles; the other must give operational checks. Never memorize example answers or IDs. Never supply missing numerical assumptions, discount rates, factual claims or requirements. Explicitly distinguish facts from subjective preferences. Reward correct decisions while avoiding spoils. Each playbook <=1800 characters. Return JSON only: {"principles":"...","checks":"...","risks":"limitations and when not to use"}.'
  r=await engine.call('gpt-oss-120b',[dict(role='system',content=prompt),dict(role='user',content=json.dumps(dict(benchmark=b,objective=e.objective(b),examples=chosen),ensure_ascii=False))],4096,dict(phase='playbook_curator',direction='02',bench=b))
  text=r['response']['outputs'][0]['text'];obj,_=json.JSONDecoder().raw_decode(text[text.index('{'):]);assert all(isinstance(obj[k],str) and 10<len(obj[k])<=1800 for k in ['principles','checks']);e.dump(path,dict(artifact=obj,call_hash=r['hash'],source_groups=sorted(seen),source_split='train',new_total_spent=engine.spent));print(b,'playbooks saved',engine.spent,flush=True)
 e.dump(HERE/'budget_snapshot.json',dict(new_known_spend=engine.spent,cap=20,saved_new_calls=len(e.readjsonl(e.OUT/'calls.jsonl')),borrowed_calls=len(borrowed)))
if __name__=='__main__':asyncio.run(main())
