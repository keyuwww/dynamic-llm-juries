"""Can one global offset replace a second answer-order call? Cached only.

Exploratory after primary inspection; fit development data only. No primary
decision or existing derived policy is overwritten.
"""
import json,sys,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit
from scipy.optimize import brentq,minimize
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H))
from eligibility import frame
from analyze_primary import paired_interval
O=H/'position_offset';O.mkdir(exist_ok=True)
names=['base4b','binary_hard_preference_ep1','binary_soft_preference_ep1','binary_consistency_preference_ep1']
v=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));v=v[v.bench=='alpacafarm'].copy();v['model']=v.model.str.removeprefix('topk_');v=v[v.model.isin(names)]
t=pd.read_json(H/'primary/predictions.jsonl',lines=True);t=t[(t.bench=='alpacafarm')&t.model.isin(names)].copy()
needed={h for z in [v,t] for hs in z.call_hashes for h in hs}
calls={r['hash']:r for r in map(json.loads,(H/'inference/calls.jsonl').open()) if r['hash'] in needed}
source={x['key']:x for x in pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/alpacafarm_items.pkl').to_dict('records')}
for z in [v,t]:
    z['logit']=z.call_hashes.map(lambda hs:calls[hs[0]]['response']['raw_AB_logprobs'][0]-calls[hs[0]]['response']['raw_AB_logprobs'][1])
assert set(v.group).isdisjoint(t.group)
results=[];predictions=[];fits=[];crossfit=[]
def parameters(z):
    l=z.logit.to_numpy();y=z.gold.to_numpy()
    # This uses only paired score outputs, no individual preference labels.
    mean=float(l.mean())
    balance=float(brentq(lambda b:np.mean(expit(l-b))-.5,-100,100))
    # Labeled control: positive slope preserves label orientation, free intercept.
    def loss(a):
        logits=np.exp(a[0])*l+a[1]
        return float(np.mean(np.logaddexp(0,logits)-y*logits))
    fit=minimize(loss,[0.,0.],method='L-BFGS-B',bounds=[(np.log(.05),np.log(20)),(-20,20)])
    assert fit.success
    return dict(mean_logit_offset=mean,balanced_probability_offset=balance,platt_slope=float(np.exp(fit.x[0])),platt_intercept=float(fit.x[1]))
def probabilities(z,p,method):
    if method=='raw':return expit(z.logit.to_numpy())
    if method=='mean_logit_offset':return expit(z.logit.to_numpy()-p[method])
    if method=='balanced_probability_offset':return expit(z.logit.to_numpy()-p[method])
    if method=='positive_platt':return expit(p['platt_slope']*z.logit.to_numpy()+p['platt_intercept'])
    assert method=='both_orders'
    prob=np.empty(len(z))
    for _,ix in z.groupby('pair_id').groups.items():
        assert len(ix)==2
        i,j=sorted(ix,key=lambda k:z.loc[k,'order']);a=(expit(z.loc[i,'logit'])+1-expit(z.loc[j,'logit']))/2
        prob[i]=a;prob[j]=1-a
    return prob
def decide(z,p,method):
    # Preserve the frozen primary's greedy-label-then-A tie rule in its raw
    # comparator. New derived policies use the already declared content-hash rule.
    if method=='raw':return z.pred.to_numpy().astype(int)
    pred=p>.5
    for i in np.flatnonzero(abs(p-.5)<1e-12):
        # The content-hash tie rule used by derived pooling policies.
        x=source[z.iloc[i].item_key]
        pred[i]=hashlib.sha256(x['resp_a'].encode()).digest()<hashlib.sha256(x['resp_b'].encode()).digest()
    return pred.astype(int)
methods=['raw','mean_logit_offset','balanced_probability_offset','positive_platt','both_orders']
for model in names:
    dev=v[v.model==model].sort_values('item_key').reset_index(drop=True);test=t[t.model==model].sort_values('item_key').reset_index(drop=True)
    assert len(dev)==112 and len(test)==182
    p=parameters(dev);position=[]
    for _,z in dev.groupby('pair_id'):
        assert len(z)==2
        position.append(float(z.logit.mean()))
    fits.append(dict(model=model,development_n=112,development_instructions=56,**p,development_position_logit_sd=float(np.std(position,ddof=1)),development_position_logit_q10_q90=list(map(float,np.quantile(position,[.1,.9])))))
    raw=test[['item_key','group','correct']].copy()
    for method in methods:
        probs=probabilities(test,p,method);pred=decide(test,probs,method);correct=pred==test.gold.to_numpy();new=test[['item_key','group']].copy();new['correct']=correct;delta,ci=paired_interval(new,raw)
        if method=='raw':assert np.array_equal(pred,test.pred.to_numpy())
        cost=test.cost.to_numpy().copy()
        if method=='both_orders':
            for _,ix in test.groupby('pair_id').groups.items():cost[list(ix)]=test.loc[list(ix),'cost'].sum()
        pair_consistency=np.mean([sum(pred[list(ix)])==1 for ix in test.groupby('pair_id').groups.values()])
        results.append(dict(model=model,method=method,n=182,independent_instructions=91,accuracy=float(correct.mean()),choose_A=float(pred.mean()),order_consistency=float(pair_consistency),delta_vs_raw=delta,group95=ci,cost_per1000=float(cost.mean()*1000),majority_logloss=float(-np.mean(test.gold*np.log(np.clip(probs,1e-9,1))+(1-test.gold)*np.log(np.clip(1-probs,1e-9,1)))),changed_decisions=int((pred!=test.pred.to_numpy()).sum())))
        for i,r in test.iterrows():predictions.append(dict(model=model,method=method,item_key=r.item_key,group=r.group,probability_A=float(probs[i]),pred=int(pred[i]),gold=int(r.gold),correct=bool(correct[i]),cost=float(cost[i])))
    # One fixed five-fold split checks transfer of each fitted correction within
    # development; five folds are not five independent replicas of the dataset.
    groups=sorted(dev.group.unique());np.random.default_rng(50119).shuffle(groups)
    for fold,held in enumerate(np.array_split(groups,5)):
        a=dev[~dev.group.isin(held)].reset_index(drop=True);b=dev[dev.group.isin(held)].reset_index(drop=True);fp=parameters(a)
        for method in methods[:-1]:
            pp=probabilities(b,fp,method);prediction=decide(b,pp,method)
            crossfit.append(dict(model=model,fold=fold,method=method,n=len(b),correct=int(sum(prediction==b.gold.to_numpy())),parameters=fp))
out=dict(status='Post-primary exploratory control; original primary and frozen both-order results unchanged',new_api_calls=0,new_api_cost=0,methods=results,fit_parameters=fits,crossfit=crossfit,assumptions=['Both answer orders imply a balanced A/B label prior; unlabeled offset fits use this protocol assumption, not individual gold outcomes','Raw comparator preserves the primary greedy-label-then-A tie rule; derived policies use the frozen secondary content-hash tie rule','A development-fitted constant offset need not transfer under question or format shift','Positive Platt scaling uses development majority labels; it can change decisions unlike temperature alone','Both-order policy uses two real cached calls and charges both; enforced consistency does not certify correctness','Post-primary selection of these forms and multiple methods makes intervals exploratory, not new confirmatory claims'])
(O/'metrics.json').write_text(json.dumps(out,indent=2)+'\n');(O/'predictions.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in predictions))
print(pd.DataFrame(results)[['model','method','accuracy','delta_vs_raw','order_consistency','cost_per1000']].to_string(index=False));print(json.dumps(fits,indent=2))
