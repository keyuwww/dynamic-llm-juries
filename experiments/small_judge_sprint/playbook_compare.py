"""Development validation sweep only; locked test cannot be selected by this script."""
import asyncio,json,sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from playbook import e,HERE,ROOT
async def main():
 m=json.loads((HERE/'manifest.json').read_text());engine=e.Engine(12.0);await engine.init()
 for r in e.readjsonl(ROOT/'experiments/judge_evolution/results/baseline_v3/calls.jsonl'):engine.saved.setdefault(r['hash'],r)
 out=HERE/'playbook';out.mkdir(exist_ok=True)
 for b in ['bffpair','alpacafarm']:
  raw=json.loads((out/f'{b}_initial.json').read_text());path=out/f'{b}_constrained.json'
  if not path.exists():
   sysmsg='Convert this candidate judging memory into PROCEDURAL ACTIONS only. Preserve the supplied objective. Remove all example answers, numerical values, fixed tax caps or interest rates, unsupported jurisdiction assumptions, specific current-law assertions and blanket refusal rules. Do not add tasks or criteria absent from the user request. For creative tasks do not impose factual-scoring priority. For missing financial inputs, identify insufficiency rather than assume values. Return JSON {"actions":["short check", "short check"],"why":"what was removed"}. At most eight short actions. No digits in any action. No example constants spelled out either.'
   r=await engine.call('gpt-oss-120b',[dict(role='system',content=sysmsg),dict(role='user',content=json.dumps(dict(objective=e.objective(b),candidate=raw['artifact']),ensure_ascii=False))],4096,dict(phase='playbook_constraint',direction='02',bench=b))
   t=r['response']['outputs'][0]['text'];obj,_=json.JSONDecoder().raw_decode(t[t.index('{'):]);assert 1<=len(obj['actions'])<=8 and all(isinstance(x,str) and not re.search(r'\d',x) for x in obj['actions']);e.dump(path,dict(artifact=obj,call_hash=r['hash']))
  constrained=json.loads(path.read_text())['artifact'];cs=[dict(e.SEEDS[0]),dict(e.SEEDS[1])]
  for name,text in [('raw_principles',raw['artifact']['principles']),('raw_checks',raw['artifact']['checks']),('constrained','\n'.join(constrained['actions']))]:cs.append(dict(id='pb_'+b+'_'+name,family='single',flow='single',first='',final=text,parent=None,generation=0))
  e.dump(out/f'{b}_candidates.json',cs)
  # All same-model conditions see identical validation presentations. No locked test is read.
  for model in ['qwen3.5-4b','qwen3.5-9b']:
   for c in cs:await e.evaluate(engine,c,m['parts'][b+'/val'],model,'playbook_validation')
  await e.evaluate(engine,e.SEEDS[0],m['parts'][b+'/val'],'gpt-oss-120b','playbook_validation')
 e.dump(out/'validation_status.json',dict(complete=True,total_new_spend=engine.spent,locked_test_evaluated=False))
 print('PLAYBOOK VALIDATION COMPLETE',engine.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
