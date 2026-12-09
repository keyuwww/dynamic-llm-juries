"""Use a fixed hash order to illustrate both help and harm on the studied public items."""
import json
import pandas as pd
from analyze import HERE,read,load_model,selected
from policy import key,parse
def main():
    pairs={r['id']:r for r in read('pairs.json.gz')};df=pd.read_csv(HERE/'decisions.csv.gz').query('rot==0')
    rows=[]
    for m in ['qwen','llama']:
        cache=load_model(m,pairs.values())
        for b,g in df[df.model==m].groupby('bench'):
            mask,_=selected(g,.25);sub=g[mask.astype(bool)].sort_values('tie')
            for sign in (1,-1):
                hits=sub[(sub.repeat-sub.base)*sign>0]
                if not len(hits):continue
                row=hits.iloc[0];r=pairs[row.id];gld='A' if r['gold'] else 'B'
                def names(seed):
                    votes=[parse(cache[h,seed]['text']) for h in r['hashes'][2:]]
                    return ['unparsed' if v is None else ('A' if v^i else 'B') for i,v in enumerate(votes)]
                rows.append(dict(model=m,bench=b,category=r['category'],source_id=r['id'],gold=gld,initial=names(2101),review=names(2102),
                                 before=float(row['base']),after=float(row['repeat']),change='helped' if sign==1 else 'hurt'))
    (HERE/'examples.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
