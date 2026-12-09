"""Cached-only exploratory transfer of crowdsourcing reliability estimation.

Fits nonprimary data only. This method was proposed after primary inspection and
is secondary, never a replacement for the frozen primary comparison. No API calls.
"""
import json,sys,hashlib,os
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logsumexp
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from eligibility import canon,items
from analyze_primary import paired_interval
O=H/'crowd_reliability';O.mkdir(exist_ok=True);f=json.loads((H/'primary/freeze.json').read_text());manifest=json.loads((H/'manifest.json').read_text())

def arrays(xs,names):
    votes=np.array([[x['judges'][j]['verdict'] if x['judges'][j]['source_parsed'] else -1 for j in names] for x in xs]);gold=np.array([x['gold'] for x in xs]);cost=np.array([[x['judges'][j]['cost'] or 0 for j in names] for x in xs]);tie=np.array([hashlib.sha256(x['a'].encode()).digest()<hashlib.sha256(x['b'].encode()).digest() for x in xs]);return votes,gold,cost,tie
def confusion(votes,q,alpha=1.):
    theta=np.empty((votes.shape[1],2,2))
    for j in range(votes.shape[1]):
        for c,weight in [(0,1-q),(1,q)]:
            counts=np.array([np.sum(weight[votes[:,j]==v]) for v in [0,1]])+alpha
            theta[j,c]=counts/counts.sum()
    return theta
def posterior(votes,theta,indices=None):
    if indices is None:indices=range(votes.shape[1])
    logs=np.full((len(votes),2),np.log(.5))
    for j in indices:
        for v in [0,1]:logs[votes[:,j]==v]+=np.log(theta[j,:,v])
    return np.exp(logs[:,1]-logsumexp(logs,axis=1))
def fit_ds(votes):
    # Majority-oriented initialization and fixed balanced prior are explicit assumptions.
    mask=votes>=0;q=(np.where(mask,votes,0).sum(1)+1)/(mask.sum(1)+2);trace=[]
    for iteration in range(300):
        theta=confusion(votes,q);new=posterior(votes,theta);change=float(np.max(abs(new-q)));trace.append(change);q=new
        if change<1e-9:break
    # Label orientation is anchored to average annotator better-than-chance, not gold labels.
    if np.mean((theta[:,0,0]+theta[:,1,1])/2)<.5:theta=theta[:,::-1,:];q=1-q
    return theta,q,dict(iterations=iteration+1,last_change=trace[-1],alpha_pseudocount=1.,class_prior=.5,initialization='Smoothed majority vote; no correctness labels used',orientation='Average worker assumed better than chance; latent class labels otherwise have a flip ambiguity')
def decide(q,tie):
    pred=q>.5;mask=abs(q-.5)<1e-12;pred[mask]=tie[mask];return pred.astype(int)
records=[];profiles=[];fitinfo=[];allpred=[]
for bench in ['bffpair','alpacafarm']:
    test=[x for x in f['items'] if x['bench']==bench];tq={canon(x['question']) for x in test}
    if bench=='bffpair':dev=[x for part in json.loads((H/'finance_cv/manifest.json').read_text())['parts'].values() for x in part]
    else:
        train=e.readjsonl(H/'distillation/labels_expanded.jsonl');keys={x['item_key'] for x in train if x['bench']==bench}|{x['key'] for x in items(manifest,bench)};dev=[x for x in e.load_data(bench) if x['key'] in keys]
    assert not {canon(x['question']) for x in dev}&tq
    assert len(dev)==f['cached_expert_selection'][bench]['nonprimary_n']
    names=sorted(test[0]['judges']);dv,dy,dc,dt=arrays(dev,names);tv,ty,tc,tt=arrays(test,names);theta,q,info=fit_ds(dv);info.update(bench=bench,n_nonprimary=len(dev));fitinfo.append(info);estimated=(theta[:,0,0]+theta[:,1,1])/2;top3=sorted(range(8),key=lambda i:(-estimated[i],names[i]))[:3]
    supervised=confusion(dv,dy.astype(float));features=np.where(dv<0,0,2*dv-1);testfeatures=np.where(tv<0,0,2*tv-1);lr=LogisticRegression(C=1.,max_iter=1000,random_state=0,solver='lbfgs').fit(features,dy)
    true_accuracy=np.array([np.mean((dv[:,j]==dy)&(dv[:,j]>=0)) for j in range(8)]);true_balanced=np.array([np.mean([np.mean(dv[(dy==c)&(dv[:,j]>=0),j]==c) for c in [0,1]]) for j in range(8)])
    for j,name in enumerate(names):profiles.append(dict(bench=bench,judge=name,unsupervised_estimated_balanced_accuracy=float(estimated[j]),nonprimary_actual_accuracy_including_invalid=float(true_accuracy[j]),nonprimary_actual_valid_balanced_accuracy=float(true_balanced[j]),estimated_probability_vote_A_if_truth_A=float(theta[j,1,1]),estimated_probability_vote_B_if_truth_B=float(theta[j,0,0]),logistic_weight=float(lr.coef_[0,j]),selected_unsupervised_top3=j in top3))
    best=f['cached_expert_selection'][bench]['model'];bi=names.index(best);base=pd.DataFrame(dict(item_key=[x['key'] for x in test],correct=(tv[:,bi]==ty)&(tv[:,bi]>=0)))
    defs=[('unsupervised_ds8',posterior(tv,theta),list(range(8))),('unsupervised_ds_top3',posterior(tv,theta,top3),top3),('supervised_conditional_independence8',posterior(tv,supervised),list(range(8))),('supervised_logistic8',lr.predict_proba(testfeatures)[:,1],list(range(8)))]
    for name,p,ix in defs:
        pred=decide(p,tt);valid=np.any(tv[:,ix]>=0,axis=1);correct=(pred==ty)&valid;current=pd.DataFrame(dict(item_key=[x['key'] for x in test],group=[x['group'] for x in test],correct=correct));delta,ci=paired_interval(current,base);pp=np.clip(p,1e-9,1-1e-9)
        row=dict(bench=bench,method=name,members=[names[i] for i in ix],n=len(test),groups=current.group.nunique(),accuracy=float(correct.mean()),runtime_cost_per1000=float(tc[:,ix].sum(1).mean()*1000),majority_label_logloss=float(-np.mean(ty*np.log(pp)+(1-ty)*np.log(1-pp))),majority_label_brier=float(np.mean((p-ty)**2)),selected_single=best,selected_single_accuracy=float(base.correct.mean()),delta_vs_single=delta,group95=ci,mean_confidence=float(np.maximum(p,1-p).mean()),unanimous_opinion_inversions=int(sum(len(set(v[v>=0]))==1 and pred[i]!=v[v>=0][0] for i,v in enumerate(tv) if (v>=0).any())));records.append(row)
        for i,x in enumerate(test):allpred.append(dict(bench=bench,method=name,item_key=x['key'],group=x['group'],gold=x['gold'],pred=int(pred[i]),probability_A=float(p[i]),correct=bool(correct[i]),cost=float(tc[i,ix].sum())))
    info['estimated_vs_actual_worker_rank_spearman']=float(spearmanr(estimated,true_balanced).statistic);info['estimated_top_judge']=names[int(estimated.argmax())];info['actual_nonprimary_best_judge']=names[int(true_accuracy.argmax())]
    errors=(dv!=dy[:,None]).astype(float);corr=np.corrcoef(errors.T);info['mean_pairwise_error_correlation']=float(corr[np.triu_indices(8,1)].mean())
    conditional=[]
    for label in [0,1]:
        for i in range(8):
            for j in range(i+1,8):
                mask=(dy==label)&(dv[:,i]>=0)&(dv[:,j]>=0);a=(dv[mask,i]!=label).astype(float);b=(dv[mask,j]!=label).astype(float)
                if a.std()>0 and b.std()>0:conditional.append(float(np.corrcoef(a,b)[0,1]))
    info['mean_pairwise_error_correlation_conditional_on_gold_valid_only']=float(np.mean(conditional))
result=dict(status='Post-primary exploratory cached experiment; no original primary method changed',new_api_calls=0,new_api_cost=0,methods=records,worker_profiles=profiles,fit_metadata=fitinfo,limits=['Dawid–Skene assumes conditionally independent annotator errors; shared LLM mistakes and item difficulty violate this model','No gold labels enter unsupervised fitting, but majority orientation and better-than-chance assumptions are necessary','Supervised controls use existing nonprimary labels; fixed hyperparameters, no test tuning','All requested runtime judges are charged; cached analysis has zero incremental API cost','A learned aggregator can invert an opinion, so it is not necessarily bounded by a selector-only oracle','Intervals resample original source groups and are unadjusted exploratory summaries, not new confirmatory tests'])
(O/'metrics.json').write_text(json.dumps(result,indent=2));(O/'predictions.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in allpred));print(json.dumps(records+fitinfo,indent=2))
