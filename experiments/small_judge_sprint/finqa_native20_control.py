"""Secondary cheap native-reasoning control, same prompt/output limit as120B."""
import asyncio,json,sys,inspect,hashlib,datetime
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
O=H/'finqa_transfer'
async def main():
 if (O/'native20_status.json').exists() and json.loads((O/'native20_status.json').read_text())['complete']:print('Native20 already complete');return
 import tinker
 assert json.loads((O/'status.json').read_text())['complete'];m=json.loads((O/'manifest.json').read_text());resolution=json.loads((O/'resolved_subset.json').read_text());allowed=set(resolution['selected_item_keys']);data=[x for x in m['items'] if x['key'] in allowed];e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'finqa-native20-control'},display_name='FinQA secondary native20B control');en=e.Engine(11.978618905);en.sem=asyncio.Semaphore(4);key='gpt-oss-20b';spec=dict(e.POOL_BY_KEY[key],context=32768);e.MODELS[key]=spec;chat=await asyncio.to_thread(e.RecordingChat,spec,service,'on');chat.client=await chat.client if inspect.isawaitable(chat.client) else chat.client;en.clients[key]=chat;upper=0.;remaining=0
 for x in data:
  msgs=[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))];n=chat.renderer.build_generation_prompt(msgs).length;v=(n*spec['price_in']+2048*spec['price_out'])/1e6;upper+=v;config=dict(model=spec['model'],renderer=chat.renderer_name,messages=msgs,max_tokens=2048,temperature=0,seed=0)
  if e.sha(config) not in en.saved:remaining+=v
 assert en.spent+remaining<=en.budget;protocol=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Secondary baseline added after initial five-condition and4Bcalculation outcomes',prompt=m['system'],max_tokens=2048,model=spec['model'],renderer=chat.renderer_name,n_sources=resolution['n_sources'],n_presentations=len(data),max_full_cost=upper,remaining_worst_cost=remaining,prior_inference_spend=en.spent,primary_unchanged=True);e.dump(O/'native20_protocol.json',protocol);out=O/'native20_predictions.jsonl';saved={r['item_key'] for r in e.readjsonl(out)}
 async def one(x):
  if x['key'] in saved:return
  r=await en.call(key,[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))],2048,dict(phase='finqa_native20_secondary',model='gpt20_native_2048',item=x['key'],document=x['group']));resp=r['response'];p=e.parsefinal(resp['outputs'][0]['text']);e.append(out,dict(model='gpt20_native_2048',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=p['pred'],valid=p['valid'],correct=p['valid'] and p['pred']==x['gold'],cost=r['cost'],n_in=resp['n_in'],n_out=resp['n_out'],call_hash=r['hash'],termination=resp['outputs'][0]['termination'],hit_token_cap=resp['n_out']>=2048,fast=False))
 await asyncio.gather(*(one(x) for x in data));assert len(e.readjsonl(out))==len(data);e.dump(O/'native20_status.json',dict(complete=True,total_inference_spend=en.spent,primary_unchanged=True));await service.close('success');print('FINQA NATIVE20 COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
