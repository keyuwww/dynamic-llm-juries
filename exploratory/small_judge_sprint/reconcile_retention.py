"""Bound storage for this sprint only. Local artifacts remain; nothing is published."""
import asyncio,json,sys,time
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
async def main():
 import tinker
 e.load_env();rest=tinker.RestClient();records=[]
 for p in sorted((H/'distillation').glob('*/checkpoints.json')):
  for ck in json.loads(p.read_text()):
   if ck['state_path']!=ck['sampler_path']:
    await rest.set_checkpoint_ttl_from_tinker_path(ck['state_path'],21*86400);records.append(dict(path=ck['state_path'],kind='optimizer_state',retention_days=21))
   days=180 if p.parent.name=='cv_finance_refit' else 30
   await rest.set_checkpoint_ttl_from_tinker_path(ck['sampler_path'],days*86400);records.append(dict(path=ck['sampler_path'],kind='sampler_weights',retention_days=days))
 e.dump(H/'distillation/retention_reconciliation.json',dict(complete=True,timestamp=time.time(),records=records,scope='Only checkpoints named by this sprint manifests. Local weight archives and call outputs remain saved.'))
 print('RETENTION RECONCILED',len(records),flush=True)
if __name__=='__main__':asyncio.run(main())
