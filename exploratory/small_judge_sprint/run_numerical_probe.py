"""Fixed controlled numerical development probe; no primary locked test is touched."""
import asyncio,json,sys,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from probability_control import ProbabilityChat,ProbabilityRenderer
async def main():
 import tinker
 engine=e.Engine(12.0);await engine.init();service=tinker.ServiceClient();base=engine.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;sources=[('probe_base4b',None)];ck=json.loads((H/'distillation/labels_expanded/checkpoints.json').read_text())[-1];assert ck['epoch']==2;sources.append(('probe_expanded_ep2',ck['sampler_path']));models=[]
 for key,path in sources:
  spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=ProbabilityChat();c.client=await service.create_sampling_client(model_path=path) if path else base.client;c.tok=base.client.get_tokenizer();c.ids=[c.tok.encode(v,add_special_tokens=False)[0] for v in ['A','B']];c.renderer=ProbabilityRenderer(base.renderer,c.tok);c.renderer_name=base.renderer_name+'_specified_AB_scores_dummy_A_v1';engine.clients[key]=c;models.append(key)
 models.append('gpt-oss-120b');items=json.loads((H/'numerical_probe/manifest.json').read_text())['items'];system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];out=H/'numerical_probe/predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(model,x):
  if (model,x['key']) in saved:return
  r=await engine.call(model,[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],4096 if model=='gpt-oss-120b' else 1,dict(phase='numerical_development_probe',model=model,item=x['key'],bench=x['bench']));p=e.parsefinal(r['response']['outputs'][0]['text']);e.append(out,dict(model=model,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hash=r['hash'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],probability_A=r['response'].get('probability_A'),latency=r['response']['latency']))
 for model in models:await asyncio.gather(*(one(model,x) for x in items));print('NUMERICAL PROBE',model,len(items),flush=True)
 e.dump(H/'numerical_probe/status.json',dict(complete=True,models=models,phase='development_transfer',primary_locked_test_unused=True))
if __name__=='__main__':asyncio.run(main())
