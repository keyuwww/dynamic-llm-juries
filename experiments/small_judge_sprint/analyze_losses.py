"""Offline decision-loss controls with source-group uncertainty and human-vote scoring."""
import json,sys,math
from pathlib import Path
import pandas as pd,numpy as np
from sklearn.metrics import roc_auc_score
H=Path(__file__).parent;sys.path.insert(0,str(H));from eligibility import frame
from report_development import interval
O=H/'loss_analysis';O.mkdir(exist_ok=True);d=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));votes=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/alpacafarm_items.pkl').set_index('key');metrics=[];detail=[]
def ece(conf,correct):
 bins=np.minimum((conf*10).astype(int),9);return sum(np.mean(bins==i)*abs(conf[bins==i].mean()-correct[bins==i].mean()) for i in range(10) if np.any(bins==i))
for b in ['bffpair','alpacafarm']:
 z=d[d.bench==b];expected=226 if b=='bffpair' else 112;base=z[z.model=='topk_base4b']
 for model,t in z.groupby('model'):
  if len(t)!=expected:continue
  a,lo,hi=interval(t);delta,dl,dh=interval(t,base);pa=t.probability_A.to_numpy();conf=np.maximum(pa,1-pa);correct=t.correct.to_numpy().astype(float);order=[]
  for pid,pair in t.groupby('pair_id'):
   assert len(pair)==2;forward=pair[pair.order==0].iloc[0];reverse=pair[pair.order==1].iloc[0];order.append(dict(consistent=int(forward.pred)+int(reverse.pred)==1,both_wrong=not forward.correct and not reverse.correct,gap=abs(forward.probability_A+reverse.probability_A-1)))
  row=dict(bench=b,model=model,n=len(t),groups=t.group.nunique(),accuracy=a,accuracy95=[lo,hi],macro_accuracy=t.groupby('group').correct.mean().mean(),delta_base=delta,delta_base95=[dl,dh],mean_confidence=conf.mean(),ece=ece(conf,correct),correctness_brier=float(np.mean((conf-correct)**2)),correctness_auc=float(roc_auc_score(correct,conf)),position_consistency=np.mean([r['consistent'] for r in order]),consistently_wrong=np.mean([r['both_wrong'] for r in order]),mean_swap_gap=np.mean([r['gap'] for r in order]),cost_per1000=t.cost.mean()*1000,tied_score_rate=t.tied_scores.mean(),score_fallback_rate=(t.score_source=='separate_label_score').mean())
  if b=='alpacafarm':
   q=[]
   for key in t.item_key:
    r=votes.loc[key];v=r['votes'];p=sum(x=='first' for x in v)/len(v);q.append(p if int(r['order'])==0 else 1-p)
   q=np.array(q);assert np.array_equal(q>.5,t.gold.to_numpy().astype(bool));p=np.clip(pa,1e-6,1-1e-6);ce=-(q*np.log(p)+(1-q)*np.log(1-p));mse=(pa-q)**2;row.update(human_vote_cross_entropy=ce.mean(),human_vote_mse=mse.mean())
   for (_,r),target,loss,err in zip(t.iterrows(),q,ce,mse):detail.append(dict(model=model,item_key=r.item_key,group=r.group,gold=r.gold,probability_A=r.probability_A,vote_fraction_A=target,cross_entropy=loss,vote_mse=err,correct=bool(r.correct)))
  metrics.append(row)
(O/'metrics.json').write_text(json.dumps(metrics,indent=2));pd.DataFrame(detail).to_json(O/'vote_score_details.jsonl',orient='records',lines=True);contrasts=[]
for a,b in [('topk_binary_soft_preference_ep1','topk_binary_hard_preference_ep1'),('topk_binary_consistency_preference_ep1','topk_binary_paired_hard_preference_ep1'),('topk_choice_only_expanded_ep1','topk_labels_expanded_ep1')]:
 for bench in ['bffpair','alpacafarm']:
  aa=d[(d.model==a)&(d.bench==bench)];bb=d[(d.model==b)&(d.bench==bench)]
  if len(aa)!=len(bb) or not len(aa):continue
  v,l,h=interval(aa,bb);contrasts.append(dict(first=a,second=b,bench=bench,metric='agreement difference',delta=v,group95=[l,h]))
 for metric in ['cross_entropy','vote_mse']:
  v=pd.DataFrame(detail);aa=v[v.model==a][['item_key','group',metric]].rename(columns={metric:'correct'});bb=v[v.model==b][['item_key',metric]].rename(columns={metric:'correct'})
  if len(aa)!=len(bb) or not len(aa):continue
  v,l,h=interval(aa,bb);contrasts.append(dict(first=a,second=b,bench='alpacafarm',metric=metric,delta=v,group95=[l,h],negative_is_better=True))
(O/'contrasts.json').write_text(json.dumps(contrasts,indent=2));print(pd.DataFrame(metrics)[['bench','model','accuracy','ece','position_consistency','cost_per1000']].to_string(index=False));print('Saved matched-control contrasts.')
