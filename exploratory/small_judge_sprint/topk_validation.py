"""Primary fast-judge protocol v2: A/B scores with the sampled token in the same request.
Missing A/B top-k scores trigger an explicit, separately costed, cached label-score call.
"""
import asyncio,json,sys,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from short_control import PrefixRenderer
from probability_control import ProbabilityChat,ProbabilityRenderer
from eligibility import items as eligible_items
async def main():
 import tinker
 en=e.Engine(12.0);await en.init();service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;sources=[('base4b',None)]
 for v in ['labels_matched','teacher_rationale','labels_expanded','labels_finance','labels_preference','choice_only_expanded','binary_hard_preference','binary_soft_preference','labels_matched_seed43','binary_paired_hard_preference','binary_consistency_preference']:
  p=H/'distillation'/v/'checkpoints.json'
  if p.exists():
   for ck in json.loads(p.read_text()):sources.append((v+'_ep'+str(ck['epoch']),ck['sampler_path']))
 registry=H/'merging/registry.json'
 if registry.exists():
  for name,x in json.loads(registry.read_text()).items():
   if not name.startswith('identity_'):sources.append((name,x['sampler_path']))
 models=[]
 for name,path in sources:
  key='topk_'+name;score='fallback_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;e.MODELS[score]=spec;client=await service.create_sampling_client(model_path=path) if path else base.client;tok=base.client.get_tokenizer();ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']]
  c=TopChat();c.client=client;c.tok=tok;c.ids=ids;c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c
  f=ProbabilityChat();f.client=client;f.tok=tok;f.ids=ids;f.renderer=ProbabilityRenderer(base.renderer,tok);f.renderer_name=base.renderer_name+'_specified_AB_scores_dummy_A_v1';en.clients[score]=f;models.append((key,score))
 m=json.loads((H/'manifest.json').read_text());system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];out=H/'calibration/topk_validation.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(model,score,x):
  if (model,x['key']) in saved:return
  msgs=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))];r=await en.call(model,msgs,1,dict(phase='topk_validation_v2',bench=x['bench'],model=model,item=x['key']));hashes=[r['hash']];pa=r['response']['probability_A'];greedy=e.parsefinal(r['response']['outputs'][0]['text']);source='same_call_topk100'
  if pa is None:
   aux=await en.call(score,msgs,1,dict(phase='topk_missing_label_fallback',bench=x['bench'],model=model,item=x['key']));hashes.append(aux['hash']);pa=aux['response']['probability_A'];source='separate_label_score'
  # Label-constrained decision for every small model; no current gold is used.
  tied=abs(pa-.5)<1e-12;pred=greedy['pred'] if tied and greedy['valid'] else int(pa>=.5);records=[en.saved[h] for h in hashes];e.append(out,dict(model=model,mode='topk_AB_v2',bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=True,probability_A=pa,tied_scores=tied,greedy_pred=greedy['pred'],greedy_valid=greedy['valid'],score_source=source,call_hashes=hashes,cost=sum(z['cost'] for z in records),n_in=sum(z['response']['n_in'] for z in records),n_out=sum(z['response']['n_out'] for z in records),latency=sum(z['response']['latency'] for z in records)))
 for model,score in models:
  for b in ['bffpair','alpacafarm']:
   data=eligible_items(m,b);await asyncio.gather(*(one(model,score,x) for x in data));print('TOPK VALIDATED',model,b,len(data),flush=True)
 e.dump(H/'calibration/topk_status.json',dict(complete_available=True,models=[m for m,_ in models],total_new_inference_spend=en.spent,locked_test_unused=True))
if __name__=='__main__':asyncio.run(main())
