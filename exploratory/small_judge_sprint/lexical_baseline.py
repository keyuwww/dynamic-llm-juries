"""Zero-LLM-call paired lexical/style baseline; no locked-test scoring."""
import sys,json,re
from pathlib import Path
import numpy as np
from scipy.sparse import hstack,csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import joblib
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
OUT=H/'calibration';OUT.mkdir(exist_ok=True)
def read(p):return [json.loads(x) for x in p.open()]
m=json.loads((H/'manifest.json').read_text());training=read(H/'distillation/labels_expanded.jsonl');trainkeys={x['item_key'] for x in training};lookup={b:[x for x in e.load_data(b) if x['key'] in trainkeys] for b in ['bffpair','alpacafarm']}
def style(text,q):
 words=re.findall(r'\w+',text.lower());qw=set(re.findall(r'\w+',q.lower()));w=set(words);return np.array([np.log1p(len(text)),np.log1p(len(words)),len(w&qw)/max(len(qw),1),len(re.findall(r'\d+',text))/max(len(words),1),len(re.findall(r'\b(not|incorrect|cannot|however|but)\b',text.lower()))/max(len(words),1),len(re.findall(r'\b(may|might|possibly|uncertain|assum)\w*',text.lower()))/max(len(words),1),text.count('\n')/max(len(words),1),text.count('*')/max(len(words),1)])
def stylerows(xs):return csr_matrix(np.stack([style(x['a'],x['question'])-style(x['b'],x['question']) for x in xs]))
allrows=[]
for b in lookup:
 train=lookup[b];val=m['parts'][b+'/val'];assert not {x['group'] for x in train}&{x['group'] for x in val};vec=TfidfVectorizer(max_features=6000,min_df=2,ngram_range=(1,2),sublinear_tf=True);vec.fit([x[k] for x in train for k in ['a','b']])
 def feature(xs,lex):
  s=stylerows(xs)
  return hstack([vec.transform([x['a'] for x in xs])-vec.transform([x['b'] for x in xs]),s]).tocsr() if lex else s
 for name,lex in [('style_only',False),('lexical_plus_style',True)]:
  # Fixed regularization; no validation hyperparameter sweep. No intercept preserves swap equivariance.
  clf=LogisticRegression(C=1,fit_intercept=False,max_iter=2000,random_state=42);clf.fit(feature(train,lex),[x['gold'] for x in train]);probs=clf.predict_proba(feature(val,lex))[:,1]
  for x,p in zip(val,probs):allrows.append(dict(bench=b,model=name,mode='offline',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=int(p>.5),correct=int(p>.5)==x['gold'],probability_A=p,cost=0,valid=True))
  joblib.dump(dict(model=clf,vectorizer=vec,uses_lexical=lex,training_keys=sorted(x['key'] for x in train)),OUT/(b+'_'+name+'.joblib'))
(OUT/'lexical_validation_predictions.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in allrows));print(json.dumps([{b:{name:np.mean([r['correct'] for r in allrows if r['bench']==b and r['model']==name]) for name in ['style_only','lexical_plus_style']}} for b in lookup],indent=2))
