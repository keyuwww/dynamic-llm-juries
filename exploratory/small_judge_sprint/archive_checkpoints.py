"""Preserve each sprint LoRA checkpoint locally, then bound private cloud retention.
No publishing; no other run modified. Signed download URLs are never logged.
"""
import asyncio,hashlib,json,sys,time,urllib.request
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
O=H/'distillation';ARCH=O/'archives';ARCH.mkdir(exist_ok=True)
async def main():
 import tinker
 e.load_env();service=tinker.ServiceClient();rest=tinker.RestClient();ledger=O/'archive_ledger.jsonl';done={x['state_path']:x for x in e.readjsonl(ledger)}
 for p in sorted(O.glob('*/checkpoints.json')):
  variant=p.parent.name
  for ck in json.loads(p.read_text()):
   if ck['state_path'] in done:continue
   if ck['state_path']==ck['sampler_path']:
    # Sampler-only checkpoints cannot initialize a training client or be exported
    # by the current SDK. Preserve inference access; never imply a local archive.
    days=180 if variant=='cv_finance_refit' else 30
    await rest.set_checkpoint_ttl_from_tinker_path(ck['sampler_path'],days*86400)
    row=dict(variant=variant,epoch=ck['epoch'],state_path=ck['state_path'],sampler_path=ck['sampler_path'],local_archive=False,cloud_sampler_retention_days=days,reason='Sampler-only checkpoint: current SDK cannot export or resume training; local calls and training outputs preserved.',timestamp=time.time())
    e.append(O/'cloud_only_retention.jsonl',row);print('CLOUD ONLY',variant,days,'days',flush=True);continue
   export_days=1 if variant.startswith('cv_finance_') else 7
   folder=(ARCH/(variant+'_ep'+str(ck['epoch']))).resolve();folder.mkdir(exist_ok=True);tc=await service.create_training_client_from_state(ck['state_path']);ext=await tc.save_weights_external(name=variant+'-archive-ep'+str(ck['epoch']),ttl_seconds=export_days*86400);links=await rest.get_external_weights_urls(ext.path);files=[]
   for relative,url in links.urls.items():
    dest=(folder/relative).resolve()
    if not dest.is_relative_to(folder):raise ValueError('Unsafe checkpoint filename')
    dest.parent.mkdir(parents=True,exist_ok=True);await asyncio.to_thread(urllib.request.urlretrieve,url,dest);files.append(dict(relative=relative,size=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
   assert files and all(f['size']>0 for f in files)
   # Preserve sampler and resumable optimizer state thirty days; archived weights remain local.
   if ck['state_path']!=ck['sampler_path']:await rest.set_checkpoint_ttl_from_tinker_path(ck['state_path'],21*86400)
   await rest.set_checkpoint_ttl_from_tinker_path(ck['sampler_path'],30*86400)
   row=dict(variant=variant,epoch=ck['epoch'],state_path=ck['state_path'],sampler_path=ck['sampler_path'],external_path=ext.path,local_folder=str(folder),files=files,cloud_state_retention_days=21,cloud_sampler_retention_days=30,cloud_export_retention_days=export_days,timestamp=time.time());e.append(ledger,row);done[ck['state_path']]=row;print('ARCHIVED',variant,ck['epoch'],'bytes',sum(f['size'] for f in files),flush=True)
if __name__=='__main__':asyncio.run(main())
