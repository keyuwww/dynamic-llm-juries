"""Read-only inventory of this sprint's checkpoint sizes; excludes unrelated runs."""
import asyncio,json,sys
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
async def main():
 import tinker
 e.load_env();rest=tinker.RestClient();records=[]
 for p in (H/'distillation').glob('*/status.json'):
  s=json.loads(p.read_text());run=s.get('model_id')
  if not run:continue
  response=await rest.list_checkpoints(run)
  for c in response.checkpoints:records.append(dict(variant=s['variant'],**c.model_dump(mode='json')))
 (H/'distillation/checkpoint_inventory.json').write_text(json.dumps(records,indent=2));size=sum(r.get('size_bytes') or 0 for r in records);print(dict(checkpoints=len(records),size_gb=size/1e9,estimated_30_day_storage_usd=size/1e9*.10))
if __name__=='__main__':asyncio.run(main())
