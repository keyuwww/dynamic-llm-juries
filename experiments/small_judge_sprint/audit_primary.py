"""Independent primary integrity and sensitivity audit; no inference or selection."""
import json,hashlib,itertools,sys,datetime,math
from pathlib import Path
import numpy as np,pandas as pd
H=Path(__file__).parent;O=H/'primary';sys.path.insert(0,str(H))
from eligibility import canon,items
f=json.loads((O/'freeze.json').read_text());assert json.loads((O/'status.json').read_text())['complete']
raw=pd.read_json(O/'predictions.jsonl',lines=True);allp=pd.read_json(O/'all_new_and_derived_predictions.jsonl',lines=True);cached=pd.read_json(O/'cached_experts.jsonl',lines=True)
calls={r['hash']:r for r in map(json.loads,(H/'inference/calls.jsonl').open())};request_count=0;max_p_error=0.;recomputed_cost=0.;ties=[]
for r in raw.to_dict('records'):
 rs=[calls[k] for k in r['call_hashes']];assert len(rs)==1 and not r['score_fallback'];v=rs[0];resp=v['response'];lp=resp['raw_AB_logprobs'];p=1/(1+math.exp(lp[1]-lp[0]));max_p_error=max(max_p_error,abs(p-r['probability_A']));assert abs(p-r['probability_A'])<1e-9
 assert v['meta']['item']==r['item_key'] and v['meta']['model']==r['model'];assert v['meta']['freeze_sha256']==hashlib.sha256((O/'freeze.json').read_bytes()).hexdigest();assert resp['n_out']==1
 spec=dict(price_in=.18,price_out=.45) if r['model']=='fast_gpt-oss-20b' else dict(price_in=.33,price_out=.84 if r['model']=='fast_gpt-oss-120b' else 1.005);cost=(resp['n_in']*spec['price_in']+resp['n_out']*spec['price_out'])/1e6;assert abs(cost-r['cost'])<1e-12;recomputed_cost+=cost;request_count+=1
 if abs(p-.5)<1e-12:ties.append(dict(model=r['model'],item=r['item_key'],greedy_valid=r['greedy_valid']))
assert request_count==2466
# Independent key/source/label integrity, without relying on derived summary metrics.
manifest=json.loads((H/'manifest.json').read_text());exclusions={};pair_checks=0
for b in ['bffpair','alpacafarm']:
 source={x['key']:x for x in items(manifest,b,'test')};frozen=[x for x in f['items'] if x['bench']==b];assert set(source)=={x['key'] for x in frozen}
 for x in frozen:assert all(x[k]==source[x['key']][k] for k in ['question','a','b','gold','pair_id','group','order'])
 for pair,z in pd.DataFrame(frozen).groupby('pair_id'):
  assert len(z)==2;z=z.sort_values('order');a,brow=z.iloc[0],z.iloc[1];assert a.gold+brow.gold==1 and a.a==brow.b and a.b==brow.a;pair_checks+=1
 # Training files are inspected by item key and canonical question, including CV refit.
 trainkeys=set()
 for p in (H/'distillation').glob('*.jsonl'):
  if p.name in ['validation_predictions.jsonl','training_ledger.jsonl']:continue
  for line in p.open():
   r=json.loads(line)
   if 'messages' in r and r.get('bench')==b and r.get('item_key'):trainkeys.add(r['item_key'])
 data=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data'/f'{b}_items.pkl');trainq={canon(q) for q in data[data.key.isin(trainkeys)].question};testq={canon(x['question']) for x in frozen};assert not trainq&testq;assert not trainkeys&set(source)
 exclusions[b]=dict(primary_n=len(frozen),primary_groups=len({x['group'] for x in frozen}),all_inspected_training_keys=len(trainkeys),canonical_training_questions=len(trainq),canonical_overlap=0,key_overlap=0)
audit=dict(asof_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=hashlib.sha256((O/'freeze.json').read_bytes()).hexdigest(),verified_requests=request_count,max_recomputed_probability_error=max_p_error,recomputed_primary_cost_usd=recomputed_cost,verified_order_pairs=pair_checks,score_fallbacks=0,tied_label_scores=len(ties),tie_details=ties,source_checks=exclusions,scope='Exact key and whitespace/lowercase canonical-question disjointness; does not rule out paraphrases, pretraining exposure, or historical aggregate exposure.')
(O/'integrity_audit.json').write_text(json.dumps(audit,indent=2))
# Order decomposition. Logit biases are descriptive; do not select a correction here.
order=[]
for (bench,model),z in raw.groupby(['bench','model']):
 scores=[]
 for pair,w in z.groupby('pair_id'):
  w=w.sort_values('order');p=np.clip(w.probability_A.to_numpy(),1e-12,1-1e-12);l=np.log(p/(1-p));scores.append(dict(pair_id=pair,position_logit=(l[0]+l[1])/2,content_logit=(l[0]-l[1])/2,abs_swap_probability_error=abs(p.sum()-1)))
 t=pd.DataFrame(scores);order.append(dict(bench=bench,model=model,n=len(z),choose_A=float(z.pred.mean()),mean_abs_position_logit=float(abs(t.position_logit).mean()),mean_abs_content_logit=float(abs(t.content_logit).mean()),mean_abs_swap_probability_error=float(t.abs_swap_probability_error.mean()),tied_scores=int(z.tied_scores.sum()),greedy_score_disagreement=int((z.pred!=z.greedy_pred).sum())))
(O/'order_diagnostics.json').write_text(json.dumps(order,indent=2))
# Preselected student contrasts: leave-one-family-out, exact 11-cluster sign flip (finance),
# random sign flip for preference. Paired symmetry is an extra assumption; descriptive only.
sens=[]
for bench,model in f['primary_students'].items():
 student=raw[(raw.bench==bench)&(raw.model==model)]
 for cname in ['base4b','cached_'+f['cached_expert_selection'][bench]['model']]:
  comp=(cached if cname.startswith('cached_') else raw);comp=comp[(comp.bench==bench)&(comp.model==cname)];z=student.merge(comp[['item_key','correct']],on='item_key',suffixes=('','_comparator'),validate='one_to_one');z['delta']=z.correct.astype(float)-z.correct_comparator.astype(float);g=z.groupby('group').delta.agg(['sum','count']);total=g['sum'].sum();n=g['count'].sum();loo=(total-g['sum'])/(n-g['count']);rng=np.random.default_rng(64173)
  signs=np.array(list(itertools.product([-1,1],repeat=len(g)))) if len(g)<=15 else rng.choice([-1,1],size=(200000,len(g)));null=signs@g['sum'].to_numpy()/n;obs=float(total/n);p=float(np.mean(abs(null)>=abs(obs)-1e-12));sens.append(dict(bench=bench,student=model,comparator=cname,delta=obs,leave_one_group_out_range=[float(loo.min()),float(loo.max())],positive_group_changes=int((g['sum']>0).sum()),negative_group_changes=int((g['sum']<0).sum()),zero_group_changes=int((g['sum']==0).sum()),group_sign_flip_two_sided_p=p,sign_flip_draws=len(signs),caveat='Exploratory sensitivity, unadjusted; sign symmetry/exchangeability assumptions are not guaranteed. Not a replacement for frozen bootstrap.'))
  z.groupby('group').agg(n=('delta','size'),delta=('delta','mean'),student_accuracy=('correct','mean'),comparator_accuracy=('correct_comparator','mean')).to_json(O/(bench+'_'+cname+'_groups.json'),orient='index',indent=2)
(O/'sensitivity.json').write_text(json.dumps(sens,indent=2));print(json.dumps({k:v for k,v in audit.items() if k!='tie_details'},indent=2));print(pd.DataFrame(sens)[['bench','comparator','delta','leave_one_group_out_range','group_sign_flip_two_sided_p']].to_string(index=False))
