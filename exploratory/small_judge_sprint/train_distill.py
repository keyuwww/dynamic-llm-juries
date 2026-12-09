"""Private 4B supervised LoRA baseline with shared-budget preflight and durable step records."""
import argparse,asyncio,json,random,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from playbook import e,HERE,ROOT
import tinker
from transformers import AutoTokenizer
from tinker_cookbook import renderers
from tinker_cookbook.supervised.data import conversation_to_datum
OUT=HERE/'distillation';RATE=.737

def inference_cost():return sum(r['cost'] for r in e.readjsonl(HERE/'inference/calls.jsonl'))
def training_reserved():return sum(r['cost_upper'] for r in e.readjsonl(OUT/'training_ledger.jsonl'))
def plain(x):
 if x is None or isinstance(x,(str,int,float,bool)):return x
 if isinstance(x,dict):return {k:plain(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [plain(v) for v in x]
 if hasattr(x,'tolist'):return x.tolist()
 if hasattr(x,'data'):return plain(x.data)
 return str(x)
async def main(a):
 variant=a.variant;folder=OUT/variant;folder.mkdir(exist_ok=True);status=folder/'status.json'
 if status.exists():
  old=json.loads(status.read_text())
  if old.get('complete'):print('Already complete; refusing duplicate training');return
  raise RuntimeError('Prior training attempt exists; inspect saved state before any retry')
 rows=e.readjsonl(OUT/(variant+'.jsonl'));tok=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True);renderer=renderers.get_renderer('qwen3_5_disable_thinking',tok,model_name='Qwen/Qwen3.5-4B');data=[];lengths=[]
 for x in rows:
  d=conversation_to_datum(x['messages']+[dict(role='assistant',content=x['target'])],renderer,max_length=None,train_on_what=renderers.TrainOnWhat.LAST_ASSISTANT_MESSAGE,reduction='mean');assert d.model_input.length<65536;data.append(d);lengths.append(d.model_input.length)
 total=sum(lengths)*a.epochs*RATE/1e6
 # No simultaneous independent budget consumers: only start after playbook validation completes.
 marker=HERE/'playbook/validation_status.json'
 if not marker.exists() or not json.loads(marker.read_text()).get('complete'):raise RuntimeError('Inference job is still active; training has not started')
 if training_reserved()+total>7.0:raise RuntimeError('Training allocation $7.00 cannot reserve this job')
 if inference_cost()+training_reserved()+total+1.0>20:raise RuntimeError('Shared $20 budget cannot reserve this job plus $1 storage allowance')
 e.load_env();service=tinker.ServiceClient();tc=await service.create_lora_training_client(base_model='Qwen/Qwen3.5-4B',rank=16,seed=a.seed,user_metadata={'experiment':'small-judge-sprint','variant':variant})
 config=dict(variant=variant,base='Qwen/Qwen3.5-4B',rank=16,seed=a.seed,learning_rate=.0001,epochs=a.epochs,batch_size=8,n=len(data),tokens_per_epoch=sum(lengths),estimated_train_cost=total,model_id=str(tc.model_id),started=time.time(),complete=False,storage_allowance=1.0,sampler_only=a.sampler_only)
 e.dump(status,config);e.dump(folder/'config.json',config)
 step=0;checkpoints=[]
 for epoch in range(a.epochs):
  order=list(range(len(data)));random.Random(a.seed+epoch).shuffle(order)
  for start in range(0,len(order),8):
   ix=order[start:start+8];batch=[data[i] for i in ix];cost=sum(lengths[i] for i in ix)*RATE/1e6
   if inference_cost()+training_reserved()+cost+1.0>20:raise RuntimeError('Shared budget reached before training step')
   reservation=dict(variant=variant,step=step,epoch=epoch+1,n=len(batch),tokens=sum(lengths[i] for i in ix),cost_upper=cost,timestamp=time.time());e.append(OUT/'training_ledger.jsonl',reservation)
   future=tc.forward_backward(batch,'cross_entropy');optim=tc.optim_step(tinker.AdamParams(learning_rate=.0001));res=await future;op=await optim
   record=dict(**reservation,metrics=plain(res.metrics),loss_fn_outputs=plain(res.loss_fn_outputs),optim_result=str(op),complete=True);e.append(folder/'training_outputs.jsonl',record);step+=1
   if step==1 or step%5==0:print(variant,'step',step,'epoch',epoch+1,'reserved_train_cost',training_reserved(),flush=True)
  save=await tc.save_weights_for_sampler(name=f'{variant}-epoch-{epoch+1}',ttl_seconds=30*86400 if a.sampler_only else None);state=save if a.sampler_only else await tc.save_state(name=f'{variant}-state-{epoch+1}')
  checkpoint=dict(epoch=epoch+1,sampler_path=save.path,state_path=state.path,step=step,timestamp=time.time());checkpoints.append(checkpoint);e.dump(folder/'checkpoints.json',checkpoints)
 config.update(complete=True,finished=time.time(),checkpoints=checkpoints,actual_token_cost_estimate=sum(r['cost_upper'] for r in e.readjsonl(OUT/'training_ledger.jsonl') if r['variant']==variant));e.dump(status,config);print('TRAINING COMPLETE',variant,config['actual_token_cost_estimate'],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--variant',choices=['labels_matched','teacher_rationale','labels_expanded','labels_finance','labels_preference','rationale_first','labels_matched_seed43','cv_finance_fold0','cv_finance_fold1','cv_finance_fold2','cv_finance_refit'],required=True);p.add_argument('--epochs',type=int,default=2);p.add_argument('--seed',type=int,default=42);p.add_argument('--sampler-only',action='store_true');args=p.parse_args()
 if args.variant.startswith('cv_finance_'):
  from train_decision import main as decision_main
  print('CV protocol dispatch: decision-token-only objective',flush=True);asyncio.run(decision_main(args))
 else:asyncio.run(main(args))
