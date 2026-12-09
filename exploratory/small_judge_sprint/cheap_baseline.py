"""Same-prompt GPT-OSS20B validation; API cost, not parameter count, determines cheap baseline."""
import asyncio,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));from playbook import e,HERE
from eligibility import items as eligible_items
async def main():
 e.MODELS['gpt-oss-20b']=dict(e.POOL_BY_KEY['gpt-oss-20b'],context=65536);engine=e.Engine(12.0);await engine.init();system=json.loads(next((HERE/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];m=json.loads((HERE/'manifest.json').read_text());p=HERE/'distillation/validation_predictions.jsonl';saved={(x['model'],x['mode'],x['item_key']) for x in e.readjsonl(p)}
 async def one(x):
  model='gpt-oss-20b';mode='normal'
  if (model,mode,x['key']) in saved:return
  r=await engine.call(model,[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],4096,dict(phase='cheap_baseline_validation',model=model,bench=x['bench'],item=x['key']));q=e.parsefinal(r['response']['outputs'][0]['text']);e.append(p,dict(model=model,mode=mode,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=q['pred']==x['gold'],**q,call_hash=r['hash'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],latency=r['response']['latency']))
 for b in ['bffpair','alpacafarm']:
  await asyncio.gather(*(one(x) for x in eligible_items(m,b)));print('CHEAP BASELINE COMPLETE',b,flush=True)
if __name__=='__main__':asyncio.run(main())
