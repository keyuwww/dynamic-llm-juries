"""Tiny TRAIN-only check: greedy choice plus both label logprobs in a single sample."""
import asyncio,json,sys,time,math,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from short_control import PrefixRenderer
class TopChat:
 async def chat(self,messages,max_tokens=1,temperature=0,seed=0):
  import tinker
  p=self.renderer.build_generation_prompt(messages);start=time.time();r=await self.client.sample(prompt=p,num_samples=1,sampling_params=tinker.types.SamplingParams(max_tokens=1,temperature=0,seed=0),topk_sample_logprobs=getattr(self,'topk',20));s=r.sequences[0];choice=self.tok.decode(list(s.tokens));top=s.topk_logprobs[0];lookup=dict(top);lp=[lookup.get(i) for i in self.ids];prob=None
  if all(x is not None for x in lp):
   ratio=math.exp(lp[1]-lp[0]);prob=1/(1+ratio)
  return dict(outputs=[dict(text=json.dumps({'final_decision':choice}),n_out=len(s.tokens),clean=choice in ['A','B'],termination=str(s.stop_reason))],n_in=p.length,n_out=len(s.tokens),latency=time.time()-start,renderer=self.renderer_name,prompt_cache_hit_tokens=int(getattr(r,'prompt_cache_hit_tokens',0) or 0),probability_A=prob,raw_AB_logprobs=lp,raw_response=dict(sequences=[dict(tokens=list(s.tokens),logprobs=list(s.logprobs),topk_logprobs=top)]))
async def main():
 import tinker
 en=e.Engine(12.0);await en.init();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;m=json.loads((H/'manifest.json').read_text());system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];key='topk_base4b';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=base.client.get_tokenizer();c.ids=[c.tok.encode(x,add_special_tokens=False)[0] for x in ['A','B']];c.renderer=PrefixRenderer(base.renderer,c.tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk20_v1';en.clients[key]=c;rows=[]
 for b in ['bffpair','alpacafarm']:
  for x in m['parts'][b+'/train'][:4]:
   r=await en.call(key,[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],1,dict(phase='topk_train_pilot',bench=b,item=x['key']));rows.append(dict(item_key=x['key'],bench=b,call_hash=r['hash'],probability_A=r['response']['probability_A'],raw_AB_logprobs=r['response']['raw_AB_logprobs'],text=r['response']['outputs'][0]['text']))
 e.dump(H/'calibration/topk_pilot.json',rows);print(json.dumps(rows,indent=2))
if __name__=='__main__':asyncio.run(main())
