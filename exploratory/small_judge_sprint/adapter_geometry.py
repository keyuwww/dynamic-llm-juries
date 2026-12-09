"""Gauge-invariant geometry of actual LoRA weight deltas, no base weights or API calls.
<BA,DC>_F = sum[(B^T D) * (C A^T)^T]. Individual A/B-factor cosine is not meaningful.
"""
import json,hashlib,time,sys
from pathlib import Path
import torch,numpy as np
from safetensors import safe_open
H=Path(__file__).parent;O=H/'adapter_geometry';O.mkdir(exist_ok=True);torch.set_num_threads(2)
models=json.loads((H/'calibration/topk_status.json').read_text())['models'];names=[m.removeprefix('topk_') for m in models if m!='topk_base4b'];paths=[H/'distillation/archives'/n/'adapter_model.safetensors' for n in names]
missing=[str(p) for p in paths if not p.exists()]
if missing:raise SystemExit('Waiting for archived weights: '+str(missing))
configs=[json.loads((p.parent/'adapter_config.json').read_text()) for p in paths];scales=np.array([c['lora_alpha']/c['r'] for c in configs]);handles=[safe_open(str(p),framework='pt',device='cpu') for p in paths];keys=[sorted(k for k in z.keys() if k.endswith('lora_A.weight')) for z in handles];assert all(k==keys[0] for k in keys)
G=np.zeros((len(names),len(names)));start=time.time();module_rows=[]
for count,ak in enumerate(keys[0]):
 bk=ak.replace('lora_A.weight','lora_B.weight');A=[z.get_tensor(ak).float() for z in handles];B=[z.get_tensor(bk).float() for z in handles];g=np.zeros_like(G)
 for i in range(len(names)):
  for j in range(i,len(names)):
   value=float(((B[i].T@B[j])*(A[j]@A[i].T).T).sum())*scales[i]*scales[j];g[i,j]=g[j,i]=value
 G+=g;module_rows.append(dict(module=ak.removesuffix('.lora_A.weight'),norms=np.sqrt(np.maximum(np.diag(g),0)).tolist()))
 if count%25==0:print('MODULE',count,'/',len(keys[0]),'seconds',round(time.time()-start,2),flush=True)
N=np.sqrt(np.maximum(np.diag(G),0));C=G/(N[:,None]*N[None,:]);D=np.sqrt(np.maximum(np.diag(G)[:,None]+np.diag(G)[None,:]-2*G,0));assert np.allclose(np.diag(C),1,atol=1e-6) and np.linalg.eigvalsh(G).min()>-1e-4*np.trace(G)
# Sanity check the trace identity against explicit dense deltas for a small module.
ak=min(keys[0],key=lambda k:handles[0].get_tensor(k).shape[1]*handles[0].get_tensor(k.replace('lora_A.weight','lora_B.weight')).shape[0]);bk=ak.replace('lora_A.weight','lora_B.weight');a=handles[0].get_tensor(ak).float();b=handles[0].get_tensor(bk).float();c=handles[1].get_tensor(ak).float();d=handles[1].get_tensor(bk).float();direct=float(((b@a)*(d@c)).sum());trace=float(((b.T@d)*(c@a.T).T).sum());assert abs(direct-trace)<1e-5*max(abs(direct),1e-8)
out=dict(models=names,gram=G.tolist(),delta_cosine=C.tolist(),delta_distance=D.tolist(),norms=N.tolist(),modules=module_rows,method='Exact Frobenius Gram of scaled BA weight deltas; streamed module tensors; float32 inner products accumulated float64',elapsed_seconds=time.time()-start,archive_sha256={n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in zip(names,paths)},dense_identity_check=dict(module=ak,direct=direct,trace=trace),new_api_cost=0,primary_test_unused=True);(O/'geometry.json').write_text(json.dumps(out,indent=2));print('GEOMETRY COMPLETE',len(names),'models',time.time()-start,flush=True)
