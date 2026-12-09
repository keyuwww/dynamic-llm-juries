"""Group-cross-fitted checkpoint selection, confidence calibration and fallback.
Uses development predictions only. No current label is an inference feature. No formal guarantee.
"""
import json,math,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score,brier_score_loss
from eligibility import items as eligible_items,frame
H=Path(__file__).parent;O=H/'calibration';O.mkdir(exist_ok=True)
read=lambda p:[json.loads(x) for x in p.open()]
m=json.loads((H/'manifest.json').read_text());items={x['key']:x for b in ['bffpair','alpacafarm'] for x in eligible_items(m,b)};calls={x['hash']:x for x in read(H/'inference/calls.jsonl')};d=pd.read_json(H/'calibration/topk_validation.jsonl',lines=True);large=pd.read_json(H/'distillation/validation_predictions.jsonl',lines=True);d=frame(d);large=frame(large);large=large[(large.model=='gpt-oss-120b')&(large['mode']=='normal')].set_index('item_key');d['confidence']=np.maximum(d.probability_A,1-d.probability_A);d['teacher_correct']=[bool(large.loc[k,'correct']) for k in d.item_key];d['teacher_cost']=[float(large.loc[k,'cost']) for k in d.item_key]
for col,fn in [('qlen',lambda x:len(x['question'])),('answerlen',lambda x:len(x['a'])+len(x['b'])),('length_difference',lambda x:abs(len(x['a'])-len(x['b']))),('digits',lambda x:sum(c.isdigit() for c in x['question']))]:d[col]=[math.log1p(fn(items[k])) for k in d.item_key]
d['logit_conf']=np.log(np.clip(d.confidence,1e-6,1-1e-6)/np.clip(1-d.confidence,1e-6,1))
summary=[];predictions=[];confidence_oof=[]
for b in ['bffpair','alpacafarm']:
 z=d[d.bench==b].copy();n=len(eligible_items(m,b));complete=[model for model,q in z.groupby('model') if len(q)==n];z=z[z.model.isin(complete)];by={model:q.set_index('item_key').sort_index() for model,q in z.groupby('model')};groups=sorted(z.group.unique());keys=sorted(large[large.bench==b].index)
 for model,q in by.items():summary.append(dict(bench=b,model=model,n=len(q),groups=q.group.nunique(),accuracy=q.correct.mean(),mean_choice_probability=q.confidence.mean(),correctness_auc=roc_auc_score(q.correct,q.confidence),raw_choice_brier=brier_score_loss(q.correct,q.confidence),wrong_confidence_over95=(q.loc[~q.correct,'confidence']>.95).mean(),cost_per1000=q.cost.mean()*1000))
 for repeat in range(10):
  shuffled=groups.copy();np.random.default_rng(829+repeat).shuffle(shuffled);folds=np.array_split(shuffled,5)
  for fold,testg in enumerate(folds):
   testset=set(testg);trainkeys=[k for k in keys if items[k]['group'] not in testset];testkeys=[k for k in keys if items[k]['group'] in testset]
   # Checkpoint selection happens on the four training folds, never the held-out fold.
   chosen=max(complete,key=lambda model:(by[model].loc[trainkeys].correct.mean(),-by[model].loc[trainkeys].cost.mean(),model));train=by[chosen].loc[trainkeys];test=by[chosen].loc[testkeys];gain=train.teacher_correct.astype(float)-train.correct.astype(float);features=['logit_conf','qlen','answerlen','length_difference','digits'];reg=make_pipeline(StandardScaler(),Ridge(alpha=10));reg.fit(train[features],gain);gainpred=reg.predict(test[features]);iso=IsotonicRegression(out_of_bounds='clip');iso.fit(train.confidence,train.correct.astype(float));calibrated=iso.predict(test.confidence)
   for idx,p in zip(test.index,calibrated):confidence_oof.append(dict(bench=b,repeat=repeat,fold=fold,item_key=idx,group=items[idx]['group'],model=chosen,correct=bool(test.loc[idx,'correct']),raw=float(test.loc[idx,'confidence']),calibrated=float(p)))
   for penalty in [0,.025,.05,.1,.2,.4]:
    avgteacher=train.teacher_cost.mean();poss=[]
    for quantile in np.linspace(0,1,11):
     threshold=float(np.quantile(train.confidence,quantile));route=train.confidence<threshold if quantile<1 else np.ones(len(train),bool);accuracy=np.where(route,train.teacher_correct,train.correct).mean();cost=(train.cost+route*train.teacher_cost).mean();poss.append((accuracy-penalty*cost/avgteacher,-cost,float(quantile),threshold))
    _,_,quantile,threshold=max(poss);confroute=(test.confidence<threshold).to_numpy() if quantile<1 else np.ones(len(test),bool)
    routes={'always_small':np.zeros(len(test),bool),'always_120b':np.ones(len(test),bool),'confidence':confroute,'learned_gain':gainpred>penalty*test.teacher_cost.to_numpy()/avgteacher,'random_same_expected_fraction':np.array([int(hashlib.sha256(f'{repeat}|{idx}'.encode()).hexdigest()[:12],16)/16**12<quantile for idx in test.index])}
    for policy,route in routes.items():
     if policy in ['always_small','always_120b'] and penalty!=0:continue
     for j,idx in enumerate(test.index):
      row=test.loc[idx];correct=bool(row.teacher_correct if route[j] else row.correct);cost=float(row.teacher_cost) if policy=='always_120b' else float(row.cost+route[j]*row.teacher_cost);predictions.append(dict(bench=b,repeat=repeat,fold=fold,item_key=idx,group=items[idx]['group'],student=chosen,policy=policy,penalty=penalty,correct=correct,cost=cost,escalated=bool(route[j]),confidence_quantile=quantile,confidence_threshold=threshold))
(O/'confidence_diagnostics.json').write_text(json.dumps(summary,indent=2));pd.DataFrame(predictions).to_json(O/'crossfit_predictions.jsonl',orient='records',lines=True);pd.DataFrame(confidence_oof).to_json(O/'confidence_oof.jsonl',orient='records',lines=True);a=pd.DataFrame(predictions).groupby(['bench','policy','penalty']).agg(accuracy=('correct','mean'),cost=('cost','mean'),fallback=('escalated','mean')).reset_index();a.to_json(O/'crossfit_metrics.json',orient='records',indent=2);print(a.to_string(index=False));print('Grouped crossfit predictions saved; locked test unused.')
