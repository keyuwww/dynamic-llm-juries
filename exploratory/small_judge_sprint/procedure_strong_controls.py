"""Strong deployment alternatives on the prospective procedure follow-up fixtures."""
import asyncio,json,sys
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from strong_format_controls import register as register_strong
from procedure_followup import choose_from_program
O=H/'procedure_curriculum/followup'
async def main():
 import tinker
 m=json.loads((O/'manifest.json').read_text());en=e.Engine(11.50);en.sem=asyncio.Semaphore(4);await en.init();service=tinker.ServiceClient();fast,info=await register_strong(en,service);en.clients['gpt-oss-20b']=await asyncio.to_thread(e.RecordingChat,e.MODELS['gpt-oss-20b'],service,'on');system_fast=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];upper=0
 for model in ['gpt-oss-120b','gpt-oss-20b']:
  s=e.MODELS[model]
  for x in m['items']:upper+=(en.clients[model].renderer.build_generation_prompt([dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))]).length*s['price_in']+4096*s['price_out'])/1e6
 for model,score in fast:
  s=e.MODELS[model]
  for x in m['items']:upper+=(en.clients[model].renderer.build_generation_prompt([dict(role='system',content=system_fast),dict(role='user',content=e.itemtext(x))]).length*s['price_in']+s['price_out'])/1e6
 e.dump(O/'strong_preflight.json',dict(upper_cost=upper,prior_inference_spend=en.spent,protected_primary_reserve=.50,allowed=en.spent+upper<=11.50));assert en.spent+upper<=11.50;out=O/'strong_predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def normal(model,x):
  if (model,x['key']) in saved:return
  r=await en.call(model,[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))],4096,dict(phase='procedure_strong_native_control',model=model,item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);pred=None;value=None
  try:pred,value=choose_from_program(p.get('obj') or {},x['a'],x['b'])
  except Exception:pass
  e.append(out,dict(model=model,mode='native_structured',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],regime=x['regime'],order=x['order'],gold=x['gold'],pred=p['pred'],correct=p['pred']==x['gold'],valid=p['valid'],executed_pred=pred,executed_correct=pred==x['gold'],execution_coverage=pred is not None,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 async def direct(model,score,x):
  if (model,x['key']) in saved:return
  r=await en.call(model,[dict(role='system',content=system_fast),dict(role='user',content=e.itemtext(x))],1,dict(phase='procedure_strong_fast_control',model=model,item=x['key']));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);assert pa is not None,'No silent fallback outside the preflight budget';pred=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);e.append(out,dict(model=model,mode='one_token_direct',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],regime=x['regime'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=True,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash'],probability_A=pa))
 for model,score in fast:await asyncio.gather(*(direct(model,score,x) for x in m['items']));print('PROC STRONG FAST',model,flush=True)
 for model in ['gpt-oss-120b','gpt-oss-20b']:await asyncio.gather(*(normal(model,x) for x in m['items']));print('PROC STRONG NATIVE',model,flush=True)
 e.dump(O/'strong_status.json',dict(complete=True,total_inference_spend=en.spent,primary_untouched=True))
if __name__=='__main__':asyncio.run(main())
