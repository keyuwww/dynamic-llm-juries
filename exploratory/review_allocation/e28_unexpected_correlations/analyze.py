"""E28 question-level partial-rank screen. Offline; never fits an inference policy."""
import hashlib
import json
import os
from pathlib import Path
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
B=10000
SPEC=[
 ('H01','q_digits','flip',1,'Question numbers → order flips'),
 ('H02','q_neg','gain',-1,'Negation → less voting benefit'),
 ('H03','q_lists','direct',1,'Question lists → verdict-only outputs'),
 ('H04','q_caps','first_position',1,'Capital letters → choosing first'),
 ('H05','q_backticks','nontruncated_parse_error',1,'Backticks → format failures'),
 ('H06','answer_similarity','certainty_all',1,'Similar answers → certainty language'),
 ('H07','answer_length_asym','output_length',-1,'Unequal answer lengths → shorter judgments'),
 ('H08','answer_list_asym','flip',1,'Unequal lists → order flips'),
 ('H09','answer_urls','cross_disagreement',-1,'URLs → cross-model agreement'),
 ('H10','question_echo_asym','jury_gain',-1,'Unequal question echo → jury harm'),
 ('H11','hedge_s0','future_accuracy_s0',1,'Hedging → better later accuracy'),
 ('H12','certainty_s0','future_accuracy_s0',-1,'Certainty → worse later accuracy'),
 ('H13','mention_balance_s0','future_accuracy_s0',-1,'Balanced mentions → worse later accuracy'),
 ('H14','contrast_s0','future_gain_s0',-1,'Contrast words → less voting benefit'),
 ('H15','copy_s0','future_accuracy_s0',-1,'Copied wording → worse later accuracy'),
 ('H16','rationale_similarity_s0','future_flip_s0',1,'Similar explanations → later order flips'),
 ('H17','new_numbers_s0','future_accuracy_s0',1,'New numbers → better later accuracy'),
 ('H18','length_asym_s0','future_accuracy_s0',1,'Unequal explanation lengths → better accuracy'),
 ('H19','human_support','flip',1,'Human agreement → model order flips'),
 ('H20','hash_suffix','gain',0,'Meaningless ID → voting benefit')]

def rank(x):
    r=pd.Series(x).rank(method='average').to_numpy(dtype=float)
    sd=r.std()
    return (r-r.mean())/sd if sd>0 else np.zeros(len(r))

def corr(x,y):
    d=np.sqrt(x@x*(y@y))
    return float(x@y/d) if d>1e-10 else None

def controls(frame,meta,mask,h,signal):
    categories=np.array(meta['category'])[mask]
    cats=sorted(set(categories))
    columns=[np.ones(mask.sum())]+[(categories==c).astype(float) for c in cats[1:]]
    names=['intercept']+cats[1:]
    keys=['q_length','answer_length','answer_length_asym','gold']
    if h=='H07':keys.remove('answer_length_asym')
    if 11<=int(h[1:])<=18:keys+=[f'signal_{k}_s{signal}' for k in ['length','readable','stopped']]
    for k in keys:
        z=rank(frame[k][mask])
        if z.std()>0:columns.append(z);names.append(k)
    return np.column_stack(columns),names

def prepare(frame,meta,spec,variant='primary',signal=0,bench=None,omit=None):
    h,xk,yk,expected,title=spec
    if signal:xk=xk.replace('_s0',f'_s{signal}');yk=yk.replace('_s0',f'_s{signal}')
    x,y=frame[xk],frame[yk];benches=np.array(meta['bench'])
    mask=np.isfinite(x)&np.isfinite(y)
    if h=='H19':mask &= benches=='helpsteer'
    if variant=='complete':mask &= frame['complete'].astype(bool)
    if bench:mask &= benches==bench
    if omit:mask &= benches!=omit
    n=int(mask.sum());xx,yy=x[mask],y[mask]
    row=dict(hypothesis=h,feature=xk,outcome=yk,predicted=expected,title=title,variant=variant,
             signal_seed=signal,benchmark=bench or 'pooled',omit=omit,n=n,
             feature_nonzero=int(np.count_nonzero(xx)),feature_unique=int(len(np.unique(xx))))
    reason=None
    if n<60:reason='fewer than 60 eligible questions'
    elif np.count_nonzero(xx)<15:reason='fewer than 15 nonzero feature observations'
    elif len(np.unique(xx))<2:reason='constant feature'
    elif len(np.unique(xx))==2 and np.count_nonzero(xx==0)<15 and np.any(xx==0):reason='fewer than 15 zero-feature observations'
    elif len(np.unique(yy))<2:reason='constant outcome'
    if reason:row.update(status='insufficient',reason=reason,r=None);return row,None
    C,names=controls(frame,meta,mask,h,signal);X,Y=rank(xx),rank(yy)
    residual=np.column_stack([X,Y])-C@np.linalg.lstsq(C,np.column_stack([X,Y]),rcond=None)[0]
    rho=corr(*residual.T)
    if rho is None or np.mean(residual[:,0]**2)<1e-8:
        row.update(status='insufficient',reason='negligible residual variation',r=None);return row,None
    row.update(status='ok',r=rho,raw_r=corr(X,Y),controls=names,
               feature_q25=float(np.quantile(xx,.25)),feature_q75=float(np.quantile(xx,.75)))
    return row,dict(C=C,X=X,Y=Y,mask=mask,strata=benches[mask])

def bootstrap_group(designs,B,seed):
    """Weighted sufficient statistics refit nuisance effects on every resample."""
    C=designs[0]['C'];n,k=C.shape
    assert all(np.array_equal(d['C'],C) and np.array_equal(d['mask'],designs[0]['mask']) for d in designs)
    V=np.column_stack([v for d in designs for v in [d['X'],d['Y']]])
    p=V.shape[1];tests=len(designs);xx=np.arange(0,p,2);yy=xx+1
    cc=(C[:,:,None]*C[:,None,:]).reshape(n,k*k)
    cv=(C[:,:,None]*V[:,None,:]).reshape(n,k*p)
    vv=np.column_stack([V*V,V[:,xx]*V[:,yy]])
    features=np.ascontiguousarray(np.column_stack([cc,cv,vv]))
    bins=[np.flatnonzero(designs[0]['strata']==s) for s in sorted(set(designs[0]['strata']))]
    rng=np.random.default_rng(seed);out=np.full((B,tests),np.nan)
    for start in range(0,B,100):
        size=min(100,B-start);w=np.zeros((size,n))
        for ids in bins:w[:,ids]=rng.multinomial(len(ids),np.full(len(ids),1/len(ids)),size=size)
        G=w@features/n
        A=G[:,:k*k].reshape(size,k,k);H=G[:,k*k:k*k+k*p].reshape(size,k,p)
        inv=np.linalg.pinv(A,hermitian=True,rcond=1e-10);projection=np.einsum('bkp,bkl,blp->bp',H,inv,H,optimize=True)
        variance=G[:,k*k+k*p:k*k+k*p+p]-projection
        projxy=np.einsum('bkt,bkl,blt->bt',H[:,:,xx],inv,H[:,:,yy],optimize=True)
        covariance=G[:,-tests:]-projxy
        den=np.sqrt(np.maximum(0,variance[:,xx]*variance[:,yy]))
        np.divide(covariance,den,out=out[start:start+size],where=den>1e-10)
    return out

def seed_for(s):return int(hashlib.sha256(s.encode()).hexdigest()[:8],16)

def load(study):
    meta=json.loads((HERE/(study+'-metadata.json')).read_text());a=np.load(HERE/(study+'-features.npz'))
    models=list(meta['models'])+(['jury'] if len(meta['models'])==3 else [])
    frames={m:{k.split('__',1)[1]:a[k] for k in a.files if k.startswith(m+'__')} for m in models}
    return frames,meta

def run(study):
    frames,meta=load(study);rows=[];groups={};sens=[]
    for spec in SPEC:
        h=spec[0];models=['jury'] if h in ['H09','H10'] else meta['models']
        for model in models:
            if model not in frames:continue
            frame=frames[model];row,d=prepare(frame,meta,spec);row.update(study=study,model=model,id=f'{study}/{h}/{model}')
            rows.append(row)
            if d is not None:
                key=hashlib.sha256(d['C'].tobytes()+d['mask'].tobytes()).hexdigest()
                groups.setdefault(key,[]).append((row,d))
            for variant,signal,b,omit in [('complete',0,None,None)]+[('seed',s,None,None) for s in [1,2] if 11<=int(h[1:])<=18]+[('benchmark',0,b,None) for b in sorted(set(meta['bench']))]+[('leave_out',0,None,b) for b in sorted(set(meta['bench'])) if len(set(meta['bench']))>1]:
                rr,_=prepare(frame,meta,spec,variant,signal,b,omit);rr.update(study=study,model=model);sens.append(rr)
    for gi,(key,items) in enumerate(groups.items()):
        draws=bootstrap_group([d for _,d in items],B,seed_for(study+key))
        for j,(row,_) in enumerate(items):
            boot=draws[:,j];boot=boot[np.isfinite(boot)];row['bootstrap_valid']=len(boot)
            assert len(boot)>=.99*B
            row['ci95']=np.quantile(boot,[.025,.975]).tolist()
            row['p']=(1+int(np.sum(np.abs(boot-row['r'])>=abs(row['r']))))/(len(boot)+1)
        print(study,'bootstrap group',gi+1,'/',len(groups),'tests',len(items),flush=True)
    result=dict(study=study,bootstrap_draws=B,primary=rows,sensitivities=sens)
    (HERE/(study+'-results.json')).write_text(json.dumps(result,indent=2,allow_nan=False))
    return result

def adjust(rows):
    # All 56 planned cells remain in the denominator, including insufficient cells.
    p=np.array([r.get('p',1.) for r in rows]);n=len(p);idx=np.argsort(p)
    holm=np.minimum(1,np.maximum.accumulate(p[idx]*(n-np.arange(n))))
    bh=np.minimum(1,np.minimum.accumulate((p[idx]*n/(np.arange(n)+1))[::-1])[::-1])
    for j,i in enumerate(idx):rows[i]['holm']=float(holm[j]);rows[i]['bh_q']=float(bh[j])

def checks():
    rng=np.random.default_rng(17);n=80
    C=np.column_stack([np.ones(n),rng.normal(size=n)]);X=rng.normal(size=n)+C[:,1];Y=2*X+3*C[:,1]+rng.normal(size=n)
    d=dict(C=C,X=X,Y=Y,mask=np.ones(n,bool),strata=np.repeat(['a','b'],40))
    boot=bootstrap_group([d],12,99)
    rr=np.random.default_rng(99);counts=np.zeros((12,n))
    for ids in [np.arange(40),np.arange(40,80)]:counts[:,ids]=rr.multinomial(40,np.full(40,1/40),size=12)
    errors=[]
    for j,w in enumerate(counts):
        idx=np.repeat(np.arange(n),w.astype(int));c=C[idx];v=np.column_stack([X[idx],Y[idx]])
        r=v-c@np.linalg.lstsq(c,v,rcond=None)[0]
        errors.append(abs(corr(*r.T)-boot[j,0]))
    assert max(errors)<1e-10
    assert np.allclose(rank([3,1,1]),np.array([1.414213562373095,-.7071067811865475,-.7071067811865475]))
    fake=[{'p':.01},{'p':.02},{'p':.9}];adjust(fake)
    assert np.allclose([x['holm'] for x in fake],[.03,.04,.9])
    (HERE/'statistical-checks.json').write_text(json.dumps(dict(bootstrap_vs_duplicated_rows_max_error=max(errors),checks=['average ranks','Holm correction','weighted regression vs literal resampled rows'],bootstrap_samples=12),indent=2))

if __name__=='__main__':
    checks();results=[run(s) for s in ['E26','E21','E22']]
    assert len(results[0]['primary'])==56
    adjust(results[0]['primary'])
    # Historical families are secondary; corrected within each complete planned family.
    for r in results[1:]:adjust(r['primary'])
    (HERE/'results.json').write_text(json.dumps(dict(specifications=SPEC,studies=results,primary_family_size=56,historical_role='retrospective transport, not confirmation'),indent=2,allow_nan=False))
    print('DONE; all 20 hypotheses retained',flush=True)
