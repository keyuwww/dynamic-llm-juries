"""Prospective equal-prompt comparison of matched supervision locations."""
import asyncio,json,sys,copy,inspect,hashlib,ast,re
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from procedure_tools import rounded
from procedure_followup import choose_from_program
O=H/'procedure_control'
async def main(run=False):
 import tinker
 m=json.loads((O/'manifest.json').read_text());assert hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest()==(O/'manifest.sha256').read_text();statuses={name:json.loads((H/'distillation'/folder/'status.json').read_text()) for name,folder in [('process_trained','procedure_curriculum'),('decision_control','procedure_decision_control')]};assert all(s['complete'] for s in statuses.values());e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'matched-procedure-evaluation'},display_name='Matched procedure supervision — fresh fixtures');en=e.Engine(11.978618905);en.sem=asyncio.Semaphore(4);base=await asyncio.to_thread(e.RecordingChat,e.MODELS['qwen3.5-4b'],service,'off');base.client=await base.client if inspect.isawaitable(base.client) else base.client;en.clients['qwen3.5-4b']=base;upper=sum((base.renderer.build_generation_prompt([dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))]).length*.33+m['max_tokens']*1.005)/1e6 for x in m['items'])*3;assert upper<=.07 and en.spent+upper<=11.978618905;receipt=dict(manifest_sha256=hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest(),driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),upper_inference_cost=upper,prior_inference_spend=en.spent,requests=192,console_url=service.get_console_url(),no_primary_changes=True);e.dump(O/'evaluation_preflight.json',receipt)
 if not run:print(json.dumps(receipt,indent=2));await service.close('success');return
 models=[]
 for name,path in [('base',None)]+[(name,s['checkpoints'][0]['sampler_path']) for name,s in statuses.items()]:
  key='matched_proc_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=copy.copy(base);c.client=await service.create_sampling_client(model_path=path) if path else base.client;en.clients[key]=c;models.append((name,key))
 out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))],m['max_tokens'],dict(phase='matched_procedure_evaluation',model=name,item=x['key'],subsplit=x['subsplit'],manifest_sha256=receipt['manifest_sha256']));text=r['response']['outputs'][0]['text'];p=e.parsefinal(text);obj=p.get('obj') or {};expected=D(x['verified_target']['return_percent']);number=False;formula=False;literal_only=False;pred=None;value=None
  try:number=D(str(obj.get('return_percent'))).quantize(D('.01'),rounding=ROUND_HALF_UP)==expected
  except Exception:pass
  try:
   expression=obj['calculation'];formula=rounded(expression)==expected;constants={D(str(n.value)) for n in ast.walk(ast.parse(expression,mode='eval')) if isinstance(n,ast.Constant) and type(n.value) in [int,float]};allowed={D(v) for v in re.findall(r'\$(\d+)',x['question'])}|{D(3),D(100)};literal_only=constants<=allowed;pred,value=choose_from_program(obj,x['a'],x['b'])
  except Exception:pass
  e.append(out,dict(model=name,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],subsplit=x['subsplit'],regime=x['regime'],order=x['order'],gold=x['gold'],reported_pred=p['pred'],reported_correct=p['pred']==x['gold'],valid_reported=p['valid'],executed_pred=pred,executed_correct=pred==x['gold'],execution_coverage=pred is not None,computed_percentage=value,arithmetic_correct=formula,allocation_correct=obj.get('allocation')==x['regime'],return_correct=number,literal_sources_only=literal_only,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash'],termination=r['response']['outputs'][0]['termination']))
 for name,key in models:await asyncio.gather(*(one(name,key,x) for x in m['items']));print('MATCHED PROCEDURE',name,len(m['items']),flush=True)
 assert len(e.readjsonl(out))==192;e.dump(O/'status.json',dict(complete=True,total_inference_spend=en.spent,manifest_sha256=receipt['manifest_sha256'],primary_models_unchanged=True));await service.close('success');print('MATCHED CONTROL ALL COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
