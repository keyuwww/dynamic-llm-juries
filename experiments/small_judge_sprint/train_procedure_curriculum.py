"""One tiny verified-process weight update. No primary model selection changes."""
import asyncio,json,sys,time,random,hashlib,urllib.request
from pathlib import Path
import torch,tinker
from transformers import AutoTokenizer
from tinker_cookbook import renderers
from tinker_cookbook.supervised.data import conversation_to_datum
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from train_distill import training_reserved,plain
from procedure_tools import rounded
O=H/'distillation/procedure_curriculum';O.mkdir(exist_ok=True)
async def main():
 status=O/'status.json'
 if status.exists():raise RuntimeError('Inspect existing status; never silently repeat training')
 manifest=json.loads((H/'procedure_curriculum/manifest.json').read_text());assert manifest['within_training_cap'];rows=e.readjsonl(H/'distillation/procedure_curriculum.jsonl');tok=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True);ren=renderers.get_renderer('qwen3_5_disable_thinking',tok,model_name='Qwen/Qwen3.5-4B');data=[];lengths=[];mask_audit=[]
 for row in rows:
  obj=json.loads(row['target']);assert str(rounded(obj['calculation']))==obj['return_percent'];encoded=tok(row['target'],add_special_tokens=False,return_offsets_mapping=True);ids=encoded['input_ids'];datum=conversation_to_datum(row['messages']+[dict(role='assistant',content=row['target'])],ren,max_length=None,train_on_what=renderers.TrainOnWhat.LAST_ASSISTANT_MESSAGE,reduction='mean');targets=datum.loss_fn_inputs['target_tokens'].to_torch().tolist();starts=[i for i in range(len(targets)-len(ids)+1) if targets[i:i+len(ids)]==ids];assert len(starts)==1;start=starts[0];original=datum.loss_fn_inputs['weights'].to_torch();weights=(original>0).float()*.1;spans=[]
  for field in ['allocation','calculation','return_percent','final_decision']:
   prefix='"'+field+'": "';left=row['target'].index(prefix)+len(prefix);right=left+len(obj[field]);spans.append((left,right,4 if field=='final_decision' else 2 if field=='allocation' else 1,field))
  for j,(left,right) in enumerate(encoded['offset_mapping']):
   matches=[weight for a,b,weight,field in spans if left<b and right>a]
   if matches:weights[start+j]=max(matches)
  assert weights.sum()>0 and (weights>0).sum()<=int((original>0).sum());weights/=weights.sum();datum.loss_fn_inputs['weights']=tinker.TensorData.from_torch(weights);data.append(datum);lengths.append(datum.model_input.length);mask_audit.append(dict(item_key=row['item_key'],json_start=start,target_tokens=len(ids),weighted_tokens=int((weights>0).sum()),weight_sum=float(weights.sum()),max_weight=float(weights.max())))
 cost=sum(lengths)*.737/1e6;assert abs(cost-manifest['train_cost_upper'])<1e-10
 if training_reserved()+cost>7:raise RuntimeError('Entire process curriculum exceeds remaining training cap')
 e.dump(O/'mask_audit.json',mask_audit);config=dict(variant='procedure_curriculum',base='Qwen/Qwen3.5-4B',rank=16,seed=42,learning_rate=.0001,epochs=1,batch_size=8,n=len(data),tokens=sum(lengths),estimated_train_cost_upper=cost,complete=False,started=time.time(),loss='Weighted assistant semantic values; format0.1, allocation2, calculation/return1, finaldecision4, per-example normalized',primary_models_unchanged=True);e.dump(O/'config.json',config);e.load_env();service=tinker.ServiceClient();tc=await service.create_lora_training_client(base_model=config['base'],rank=16,seed=42,user_metadata={'experiment':'small-judge-sprint','variant':'procedure_curriculum'});config['model_id']=str(tc.model_id);e.dump(status,config);order=list(range(len(data)));random.Random(42).shuffle(order)
 for step,start in enumerate(range(0,len(order),8)):
  ix=order[start:start+8];tokens=sum(lengths[i] for i in ix);upper=tokens*.737/1e6
  assert training_reserved()+upper<=7;e.append(H/'distillation/training_ledger.jsonl',dict(variant='procedure_curriculum',epoch=1,step=step,n=len(ix),tokens=tokens,cost_upper=upper,billing_multiplier=1,timestamp=time.time()));fb=tc.forward_backward([data[i] for i in ix],'cross_entropy');opt=tc.optim_step(tinker.AdamParams(learning_rate=.0001));result=await fb;optim=await opt;e.append(O/'training_outputs.jsonl',dict(step=step,epoch=1,tokens=tokens,cost_upper=upper,metrics=plain(result.metrics),loss_fn_outputs=plain(result.loss_fn_outputs),optim_result=str(optim),complete=True));print('PROCEDURE TRAIN',step+1,'of',len(data)//8,'reserved',training_reserved(),flush=True)
 sampler=await tc.save_weights_for_sampler(name='procedure-curriculum-epoch-1',ttl_seconds=30*86400);state=await tc.save_state(name='procedure-curriculum-state-1',ttl_seconds=21*86400);ck=dict(epoch=1,sampler_path=sampler.path,state_path=state.path,step=step+1,timestamp=time.time());e.dump(O/'checkpoints.json',[ck])
 # Export while the training client is live. Private files only, URLs never printed.
 ext=await tc.save_weights_external(name='procedure-curriculum-archive',ttl_seconds=86400);rest=tinker.RestClient();links=await rest.get_external_weights_urls(ext.path);folder=(H/'distillation/archives/procedure_curriculum_ep1').resolve();folder.mkdir(exist_ok=True);files=[]
 for name,url in links.urls.items():
  dest=(folder/name).resolve();assert dest.is_relative_to(folder);dest.parent.mkdir(parents=True,exist_ok=True);await asyncio.to_thread(urllib.request.urlretrieve,url,dest);files.append(dict(relative=name,size=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
 assert files;e.append(H/'distillation/archive_ledger.jsonl',dict(variant='procedure_curriculum',epoch=1,state_path=state.path,sampler_path=sampler.path,external_path=ext.path,local_folder=str(folder),files=files,cloud_state_retention_days=21,cloud_sampler_retention_days=30,cloud_export_retention_days=1,timestamp=time.time()));config.update(complete=True,finished=time.time(),checkpoints=[ck],actual_token_cost_upper=cost,locally_archived=True);e.dump(status,config);e.dump(H/'procedure_curriculum/training_status.json',dict(complete=True,training_cost_upper=cost,primary_models_unchanged=True));print('PROCEDURE COMPLETE',cost,flush=True)
if __name__=='__main__':asyncio.run(main())
