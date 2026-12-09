"""Analyze the frozen reserved check only after all planned calls complete."""
import json,sys,hashlib,itertools
from pathlib import Path
import numpy as np,pandas as pd
H=Path(__file__).parent;O=H/'primary'
def paired_interval(a,b,draws=20000):
 z=a.merge(b[['item_key','correct']],on='item_key',suffixes=('','_base'),validate='one_to_one');assert len(z)==len(a)==len(b);z['delta']=z.correct.astype(float)-z.correct_base.astype(float);g=z.groupby('group').delta.agg(['sum','count']);rng=np.random.default_rng(58713);ix=rng.integers(0,len(g),(draws,len(g)));values=g['sum'].to_numpy()[ix].sum(1)/g['count'].to_numpy()[ix].sum(1);return float(z.delta.mean()),list(map(float,np.quantile(values,[.025,.975])))
def order_stats(z):
 pair=z.groupby('pair_id').agg(correct=('correct','sum'),valid=('valid','all'),n=('correct','size'),pred_sum=('pred','sum'));assert (pair.n==2).all();return dict(order_consistency=float(((pair.pred_sum==1)&pair.valid).mean()),both_orders_correct=float(((pair.correct==2)&pair.valid).mean()),both_orders_wrong=float((pair.correct==0).mean()))
def score(z,source):
 out=dict(model=z.model.iloc[0],bench=z.bench.iloc[0],source=source,n=len(z),groups=z.group.nunique(),accuracy=float(z.correct.mean()),macro_accuracy=float(z.groupby('group').correct.mean().mean()),valid=float(z.valid.mean()),cost_per1000=float(z.cost.mean()*1000),**order_stats(z))
 if 'probability_A' in z and z.probability_A.notna().all():
  p=z.probability_A.to_numpy();y=z.gold.to_numpy();confidence=np.maximum(p,1-p);out['mean_confidence']=float(confidence.mean());out['brier_majority']=float(np.mean((p-y)**2));out['logloss_majority']=float(-np.mean(y*np.log(np.clip(p,1e-9,1))+(1-y)*np.log(np.clip(1-p,1e-9,1))));ece=0
  for lo,hi in zip(np.linspace(.5,1,11)[:-1],np.linspace(.5,1,11)[1:]):
   mask=(confidence>=lo)&(confidence<hi if hi<1 else confidence<=hi)
   if mask.any():ece+=mask.mean()*abs(confidence[mask].mean()-z.correct.to_numpy()[mask].mean())
  out['ece_majority']=float(ece)
  if out['bench']=='alpacafarm':
   raw=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/alpacafarm_items.pkl').set_index('key');q=[]
   for key in z.item_key:
    r=raw.loc[key];v=sum(x=='first' for x in r.votes)/len(r.votes);q.append(v if int(r['order'])==0 else 1-v)
   q=np.array(q);out['human_vote_crossentropy']=float(-np.mean(q*np.log(np.clip(p,1e-9,1))+(1-q)*np.log(np.clip(1-p,1e-9,1))));out['human_vote_mse']=float(np.mean((p-q)**2))
 return out

def main():
 status=O/'status.json'
 if not status.exists() or not json.loads(status.read_text()).get('complete'):raise SystemExit('Primary calls incomplete or unstarted; no analysis performed')
 f=json.loads((O/'freeze.json').read_text());raw=pd.read_json(O/'predictions.jsonl',lines=True);cached=pd.read_json(O/'cached_experts.jsonl',lines=True);assert len(raw)==2466 and len(cached)==2560;assert not raw.duplicated(['model','item_key']).any();texts={x['key']:x for x in f['items']};derived=[]
 def make(name,bench,t,p,cost):
  p=np.asarray(p);pred=p>.5
  for i in np.flatnonzero(abs(p-.5)<1e-12):
   x=texts[t.iloc[i].item_key];pred[i]=hashlib.sha256(x['a'].encode()).digest()<hashlib.sha256(x['b'].encode()).digest()
  out=t[['bench','item_key','group','pair_id','order','gold']].copy();out['model']=name;out['pred']=pred.astype(int);out['correct']=out.pred==out.gold;out['valid']=True;out['probability_A']=p;out['cost']=cost;derived.append(out)
 for model in f['secondary_derived']['bidirectional']:
  for b in ['bffpair','alpacafarm']:
   t=raw[(raw.model==model)&(raw.bench==b)].sort_values('item_key').reset_index(drop=True)
   if t.empty:continue
   p=np.empty(len(t));cost=np.empty(len(t))
   for pair,ix in t.groupby('pair_id').groups.items():
    assert len(ix)==2;i,j=sorted(ix,key=lambda k:int(t.iloc[k]['order']));v=(t.iloc[i].probability_A+1-t.iloc[j].probability_A)/2;p[i]=v;p[j]=1-v;cost[i]=cost[j]=t.iloc[i].cost+t.iloc[j].cost
   make('bidirectional_'+model,b,t,p,cost)
 members=f['secondary_derived']['preference_fixed_pool'];parts=[raw[(raw.bench=='alpacafarm')&(raw.model==model)].set_index('item_key').sort_index() for model in members];assert all(p.index.equals(parts[0].index) for p in parts);t=parts[0].reset_index();make('fixed_three_preference','alpacafarm',t,np.stack([p.probability_A.to_numpy() for p in parts]).mean(0),sum(p.cost.to_numpy() for p in parts))
 d=pd.concat([raw]+derived,ignore_index=True);d.to_json(O/'all_new_and_derived_predictions.jsonl',orient='records',lines=True);metrics=[]
 for (b,model),z in d.groupby(['bench','model']):metrics.append(score(z,'derived deployment policy' if model.startswith(('bidirectional_','fixed_three')) else 'new common fast scoring'))
 for (b,model),z in cached.groupby(['bench','model']):metrics.append(score(z,'historical cached no-reference; recorded cost'))
 (O/'metrics.json').write_text(json.dumps(metrics,indent=2));contrasts=[];headlines=[]
 for b,student in f['primary_students'].items():
  s=d[(d.bench==b)&(d.model==student)];base=d[(d.bench==b)&(d.model=='base4b')];historical='cached_'+f['cached_expert_selection'][b]['model'];expert=cached[(cached.bench==b)&(cached.model==historical)]
  for name,comp in [('matched_base4b',base),('selected_historical_expert',expert),('fast20b',d[(d.bench==b)&(d.model=='fast_gpt-oss-20b')]),('fast120b',d[(d.bench==b)&(d.model=='fast_gpt-oss-120b')])]:
   delta,ci=paired_interval(s,comp);contrasts.append(dict(bench=b,student=student,comparator=name,comparator_model=comp.model.iloc[0],delta=delta,group95=ci,practical_2pp_interval_compatible=ci[0]>-.02,interpretation='Descriptive unadjusted group bootstrap; not a formal equivalence guarantee'))
  headlines.append(dict(bench=b,student_model=student,student_accuracy=float(s.correct.mean()),base_accuracy=float(base.correct.mean()),cached_expert_model=historical,cached_expert_accuracy=float(expert.correct.mean()),fast20_accuracy=float(d[(d.bench==b)&(d.model=='fast_gpt-oss-20b')].correct.mean()),fast120_accuracy=float(d[(d.bench==b)&(d.model=='fast_gpt-oss-120b')].correct.mean())))
 # Fixed, mechanistic secondary contrasts, never used to choose a new primary winner.
 for b in ['bffpair','alpacafarm']:
  a=d[(d.bench==b)&(d.model=='choice_only_expanded_ep1')];c=d[(d.bench==b)&(d.model=='labels_expanded_ep1')];delta,ci=paired_interval(a,c);contrasts.append(dict(bench=b,student='choice_only_expanded_ep1',comparator='matched_JSON_loss',comparator_model='labels_expanded_ep1',delta=delta,group95=ci,secondary=True))
 for a,c in [('binary_soft_preference_ep1','binary_hard_preference_ep1'),('binary_consistency_preference_ep1','binary_paired_hard_preference_ep1'),('fixed_three_preference','binary_hard_preference_ep1'),('bidirectional_binary_hard_preference_ep1','binary_hard_preference_ep1')]:
  x=d[(d.bench=='alpacafarm')&(d.model==a)];y=d[(d.bench=='alpacafarm')&(d.model==c)];delta,ci=paired_interval(x,y);contrasts.append(dict(bench='alpacafarm',student=a,comparator=c,comparator_model=c,delta=delta,group95=ci,secondary=True))
 (O/'contrasts.json').write_text(json.dumps(contrasts,indent=2));(O/'headline_metrics.json').write_text(json.dumps(headlines,indent=2));print(pd.DataFrame(headlines).to_string(index=False));print('Frozen analysis complete; no model/procedure selected from primary outcomes')
if __name__=='__main__':main()
