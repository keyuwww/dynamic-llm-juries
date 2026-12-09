"""Pair model contrasts on the same questions; never infer heterogeneity from separate p-values."""
import json
import pandas as pd
from analyze import HERE,selected,boot
def main():
    df=pd.read_csv(HERE/'control-pairs.csv.gz')
    out={}
    for b,g in df.groupby('bench'):
        arms={}
        for m,sub in g.groupby('model'):
            sub=sub.sort_values('id');mask,_=selected(sub,.25)
            effects=pd.DataFrame({'id':sub.id,'target_over_random':(mask-mask.mean())*(sub.repeat-sub.base),
                'cross_over_self':mask*(sub.cross-sub.repeat)})
            if 'header' in sub:effects['headers_over_self']=mask*(sub.header-sub.repeat)
            arms[m]=effects.set_index('id')
        a,before=arms['qwen'],arms['llama'];assert a.index.equals(before.index)
        out[b]={k:boot(a[k]-before[k]) for k in a}
    (HERE/'interactions.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
