"""Exact LoRA delta composition and rank-preserving SVD, without loading the base model.
A/B factors are never naively averaged. All validation uses random vectors, not evaluation labels.
"""
import json,hashlib,time
from pathlib import Path
import torch
from safetensors.torch import load_file,save_file
H=Path(__file__).parent;O=H/'merging';O.mkdir(exist_ok=True);torch.set_num_threads(2)
parents=[H/'distillation/archives/labels_finance_ep1',H/'distillation/archives/labels_preference_ep1'];weights=[load_file(str(p/'adapter_model.safetensors')) for p in parents];configs=[json.loads((p/'adapter_config.json').read_text()) for p in parents];assert weights[0].keys()==weights[1].keys();assert all(c['r']==16 and c['lora_alpha']==32 for c in configs);gen=torch.Generator().manual_seed(238)
recipes=[('merge_f025_p075',.25,16),('merge_f050_p050',.5,16),('merge_f075_p025',.75,16),('merge_f050_p050_exact32',.5,32)]
for name,finance_weight,rank in recipes:
 folder=O/name
 if (folder/'recipe.json').exists():print('Already prepared',name,flush=True);continue
 folder.mkdir(exist_ok=True);merged={};diagnostics=[];start=time.time()
 for ak in sorted(k for k in weights[0] if k.endswith('lora_A.weight')):
  bk=ak.replace('lora_A.weight','lora_B.weight');a1,a2=[x[ak].float() for x in weights];b1,b2=[x[bk].float() for x in weights];assert a1.shape==a2.shape and b1.shape==b2.shape;ac=torch.cat([a1,a2],dim=0);bc=torch.cat([finance_weight*b1,(1-finance_weight)*b2],dim=1)
  if rank==16:
   qb,rb=torch.linalg.qr(bc,mode='reduced');qa,ra=torch.linalg.qr(ac.T,mode='reduced');u,s,vh=torch.linalg.svd(rb@ra.T,full_matrices=False);root=torch.sqrt(s[:16]);b=(qb@u[:,:16])*root.unsqueeze(0);a=(root.unsqueeze(1)*vh[:16])@qa.T;energy=float(s[:16].square().sum()/s.square().sum())
  else:a,b=ac,bc;energy=1.
  x=torch.randn(a1.shape[1],3,generator=gen);target=finance_weight*(b1@(a1@x))+(1-finance_weight)*(b2@(a2@x));actual=b@(a@x);rel=float(torch.linalg.vector_norm(actual-target)/torch.linalg.vector_norm(target).clamp_min(1e-20));norm1=torch.trace((b1.T@b1)@(a1@a1.T)).clamp_min(0);norm2=torch.trace((b2.T@b2)@(a2@a2.T)).clamp_min(0);cross=torch.trace((b1.T@b2)@(a2@a1.T));cos=float(cross/(norm1*norm2).sqrt().clamp_min(1e-20));diagnostics.append(dict(module=ak.replace('.lora_A.weight',''),retained_energy=energy,random_vector_relative_error=rel,parent_delta_cosine=cos))
  if rank==32:assert rel<1e-5
  merged[ak]=a.contiguous();merged[bk]=b.contiguous()
 assert set(merged)==set(weights[0]);save_file(merged,str(folder/'adapter_model.safetensors'));config=dict(configs[0]);config.update(r=rank,lora_alpha=2*rank);(folder/'adapter_config.json').write_text(json.dumps(config,indent=2));recipe=dict(name=name,finance_weight=finance_weight,preference_weight=1-finance_weight,rank=rank,lora_alpha=2*rank,base_model='Qwen/Qwen3.5-4B',parents=[str(p) for p in parents],parent_hashes=[hashlib.sha256((p/'adapter_model.safetensors').read_bytes()).hexdigest() for p in parents],method='Exact concatenated delta followed by QR/small-SVD rank reduction' if rank==16 else 'Exact concatenated low-rank delta',min_retained_energy=min(d['retained_energy'] for d in diagnostics),mean_retained_energy=sum(d['retained_energy'] for d in diagnostics)/len(diagnostics),max_random_vector_relative_error=max(d['random_vector_relative_error'] for d in diagnostics),source_training_cost_excluded_from_merge_cost=False,new_gradient_training_cost=0,elapsed_seconds=time.time()-start,diagnostics=diagnostics);(folder/'recipe.json').write_text(json.dumps(recipe,indent=2));print(name,'rank',rank,'min_energy',recipe['min_retained_energy'],'seconds',recipe['elapsed_seconds'],flush=True)
