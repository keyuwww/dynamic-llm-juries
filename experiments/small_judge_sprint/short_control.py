"""Forced one-token A/B control. Exact prefilling is included in billed input and cache ID."""
import asyncio,json,sys,time,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from playbook import e,HERE
from eligibility import items as eligible_items
PREFIX='{"final_decision": "'
class PrefixRenderer:
 def __init__(self,base,tok):self.base=base;self.tok=tok
 def build_generation_prompt(self,messages):
  from tinker import types
  return self.base.build_generation_prompt(messages).append(types.EncodedTextChunk(tokens=self.tok.encode(PREFIX,add_special_tokens=False)))
class ShortChat:
 async def chat(self,messages,max_tokens=1,temperature=0,seed=0):
  from tinker import types
  prompt=self.renderer.build_generation_prompt(messages);start=time.time();res=await asyncio.wait_for(self.client.sample_async(prompt=prompt,num_samples=1,sampling_params=types.SamplingParams(max_tokens=1,temperature=0,seed=0)),600);seq=res.sequences[0];tokens=list(seq.tokens);s=self.tok.decode(tokens);clean=s in ['A','B'];return dict(outputs=[dict(text=PREFIX+s+'"}' if clean else s,n_out=len(tokens),clean=clean,termination='fixed_one_token')],n_in=prompt.length,n_out=len(tokens),latency=time.time()-start,renderer=self.renderer_name,raw_response=dict(sequences=[dict(tokens=tokens,logprobs=list(seq.logprobs) if seq.logprobs is not None else None,stop_reason=str(seq.stop_reason))]),raw_choice=s)
async def main(args):
 import tinker
 engine=e.Engine(12.0);await engine.init();service=tinker.ServiceClient();base=engine.clients['qwen3.5-4b'];models=[];sources=[('base4b',None)]
 for v in ['labels_matched','teacher_rationale','labels_expanded']:
  p=HERE/'distillation'/v/'checkpoints.json'
  if p.exists():
   for ck in json.loads(p.read_text()):sources.append((v+'_ep'+str(ck['epoch']),ck['sampler_path']))
 for name,path in sources:
  key='short_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;chat=ShortChat();chat.client=await service.create_sampling_client(model_path=path) if path else base.client;chat.tok=base.client.get_tokenizer();chat.renderer=PrefixRenderer(base.renderer,chat.tok);chat.renderer_name=base.renderer_name+'_prefill_'+PREFIX;engine.clients[key]=chat;models.append(key)
 system=json.loads(next((HERE/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];manifest=json.loads((HERE/'manifest.json').read_text());out=HERE/'distillation'/('short_pilot_predictions.jsonl' if args.pilot else 'short_validation_predictions.jsonl');saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(model,x):
  if (model,x['key']) in saved:return
  msgs=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))];r=await engine.call(model,msgs,1,dict(phase='forced_short_train_pilot' if args.pilot else 'forced_short_validation',model=model,bench=x['bench'],item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);e.append(out,dict(model=model,mode='forced_short',bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hash=r['hash'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],latency=r['response']['latency'],raw_choice=r['response'].get('raw_choice')))
 for model in models:
  for b in ['bffpair','alpacafarm']:
   items=manifest['parts'][b+'/train'] if args.pilot else eligible_items(manifest,b);items=items[:12] if args.pilot else items
   await asyncio.gather(*(one(model,x) for x in items));print('SHORT',model,b,len(items),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--pilot',action='store_true');asyncio.run(main(p.parse_args()))
