"""Freeze a small gain predictor on E20, independent of all E21 gold labels."""
import collections,csv,gzip,hashlib,json,re,sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from policy import key,group_order,STATES
HERE=Path(__file__).resolve().parent
COLS=['split_first','split_second','missing','input_length','mean_output_length','output_length_gap','lexical_overlap']
def feat(rows,s):
    tokens=[set(re.findall(r'[a-z]{3,}',r['text'].lower())) for r in rows]
    a,b=[r['n_out'] for r in rows]
    return [int(s==v) for v in STATES[:3]]+[np.log1p(sum(r['n_in'] for r in rows)/2),np.log1p((a+b)/2),
        abs(np.log1p(a)-np.log1p(b)),len(tokens[0]&tokens[1])/max(1,len(tokens[0]|tokens[1]))]
def fit(df):
    x=df[COLS].to_numpy();y=(df.repeat-df.base).to_numpy()
    mu=x.mean(axis=0);sd=np.maximum(x.std(axis=0),1e-6);z=(x-mu)/sd
    coef=np.linalg.solve(z.T@z+100*np.eye(len(COLS)),z.T@(y-y.mean()))
    return dict(features=COLS,center=mu.tolist(),scale=sd.tolist(),weight=coef.tolist(),intercept=y.mean())
def score(fit,x):return fit['intercept']+((np.asarray(x)-fit['center'])/fit['scale'])@fit['weight']
def main():
    old=HERE.parent/'e20_review_transfer';df=pd.read_csv(HERE/'dev-pairs.csv')
    pairs={r['id']:r for r in json.loads(gzip.decompress((old/'pairs.json.gz').read_bytes()))}
    cache={}
    db=sqlite3.connect(f"file:{old/'hosted.sqlite'}?mode=ro",uri=True)
    for m,h,v in db.execute("select model,h,response from jobs where state='done' and model not like '%/revote'"):
        v=json.loads(v);cache[m.split('/')[0],h]=dict(text=v['outputs'][0]['text'],n_in=v['n_in'],n_out=v['n_out'])
    df[COLS]=[feat([cache[r.model,h] for h in pairs[r.id]['hashes'][2:]],r.state) for r in df.itertuples()]
    frozen=fit(df);p=HERE/'frozen-predictor.json'
    if p.exists():assert json.loads(p.read_text())==frozen
    else:p.write_text(json.dumps(frozen,indent=2))
    rows=[]
    for b in df.bench.unique():
        model_fit=fit(df[df.bench!=b])
        for m,g in df[df.bench==b].groupby('model'):
            n=len(g);k=n//4;d=(g.repeat-g.base).to_numpy()
            pred=score(model_fit,g[COLS].to_numpy());tie=g.id.map(key)
            def mask(priority):
                order=sorted(range(n),key=lambda i:(priority[i],tie.iloc[i]))
                z=np.zeros(n);z[order[:k]]=1;return z
            rule=mask(g.state.map(group_order).to_numpy());learned=mask(-pred)
            advantage=(rule-k/n)*d
            rows.append(dict(model=m,held_out=b,n=n,vs_random=advantage.mean(),
                predictor_vs_rule=((learned-rule)*d).mean(),estimated_n_for_2pp=int(np.ceil((2.8*advantage.std(ddof=1)/.02)**2))))
    pd.DataFrame(rows).to_csv(HERE/'development-cv.csv',index=False);print(rows)
if __name__=='__main__':main()
