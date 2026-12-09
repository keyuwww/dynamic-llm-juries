"""Offline E3 weakness discovery. Outputs are descriptive, cross-fitted diagnostics."""
from pathlib import Path
import hashlib
import json
import os
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import normalize
from sentence_transformers import SentenceTransformer
import torch

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'experiments/judge_evolution_published/results/train_fit_rewardbench_v2'
OUT = RUN / 'cluster_comparison'
REV = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'

def stable_key(key):
    return hashlib.sha256(('e3-tie-42/'+key).encode()).digest()

def run():
    OUT.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    model = SentenceTransformer(str(Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots'/REV),device='cpu',local_files_only=True)
    def encode(texts):
        return model.encode(list(texts),normalize_embeddings=True,show_progress_bar=False)
    frame = pd.read_csv(RUN/'category_breakdown/heldout_items.csv')
    assert len(frame)==1222 and frame.item.is_unique and frame.groupby('component').fold.nunique().max()==1
    assert frame.groupby('qid').gold.agg(list).apply(lambda v:sorted(v)==[0,1]).all()
    manifest=json.loads((RUN/'manifest.json').read_text())
    answers={x['key']:x['conv'][1]['content'] for x in manifest['items']}
    assignments=[]; folds=[]
    for domain,label in [('math','subject'),('code','bug_type')]:
        d=frame[frame.category==domain].sort_values(['qid','item']).reset_index(drop=True)
        assert d[label].notna().all()
        questions=d.drop_duplicates('qid')
        texts=questions.question.tolist()
        features=encode(texts)
        question_features=dict(zip(questions.qid,features))
        x=np.stack([question_features[q] for q in d.qid])
        methods=[('Source labels',None),('Question embeddings',x)]
        if domain=='code':
            code=encode([answers[k] for k in d.item])
            methods.append(('Question + code',normalize(x+code)))
        for method,features in methods:
            for f in range(5):
                train=d[d.fold!=f].copy(); test=d[d.fold==f].copy()
                if features is None:
                    train['group']=train[label];test['group']=test[label]
                else:
                    # One vector per question for question-only clustering.
                    fit=train.drop_duplicates('qid') if method=='Question embeddings' else train
                    km=KMeans(n_clusters=d[label].nunique(),n_init=20,random_state=42).fit(features[fit.index])
                    train['group']=km.predict(features[train.index]);test['group']=km.predict(features[test.index])
                tr_accuracy=train.groupby('group').original.mean()
                weakest=tr_accuracy.idxmin()
                test['weak']=test.group==weakest
                # Rank by training weakness. Break group ties with a fixed label-blind hash.
                keys=test.qid if method!='Question + code' else test.item
                ranked=sorted(test.index,key=lambda i:(tr_accuracy[test.at[i,'group']],stable_key(keys.at[i])))
                if method!='Question + code':
                    selected=list(dict.fromkeys(test.loc[ranked,'qid']))[:round(test.qid.nunique()/5)]
                    test['top20']=test.qid.isin(selected)
                else:
                    test['top20']=test.index.isin(ranked[:2*round(test.qid.nunique()/5)])
                ari_set=test.drop_duplicates('qid') if method!='Question + code' else test[test.gold==0]
                ari=adjusted_rand_score(ari_set[label],ari_set.group) if features is not None else None
                test['domain']=domain;test['method']=method
                assignments.append(test[['item','qid','component','fold','domain','method','group','weak','top20','original',label]].rename(columns={label:'source_label'}))
                for flag in ['weak','top20']:
                    target=test[test[flag]]
                    rest=test[~test[flag]]
                    folds.append(dict(domain=domain,method=method,fold=f,rule=flag,selected=len(target),
                                      heldout=len(test),errors=int((1-target.original).sum()),total_errors=int((1-test.original).sum()),
                                      expected=len(target)*(1-test.original).mean(),
                                      worse=float(target.original.mean()<rest.original.mean()) if len(target) and len(rest) else np.nan,
                                      ari=ari,weakest=str(weakest),train_weak_n=int((train.group==weakest).sum())))
    a=pd.concat(assignments);a.to_csv(OUT/'assignments.csv',index=False)
    fs=pd.DataFrame(folds);fs.to_csv(OUT/'folds.csv',index=False)
    summary=[]
    for (domain,method,rule),v in fs.groupby(['domain','method','rule'],sort=False):
        total=v.total_errors.sum(); hits=v.errors.sum()
        summary.append(dict(domain=domain,method=method,rule=rule,selected=int(v.selected.sum()),answers=int(v.heldout.sum()),
                            captured=int(hits),errors=int(total),expected=float(v.expected.sum()),lift=float(hits/v.expected.sum()),
                            weaker_folds=int(v.worse.sum()),nonempty_folds=int(v.worse.count()),mean_ari=None if method=='Source labels' else float(v.ari.mean())))
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(pd.DataFrame(summary).round(3).to_string(index=False))

if __name__=='__main__':
    run()
