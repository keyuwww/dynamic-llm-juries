"""Post-primary lexical overlap audit, without changing splits or scores."""
import json,sys,re,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
from eligibility import canon
f=json.loads((H/'primary/freeze.json').read_text())
out=[]
def mask_numbers(s):
    return re.sub(r'(?<![a-z])[-+]?\d[\d,.]*(?:%|\b)', '<NUMBER>', canon(s))
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
for bench in ['bffpair','alpacafarm']:
    keys=set()
    for p in (H/'distillation').glob('*.jsonl'):
        if p.name in ['validation_predictions.jsonl','training_ledger.jsonl']:continue
        for line in p.open():
            r=json.loads(line)
            if 'messages' in r and r.get('bench')==bench and r.get('item_key'):keys.add(r['item_key'])
    source=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data'/f'{bench}_items.pkl')
    train=sorted({canon(q) for q in source[source.key.isin(keys)].question})
    test=sorted({canon(x['question']) for x in f['items'] if x['bench']==bench})
    assert not set(train)&set(test)
    modes=[]
    for name,transform in [('literal',canon),('numbers_masked',mask_numbers),('alphabetic_words',canon)]:
        transformed=[transform(s) for s in train+test]
        if name=='alphabetic_words':
            vec=TfidfVectorizer(analyzer='word',ngram_range=(1,2),token_pattern=r'\b[a-zA-Z][a-zA-Z_]+\b',stop_words='english',lowercase=True,norm='l2')
            description='Alphabetic-word1–2gram TF–IDF cosine; English stopwords and table punctuation excluded'
        else:
            vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),lowercase=False,norm='l2')
            description='Joint-corpus character-word-boundary3–5gram TF–IDF cosine'
        matrix=vec.fit_transform(transformed)
        sim=(matrix[len(train):]@matrix[:len(train)].T).toarray()
        index=sim.argmax(axis=1);best=sim[np.arange(len(test)),index]
        exact=[dict(test_sha256=digest(q),train_sha256=digest(train[j]),test_question=q,train_question=train[j]) for q,j in zip(test,index) if transform(q)==transform(train[j])]
        top=sorted(range(len(test)),key=lambda i:-best[i])[:8]
        modes.append(dict(mode=name,similarity=description,maximum=float(best.max()),median_nearest=float(np.median(best)),nearest_above_point8=int((best>=.8).sum()),nearest_above_point9=int((best>=.9).sum()),transformed_exact_matches=exact,top_pairs=[dict(cosine=float(best[i]),test_sha256=digest(test[i]),train_sha256=digest(train[index[i]]),test_question=test[i],train_question=train[index[i]]) for i in top]))
    out.append(dict(bench=bench,unique_training_questions=len(train),unique_primary_questions=len(test),canonical_exact_overlap=0,modes=modes))
result=dict(status='Post-primary lexical diagnostic only; original splits, models and metrics unchanged',new_api_calls=0,new_api_cost=0,benchmarks=out,limitations=['Similarity cutoffs are descriptive screening thresholds, not calibrated duplicate or leakage classifications','Joint text vocabulary fitting is used only for this offline audit, not a deployed predictor','Does not audit answer-text overlap, paraphrase semantics, historical aggregate exposure or pretraining contamination','No primary item is excluded and no model is reselected from these diagnostics'])
(H/'primary/near_duplicate_audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps([{k:r[k] for k in ['bench','unique_training_questions','unique_primary_questions','canonical_exact_overlap']}|{'modes':[{k:z[k] for k in ['mode','maximum','median_nearest','nearest_above_point8','nearest_above_point9']}|{'transformed_exact_matches':len(z['transformed_exact_matches'])} for z in r['modes']]} for r in out],indent=2))
