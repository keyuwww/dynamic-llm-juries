"""Cost-gated external transfer with frozen existing models; default preflight only."""
import asyncio,json,sys,copy,inspect,hashlib,datetime
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from short_control import PrefixRenderer
from strong_format_controls import register
O=H/'finqa_transfer'
async def main(run=False):
 import tinker
 m=json.loads((O/'manifest.json').read_text());assert hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest()==(O/'manifest.sha256').read_text();e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'finqa-transfer'},display_name='Small judge — FinQA-derived transfer');en=e.Engine(11.978618905);en.sem=asyncio.Semaphore(4)
 for key in ['qwen3.5-4b','gpt-oss-120b']:en.clients[key]=await asyncio.to_thread(e.RecordingChat,e.MODELS[key],service,'on' if key=='gpt-oss-120b' else 'off')
 base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];models=[]
 for name,path in [('base4b_fast',None),('finance_student_fast',m['finance_sampler'])]:
  key='finqa_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=TopChat();c.client=await service.create_sampling_client(model_path=path) if path else base.client;c.tok=tok;c.ids=ids;c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;models.append((name,key,1,True))
 strong,_=await register(en,service)
 for key,scorekey in strong:models.append(('gpt20_fast' if '20b' in key and '120b' not in key else 'gpt120_fast',key,1,True))
 models.append(('gpt120_native_2048','gpt-oss-120b',m['max_native_tokens'],False))
 def upper(items,only_new=False):
  cost=0.;max_input=0
  for name,key,limit,fast in models:
   for x in items:
    messages=[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))];n=en.clients[key].renderer.build_generation_prompt(messages).length;assert n+limit<=e.MODELS[key]['context'];config=dict(model=e.MODELS[key]['model'],renderer=en.clients[key].renderer_name,messages=messages,max_tokens=limit,temperature=0,seed=0)
    if not only_new or e.sha(config) not in en.saved:cost+=(n*e.MODELS[key]['price_in']+limit*e.MODELS[key]['price_out'])/1e6
    max_input=max(max_input,n)
  return cost,max_input
 data=m['items'];cost16,max_input=upper(data);n=16;path=O/'resolved_subset.json'
 if path.exists():
  frozen=json.loads(path.read_text());n=frozen['n_sources'];allowed=set(frozen['selected_item_keys']);data=[x for x in data if x['key'] in allowed]
 elif en.spent+cost16>en.budget:n=8;data=data[:16]
 cost,max_input=upper(data);remaining,_=upper(data,only_new=True);assert en.spent+remaining<=en.budget
 resolution=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),manifest_sha256=hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest(),n_sources=n,n_presentations=len(data),mandatory_requests=len(models)*len(data),selected_item_keys=[x['key'] for x in data],worst_cost_16_sources=cost16,selected_worst_cost=cost,max_input_tokens=max_input,prior_inference_spend=en.spent,inference_guard_after_failed_reserve=en.budget,reason='Outcome-blind token budget gate; no model outputs inspected',models=[dict(name=name,key=key,max_tokens=limit,fast=fast) for name,key,limit,fast in models])
 if path.exists():
  old=json.loads(path.read_text());assert old['selected_item_keys']==resolution['selected_item_keys'];resolution=old
 else:e.dump(path,resolution)
 print(json.dumps(resolution,indent=2),flush=True)
 if not run:await service.close('success');return
 e.dump(O/'run_receipt.json',dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),resolved_subset_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),console_url=service.get_console_url(),primary_unchanged=True));out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,limit,fast,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))],limit,dict(phase='finqa_external_transfer',model=name,item=x['key'],document=x['group'],manifest_sha256=resolution['manifest_sha256']));resp=r['response'];parsed=e.parsefinal(resp['outputs'][0]['text']);p=resp.get('probability_A');pred=parsed['pred'];valid=bool(parsed['valid'])
  if fast:
   valid=p is not None;pred=(parsed['pred'] if abs(p-.5)<1e-12 and parsed['valid'] else int(p>=.5)) if valid else None
  e.append(out,dict(model=name,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,valid=valid,correct=bool(valid and pred==x['gold']),probability_A=p,greedy_pred=parsed['pred'],greedy_valid=parsed['valid'],cost=r['cost'],n_in=resp['n_in'],n_out=resp['n_out'],call_hash=r['hash'],termination=resp['outputs'][0]['termination'],hit_token_cap=resp['n_out']>=limit,fast=fast))
 for name,key,limit,fast in models:await asyncio.gather(*(one(name,key,limit,fast,x) for x in data));print('FINQA COMPLETE',name,len(data),flush=True)
 assert len(e.readjsonl(out))==len(models)*len(data);e.dump(O/'status.json',dict(complete=True,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),total_inference_spend=en.spent,n_sources=n,primary_unchanged=True));await service.close('success');print('FINQA ALL COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
