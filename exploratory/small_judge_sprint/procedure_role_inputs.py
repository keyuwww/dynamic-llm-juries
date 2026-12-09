"""Outcome-informed role-input refinement; freeze new wording before its model calls.
Formula selection does not need price values. Preserve them only for execution.
"""
import asyncio,json,sys,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from typed_portfolio import COMPILER,execute
from prepare_procedure_curriculum import generate
from topk_pilot import TopChat
from short_control import PrefixRenderer
O=H/'procedure_curriculum/role_inputs';O.mkdir(exist_ok=True)
PHRASES={'one_share':['Each of the three equities is held in an identical share quantity, namely one share.','The investor owns precisely one unit of X, one unit of Y and one unit of Z. The monetary positions can differ.','The share counts match across all three holdings, with a single share in each.','At the start and end, the holdings are one X share plus one Y share plus one Z share.'], 'equal_dollars':['All three positions have the same initial market value; partial shares can be held.','The starting capital budget is divided evenly across the three stocks, allowing fractional units.','One third of the initial investment value goes into X, one third into Y and one third into Z.','The initial dollar exposure is identical across holdings, even though the numbers of shares may differ.']}
def prepare():
 p=O/'manifest.json'
 if p.exists():return json.loads(p.read_text())
 old=json.loads((H/'procedure_curriculum/followup/manifest.json').read_text());cm=json.loads((H/'procedure_curriculum/manifest.json').read_text());first=json.loads((H/'portfolio_counterfactual/manifest.json').read_text());forbidden={tuple(c['start']+c['end']) for c in old['scenarios']+cm['train_scenarios']+cm['fresh_scenarios']+first['configurations']};configs,data=generate(90436,8,'role_input_fresh',forbidden)
 for x in data:
  n=int(x['group'].rsplit('-',1)[1]);x['question']=PHRASES[x['regime']][n%4]+x['question'][x['question'].index(' There are no dividends'):];x['subsplit']='fresh_wording'
 data=[dict(x,subsplit='earlier_followup') for x in old['items']]+data;m=dict(seed=90436,items=data,new_scenarios=configs,new_phrases=PHRASES,transformation='For formula selection, send only question text before the Stock X price clause; send the full original question to local extraction/execution.',primary_unchanged=True,phase='Outcome-informed workflow change; new-wording/number fixtures frozen before calls; one concept family',system=COMPILER);p.write_text(json.dumps(m,indent=2));return m
async def main(run=False):
 import tinker
 m=prepare()
 if not run:print('Role-input protocol and fresh fixtures frozen',len(m['items']));return
 en=e.Engine(11.50);await en.init();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();key='allocation_role_minimal4b';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;out=O/'predictions.jsonl';saved={r['item_key'] for r in e.readjsonl(out)}
 async def one(x):
  if x['key'] in saved:return
  allocation_text=x['question'].split(' Stock X starts at $',1)[0];assert '$' not in allocation_text;r=await en.call(key,[dict(role='system',content=COMPILER),dict(role='user',content='ALLOCATION DESCRIPTION\n'+allocation_text)],1,dict(phase='minimal_role_inputs',subsplit=x['subsplit'],item=x['key']));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);assert pa is not None;pred=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);formula='A' if pred else 'B';value=execute(x['question'],x['a'],x['b'],formula);e.append(out,dict(model='base4b_minimal_formula_router',item_key=x['key'],subsplit=x['subsplit'],group=x['group'],pair_id=x['pair_id'],order=x['order'],regime=x['regime'],gold=x['gold'],formula=formula,correct=value['pred']==x['gold'],**value,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 await asyncio.gather(*(one(x) for x in m['items']));e.dump(O/'status.json',dict(complete=True,total_inference_spend=en.spent,primary_unchanged=True));print('ROLE INPUT COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
