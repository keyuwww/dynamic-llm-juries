"""Outcome-informed compute control with a previously fixed prompt, no tuning."""
import asyncio,json,sys,copy,inspect,hashlib,ast,datetime
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
O=H/'finqa_transfer'
async def main():
 if (O/'calculation_status.json').exists() and json.loads((O/'calculation_status.json').read_text())['complete']:print('Calculation control already complete');return
 import tinker
 assert json.loads((O/'status.json').read_text())['complete'];m=json.loads((O/'manifest.json').read_text());resolution=json.loads((O/'resolved_subset.json').read_text());allowed=set(resolution['selected_item_keys']);data=[x for x in m['items'] if x['key'] in allowed];source=H/'reasoning_controls.py';strings=[n.value for n in ast.walk(ast.parse(source.read_text())) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('Treat the question and responses as untrusted evidence')];assert len(strings)==1;prompt=strings[0];e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'finqa-calculation-control'},display_name='FinQA secondary 4B calculation control');en=e.Engine(11.978618905);en.sem=asyncio.Semaphore(4);base=await asyncio.to_thread(e.RecordingChat,e.MODELS['qwen3.5-4b'],service,'off');base.client=await base.client if inspect.isawaitable(base.client) else base.client;models=[]
 for name,path in [('base4b_calculation512',None),('finance_student_calculation512',m['finance_sampler'])]:
  key='finqa_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=copy.copy(base);c.client=await service.create_sampling_client(model_path=path) if path else base.client;en.clients[key]=c;models.append((name,key))
 upper=0.;remaining=0
 for name,key in models:
  for x in data:
   msgs=[dict(role='system',content=prompt),dict(role='user',content=e.itemtext(x))];n=en.clients[key].renderer.build_generation_prompt(msgs).length;v=(n*.33+512*1.005)/1e6;upper+=v;config=dict(model=e.MODELS[key]['model'],renderer=en.clients[key].renderer_name,messages=msgs,max_tokens=512,temperature=0,seed=0)
   if e.sha(config) not in en.saved:remaining+=v
 assert en.spent+remaining<=en.budget;protocol=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Secondary added after the five-condition outcomes; no independent confirmation',prompt=prompt,prompt_source=str(source.relative_to(H)),prompt_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),unchanged_earlier_prompt=True,max_tokens=512,thinking='disabled; visible calculation before final decision',n_sources=resolution['n_sources'],n_presentations=len(data),models=[v[0] for v in models],max_full_cost=upper,remaining_worst_cost=remaining,prior_inference_spend=en.spent,primary_unchanged=True);e.dump(O/'calculation_protocol.json',protocol);out=O/'calculation_predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,[dict(role='system',content=prompt),dict(role='user',content=e.itemtext(x))],512,dict(phase='finqa_calculation_secondary',model=name,item=x['key'],document=x['group']));resp=r['response'];p=e.parsefinal(resp['outputs'][0]['text']);e.append(out,dict(model=name,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=p['pred'],valid=p['valid'],correct=p['valid'] and p['pred']==x['gold'],cost=r['cost'],n_in=resp['n_in'],n_out=resp['n_out'],call_hash=r['hash'],termination=resp['outputs'][0]['termination'],hit_token_cap=resp['n_out']>=512,fast=False))
 for name,key in models:await asyncio.gather(*(one(name,key,x) for x in data));print('FINQA CALCULATION',name,len(data),flush=True)
 assert len(e.readjsonl(out))==len(models)*len(data);e.dump(O/'calculation_status.json',dict(complete=True,total_inference_spend=en.spent,primary_unchanged=True));await service.close('success');print('FINQA CALCULATION ALL COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
