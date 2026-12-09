import json
import numpy as np
import pandas as pd
from analyze import HERE,read,load_model,boot,score_votes,selected,SEEDS
from policy import canonical,parse,state,key
def main():
    pairs=read('pairs.json.gz');out={};all_rows=[]
    for m in ('qwen','llama'):
        cache=load_model(m,pairs)
        for r in pairs:
            votes=[[parse(cache[h,s]['text']) for h in r['hashes'][2:]] for s in SEEDS]
            for i in range(3):
                a,b,c=[canonical(votes[(i+j)%3]) for j in range(3)]
                value=lambda v:score_votes(v,r['gold'])
                all_rows.append(dict(model=m,bench=r['bench'],id=r['id'],rot=i,tie=key(r['id']),state=state(votes[i]),
                    st_next=state(votes[(i+1)%3]),valid=all(None not in v for v in votes),
                    A=value(a),B=value(b),C=value(c),AC=value(a+c),BC=value(b+c),
                    cap_initial=value(a)==0 and len(a)==2 and len(set(a))==1))
    df=pd.DataFrame(all_rows)
    for (m,b),g in df.groupby(['model','bench']):
        rotations=[];blocks=[]
        for i,h in g.groupby('rot'):
            mask,_=selected(h,.25);f=mask.mean();a=h.A.to_numpy();c=h.C.to_numpy();ac=h.AC.to_numpy()
            same=(mask-f)*(ac-a);indep=(mask-f)*(h.BC-h.B);replacement=(mask-f)*(c-a)
            chosen=mask.astype(bool);initial_wrong=h.cap_initial & chosen
            updated=np.where(chosen,ac,a)
            rotations.append(dict(reuse=boot(same),independent=boot(indep),difference=boot(same-indep),
                replace=boot(replacement),pre_coverage=float(np.mean(a!=.5)),post_coverage=float(np.mean(updated!=.5)),
                wrong_unanimous=int(h.cap_initial.sum()),wrong_selected=int(initial_wrong.sum()),
                own_second_fully_repairs=int((initial_wrong & (h.C==1)).sum()),
                split_persists=float(h[h.state.str.startswith('split')].st_next.str.startswith('split').mean())))
            blocks.append(pd.DataFrame(dict(id=h.id,reuse=same,independent=indep,difference=same-indep,replace=replacement)))
        avg=pd.concat(blocks).groupby('id').mean()
        out[m+'/'+b]=dict(rotations=rotations,average={k:boot(avg[k]) for k in avg})
    (HERE/'mechanism.json').write_text(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__':main()
