"""OOF finance replication with matched fast-scoring base control and a frozen refit gate."""
import asyncio,json,sys,inspect,time
from pathlib import Path
import pandas as pd,numpy as np
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from topk_pilot import TopChat
from short_control import PrefixRenderer
from probability_control import ProbabilityChat,ProbabilityRenderer
from report_development import interval
async def main():
 import tinker
 en=e.Engine(12.0);await en.init();service=tinker.ServiceClient();base=en.clients['qwen3.5-4b'];base.client=await base.client if inspect.isawaitable(base.client) else base.client;tok=base.client.get_tokenizer();ids=[tok.encode(x,add_special_tokens=False)[0] for x in ['A','B']];system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];m=json.loads((H/'finance_cv/manifest.json').read_text());out=H/'finance_cv/predictions.jsonl';saved={(r['arm'],r['variant'],r['item_key']) for r in e.readjsonl(out)}
 async def register(name,path=None):
  key='cv_'+name;score='cv_score_'+name;spec=dict(e.MODELS['qwen3.5-4b']);spec['model']=path or spec['model'];e.MODELS[key]=spec;e.MODELS[score]=spec;client=await service.create_sampling_client(model_path=path) if path else base.client;c=TopChat();c.client=client;c.tok=tok;c.ids=ids;c.topk=100;c.renderer=PrefixRenderer(base.renderer,tok);c.renderer_name=base.renderer_name+'_prefill_AB_greedy_topk100_v2';en.clients[key]=c;f=ProbabilityChat();f.client=client;f.tok=tok;f.ids=ids;f.renderer=ProbabilityRenderer(base.renderer,tok);f.renderer_name=base.renderer_name+'_specified_AB_scores_dummy_A_v1';en.clients[score]=f;return key,score
 async def one(arm,variant,fold,model,score,x):
  key=(arm,variant,x['key'])
  if key in saved:return
  messages=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))];r=await en.call(model,messages,1,dict(phase='finance_group_cv',arm=arm,variant=variant,fold=fold,item=x['key'],bench='bffpair'));hashes=[r['hash']];pa=r['response']['probability_A'];greedy=e.parsefinal(r['response']['outputs'][0]['text']);source='same_call_topk100'
  if pa is None:
   aux=await en.call(score,messages,1,dict(phase='finance_cv_score_fallback',arm=arm,variant=variant,item=x['key']));hashes.append(aux['hash']);pa=aux['response']['probability_A'];source='separate_label_score'
  pred=greedy['pred'] if abs(pa-.5)<1e-12 and greedy['valid'] else int(pa>=.5);rs=[en.saved[k] for k in hashes];e.append(out,dict(arm=arm,variant=variant,fold=fold,bench='bffpair',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=True,probability_A=pa,score_source=source,call_hashes=hashes,cost=sum(z['cost'] for z in rs),n_in=sum(z['response']['n_in'] for z in rs),n_out=sum(z['response']['n_out'] for z in rs)));saved.add(key)
 basekey,basescore=await register('base4b')
 for fold in range(3):
  variant='cv_finance_fold'+str(fold);items=m['parts'][variant];assert not {x['group'] for x in items}&set(m['primary_reserved_groups']);await asyncio.gather(*(one('base','base4b',fold,basekey,basescore,x) for x in items))
  checkpoint=H/'distillation'/variant/'checkpoints.json'
  while not checkpoint.exists():await asyncio.sleep(30)
  ck=json.loads(checkpoint.read_text())[0];model,score=await register(variant,ck['sampler_path']);await asyncio.gather(*(one('student',variant,fold,model,score,x) for x in items));print('CV EVALUATED',variant,len(items),flush=True)
 # Free cached-expert reference, selected on each fold's training groups only.
 for fold in range(3):
  variant='cv_finance_fold'+str(fold);held=m['parts'][variant];training=[x for v,part in m['parts'].items() if v!=variant for x in part];names=list(training[0]['judges']);best=max(names,key=lambda name:(sum(bool(x['judges'][name]['source_parsed']) and x['judges'][name]['verdict']==x['gold'] for x in training)/len(training),name))
  for x in held:
   cache=x['judges'][best];key=('cached_expert',best,x['key'])
   if key in saved:continue
   pred=cache['verdict'] if cache['source_parsed'] else None;e.append(out,dict(arm='cached_expert',variant=best,fold=fold,bench='bffpair',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,correct=pred==x['gold'],valid=bool(cache['source_parsed']),cost=cache.get('cost'),new_api_cost=0,runtime_cost_basis='historical cached no-reference protocol; different prompt',call_hashes=[]));saved.add(key)
 d=pd.DataFrame(e.readjsonl(out));baseframe=d[d.arm=='base'];student=d[d.arm=='student'];assert len(baseframe)==len(student)==746 and baseframe.item_key.nunique()==746;delta,lo,hi=interval(student,baseframe);joined=student.merge(baseframe[['item_key','correct']],on='item_key',suffixes=('','_base'));joined['difference']=joined.correct.astype(float)-joined.correct_base.astype(float);macro=joined.groupby('group').difference.mean().mean();byfold=joined.groupby('fold').difference.mean().to_dict();gate=dict(complete=True,refit_allowed=bool(delta>1e-12 and sum(v>1e-12 for v in byfold.values())>=2 and macro>=-1e-12),micro_delta=float(delta),micro_delta_group95=[float(lo),float(hi)],macro_family_delta=float(macro),fold_deltas={str(k):float(v) for k,v in byfold.items()},n=746,groups=49,base_accuracy=float(baseframe.correct.mean()),student_accuracy=float(student.correct.mean()),cached_expert_accuracy=float(d[d.arm=='cached_expert'].correct.mean()),source='Predeclared spending gate; not a significance or equivalence guarantee.',locked_primary_test_unused=True);e.dump(H/'finance_cv/gate.json',gate);e.dump(H/'finance_cv/evaluation_status.json',dict(complete=True,new_total_inference_spend=en.spent));print(json.dumps(gate,indent=2),flush=True)
if __name__=='__main__':asyncio.run(main())
