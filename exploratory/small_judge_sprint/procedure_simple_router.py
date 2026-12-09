"""Necessary simpler alternative: unchanged base model picks a known formula; code executes it."""
import asyncio,json,sys,inspect
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from typed_portfolio import COMPILER,execute
from topk_pilot import TopChat
from short_control import PrefixRenderer
O=H/'procedure_curriculum/followup'
async def main():
 import tinker
 m=json.loads((O/'manifest.json').read_text());en=e.Engine(11.50);await en.init();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();key='simple_formula_router4b';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;out=O/'simple_router_predictions.jsonl';saved={x['item_key'] for x in e.readjsonl(out)};e.dump(O/'simple_router_protocol.json',dict(model='Untrained base4B',system=COMPILER,source='Identical question-only formula-selector prompt to the earlier typed workflow; no new prompt optimization',knowledge='Two trusted formulas supplied in the tool menu; no current numerical answer or human label supplied',role='Select operation, not a judge; execute locally',primary_unchanged=True))
 async def one(x):
  if x['key'] in saved:return
  r=await en.call(key,[dict(role='system',content=COMPILER),dict(role='user',content='QUESTION\n'+x['question'])],1,dict(phase='simple_formula_router_fresh_wording',item=x['key']));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);assert pa is not None;choice=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);formula='A' if choice else 'B';result=execute(x['question'],x['a'],x['b'],formula);e.append(out,dict(model='base_formula_router',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],regime=x['regime'],gold=x['gold'],formula=formula,correct=result['pred']==x['gold'],**result,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 await asyncio.gather(*(one(x) for x in m['items']));e.dump(O/'simple_router_status.json',dict(complete=True,total_inference_spend=en.spent,primary_unchanged=True));print('SIMPLE ROUTER COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
