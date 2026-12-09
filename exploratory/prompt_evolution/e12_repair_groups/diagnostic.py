"""Leave one probe out and predict its repair outcome on unseen conversations."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import torch

D=Path(__file__).resolve().parent/'results'
def load(p):return json.loads(p.read_text())
def neighborhood(s,y):
    cutoff=sorted(s,reverse=True)[2]
    above=(s>cutoff); ties=np.isclose(s,cutoff,atol=0,rtol=0)
    return float((y[above].sum()+(3-above.sum())*y[ties].mean())/3)
def run():
    assert neighborhood(np.array([1.,1.,1.,1.]),np.array([1,0,1,0]))==.5
    m=load(D/'manifest.json');torch.set_num_threads(2)
    model=SentenceTransformer(str(Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41'),device='cpu',local_files_only=True)
    vals={}
    for task in m['data']:
        evidence={}; covered=set()
        for fold in range(3):
            f=load(D/f'{task}-{fold}'/'freeze.json')
            for d,x in f['incidents'].items():
                assert d not in evidence or x==evidence[d]
                evidence[d]=x
            covered.update(m['plans'][f'{task}-{fold}']['train'])
        ids=sorted(evidence);texts=[evidence[d]['diagnosis'] for d in ids]
        vec=dict(zip(ids,model.encode(texts,normalize_embeddings=True,show_progress_bar=False)))
        groups=defaultdict(list)
        for fold in range(3):
            split=m['plans'][f'{task}-{fold}'];train=sorted(set(split['train'])&set(ids))
            assert not set(train)&set(split['test'])
            matrix=np.array([evidence[d]['profile']+[evidence[d]['unseen_probe']] for d in train],dtype=bool)
            for d in split['test']:
                if d not in evidence:continue
                target=np.array(evidence[d]['profile']+[evidence[d]['unseen_probe']]); scores=[]
                for hide in range(5):
                    mask=np.arange(5)!=hide; a=target[mask]; b=matrix[:,mask]; y=matrix[:,hide]
                    union=(b|a).sum(1); jac=(b&a).sum(1)/np.maximum(union,1)
                    count=-abs(b.sum(1)-a.sum())
                    cosine=np.array([vec[d]@vec[k] for k in train])
                    pred=[neighborhood(v,y) for v in (jac,count,cosine)]+[float(y.mean())]
                    scores.append([(x-float(target[hide]))**2 for x in pred])
                groups[fold].append(dict(doc=d,brier=np.mean(scores,axis=0).tolist()))
        arr=[np.array([r['brier'] for r in rows]) for rows in groups.values()]
        obs=np.concatenate(arr);rng=np.random.default_rng(124)
        draws=sum(v[rng.integers(len(v),size=(5000,len(v)))].sum(1) for v in arr)/len(obs)
        vals[task]=dict(order=['behavior','repair_count','semantic','prevalence'],brier=obs.mean(0).tolist(),
                        ci_behavior_minus_others=np.quantile(draws[:,[0]]-draws[:,1:],[.025,.975],axis=0).T.tolist(),
                        all_contexts=len(m['data'][task]),covered=len(covered),eligible=len(obs),folds=groups)
    (D/'diagnostic.json').write_text(json.dumps(vals))
if __name__=='__main__':run()
