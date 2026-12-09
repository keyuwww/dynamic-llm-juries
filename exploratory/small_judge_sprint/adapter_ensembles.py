"""Offline nested group selection of adapter panels. All future deployment calls are costed.
No held-out primary test is read. Equal-weight pools; no fitted fusion weights.
"""
import json,itertools,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.metrics import cohen_kappa_score
H=Path(__file__).parent;O=H/'ensembles_v2';O.mkdir(exist_ok=True)
import sys;sys.path.insert(0,str(H));from eligibility import frame
raw=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));normal=frame(pd.read_json(H/'distillation/validation_predictions.jsonl',lines=True));allmetrics=[];allcv=[];selection=[];pairmetrics=[];definitions=[]
manifest=json.loads((H/'manifest.json').read_text());texts={x['key']:x for b in ['bffpair','alpacafarm'] for x in manifest['parts'][b+'/val']}
for b in ['bffpair','alpacafarm']:
 z=raw[raw.bench==b];keys=sorted(z.item_key.unique());n=len(keys);models=[m for m,t in z.groupby('model') if len(t)==n];lookup=z.drop_duplicates('item_key').set_index('item_key').loc[keys];gold=lookup.gold.to_numpy();groups=lookup.group.to_numpy();candidates=[]
 def add(name,kind,members,p,cost,pred_override=None,valid_override=None):
  p=np.asarray(p);tied=abs(p-.5)<=1e-12;pred=p>.5
  # Pooled ties choose the same candidate under swapped order using a content hash, never gold.
  for i in np.flatnonzero(tied):pred[i]=hashlib.sha256(texts[keys[i]]['a'].encode()).digest()<hashlib.sha256(texts[keys[i]]['b'].encode()).digest()
  if pred_override is not None:pred=np.asarray(pred_override).astype(bool)
  valid=np.ones(n,bool) if valid_override is None else np.asarray(valid_override).astype(bool);correct=(pred==gold)&valid;candidates.append(dict(name=name,kind=kind,members=members,p=p,cost=np.asarray(cost),correct=correct,valid=valid));definitions.append(dict(bench=b,name=name,kind=kind,members=members));allmetrics.append(dict(bench=b,name=name,kind=kind,members=members,n=n,groups=len(set(groups)),accuracy=float(correct.mean()),valid=float(valid.mean()),cost_per1000=float(np.mean(cost)*1000)))
 probs={m:z[z.model==m].set_index('item_key').loc[keys].probability_A.to_numpy() for m in models};costs={m:z[z.model==m].set_index('item_key').loc[keys].cost.to_numpy() for m in models}
 for m in models:add(m,'single',[m],probs[m],costs[m],z[z.model==m].set_index('item_key').loc[keys].pred.to_numpy())
 for size in [2,3]:
  for members in itertools.combinations(models,size):
   p=np.stack([probs[m] for m in members]);cost=sum(costs[m] for m in members);add('mean'+str(size)+':'+','.join(members),'mean'+str(size),list(members),p.mean(0),cost)
   if size==3:add('vote3:'+','.join(members),'vote3',list(members),(p>.5).mean(0),cost)
 for m in models:
  t=z[z.model==m].set_index('item_key').loc[keys];p=probs[m];pb=np.empty(n);cb=np.empty(n)
  for pid,ts in t.groupby('pair_id'):
   assert len(ts)==2 and set(ts.order)=={0,1};idx=[keys.index(k) for k in ts.index];i,j=sorted(idx,key=lambda k:int(t.iloc[k]['order']));canonical=(p[i]+1-p[j])/2;pb[i]=canonical;pb[j]=1-canonical;cb[i]=cb[j]=costs[m][i]+costs[m][j]
  add('bidirectional:'+m,'bidirectional',[m],pb,cb)
 for model in ['gpt-oss-20b','gpt-oss-120b']:
  t=normal[(normal.bench==b)&(normal.model==model)&(normal['mode']=='normal')].set_index('item_key').loc[keys];# invalid parsed predictions retain incorrect status
  p=t.pred.fillna(.5).to_numpy();add(model,'direct_reference',[model],p,t.cost.to_numpy(),t.pred.fillna(0).to_numpy(),t.valid.to_numpy())
 teacher=next(c for c in candidates if c['name']=='gpt-oss-120b');teacher_acc=teacher['correct'];teacher_cost=teacher['cost']
 for x,y in itertools.combinations(models,2):
  a=z[z.model==x].set_index('item_key').loc[keys].pred.to_numpy().astype(bool);c=z[z.model==y].set_index('item_key').loc[keys].pred.to_numpy().astype(bool);ea=a!=gold;ec=c!=gold;pairmetrics.append(dict(bench=b,first=x,second=y,prediction_kappa=float(cohen_kappa_score(a,c)),error_phi=float(np.corrcoef(ea.astype(float),ec.astype(float))[0,1]),both_wrong=float((ea&ec).mean()),second_repairs_first=float(((~ec)&ea).sum()/max(ea.sum(),1))))
 # All candidate selection is inside training folds. Cost ceilings are prespecified fractions of direct120B runtime.
 unique=sorted(set(groups))
 for repeat in range(10):
  shuffled=unique.copy();np.random.default_rng(923+repeat).shuffle(shuffled)
  for fold,testgroups in enumerate(np.array_split(shuffled,5)):
   test=np.isin(groups,testgroups);train=~test;refcost=teacher_cost[train].mean()
   for ceiling in [.25,.5,.75,1,1.5]:
    for family,allowed in [('single',[c for c in candidates if c['kind'] in ['single','direct_reference']]),('any',[c for c in candidates])]:
     feasible=[c for c in allowed if c['cost'][train].mean()<=ceiling*refcost]
     if not feasible:continue
     winner=max(feasible,key=lambda c:(c['correct'][train].mean(),-c['cost'][train].mean(),c['name']));selection.append(dict(bench=b,repeat=repeat,fold=fold,ceiling=ceiling,family=family,winner=winner['name'],kind=winner['kind']))
     for i in np.flatnonzero(test):allcv.append(dict(bench=b,repeat=repeat,fold=fold,ceiling=ceiling,family=family,item_key=keys[i],group=groups[i],winner=winner['name'],correct=bool(winner['correct'][i]),cost=float(winner['cost'][i]),teacher_correct=bool(teacher_acc[i]),teacher_cost=float(teacher_cost[i])))
pd.DataFrame(allmetrics).to_json(O/'candidate_metrics.json',orient='records',indent=2);pd.DataFrame(allcv).to_json(O/'crossfit_predictions.jsonl',orient='records',lines=True);pd.DataFrame(selection).to_json(O/'selection.json',orient='records',indent=2);pd.DataFrame(pairmetrics).to_json(O/'complementarity.json',orient='records',indent=2);(O/'candidate_definitions.json').write_text(json.dumps(definitions,indent=2));summary=pd.DataFrame(allcv).groupby(['bench','ceiling','family']).agg(accuracy=('correct','mean'),cost=('cost','mean'),teacher_accuracy=('teacher_correct','mean')).reset_index();summary.to_json(O/'crossfit_metrics.json',orient='records',indent=2);print(summary.to_string(index=False));print('No primary locked test used.')
