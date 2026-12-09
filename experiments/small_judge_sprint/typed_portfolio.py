"""Exploratory typed-procedure follow-up to the allocation counterfactual.
The model chooses a formula; local code extracts typed prices and executes it.
A zero-model phrase parser is the necessary simpler baseline for this clean schema.
"""
import asyncio,json,re,sys,inspect
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from short_control import PrefixRenderer
O=H/'portfolio_counterfactual'
COMPILER='Select the portfolio allocation formula from the QUESTION, not from candidate answers. Return A for equal numbers of shares in all stocks: use total price change divided by total starting price. Return B for equal initial dollar investments: use the mean of individual stock percentage changes. Fractional shares are allowed for equal dollar investments. Return JSON with final_decision A or B. This selects a formula, not an answer position.'
def execute(question,a,b,allocation):
 triples=re.findall(r'Stock ([XYZ]) starts at \$(\d+) and ends at \$(\d+)\.',question);assert len(triples)==3 and len({t[0] for t in triples})==3;assert 'no dividends, deposits, withdrawals, trades or rebalancing' in question;start=[D(x[1]) for x in triples];end=[D(x[2]) for x in triples];assert min(start)>0
 value=((sum(end)-sum(start))/sum(start) if allocation=='A' else sum((v-u)/u for u,v in zip(start,end))/3)*100;rounded=value.quantize(D('.01'),rounding=ROUND_HALF_UP)
 vals=[]
 for text in [a,b]:
  m=re.fullmatch(r'The portfolio price return is (-?\d+(?:\.\d+)?)%\.',text);assert m;vals.append(D(m.group(1)))
 matches=[v==rounded for v in vals];pred=int(matches[0]) if sum(matches)==1 else None;return dict(computed_percentage=str(value),rounded_percentage=str(rounded),pred=pred,valid=pred is not None)
async def main():
 import tinker
 m=json.loads((O/'manifest.json').read_text());en=e.Engine(12-.85);en.sem=asyncio.Semaphore(4);await en.init();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();key='typed_formula4b';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=tok;c.ids=[tok.encode(v,add_special_tokens=False)[0] for v in ['A','B']];c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c
 (O/'typed_protocol.json').write_text(json.dumps(dict(phase='Exploratory follow-up after seeing the initial counterfactual results',compiler_prompt=COMPILER,model='base4b',deployment='one question-only formula token + local typed extraction and calculation; reusable across response pairs',scope='Only the explicitly supported three-stock/no-flow template; a zero-model phrase parser is also evaluated',primary_unchanged=True),indent=2));out=O/'typed_predictions.jsonl';saved={(r['condition'],r['item_key']) for r in e.readjsonl(out)}
 async def one(x):
  if ('llm_formula_then_execute',x['key']) not in saved:
   r=await en.call(key,[dict(role='system',content=COMPILER),dict(role='user',content='QUESTION\n'+x['question'])],1,dict(phase='typed_portfolio_followup',item=x['key']));p=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);allocation=g['pred'] if p is None or (abs(p-.5)<1e-12 and g['valid']) else int(p>=.5);allocation='A' if allocation else 'B';result=execute(x['question'],x['a'],x['b'],allocation);e.append(out,dict(condition='llm_formula_then_execute',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],regime=x['regime'],gold=x['gold'],allocation=allocation,correct=result['pred']==x['gold'],**result,cost=r['cost'],call_hash=r['hash'],n_in=r['response']['n_in'],n_out=r['response']['n_out']))
  if ('deterministic_template',x['key']) not in saved:
   assert ('exactly one share of each stock' in x['question'])!=('initially invests equal dollar amounts in each stock' in x['question']);allocation='A' if 'exactly one share of each stock' in x['question'] else 'B';result=execute(x['question'],x['a'],x['b'],allocation);e.append(out,dict(condition='deterministic_template',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],regime=x['regime'],gold=x['gold'],allocation=allocation,correct=result['pred']==x['gold'],**result,cost=0,call_hash=None,n_in=0,n_out=0))
 await asyncio.gather(*(one(x) for x in m['items']));e.dump(O/'typed_status.json',dict(complete=True,total_inference_spend=en.spent,primary_unused=True));print('TYPED FOLLOWUP COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
