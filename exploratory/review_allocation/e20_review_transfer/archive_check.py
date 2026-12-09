"""Same-item sensitivity of E19 to re-eliciting its A/B votes with confidence."""
import json,sys
import numpy as np
import pandas as pd
from analyze import boot
from prepare import HERE,EX,DATA,load
sys.path.insert(0,str(EX/'e19_benchmark_scorecard'))
from score import finance

def stats(d):
    return dict(n=len(d),groups=d.group.nunique(),ties=int(d.review.sum()),**d[['scalar','hybrid','direct']].mean().to_dict(),vs_direct=boot(d.hybrid-d.direct,d.group),vs_scalar=boot(d.hybrid-d.scalar,d.group))
def main():
    path=EX/'cross_benchmark/results/confidence/bffpair/judgments.jsonl'
    models=['nemotron3-nano-30b','qwen3.5-4b']
    confidence={m:{} for m in models}
    for line in path.open():
        r=json.loads(line)
        if r['judge'] in models:
            dest=confidence[r['judge']];assert r['item_id'] not in dest;dest[r['item_id']]=r
    gold=pd.read_pickle(DATA/'bffpair_items.pkl').query('order==0').set_index('pair_id').gold
    ids={r['id'] for r in load('pairs.json.gz') if r['bench']=='bff_repeat'}
    out={};rows=[]
    for m in models:
        df=finance(m)
        out[m]={'original':stats(df),'original_subset':stats(df[df.pair_id.isin(ids)])}
        for method in ['new_hard','new_probability']:
            x=df.copy();vals=[];valid_probs=0
            for row in x.itertuples():
                g=int(gold[row.pair_id]);canonical=[];hits=[]
                for rev,orientation in enumerate(['ab','ba']):
                    r=confidence[m][row.pair_id+'|'+orientation]
                    assert int(r['gold'])==g^rev
                    v=r['verdict'];p=r.get('p_verdict')
                    hits.append(float(v in [0,1] and v==(g^rev)))
                    if v in [0,1] and p is not None and np.isfinite(p):
                        valid_probs+=1
                        p=float(p);assert 0<=p<=1
                    elif v in [0,1]:p=1.
                    else:p=.5
                    canonical.append(p if v==(1^rev) else 1-p)
                margin=sum(canonical)-1
                vals.append(sum(hits)/2 if method=='new_hard' else (.5 if abs(margin)<1e-12 else float((margin>0)==g)))
            x['direct']=vals;x['hybrid']=np.where(x.review,x.direct,x.scalar)
            out[m][method]=dict(**stats(x),valid_probability_votes=valid_probs)
            rows.extend(dict(model=m,variant=method,**r) for r in x.to_dict('records'))
    out_file=HERE/'archive-check.json'
    out_file.write_text(json.dumps(out,indent=2));pd.DataFrame(rows).to_csv(HERE/'archive-pairs.csv',index=False)
    print(out_file)
if __name__=='__main__':main()
