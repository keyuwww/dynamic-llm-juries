"""Strong models under the same one-token A/B scoring contract as the small judges.
Explicit Harmony final channel, no generated analysis; natural reasoning remains a separate configuration.
"""
import asyncio,json,sys,inspect,argparse
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from probability_control import ProbabilityChat
from short_control import PREFIX
from eligibility import items
O=H/'strong_format_controls';O.mkdir(exist_ok=True)
class FinalRenderer:
 def __init__(self,base,tok):self.base=base;self.tok=tok
 def build_generation_prompt(self,messages):
  import tinker
  # The official GPT-OSS renderer ends with the bare assistant role header.
  p=self.base.build_generation_prompt(messages);return p.append(tinker.types.EncodedTextChunk(tokens=self.tok.encode('<|channel|>final<|message|>'+PREFIX,add_special_tokens=False)))
class FinalScoreRenderer:
 def __init__(self,base,tok):self.base=base;self.tok=tok
 def build_generation_prompt(self,messages):
  import tinker
  return self.base.build_generation_prompt(messages).append(tinker.types.EncodedTextChunk(tokens=self.tok.encode('A',add_special_tokens=False)))
async def register(en,service):
 from tinker_cookbook.renderers.gpt_oss import GptOssRenderer
 result=[];info=[]
 for source in ['gpt-oss-120b','gpt-oss-20b']:
  spec=dict(e.MODELS[source]) if source in e.MODELS else dict(e.POOL_BY_KEY[source],context=32768)
  if source=='gpt-oss-20b':spec['context']=32768
  e.MODELS[source]=spec
  if source not in en.clients:en.clients[source]=await asyncio.to_thread(e.RecordingChat,spec,service,'off')
  base=en.clients[source];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();ren=GptOssRenderer(tok,use_system_prompt=False);final=FinalRenderer(ren,tok);ids=[tok.encode(s,add_special_tokens=False) for s in ['A','B']];assert all(len(x)==1 for x in ids);ids=[x[0] for x in ids];key='fast_'+source;score='score_'+key;e.MODELS[key]=e.MODELS[score]=spec
  c=TopChat();c.client=base.client;c.tok=tok;c.ids=ids;c.topk=100;c.renderer=final;c.renderer_name='gpt_oss_no_sysprompt_explicit_final_AB_topk100_v1';en.clients[key]=c
  f=ProbabilityChat();f.client=base.client;f.tok=tok;f.ids=ids;f.renderer=FinalScoreRenderer(final,tok);f.renderer_name='gpt_oss_no_sysprompt_final_AB_scores_dummyA_v1';en.clients[score]=f;result.append((key,score));tail=final.build_generation_prompt([dict(role='user',content='Test renderer')]);tokens=[t for chunk in tail.chunks for t in chunk.tokens];decoded=tok.decode(tokens[-32:]);assert decoded.endswith('<|start|>assistant<|channel|>final<|message|>'+PREFIX);info.append(dict(model=source,renderer=c.renderer_name,AB_token_ids=ids,prompt_tail=decoded))
 return result,info
async def main(phase):
 import tinker
 en=e.Engine(12.0);await en.init();service=tinker.ServiceClient();models,info=await register(en,service);m=json.loads((H/'manifest.json').read_text());system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];preflight=[]
 for model,score in models:
  for split in ['val','test']:
   for b in ['bffpair','alpacafarm']:
    data=items(m,b,split);lengths=[en.clients[model].renderer.build_generation_prompt([dict(role='system',content=system),dict(role='user',content=e.itemtext(x))]).length for x in data];spec=e.MODELS[model];preflight.append(dict(model=model,split=split,bench=b,n=len(data),input_tokens=sum(lengths),exact_one_token_cost=(sum(lengths)*spec['price_in']+len(data)*spec['price_out'])/1e6))
 e.dump(O/'preflight.json',dict(complete=True,rows=preflight,renderers=info,inference_spent=en.spent,primary_unused=True));print(json.dumps(preflight,indent=2),flush=True)
 if phase=='preflight':return
 if phase not in ['pilot','validation']:raise ValueError('Primary evaluation must use the separately frozen primary driver')
 out=O/(phase+'_predictions.jsonl');saved={(r['model'],r['item_key']) for r in e.readjsonl(out)}
 async def one(model,score,x):
  if (model,x['key']) in saved:return
  msgs=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))];r=await en.call(model,msgs,1,dict(phase='strong_format_'+phase,bench=x['bench'],model=model,item=x['key']));hashes=[r['hash']];pa=r['response']['probability_A'];greedy=e.parsefinal(r['response']['outputs'][0]['text']);fallback=pa is None
  if pa is None:
   r2=await en.call(score,msgs,1,dict(phase='strong_format_score_fallback',item=x['key'],model=model));pa=r2['response']['probability_A'];hashes.append(r2['hash'])
  pred=greedy['pred'] if abs(pa-.5)<1e-12 and greedy['valid'] else int(pa>=.5);rs=[en.saved[k] for k in hashes];e.append(out,dict(model=model,bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=True,probability_A=pa,score_fallback=fallback,cost=sum(y['cost'] for y in rs),n_in=sum(y['response']['n_in'] for y in rs),n_out=sum(y['response']['n_out'] for y in rs),call_hashes=hashes))
 for model,score in models:
  for b in ['bffpair','alpacafarm']:
   data=m['parts'][b+'/train'][:4] if phase=='pilot' else items(m,b);await asyncio.gather(*(one(model,score,x) for x in data));print('STRONG FORMAT',phase,model,b,len(data),flush=True)
 e.dump(O/(phase+'_status.json'),dict(complete=True,total_inference_spend=en.spent,primary_unused=True))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=['preflight','pilot','validation'],default='preflight');asyncio.run(main(p.parse_args().phase))
