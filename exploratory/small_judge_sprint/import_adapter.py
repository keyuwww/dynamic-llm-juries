"""Private Tinker import of our locally archived/merged adapter. No model publishing.
Signed upload URLs stay in memory and are never recorded. No gradient steps are performed.
"""
import asyncio,argparse,json,sys,time,hashlib
from pathlib import Path
import requests
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
async def main(a):
 import tinker
 folder=Path(a.folder).resolve();config=json.loads((folder/'adapter_config.json').read_text());rank=int(config['r']);assert config['lora_alpha']==2*rank;O=H/'merging';O.mkdir(exist_ok=True);status=O/(a.name+'_import.json')
 if status.exists():
  old=json.loads(status.read_text())
  if old.get('complete'):print('Already imported',a.name,flush=True);return
  raise RuntimeError('Prior import is incomplete; inspect before retrying')
 e.load_env();rest=tinker.RestClient();service=tinker.ServiceClient();lc=tinker.LoraConfig(rank=rank,seed=42,train_unembed=True,train_mlp=True,train_attn=True);upload=await rest.external_weights_upload_start(base_model='Qwen/Qwen3.5-4B',lora_config=lc);record=dict(name=a.name,folder=str(folder),rank=rank,upload_id=upload.upload_id,started=time.time(),complete=False,file_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob('adapter_*')});e.dump(status,record)
 def put(relative,url):
  file=(folder/relative).resolve()
  if not file.is_relative_to(folder) or not file.is_file():raise ValueError('Unexpected private upload filename')
  try:
   with file.open('rb') as f:response=requests.put(url,data=f,timeout=300)
  except requests.RequestException as error:raise RuntimeError('Private upload transport failed: '+type(error).__name__) from None
  if not response.ok:raise RuntimeError('Private upload failed with HTTP '+str(response.status_code))
 for relative,url in upload.urls.items():await asyncio.to_thread(put,relative,url)
 finished=await rest.external_weights_upload_finish(upload.upload_id);record['external_path']=finished.tinker_path;e.dump(status,record);await rest.set_checkpoint_ttl_from_tinker_path(finished.tinker_path,7*86400)
 client=await service.create_lora_training_client(base_model='Qwen/Qwen3.5-4B',rank=rank,seed=42,user_metadata={'experiment':'small-judge-sprint','merged_adapter':a.name});await client.load_state(finished.tinker_path);sampler=await client.save_weights_for_sampler(name=a.name,ttl_seconds=7*86400);record.update(sampler_path=sampler.path,complete=True,finished=time.time(),new_training_tokens=0,private=True,cloud_retention_days=7);e.dump(status,record)
 reg=O/'registry.json';registry=json.loads(reg.read_text()) if reg.exists() else {};registry[a.name]=record;e.dump(reg,registry);print('PRIVATE IMPORT COMPLETE',a.name,'rank',rank,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--folder',required=True);p.add_argument('--name',required=True);asyncio.run(main(p.parse_args()))
