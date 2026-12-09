"""Secondary, outcome-informed comparator; unchanged previously specified role prompt."""
import asyncio,json,sys,inspect,hashlib
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from typed_portfolio import COMPILER,execute
from topk_pilot import TopChat
from short_control import PrefixRenderer
O=H/'procedure_control'
async def main():
 import tinker
 m=json.loads((O/'manifest.json').read_text());assert json.loads((O/'status.json').read_text())['complete'];e.load_env();service=tinker.ServiceClient(user_metadata={'experiment':'small-judge-sprint','phase':'matched-control-secondary-router'});en=e.Engine(11.978618905);base=await asyncio.to_thread(e.RecordingChat,e.MODELS['qwen3.5-4b'],service,'off');base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();key='matched_proc_minimal_router';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;msgs={x['question'].split(' Stock X starts at $',1)[0] for x in m['items']};upper=sum((c.renderer.build_generation_prompt([dict(role='system',content=COMPILER),dict(role='user',content='ALLOCATION DESCRIPTION\n'+text)]).length*.33+1.005)/1e6 for text in msgs);assert upper<.002;protocol=dict(phase='Secondary comparator added after three-model outcomes',new_prompt=False,system=COMPILER,transformation='Previously fixed allocation-only input; trusted numerical execution',unique_role_inputs=len(msgs),worst_new_cost=upper,primary_unchanged=True);e.dump(O/'secondary_router_protocol.json',protocol);out=O/'router_predictions.jsonl';saved={r['item_key'] for r in e.readjsonl(out)}
 async def one(x):
  if x['key'] in saved:return
  text=x['question'].split(' Stock X starts at $',1)[0];r=await en.call(key,[dict(role='system',content=COMPILER),dict(role='user',content='ALLOCATION DESCRIPTION\n'+text)],1,dict(phase='matched_procedure_secondary_router',item=x['key'],subsplit=x['subsplit']));pa=r['response']['probability_A'];g=e.parsefinal(r['response']['outputs'][0]['text']);pred=g['pred'] if abs(pa-.5)<1e-12 and g['valid'] else int(pa>=.5);formula='A' if pred else 'B';value=execute(x['question'],x['a'],x['b'],formula);e.append(out,dict(item_key=x['key'],subsplit=x['subsplit'],group=x['group'],pair_id=x['pair_id'],regime=x['regime'],order=x['order'],gold=x['gold'],formula=formula,correct=value['pred']==x['gold'],**value,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 await asyncio.gather(*(one(x) for x in m['items']));assert len(e.readjsonl(out))==64;e.dump(O/'secondary_router_status.json',dict(complete=True,total_inference_spend=en.spent,primary_unchanged=True));await service.close('success');print('SECONDARY ROUTER COMPLETE',en.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
