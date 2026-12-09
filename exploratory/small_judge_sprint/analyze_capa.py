"""Descriptive relation between parameter geometry, behavior and useful partner selection."""
import json,sys,hashlib,itertools
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score
H=Path(__file__).parent;sys.path.insert(0,str(H));from eligibility import frame
O=H/'adapter_geometry';capa_output=True;geometry=json.loads((O/'geometry.json').read_text());names=geometry['models'];C=np.array(geometry['delta_cosine']);raw=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));pairs=pd.read_json(H/'ensembles_v2/complementarity.json');records=[];correlations=[];selection=[];predictions=[];manifest=json.loads((H/'manifest.json').read_text());texts={x['key']:x for b in ['bffpair','alpacafarm'] for x in manifest['parts'][b+'/val']}
for b in ['bffpair','alpacafarm']:
 z=raw[raw.bench==b];keys=sorted(z.item_key.unique());models=sorted(z.model.unique());tables={m:z[z.model==m].set_index('item_key').loc[keys] for m in models};gold=tables[models[0]].gold.to_numpy();groups=tables[models[0]].group.to_numpy();probs={m:t.probability_A.to_numpy() for m,t in tables.items()};actual={m:t.pred.to_numpy().astype(bool) for m,t in tables.items()};correct={m:actual[m]==gold for m in models};costs={m:t.cost.to_numpy() for m,t in tables.items()};tie=np.array([hashlib.sha256(texts[k]['a'].encode()).digest()<hashlib.sha256(texts[k]['b'].encode()).digest() for k in keys])
 def pool(a,c):
  p=(probs[a]+probs[c])/2;return np.where(abs(p-.5)<1e-12,tie,p>.5)
 for a,c in itertools.combinations(names,2):
  first='topk_'+a;second='topk_'+c;i=names.index(a);j=names.index(c);pair=pairs[(pairs.bench==b)&(((pairs['first']==first)&(pairs['second']==second))|((pairs['first']==second)&(pairs['second']==first)))].iloc[0];ac=correct[first];cc=correct[second];records.append(dict(bench=b,first=a,second=c,delta_cosine=float(C[i,j]),prediction_kappa=float(pair.prediction_kappa),error_phi=float(pair.error_phi),mean_member_accuracy=float((ac.mean()+cc.mean())/2),best_member_accuracy=float(max(ac.mean(),cc.mean())),oracle_gain=float((ac|cc).mean()-max(ac.mean(),cc.mean())),pooled_gain=float((pool(first,second)==gold).mean()-max(ac.mean(),cc.mean()))))
 r=pd.DataFrame([r for r in records if r['bench']==b])
 for target in ['prediction_kappa','error_phi','oracle_gain','pooled_gain']:
  correlations.append(dict(bench=b,target=target,spearman=float(spearmanr(r.delta_cosine,r[target]).statistic),pairs=len(r),independent_observations=False))
 # Fixed group folds and same two-member pool; only the partner-selection rule changes.
 unique=sorted(set(groups))
 for repeat in range(10):
  shuffled=unique.copy();np.random.default_rng(923+repeat).shuffle(shuffled)
  for fold,held in enumerate(np.array_split(shuffled,5)):
   test=np.isin(groups,held);train=~test;anchor=max(models,key=lambda m:(correct[m][train].mean(),-costs[m][train].mean(),m));others=[m for m in models if m!=anchor]
   def capa(m):
    u=probs[anchor][train];v=probs[m][train];y=gold[train];ru=np.where(y==1,u,1-u);rv=np.where(y==1,v,1-v);observed=np.mean(u*v+(1-u)*(1-v));expected=ru.mean()*rv.mean()+(1-ru.mean())*(1-rv.mean());return (observed-expected)/max(1-expected,1e-12)
   choices={'lowest_capa':min(others,key=lambda m:(capa(m),m)),'lowest_kappa':min(others,key=lambda m:(cohen_kappa_score(actual[anchor][train],actual[m][train]),m)),'best_partner_accuracy':max(others,key=lambda m:(correct[m][train].mean(),-costs[m][train].mean(),m)),'best_pooled_accuracy':max(others,key=lambda m:((pool(anchor,m)[train]==gold[train]).mean(),-(costs[anchor][train]+costs[m][train]).mean(),m))}
   for rule,partner in choices.items():
    pr=pool(anchor,partner);total=costs[anchor]+costs[partner];selection.append(dict(bench=b,repeat=repeat,fold=fold,rule=rule,anchor=anchor,partner=partner))
    for i in np.flatnonzero(test):predictions.append(dict(bench=b,repeat=repeat,fold=fold,rule=rule,item_key=keys[i],group=groups[i],correct=bool(pr[i]==gold[i]),anchor_correct=bool(correct[anchor][i]),cost=float(total[i]),anchor_cost=float(costs[anchor][i])))
(O/'capa_behavior_pairs.json').write_text(json.dumps(records,indent=2));(O/'capa_correlations.json').write_text(json.dumps(correlations,indent=2));pd.DataFrame(selection).to_json(O/'capa_partner_selections.json',orient='records',indent=2);p=pd.DataFrame(predictions);p.to_json(O/'capa_partner_predictions.jsonl',orient='records',lines=True);summary=p.groupby(['bench','rule']).agg(accuracy=('correct','mean'),cost=('cost','mean'),anchor_accuracy=('anchor_correct','mean'),anchor_cost=('anchor_cost','mean')).reset_index();summary.to_json(O/'capa_partner_metrics.json',orient='records',indent=2);print(summary.to_string(index=False));print(pd.DataFrame(correlations).to_string(index=False))
