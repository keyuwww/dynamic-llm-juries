"""Matched-input validation of base/LoRA judges; no locked test evaluation."""
import asyncio,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from playbook import e,HERE,ROOT
from eligibility import items as eligible_items
async def main():
 m=json.loads((HERE/'manifest.json').read_text());engine=e.Engine(12.0);await engine.init();service=__import__('tinker').ServiceClient();base=engine.clients['qwen3.5-4b'];models=['qwen3.5-4b','qwen3.5-9b','gpt-oss-120b']
 for variant in ['labels_matched','teacher_rationale','labels_expanded','labels_finance','labels_preference','rationale_first']:
  p=HERE/'distillation'/variant/'checkpoints.json'
  if not p.exists():continue
  for ck in json.loads(p.read_text()):
   key=f'lora_{variant}_ep{ck["epoch"]}';spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=ck['sampler_path'];e.MODELS[key]=spec
   chat=object.__new__(e.RecordingChat);chat.spec=spec;chat._renderers=base._renderers;chat.client=await service.create_sampling_client(model_path=ck['sampler_path']);chat.renderer_name=base.renderer_name;chat.renderer=base.renderer;chat.stop=base.stop;engine.clients[key]=chat;models.append(key)
 source=json.loads(next((HERE/'distillation/labels_matched.jsonl').open()));system=source['messages'][0]['content'];path=HERE/'distillation/validation_predictions.jsonl';saved={(r['model'],r['mode'],r['bench'],r['item_key']) for r in e.readjsonl(path)}
 async def one(model,mode,x):
  key=(model,mode,x['bench'],x['key'])
  if key in saved:return
  prompt=system if mode=='normal' else system+' Return only JSON with final_decision A or B; omit the rationale and all other fields.'
  messages=[dict(role='system',content=prompt),dict(role='user',content=e.itemtext(x))];r=await engine.call(model,messages,4096 if model=='gpt-oss-120b' else 1024,dict(phase='distill_validation',direction='03',bench=x['bench'],model=model,mode=mode,item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);e.append(path,dict(model=model,mode=mode,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hash=r['hash'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],latency=r['response']['latency']));saved.add(key)
 for model in models:
  for mode in (['normal','verdict_only'] if model in ['qwen3.5-4b','gpt-oss-120b'] else ['normal']):
   for b in ['bffpair','alpacafarm']:
    await asyncio.gather(*(one(model,mode,x) for x in eligible_items(m,b)));print('VALIDATED',model,mode,b,flush=True)
 e.dump(HERE/'distillation/validation_status.json',dict(complete_available=True,models=models,new_total_inference_spend=engine.spent,locked_test_evaluated=False))
if __name__=='__main__':asyncio.run(main())
