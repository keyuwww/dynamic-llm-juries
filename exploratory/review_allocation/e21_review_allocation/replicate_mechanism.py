"""Replay the frozen independent-draw contrast for the third judge; verify the first two."""
import json
import pandas as pd
from analyze import HERE, SEEDS, boot, load_model, read, score_votes, selected
from policy import canonical, key, parse, state

def main():
    pairs=read('pairs.json.gz');result=json.loads((HERE/'mechanism.json').read_text())
    for m in ['qwen','llama','nano']:
        cache=load_model(m,pairs);rows=[]
        for item in pairs:
            rounds=[[parse(cache[h,s]['text']) for h in item['hashes'][2:]] for s in SEEDS]
            def credit(v):return score_votes(v,item['gold'])
            for i in range(3):
                a,b,c=[canonical(rounds[(i+j)%3]) for j in range(3)]
                reuse=credit(a+c)-credit(a);fresh=credit(b+c)-credit(b)
                rows.append(dict(id=item['id'],bench=item['bench'],rot=i,tie=key(item['id']),state=state(rounds[i]),
                    reuse=reuse,independent=fresh,difference=reuse-fresh,replace=credit(c)-credit(a)))
        for bench,frame in pd.DataFrame(rows).groupby('bench'):
            blocks=[]
            for _,g in frame.groupby('rot'):
                mask,_=selected(g,.25)
                cols=['reuse','independent','difference','replace']
                block=g[cols].multiply(mask-mask.mean(),axis=0).assign(id=g.id)
                blocks.append(block)
            av=pd.concat(blocks).groupby('id').mean()
            estimates={c:boot(av[c]) for c in cols}
            if m=='nano':result[m+'/'+bench]=dict(average=estimates)
            else:
                for c in cols:
                    assert abs(estimates[c]['mean']-result[m+'/'+bench]['average'][c]['mean'])<1e-12
    (HERE/'mechanism.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
