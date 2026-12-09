import json,gzip,sqlite3,csv,collections
import numpy as np
from pathlib import Path
from policy import outcomes,state,parse,test,STATES
HERE=Path(__file__).resolve().parent
def fit():
    test();old=HERE.parent/'e20_review_transfer'
    pairs={x['id']:x for x in json.loads(gzip.decompress((old/'pairs.json.gz').read_bytes()))}
    db=sqlite3.connect(f"file:{old/'hosted.sqlite'}?mode=ro",uri=True)
    rep={(m.split('/')[0],h):parse(json.loads(s)['outputs'][0]['text']) for m,h,s in db.execute("select model,h,response from jobs where state='done' and model like '%/revote'")}
    data=[]
    for r in csv.DictReader((old/'pair-results.csv').open()):
        m,b,id=r['model'],r['bench'],r['id'];h=pairs[id]['hashes']
        if r['mode']!='fresh' or (m,h[2]) not in rep or b=='bff_repeat':continue
        def get(k):return int(float(r[k])) if r[k]!='' else None
        first=[get('ab'),get('ba')]; second=[rep[m,t] for t in h[2:]]
        base,repeat,switch,scalar=outcomes(first,second,[get('sa'),get('sb')],int(r['gold']))
        data.append(dict(model=m,bench=b,id=id,state=state(first),base=base,repeat=repeat,switch=switch))
    summary={};rule={}
    for s in STATES:
        rows=[r for r in data if r['state']==s];n=len(rows)
        summary[s]={'n':n}
        for a in ('repeat','switch'):
            d=np.array([r[a]-r['base'] for r in rows]);summary[s][a]=dict(mean=d.mean(),gain=np.maximum(0,d).mean(),loss=np.maximum(0,-d).mean())
        rule[s]='switch' if n>=40 and summary[s]['switch']['mean']-summary[s]['repeat']['mean']>.02 else 'repeat'
    (HERE/'dev-summary.json').write_text(json.dumps(summary,indent=2))
    p=HERE/'frozen-rule.json'
    if p.exists():assert json.loads(p.read_text())==rule
    else:p.write_text(json.dumps(rule,indent=2))
    with (HERE/'dev-pairs.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    print(rule,summary)
if __name__=='__main__':fit()
