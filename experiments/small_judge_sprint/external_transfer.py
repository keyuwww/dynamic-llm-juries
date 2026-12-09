"""A fixed small out-of-domain transfer diagnostic, using local benchmark items."""
import asyncio,json,sys,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from short_control import PrefixRenderer
from topk_pilot import TopChat
async def main(run=False):
 import tinker
 O=H/'external_transfer';m=json.loads((O/'manifest.json').read_text());en=e.Engine(12.0);await en.init();service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];renderer=PrefixRenderer(base.renderer,tok)
 messages={x['key']:[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))] for x in m['items']};tokens={k:renderer.build_generation_prompt(v).length for k,v in messages.items()};upper=sum((n*.33+1.005)/1e6 for n in tokens.values())*2;preflight=dict(complete=True,items=len(tokens),model_conditions=2,input_tokens=sum(tokens.values()),upper_cost=upper,inference_spent=en.spent,primary_reserve=.85,allowed=en.spent+upper+.85<=12.0,max_tokens=max(tokens.values()),manifest_sha256=e.sha(m));e.dump(O/'preflight.json',preflight);print(preflight,flush=True)
 if not run:return
 if not preflight['allowed']:e.dump(O/'status.json',dict(complete=True,skipped_for_primary_reserve=True));return
 models=[]
 for name in m['models']:
  path=None if name=='base4b' else json.loads((H/'distillation/choice_only_expanded/checkpoints.json').read_text())[0]['sampler_path'];client=await service.create_sampling_client(model_path=path) if path else base.client;key='external_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=TopChat();c.client=client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=renderer;c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;models.append((name,key))
 out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,messages[x['key']],1,dict(phase='external_transfer_development',item=x['key'],bench=x['bench'],model=name));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text'])
  # No silent fallback spend; if scores absent, retain the actual sampled decision and record it.
  pred=g['pred'] if pa is None or (abs(pa-.5)<1e-12 and g['valid']) else int(pa>=.5);e.append(out,dict(model=name,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],category=x['category'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=pred is not None,probability_A=pa,missing_label_scores=pa is None,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 for name,key in models:
  await asyncio.gather(*(one(name,key,x) for x in m['items']));print('EXTERNAL',name,flush=True)
 e.dump(O/'status.json',dict(complete=True,total_inference_spend=en.spent,primary_unused=True))
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
