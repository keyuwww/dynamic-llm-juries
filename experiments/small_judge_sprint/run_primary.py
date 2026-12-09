"""Frozen within-sprint primary check. Default preflights only; --run dispatches samples.
Never performs model, prompt or panel selection using primary outcomes.
"""
import asyncio,json,sys,inspect,hashlib,datetime
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from short_control import PrefixRenderer
from probability_control import ProbabilityChat,ProbabilityRenderer
from strong_format_controls import register as register_strong
O=H/'primary'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validate():
 f=json.loads((O/'freeze.json').read_text());assert sha(O/'freeze.json')==(O/'freeze.sha256').read_text().strip()
 amendments=json.loads((O/'source_amendments.json').read_text()) if (O/'source_amendments.json').exists() else {}
 for file,expected in f['hashes'].items():assert sha(H/file)==amendments.get(file,{}).get('new_sha256',expected),file
 return f
async def main(run=False):
 import tinker
 f=validate();en=e.Engine(12.0);e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'frozen-primary'},display_name='Small judge sprint — frozen primary')
 for key in ['qwen3.5-4b','gpt-oss-120b']:
  en.clients[key]=await asyncio.to_thread(e.RecordingChat,e.MODELS[key],service,'on' if key=='gpt-oss-120b' else 'off')
 base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();ids=[tok.encode(v,add_special_tokens=False)[0] for v in ['A','B']];renderer=PrefixRenderer(base.renderer,tok);lengths={x['key']:renderer.build_generation_prompt([dict(role='system',content=f['system']),dict(role='user',content=e.itemtext(x))]).length for x in f['items']};fast_cost=sum(sum((lengths[x['key']]*.33+1.005)/1e6 for x in f['items'] if x['bench'] in condition['benches']) for condition in f['small_conditions']);strong,renderers=await register_strong(en,service);strong_cost=0
 for model,score in strong:
  spec=e.MODELS[model]
  strong_cost+=sum((en.clients[model].renderer.build_generation_prompt([dict(role='system',content=f['system']),dict(role='user',content=e.itemtext(x))]).length*spec['price_in']+spec['price_out'])/1e6 for x in f['items'])
 n=sum(sum(x['bench'] in c['benches'] for x in f['items']) for c in f['small_conditions'])+len(strong)*len(f['items']);preflight=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=sha(O/'freeze.json'),small_exact_one_token_cost=fast_cost,strong_exact_one_token_cost=strong_cost,total_one_token_cost=fast_cost+strong_cost,fallback_allowance=.05,mandatory_calls=n,prior_inference_spend=en.spent,within_inference_cap=en.spent+fast_cost+strong_cost+.05<=12,renderers=renderers,max_small_input_tokens=max(lengths.values()),primary_outputs_generated=False);e.dump(O/'preflight.json',preflight);print(json.dumps(preflight,indent=2),flush=True)
 if not run:await service.close('success');return
 assert preflight['within_inference_cap'];receipt=dict(driver_sha256=sha(Path(__file__)),freeze_sha256=sha(O/'freeze.json'),started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),console_url=service.get_console_url(),policy='All frozen conditions; no outcome-dependent stopping or selection');e.dump(O/'run_receipt.json',receipt);models=[]
 for condition in f['small_conditions']:
  name=condition['name'];path=condition['model_path'];key='primary_'+name;score='primary_score_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=e.MODELS[score]=spec;client=await service.create_sampling_client(model_path=path) if path else base.client;c=TopChat();c.client=client;c.tok=tok;c.ids=ids;c.topk=100;c.renderer=renderer;c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;s=ProbabilityChat();s.client=client;s.tok=tok;s.ids=ids;s.renderer=ProbabilityRenderer(base.renderer,tok);s.renderer_name=base.renderer_name+'_specified_AB_scores_dummy_A_v1';en.clients[score]=s;models.append((name,key,score,condition['benches']))
 for key,score in strong:models.append((key,key,score,['bffpair','alpacafarm']))
 out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,score,x):
  if (name,x['key']) in saved:return
  msgs=[dict(role='system',content=f['system']),dict(role='user',content=e.itemtext(x))];r=await en.call(key,msgs,1,dict(phase='frozen_primary',model=name,bench=x['bench'],item=x['key'],freeze_sha256=receipt['freeze_sha256']));hashes=[r['hash']];pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);fallback=pa is None
  if pa is None:
   aux=await en.call(score,msgs,1,dict(phase='frozen_primary_label_score_fallback',model=name,item=x['key']));hashes.append(aux['hash']);pa=aux['response']['probability_A']
  pred=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);rs=[en.saved[k] for k in hashes];e.append(out,dict(model=name,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=True,probability_A=pa,tied_scores=abs(pa-.5)<1e-12,greedy_pred=g['pred'],greedy_valid=g['valid'],score_fallback=fallback,call_hashes=hashes,cost=sum(y['cost'] for y in rs),n_in=sum(y['response']['n_in'] for y in rs),n_out=sum(y['response']['n_out'] for y in rs)))
 for name,key,score,benches in models:
  for b in benches:
   data=[x for x in f['items'] if x['bench']==b];await asyncio.gather(*(one(name,key,score,x) for x in data));print('PRIMARY COMPLETE',name,b,len(data),flush=True)
 # Historical baselines are frozen independently of this evaluation and incur no new API calls.
 cached=O/'cached_experts.jsonl'
 cached_saved={(r['model'],r['item_key']) for r in e.readjsonl(cached)}
 for x in f['items']:
  for name,j in x['judges'].items():
   if ('cached_'+name,x['key']) in cached_saved:continue
   valid=bool(j['source_parsed']);pred=j['verdict'] if valid else None;e.append(cached,dict(model='cached_'+name,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,valid=valid,correct=valid and pred==x['gold'],cost=j['cost'],new_api_cost=0,cost_basis='Historical recorded tokens/rates and prompt; reprice separately before current deployment claims'))
 assert len(e.readjsonl(out))==n
 assert len(e.readjsonl(cached))==len(f['items'])*8
 e.dump(O/'status.json',dict(complete=True,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),total_inference_spend=en.spent,freeze_sha256=receipt['freeze_sha256'],driver_sha256=receipt['driver_sha256'],expected_new_protocol_rows=n,primary_methods_unchanged=True));await service.close('success');print('PRIMARY ALL CONDITIONS COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
