"""Matched-prompt base/adapter process test on old diagnostic and fresh frozen numbers."""
import asyncio,json,sys,copy,inspect,re,ast
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from procedure_tools import rounded
from typed_portfolio import execute
O=H/'procedure_curriculum'
async def main():
 import tinker
 m=json.loads((O/'manifest.json').read_text());status=json.loads((H/'distillation/procedure_curriculum/status.json').read_text());assert status['complete'];en=e.Engine(11.48);en.sem=asyncio.Semaphore(4);await en.init();service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;models=[]
 for name,path in [('base',None),('trained',status['checkpoints'][0]['sampler_path'])]:
  key='procedure_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;chat=copy.copy(base);chat.client=await service.create_sampling_client(model_path=path) if path else base.client;en.clients[key]=chat;models.append((name,key))
 data=[dict(x,subsplit='existing_diagnostic') for x in m['existing_diagnostic_items']]+[dict(x,subsplit='fresh_numbers') for x in m['fresh_items']];upper=sum((base.renderer.build_generation_prompt([dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))]).length*.33+256*1.005)/1e6 for x in data)*2;e.dump(O/'evaluation_preflight.json',dict(queries=len(data),models=2,upper_cost=upper,prior_inference_spend=en.spent,protected_primary_reserve=.52,allowed=en.spent+upper<=11.48));assert en.spent+upper<=11.48;out=O/'predictions.jsonl';saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(name,key,x):
  if (name,x['key']) in saved:return
  r=await en.call(key,[dict(role='system',content=m['system']),dict(role='user',content=e.itemtext(x))],256,dict(phase='procedure_curriculum_evaluation',model=name,subsplit=x['subsplit'],item=x['key']));text=r['response']['outputs'][0]['text'];p=e.parsefinal(text);obj=p.get('obj') or {};goldformula='A' if x['regime']=='one_share' else 'B';expected=execute(x['question'],x['a'],x['b'],goldformula)['rounded_percentage'];allocation=obj.get('allocation')==x['regime'];number=False;formula=False;literal_only=False
  try:number=D(str(obj.get('return_percent'))).quantize(D('.01'),rounding=ROUND_HALF_UP)==D(expected)
  except Exception:pass
  try:
   expression=obj['calculation'];formula=rounded(expression)==D(expected);constants={D(str(n.value)) for n in ast.walk(ast.parse(expression,mode='eval')) if isinstance(n,ast.Constant) and type(n.value) in [int,float]};allowed={D(v) for v in re.findall(r'\$(\d+)',x['question'])}|{D(3),D(100)};literal_only=constants<=allowed
  except Exception:pass
  correct=p['pred']==x['gold'];e.append(out,dict(model=name,item_key=x['key'],bench='portfolio_curriculum',subsplit=x['subsplit'],group=x['group'],pair_id=x['pair_id'],order=x['order'],regime=x['regime'],gold=x['gold'],pred=p['pred'],correct=correct,valid=p['valid'],allocation_correct=allocation,return_correct=number,arithmetic_correct=formula,literal_sources_only=literal_only,all_fields_correct=bool(correct and allocation and number and formula),expected_percentage=expected,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash'],termination=r['response']['outputs'][0]['termination']))
 for name,key in models:await asyncio.gather(*(one(name,key,x) for x in data));print('PROCEDURE EVALUATED',name,len(data),flush=True)
 e.dump(O/'evaluation_status.json',dict(complete=True,total_inference_spend=en.spent,primary_models_unchanged=True))
if __name__=='__main__':asyncio.run(main())
