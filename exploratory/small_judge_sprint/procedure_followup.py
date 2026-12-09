"""Frozen new-number/new-wording test of execution after learned program generation.
Outcome-informed workflow follow-up, distinct from the original training experiment.
"""
import asyncio,json,sys,copy,inspect,re
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from prepare_procedure_curriculum import generate,SYSTEM
from procedure_tools import arithmetic
O=H/'procedure_curriculum/followup';O.mkdir(exist_ok=True)
PHRASES={
'one_share':['You buy the same number of shares of each of the three stocks, one share apiece.','The position sizes are one unit of X, one of Y, and one of Z.','The portfolio contains one X share, one Y share and one Z share, rather than equal monetary stakes.','Hold one share of X, Y and Z throughout the period.'],
'equal_dollars':['At inception, exactly one third of the total cash is allocated to each of X, Y and Z. Fractional holdings are permitted.','The initial monetary investment is identical in all three positions; the share counts need not match.','Use an equal-weight portfolio at the start, with the same dollar value in each holding and fractional shares where needed.','Each stock receives the same initial capital allocation; fractional shares may be purchased.']}
def prepare():
 p=O/'manifest.json'
 if p.exists():return json.loads(p.read_text())
 old=json.loads((H/'procedure_curriculum/manifest.json').read_text());original=json.loads((H/'portfolio_counterfactual/manifest.json').read_text());forbidden={tuple(c['start']+c['end']) for c in old['train_scenarios']+old['fresh_scenarios']+original['configurations']};configs,data=generate(90435,8,'procedure_followup',forbidden)
 for x in data:
  n=int(x['group'].rsplit('-',1)[1]);tail=x['question'][x['question'].index(' There are no dividends'):];x['question']=PHRASES[x['regime']][n%4]+tail
 m=dict(seed=90435,scenarios=configs,items=data,system=SYSTEM,phrases=PHRASES,models=['base','trained'],max_tokens=256,workflow='Generate program; bounded Decimal execution; compare result with candidate numeric claims; abstain if no unique match. No gold used in this procedure.',phase='Prospective new fixtures for an outcome-informed follow-up; one concept family, not a broad independent benchmark',primary_models_unchanged=True);p.write_text(json.dumps(m,indent=2));return m
def choose_from_program(obj,a,b):
 value=arithmetic(obj['calculation']).quantize(D('.01'),rounding=ROUND_HALF_UP);values=[]
 for text in [a,b]:
  match=re.fullmatch(r'The portfolio price return is (-?\d+(?:\.\d+)?)%\.',text);assert match;values.append(D(match.group(1)))
 flags=[v==value for v in values];pred=int(flags[0]) if sum(flags)==1 else None;return pred,str(value)
async def main(run=False):
 import tinker
 m=prepare()
 if not run:print('Prepared',len(m['items']),'fresh paraphrased presentations',flush=True);return
 en=e.Engine(11.48);en.sem=asyncio.Semaphore(4);await en.init();service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;status=json.loads((H/'distillation/procedure_curriculum/status.json').read_text());assert status['complete'];models=[];upper=sum((base.renderer.build_generation_prompt([dict(role='system',content=SYSTEM),dict(role='user',content=e.itemtext(x))]).length*.33+256*1.005)/1e6 for x in m['items'])*2;assert en.spent+upper<=11.48;e.dump(O/'preflight.json',dict(upper_cost=upper,previous_inference_spend=en.spent,protected_primary_reserve=.52,allowed=True))
 for name,path in [('base',None),('trained',status['checkpoints'][0]['sampler_path'])]:
  key='proc_followup_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;c=copy.copy(base);c.client=await service.create_sampling_client(model_path=path) if path else base.client;en.clients[key]=c;models.append((name,key))
 out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,[dict(role='system',content=SYSTEM),dict(role='user',content=e.itemtext(x))],256,dict(phase='procedure_execution_fresh_followup',model=name,item=x['key']));p=e.parsefinal(r['response']['outputs'][0]['text']);obj=p.get('obj') or {};pred=None;value=None
  try:pred,value=choose_from_program(obj,x['a'],x['b'])
  except Exception:pass
  e.append(out,dict(model=name,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],regime=x['regime'],order=x['order'],gold=x['gold'],reported_pred=p['pred'],reported_correct=p['pred']==x['gold'],executed_pred=pred,executed_correct=pred==x['gold'],execution_coverage=pred is not None,computed_percentage=value,allocation_correct=obj.get('allocation')==x['regime'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash'],valid_reported=p['valid']))
 for name,key in models:await asyncio.gather(*(one(name,key,x) for x in m['items']));print('FOLLOWUP',name,len(m['items']),flush=True)
 e.dump(O/'status.json',dict(complete=True,total_inference_spend=en.spent,primary_models_unchanged=True))
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
