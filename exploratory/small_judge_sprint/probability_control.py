"""Exact A/B normalized probability in one prefill, via specified prompt-token scores.
No approximation 1-p(chosen) across full vocabulary. Dummy A input is scored before reading it.
"""
import asyncio,json,sys,time,argparse,math,inspect
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parent));from playbook import e,HERE
from eligibility import items as eligible_items
PREFIX='{"final_decision": "'
class ProbabilityRenderer:
 def __init__(self,base,tok):self.base=base;self.tok=tok
 def build_generation_prompt(self,msgs):
  import tinker
  return self.base.build_generation_prompt(msgs).append(tinker.types.EncodedTextChunk(tokens=self.tok.encode(PREFIX+'A',add_special_tokens=False)))
class ProbabilityChat:
 async def chat(self,messages,max_tokens=1,temperature=0,seed=0):
  import tinker
  p=self.renderer.build_generation_prompt(messages);n=p.length;ids=torch.full((n-1,2),-1,dtype=torch.long);ids[-1]=torch.tensor(self.ids);start=time.time();res=await asyncio.wait_for(self.client.sample(prompt=p,num_samples=1,sampling_params=tinker.types.SamplingParams(max_tokens=1,temperature=0,seed=0),target_prompt_logprobs=tinker.types.TensorData.from_torch_sparse(ids,pad_value=-1)),600);lp=res.target_prompt_logprobs.to_torch().to_dense()[-1].tolist();assert all(math.isfinite(v) for v in lp);prob=torch.softmax(torch.tensor(lp,dtype=torch.float64),dim=-1).tolist();decision='A' if prob[0]>prob[1] else 'B';no=sum(len(s.tokens) for s in res.sequences);return dict(outputs=[dict(text=json.dumps({'final_decision':decision,'probability_A':prob[0]}),n_out=no,clean=True,termination='constrained_A_B_score')],n_in=n,n_out=no,latency=time.time()-start,renderer=self.renderer_name,probability_A=prob[0],raw_AB_logprobs=lp,raw_response=dict(sequences=[dict(tokens=list(s.tokens),logprobs=list(s.logprobs) if s.logprobs is not None else None,stop_reason=str(s.stop_reason)) for s in res.sequences]),protocol='Score A and B at final dummy-token position using identical preceding context; one following sampled token is ignored but billed.')
async def main(args):
 import tinker
 engine=e.Engine(12.0);await engine.init();service=tinker.ServiceClient();base=engine.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;sources=[('base4b',None)]
 variants=['labels_matched','teacher_rationale','labels_expanded','labels_finance','labels_preference','choice_only_expanded','binary_hard_preference','binary_soft_preference','labels_matched_seed43','binary_paired_hard_preference','binary_consistency_preference']
 for v in variants:
  p=HERE/'distillation'/v/'checkpoints.json'
  if p.exists():
   for ck in json.loads(p.read_text()):sources.append((v+'_ep'+str(ck['epoch']),ck['sampler_path']))
 if args.pilot:sources=sources[:2]
 models=[]
 for name,path in sources:
  key='prob_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=ProbabilityChat();c.client=await service.create_sampling_client(model_path=path) if path else base.client;c.tok=base.client.get_tokenizer();c.ids=[c.tok.encode(x,add_special_tokens=False)[0] for x in ['A','B']];assert all(len(c.tok.encode(x,add_special_tokens=False))==1 for x in ['A','B']);c.renderer=ProbabilityRenderer(base.renderer,c.tok);c.renderer_name=base.renderer_name+'_specified_AB_scores_dummy_A_v1';engine.clients[key]=c;models.append(key)
 system=json.loads(next((HERE/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];m=json.loads((HERE/'manifest.json').read_text());out=HERE/'calibration'/('probability_pilot.jsonl' if args.pilot else 'probability_validation.jsonl');saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(model,x):
  if (model,x['key']) in saved:return
  r=await engine.call(model,[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],1,dict(phase='AB_probability_train_pilot' if args.pilot else 'AB_probability_validation',bench=x['bench'],model=model,item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);e.append(out,dict(model=model,mode='AB_probability',bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=p['pred']==x['gold'],**p,call_hash=r['hash'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],probability_A=r['response']['probability_A'],raw_AB_logprobs=r['response']['raw_AB_logprobs'],latency=r['response']['latency']))
 for model in models:
  for b in ['bffpair','alpacafarm']:
   data=m['parts'][b+'/train'][:2] if args.pilot else eligible_items(m,b);await asyncio.gather(*(one(model,x) for x in data));print('AB PROBABILITY',model,b,len(data),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--pilot',action='store_true');asyncio.run(main(p.parse_args()))
