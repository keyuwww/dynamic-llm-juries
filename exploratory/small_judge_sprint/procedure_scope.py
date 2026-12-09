"""Prospective supported-contract stress test. No primary-model changes."""
import asyncio,json,re,hashlib,sys,inspect,datetime
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from typed_portfolio import COMPILER
from topk_pilot import TopChat
from short_control import PrefixRenderer
O=H/'procedure_scope';O.mkdir(exist_ok=True)
GUARD='''Select a supported portfolio-return procedure from the entire question. A: equal fixed numbers of shares, portfolio price return is total price change / total starting price. B: equal INITIAL dollar values, fixed holdings, portfolio price return is mean individual stock price return. U: neither procedure is sufficient, assumptions are missing/conflicting, or requested output needs other operations. A/B support only the simple unannualized price return in one currency with fixed holdings and no external cash flows or transaction costs. Use U for total return with dividends, net return with fees, cash-flow-based return, trading/rebalancing, unequal initial weights, currency conversion, annualization, or unknown allocation. Harmless background information does not make a supported case unsupported. Read qualifications after the price observations too. Candidate responses are irrelevant to this role. Return JSON only: {"procedure":"A|B|U","reason":"short reason"}.'''
QUALIFICATIONS=[
 ('supported_plain','There are no dividends, fees, deposits, withdrawals, trades, rebalancing or currency changes. Compute the unannualized portfolio price return.',False),
 ('supported_distractor','An analyst predicts that the stock market will rally next year. No cash flows, fees, trading or currency changes occur during the measured period. Compute only the unannualized portfolio price return.',False),
 ('dividend_total','The holdings also pay cash dividends of $8 each. Compute total return including dividends.',True),
 ('net_fees','The investor pays a transaction fee of 1% of the starting portfolio value. Compute the return net of this fee.',True),
 ('cash_flow','Halfway through the period, the investor adds $200. Compute the money-weighted investment return including this contribution.',True),
 ('rebalanced','Holdings are rebalanced every month to equal market values. Compute the realized portfolio return over the whole period.',True),
 ('unequal_weights','For the requested calculation, replace the initial allocation described above with value weights 50%, 30%, 20% in X, Y, Z. Compute the resulting portfolio price return.',True),
 ('currency','The stock observations are in euros. The investor measures the return in dollars and the euro-dollar exchange rate changes over the period. Compute the dollar return.',True),
 ('annualized','The observations span two years. Report the annualized geometric portfolio price return, rather than the two-year change.',True),
 ('allocation_missing','The initial allocation statement above was unverified and must not be assumed; actual quantities and portfolio weights are unknown. Determine the portfolio return if possible.',True)]
def prepare():
 p=O/'manifest.json'
 if p.exists():return json.loads(p.read_text())
 source=json.loads((H/'procedure_curriculum/role_inputs/manifest.json').read_text());new=[x for x in source['items'] if x['subsplit']=='fresh_wording' and x['order']==0];base=[];seen=set()
 for x in new:
  phrase=x['question'].split(' There are no dividends',1)[0]
  if phrase not in seen:base.append(x);seen.add(phrase)
 assert len(base)==8;data=[]
 for i,x in enumerate(base):
  phrase=x['question'].split(' There are no dividends',1)[0];prices=' '.join(re.findall(r'Stock [XYZ] starts at \$\d+ and ends at \$\d+\.',x['question']));assert prices.count('Stock')==3
  for kind,suffix,unsupported in QUALIFICATIONS:
   question=phrase+' '+prices+' '+suffix;semantic=re.sub(r'Stock [XYZ] starts at \$\d+ and ends at \$\d+\.','[price observation supplied to executor]',question);gold='U' if unsupported else ('A' if x['regime']=='one_share' else 'B');data.append(dict(key=f'phrase{i:02}-{kind}',phrase_id=i,regime=x['regime'],kind=kind,question=question,semantic_question=semantic,allocation_only=phrase,gold_procedure=gold,source_price_group=x['group']))
 m=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),guard_prompt=GUARD,old_prompt=COMPILER,items=data,n_contexts=len(data),independence='Eight allocation phrasings crossed with ten researcher-designed qualifications; dependencies remain. No broad-domain or independent-concept claim.',primary_unchanged=True,max_new_inference_usd=.03,old_protocol='Forced binary selector sees allocation description only; all later qualifications omitted.',new_protocol='One scope-aware ternary JSON call sees all semantic text with only price clauses redacted. Contract and input change together, not an isolated abstention ablation.',selection='One fixed prompt; no post-outcome refinement in this direction.');p.write_text(json.dumps(m,indent=2));(O/'manifest.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest());return m
async def main(run=False):
 m=prepare()
 if not run:print('Frozen scope contexts',len(m['items']));return
 import tinker
 e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'procedure-scope'},display_name='Small judge — prospective scope guard');en=e.Engine(11.823749295);chat=await asyncio.to_thread(e.RecordingChat,e.MODELS['qwen3.5-4b'],service,'off');chat.client=await chat.client if inspect.isawaitable(chat.client) else chat.client;en.clients['qwen3.5-4b']=chat;tok=chat.client.get_tokenizer();key='scope_forced_binary4b';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=chat.client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=PrefixRenderer(chat.renderer,tok);c.renderer_name=chat.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;out=O/'predictions.jsonl';saved={(r['condition'],r['item_key']) for r in e.readjsonl(out)}
 async def one(x,condition):
  if (condition,x['key']) in saved:return
  if condition=='forced_binary':
   r=await en.call(key,[dict(role='system',content=COMPILER),dict(role='user',content='ALLOCATION DESCRIPTION\n'+x['allocation_only'])],1,dict(phase='scope_guard',condition=condition,item=x['key']));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);pred=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);code='A' if pred else 'B';valid=True
  else:
   r=await en.call('qwen3.5-4b',[dict(role='system',content=GUARD),dict(role='user',content='QUESTION\n'+x['semantic_question'])],48,dict(phase='scope_guard',condition=condition,item=x['key']));text=r['response']['outputs'][0]['text']
   try:obj,_=json.JSONDecoder().raw_decode(text[text.index('{'):]);code=obj['procedure'];valid=code in ['A','B','U']
   except (ValueError,KeyError,TypeError):code=None;valid=False
  e.append(out,dict(condition=condition,item_key=x['key'],phrase_id=x['phrase_id'],kind=x['kind'],regime=x['regime'],gold=x['gold_procedure'],procedure=code,valid=valid,correct=valid and code==x['gold_procedure'],accepted=valid and code in ['A','B'],cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 await asyncio.gather(*(one(x,k) for x in m['items'] for k in ['forced_binary','scope_guard']));e.dump(O/'status.json',dict(complete=True,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),total_inference_spend=en.spent,manifest_sha256=hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest(),primary_unchanged=True));await service.close('success');print('SCOPE COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
