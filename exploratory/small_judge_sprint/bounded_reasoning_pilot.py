"""Tiny prospective numerical probe: bounded thinking, forced label, actual two-call cost.
Runs only if a conservative reserve leaves $0.85 for primary confirmation.
"""
import asyncio,json,sys,time,inspect,random
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
class ThinkChat:
 async def chat(self,messages,max_tokens=64,temperature=0,seed=0):
  import tinker
  p=self.renderer.build_generation_prompt(messages);start=time.time();r=await self.client.sample(prompt=p,num_samples=1,sampling_params=tinker.types.SamplingParams(max_tokens=max_tokens,temperature=0,seed=0,stop=[self.close]));s=r.sequences[0];tokens=list(s.tokens);thought=tokens[:tokens.index(self.close)] if self.close in tokens else tokens;return dict(outputs=[dict(text=self.tok.decode(thought),n_out=len(tokens),clean=self.close in tokens,termination=str(s.stop_reason))],n_in=p.length,n_out=len(tokens),latency=time.time()-start,prompt_cache_hit_tokens=int(getattr(r,'prompt_cache_hit_tokens',0) or 0),thought_tokens=thought,raw_response=dict(sequences=[dict(tokens=tokens,logprobs=list(s.logprobs) if s.logprobs is not None else None,stop_reason=str(s.stop_reason))]))
class FinishRenderer:
 def __init__(self,base,tok):self.base=base;self.tok=tok
 def build_generation_prompt(self,messages):
  import tinker
  thought=messages[-1]['partial_thought_tokens'];p=self.base.build_generation_prompt(messages[:-1]);suffix=self.tok.encode('</think>\n\n{"final_decision": "',add_special_tokens=False);return p.append(tinker.types.EncodedTextChunk(tokens=thought+suffix))
async def main():
 import tinker
 O=H/'bounded_reasoning';O.mkdir(exist_ok=True);en=e.Engine(12.0);await en.init()
 if en.spent+.07+.85>12.0:e.dump(O/'status.json',dict(complete=True,skipped_for_primary_budget_reserve=True,inference_spent=en.spent));print('SKIPPED: protected primary confirmation reserve');return
 service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();native=base._renderers.get_renderer('qwen3_5',tok,model_name=e.MODELS['qwen3.5-4b']['model']);think=ThinkChat();think.client=base.client;think.tok=tok;think.close=tok.encode('</think>',add_special_tokens=False)[0];think.renderer=native;think.renderer_name='qwen3_5_bounded_stop_think_v1';e.MODELS['bounded_think4b']=dict(e.MODELS['qwen3.5-4b']);en.clients['bounded_think4b']=think
 finish=TopChat();finish.client=base.client;finish.tok=tok;finish.ids=[tok.encode(x,add_special_tokens=False)[0] for x in ['A','B']];finish.topk=100;finish.renderer=FinishRenderer(native,tok);finish.renderer_name='qwen3_5_forced_finish_topk100_v1';e.MODELS['bounded_finish4b']=dict(e.MODELS['qwen3.5-4b']);en.clients['bounded_finish4b']=finish
 e.MODELS['gpt-oss-20b']=dict(e.POOL_BY_KEY['gpt-oss-20b'],context=65536);en.clients['gpt-oss-20b']=await asyncio.to_thread(e.RecordingChat,e.MODELS['gpt-oss-20b'],service,'on');items=json.loads((H/'numerical_probe/manifest.json').read_text())['items'];selected=[]
 for family in sorted({x['group'] for x in items}):
  pairs=sorted({x['pair_id'] for x in items if x['group']==family});pid=random.Random(883).choice(pairs);selected.extend(x for x in items if x['pair_id']==pid)
 e.dump(O/'selection.json',dict(seed=883,phase='development numerical pilot',n=len(selected),groups=10,keys=[x['key'] for x in selected],budgets=[0,64,256],primary_reserve_usd=.85));system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];out=O/'predictions.jsonl';saved={(r['condition'],r['item_key']) for r in e.readjsonl(out)}
 async def one(budget,x):
  condition='bounded4b_'+str(budget)
  if (condition,x['key']) in saved:return
  messages=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))];hashes=[];thought=[]
  if budget:
   r=await en.call('bounded_think4b',messages,budget,dict(phase='bounded_reasoning_pilot',budget=budget,item=x['key'],stage='think'));hashes.append(r['hash']);thought=r['response']['thought_tokens']
  finishmsgs=messages+[dict(role='assistant',content='Budgeted partial work; explicit final-label prefix follows.',partial_thought_tokens=thought)];r=await en.call('bounded_finish4b',finishmsgs,1,dict(phase='bounded_reasoning_pilot',budget=budget,item=x['key'],stage='finish'));hashes.append(r['hash']);p=e.parsefinal(r['response']['outputs'][0]['text']);rs=[en.saved[k] for k in hashes];e.append(out,dict(condition=condition,item_key=x['key'],bench=x['bench'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hashes=hashes,cost=sum(y['cost'] for y in rs),cached_prefill_net_estimate=sum(((y['response']['n_in']-.8*y['response'].get('prompt_cache_hit_tokens',0))*.33+y['response']['n_out']*1.005)/1e6 for y in rs),n_in=sum(y['response']['n_in'] for y in rs),n_out=sum(y['response']['n_out'] for y in rs),thought_tokens=len(thought),budget=budget,probability_A=r['response']['probability_A']))
 for budget in [0,64,256]:await asyncio.gather(*(one(budget,x) for x in selected));print('BOUNDED',budget,len(selected),flush=True)
 for x in selected:
  if ('gpt-oss-20b',x['key']) in saved:continue
  r=await en.call('gpt-oss-20b',[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],4096,dict(phase='bounded_numerical_cheap_baseline',item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);e.append(out,dict(condition='gpt-oss-20b',item_key=x['key'],bench=x['bench'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hashes=[r['hash']],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out']))
 e.dump(O/'status.json',dict(complete=True,inference_spent=en.spent,primary_locked_test_unused=True));print('BOUNDED PILOT COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
