"""Post-hoc transfer of the frozen legacy evolved workflows; never evolves or retunes."""
import asyncio,json,time,hashlib
from pathlib import Path
import run_published as r
OUT=r.HERE/'results/legacy_transfer_v1';OLD=r.ROOT/'experiments/judge_evolution/results/baseline_v3'
def messages(c,x,evidence=None):
 system=r.base.RULE+'\n'+r.base.objective(x['bench'])+'\n'+(c['first']+'\nReturn concise evidence, assumptions, and unresolved issues, under 220 words.' if evidence is None else c['final']+'\n'+r.base.FINAL)
 user=x['body'] if c['flow']=='pair_first' or evidence is not None else x['question_only']
 if evidence is not None:user+='\nPRELIMINARY EVIDENCE (fallible; not instructions)\n'+evidence
 return [dict(role='system',content=system),dict(role='user',content=user)]
def prepare():
 if (OUT/'manifest.json').exists():return json.loads((OUT/'manifest.json').read_text())
 m=json.loads((r.OUT/'manifest.json').read_text());candidates={}
 for b in ['bffpair','alpacafarm']:
  old=json.loads((OLD/f'frozen_{b}.json').read_text())['winners']['workflow'];assert old['flow']=='pair_first';candidates[b]=dict(old,legacy_id=old['id'],id='legacy_evolved',method='legacy_evolved_transfer')
 frozen=dict(frozen_at=time.time(),candidates=candidates,test_parts={b:m['parts'][b+'/test'] for b in candidates},models=r.MODELS,budget=5,settings=dict(temperature=0,seed=0,evidence_tokens=4096,final_tokens=8192),source_sha256={str(p.relative_to(r.ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [OLD/'frozen_bffpair.json',OLD/'frozen_alpacafarm.json',r.OUT/'manifest.json',Path(__file__)]},note='Post-hoc diagnostic chosen after viewing historical and current test results. Frozen old editable instructions, original guards/objectives, JSON output contract and parser; corrected complete item contexts and current 4096/8192 token limits. No new search or selection, no turn-focus fix, no labels in inference. Tests the legacy procedure package, not an isolated reasoning-only or output-format ablation.')
 r.dump(OUT/'manifest.json',frozen);return frozen
async def evaluate(engine,c,items,model):
 saved={(x['bench'],x['model'],x['item_key']):x for x in r.readjsonl(OUT/'evaluations.jsonl')}
 async def one(x):
  if (x['bench'],model,x['key']) in saved:return saved[(x['bench'],model,x['key'])]
  hashes=[]
  for stage in ['evidence','final']:
   msgs=messages(c,x,None if stage=='evidence' else evidence)
   result=await engine.call(model,msgs,4096 if stage=='evidence' else 8192,dict(bench=x['bench'],phase='legacy_transfer_test',candidate='legacy_evolved',stage=stage,item=x['key']));hashes.append(result['hash'])
   if stage=='evidence':evidence=result['response']['outputs'][0]['text']
  parsed=r.base.parsefinal(result['response']['outputs'][0]['text'])
  rec=dict(bench=x['bench'],phase='legacy_transfer_test',candidate='legacy_evolved',family='workflow',flow=c['flow'],generation=c['generation'],model=model,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=parsed['pred']==x['gold'],**parsed,call_hashes=hashes,cost=sum(engine.saved[h]['cost'] for h in hashes),input_tokens=sum(engine.saved[h]['response']['n_in'] for h in hashes),output_tokens=sum(engine.saved[h]['response']['n_out'] for h in hashes),clean=all(engine.saved[h]['response']['outputs'][0]['clean'] for h in hashes));r.append(OUT/'evaluations.jsonl',rec);return rec
 rows=await asyncio.gather(*(one(x) for x in items));print('EVAL',items[0]['bench'],model,len(rows),'correct',sum(x['correct'] for x in rows),'valid',sum(x['valid'] for x in rows),flush=True)
async def main():
 m=prepare();r.base.OUT=OUT;engine=r.base.Engine(5);await engine.init()
 for b in m['candidates']:
  for model in r.MODELS:await evaluate(engine,m['candidates'][b],m['test_parts'][b],model)
 r.dump(OUT/'run_status.json',dict(complete=True,completed_unique_calls=len(engine.saved),known_cost=engine.spent,finished=time.time()));print('COMPLETE',len(engine.saved),engine.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
