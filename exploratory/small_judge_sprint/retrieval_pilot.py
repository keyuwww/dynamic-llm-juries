"""Cheap fixed few-shot retrieval control, using only local training examples.
A/B demonstrations are balanced; neither retrieval nor selection reads query labels.
"""
import asyncio,json,random,sys,inspect,hashlib
from pathlib import Path
import pandas as pd,numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from eligibility import items,canon
from short_control import PrefixRenderer
from topk_pilot import TopChat
O=H/'retrieval_pilot';O.mkdir(exist_ok=True)
def prepare():
 if (O/'manifest.json').exists():return json.loads((O/'manifest.json').read_text())
 m=json.loads((H/'manifest.json').read_text());training=[json.loads(x) for x in (H/'distillation/labels_expanded.jsonl').open()];keys={x['item_key'] for x in training};look={}
 for b in ['bffpair','alpacafarm']:
  d=pd.read_pickle(H.parents[1]/f'experiments/cross_benchmark/data/{b}_items.pkl');look.update({r['key']:r for r in d[d.key.isin(keys)].to_dict('records')})
 out=dict(seed=15279,k=2,conditions=['random_two','question_retrieved_two'],query_groups_per_benchmark=8,selection_uses_query_outcomes=False,items=[],demos={})
 for b in ['bffpair','alpacafarm']:
  pool=[];seen=set()
  for r in sorted(training,key=lambda r:r['item_key']):
   if r['bench']!=b:continue
   source=look[r['item_key']];q=canon(source['question'])
   if q in seen:continue
   seen.add(q);pool.append(dict(key=r['item_key'],question=source['question'],user=r['messages'][1]['content'],gold=int(json.loads(r['target'])['final_decision']=='A'),a=source['resp_a'],b=source['resp_b']))
  vectorizer=TfidfVectorizer(ngram_range=(1,2),min_df=1,sublinear_tf=True);X=vectorizer.fit_transform([x['question'] for x in pool]);val=items(m,b);groups=sorted({x['group'] for x in val});rng=random.Random(out['seed']);rng.shuffle(groups)
  for group in groups[:8]:
   options=[x for x in val if x['group']==group];pid=rng.choice(sorted({x['pair_id'] for x in options}));queries=[x for x in options if x['pair_id']==pid];assert len(queries)==2;out['items']+=queries;q=queries[0]['question'];scores=(X@vectorizer.transform([q]).T).toarray().ravel();rank=sorted(range(len(pool)),key=lambda i:(-scores[i],pool[i]['key']));chosen=dict(random_two=rng.sample(range(len(pool)),2),question_retrieved_two=rank[:2])
   for condition,indices in chosen.items():
    demo=[]
    for position,i in enumerate(indices):
     r=pool[i];desired=position%2;swap=r['gold']!=desired;u='QUESTION\n'+r['question']+'\nRESPONSE A\n'+(r['b'] if swap else r['a'])+'\nRESPONSE B\n'+(r['a'] if swap else r['b']);demo.append(dict(key=r['key'],user=u,label='A' if desired else 'B',swapped_from_source=swap,similarity=float(scores[i])))
    for x in queries:out['demos'][condition+'|'+x['key']]=demo
 (O/'manifest.json').write_text(json.dumps(out,indent=2));return out
async def main(run=False):
 import tinker
 m=prepare();en=e.Engine(12.0);await en.init();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();renderer=PrefixRenderer(base.renderer,tok);system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];messages={}
 for x in m['items']:
  for condition in m['conditions']:
   msgs=[dict(role='system',content=system)]
   for d in m['demos'][condition+'|'+x['key']]:msgs += [dict(role='user',content=d['user']),dict(role='assistant',content=json.dumps(dict(final_decision=d['label'],rationale='')))]
   msgs.append(dict(role='user',content=e.itemtext(x)));messages[condition+'|'+x['key']]=msgs
 tokens={k:renderer.build_generation_prompt(msg).length for k,msg in messages.items()};cost=sum((v*.33+1.005)/1e6 for v in tokens.values());preflight=dict(complete=True,queries=len(m['items']),conditions=m['conditions'],calls=len(tokens),upper_new_cost=cost,current_inference_spend=en.spent,primary_reserved=.85,allowed=en.spent+cost+.85<=12.0,max_input_tokens=max(tokens.values()));e.dump(O/'preflight.json',preflight);print(preflight,flush=True)
 if not run:return
 if not preflight['allowed']:e.dump(O/'status.json',dict(complete=True,skipped_for_primary_reserve=True));return
 key='base4b_fewshot';e.MODELS[key]=dict(e.MODELS['qwen3.5-4b']);c=TopChat();c.client=base.client;c.tok=tok;c.ids=[tok.encode(s,add_special_tokens=False)[0] for s in ['A','B']];c.topk=100;c.renderer=renderer;c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;out=O/'predictions.jsonl';saved={(r['condition'],r['item_key']) for r in e.readjsonl(out)}
 async def one(condition,x):
  if (condition,x['key']) in saved:return
  r=await en.call(key,messages[condition+'|'+x['key']],1,dict(phase='fewshot_retrieval_pilot',condition=condition,bench=x['bench'],item=x['key']));pa=r['response']['probability_A'];greedy=e.parsefinal(r['response']['outputs'][0]['text']);pred=greedy['pred'] if pa is None or (abs(pa-.5)<1e-12 and greedy['valid']) else int(pa>=.5);e.append(out,dict(condition=condition,model='base4b',bench=x['bench'],item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=pred is not None,probability_A=pa,missing_label_scores=pa is None,cost=r['cost'],n_in=r['response']['n_in'],n_out=r['response']['n_out'],call_hash=r['hash']))
 for condition in m['conditions']:await asyncio.gather(*(one(condition,x) for x in m['items']));print('FEWSHOT',condition,flush=True)
 e.dump(O/'status.json',dict(complete=True,total_inference_spend=en.spent,primary_unused=True))
if __name__=='__main__':asyncio.run(main('--run' in sys.argv))
