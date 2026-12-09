"""Direct A/B objective controls, with hard/soft human vote targets. Private 4B LoRA.
Client custom loss conservatively reserves twice standard token cost. No test scoring.
"""
import asyncio,argparse,json,random,sys,time
from pathlib import Path
import numpy as np,pandas as pd,torch,tinker
from transformers import AutoTokenizer
from tinker_cookbook import renderers
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from train_distill import plain,training_reserved,inference_cost
PREFIX='{"final_decision": "';RATE=.737;O=H/'distillation'
def binary_loss(logps,q):
 normalized=logps-torch.logsumexp(logps,dim=-1);return -(q*normalized[0]+(1-q)*normalized[1])
async def main(a):
 variant=a.variant;folder=O/variant;folder.mkdir(exist_ok=True);status=folder/'status.json'
 if status.exists():
  if json.loads(status.read_text()).get('complete'):print('Already complete');return
  raise RuntimeError('An unfinished run requires inspection before retry')
 rows=e.readjsonl(O/(variant+'.jsonl')) if variant.startswith('cv_finance_') else e.readjsonl(O/'labels_expanded.jsonl');binary=variant in ['binary_hard_preference','binary_soft_preference','binary_paired_hard_preference','binary_consistency_preference'];paired=variant in ['binary_paired_hard_preference','binary_consistency_preference']
 if binary:rows=[r for r in rows if r['bench']=='alpacafarm']
 table=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/alpacafarm_items.pkl').set_index('key');tok=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True);ren=renderers.get_renderer('qwen3_5_disable_thinking',tok,model_name='Qwen/Qwen3.5-4B');letters=[tok.encode(x,add_special_tokens=False) for x in ['A','B']];assert all(len(x)==1 for x in letters);ids=[x[0] for x in letters];data=[];lengths=[];metadata=[]
 for r in rows:
  gold=int(json.loads(r['target'])['final_decision']=='A');q=float(gold)
  if variant=='binary_soft_preference':
   source=table.loc[r['item_key']];vs=source['votes'];q=sum(v=='first' for v in vs)/len(vs);q=q if int(source['order'])==0 else 1-q;assert (q>.5)==bool(gold)
  prompt=ren.build_generation_prompt(r['messages']).append(tinker.types.EncodedTextChunk(tokens=tok.encode(PREFIX,add_special_tokens=False)));n=prompt.length
  if binary:
   targets=torch.zeros(n,2,dtype=torch.long);targets[-1]=torch.tensor(ids);datum=tinker.Datum(model_input=prompt,loss_fn_inputs={'target_tokens':targets,'weights':torch.zeros(n,2),'probability_A':torch.tensor([q])})
  else:
   targets=torch.zeros(n,dtype=torch.long);targets[-1]=ids[0 if gold else 1];weights=torch.zeros(n);weights[-1]=1;datum=tinker.Datum(model_input=prompt,loss_fn_inputs={'target_tokens':targets,'weights':weights})
  assert n<65536;data.append(datum);lengths.append(n);metadata.append(dict(bench=r['bench'],item_key=r['item_key'],probability_A=q,n=n))
 multiplier=2 if binary else 1;total=sum(lengths)*RATE*multiplier/1e6;config=dict(variant=variant,base='Qwen/Qwen3.5-4B',rank=16,seed=42,learning_rate=.0001,epochs=1,batch_size=8,n=len(data),tokens_per_epoch=sum(lengths),estimated_train_cost_upper=total,billing_multiplier=multiplier,loss='A/B-normalized cross-entropy with observed human vote fractions' if variant=='binary_soft_preference' else 'A/B-normalized cross-entropy with majority labels' if binary else 'Full-vocabulary cross-entropy on decision token only',position_consistency_js_weight_per_example=.5 if variant=='binary_consistency_preference' else 0,pair_grouped_minibatches=paired,sampler_only=variant.startswith('cv_finance_'),prefix=PREFIX,started=time.time(),complete=False)
 e.dump(folder/'config.json',config);e.dump(folder/'training_examples.json',metadata)
 if training_reserved()+total>7.0 or inference_cost()+training_reserved()+total+1.0>20:raise RuntimeError('Insufficient shared budget for entire training control')
 e.load_env();service=tinker.ServiceClient();tc=await service.create_lora_training_client(base_model=config['base'],rank=16,seed=42,user_metadata={'experiment':'small-judge-sprint','variant':variant});config['model_id']=str(tc.model_id);e.dump(status,config);order=list(range(len(data)))
 if paired:
  pairs={}
  for i,row in enumerate(rows):pairs.setdefault(row['item_key'].rsplit('|',1)[0],[]).append(i)
  pairlist=[sorted(ix,key=lambda i:int(table.loc[rows[i]['item_key'],'order'])) for _,ix in sorted(pairs.items())];assert all(len(ix)==2 for ix in pairlist);random.Random(42).shuffle(pairlist);order=[i for ix in pairlist for i in ix]
 else:random.Random(42).shuffle(order)
 def loss_fn(batch,lps):
  losses=[binary_loss(lp[-1],float(d.loss_fn_inputs['probability_A'].to_torch()[0])) for d,lp in zip(batch,lps)];ce=torch.stack(losses).sum();jses=[]
  if variant=='binary_consistency_preference':
   for i in range(0,len(lps),2):
    u=torch.softmax(lps[i][-1],dim=-1);v=torch.flip(torch.softmax(lps[i+1][-1],dim=-1),dims=[0]);mix=(u+v)/2;js=.5*((u*(torch.log(u.clamp_min(1e-12))-torch.log(mix.clamp_min(1e-12)))).sum()+(v*(torch.log(v.clamp_min(1e-12))-torch.log(mix.clamp_min(1e-12)))).sum());jses.append(js)
  loss=ce+torch.stack(jses).sum() if jses else ce
  return loss,{'binary_ce':float(ce.detach())/len(batch),'position_js':float(torch.stack(jses).mean().detach()) if jses else 0,'n_examples':len(batch)}
 for step,start in enumerate(range(0,len(order),8)):
  ix=order[start:start+8];batch=[data[i] for i in ix];cost=sum(lengths[i] for i in ix)*RATE*multiplier/1e6
  if inference_cost()+training_reserved()+cost+1.0>20 or training_reserved()+cost>7.0:raise RuntimeError('Shared budget reached before step')
  reservation=dict(variant=variant,step=step,epoch=1,n=len(batch),tokens=sum(lengths[i] for i in ix),cost_upper=cost,billing_multiplier=multiplier,timestamp=time.time());e.append(O/'training_ledger.jsonl',reservation)
  f=tc.forward_backward_custom(batch,loss_fn) if binary else tc.forward_backward(batch,'cross_entropy');opt=tc.optim_step(tinker.AdamParams(learning_rate=.0001));result=await f;op=await opt;e.append(folder/'training_outputs.jsonl',dict(**reservation,metrics=plain(result.metrics),loss_fn_outputs=plain(result.loss_fn_outputs),optim_result=str(op),complete=True))
  if step==0 or (step+1)%5==0:print('DECISION TRAIN',variant,step+1,'reserved_train',training_reserved(),flush=True)
 save=await tc.save_weights_for_sampler(name=variant+'-epoch-1',ttl_seconds=30*86400 if variant.startswith('cv_finance_') else None);state=save if variant.startswith('cv_finance_') else await tc.save_state(name=variant+'-state-1');ck=dict(epoch=1,sampler_path=save.path,state_path=state.path,step=step+1,timestamp=time.time());e.dump(folder/'checkpoints.json',[ck]);config.update(complete=True,finished=time.time(),checkpoints=[ck],actual_token_cost_upper=total);e.dump(status,config);print('COMPLETE',variant,total,flush=True)
if __name__=='__main__':
 # Pure local check of the binary objective, including soft-target optimality.
 t=torch.tensor([np.log(.75),np.log(.25)],requires_grad=True);binary_loss(t,.75).backward();assert float(torch.abs(t.grad).max())<1e-6
 p=argparse.ArgumentParser();p.add_argument('--variant',choices=['choice_only_expanded','binary_hard_preference','binary_soft_preference','binary_paired_hard_preference','binary_consistency_preference','cv_finance_fold0','cv_finance_fold1','cv_finance_fold2','cv_finance_refit'],required=True);asyncio.run(main(p.parse_args()))
