"""Held-out category transfer and paired uncertainty for the WebNLG experiment."""
from collections import defaultdict,Counter
import numpy as np,json
from report import D,load,fmt,effect,table,REPORT,rho,pairs,compare
from ties import ranked,PAIRS
def main():
    root=D/'external'
    if (root/'skipped.json').exists():return
    m=load(root/'manifest.json');baseline=load(root/'baseline.json')['scores'];loc=root/'webnlg'
    metrics=defaultdict(list);cc=defaultdict(lambda:defaultdict(list));counts=Counter();choices=[]
    for slug,sp in m['plans'].items():
        f=load(loc/(slug+'-freeze.json'));t=load(loc/(slug+'-test.json'))
        choices.append(f['selected']);vs=defaultdict(list)
        for d in sp['test']:
            doc=m['data'][d];p=baseline[d];y=doc['gold'];cat=doc['category']
            estimates=dict(original=p,fixed=ranked(p,t['standard'][d],True),evolved=ranked(p,t['selected'][d],True),full=ranked(p,t['standard'][d],False),oracle=[x+.02*v for x,v in zip(p,y)])
            for key,s in estimates.items():
                val=rho(y,s);vs[key].append(val);cc[cat][key].append(val)
            orig=pairs(y,p);new=pairs(y,estimates['evolved'])
            counts.update(fixed=int((~orig&new).sum()),broken=int((orig&~new).sum()),sources=1,ties=len(t['selected'][d]))
        for k,v in vs.items():metrics[k].append(v)
    assert counts['sources']==len(m['data']) and not counts['broken']
    bycat={c:{k:float(np.mean(v)) for k,v in a.items()} for c,a in cc.items()}
    contrasts={}
    for a,b in [('evolved','fixed'),('fixed','original'),('evolved','original'),('full','evolved')]:
        catdiff=[r[a]-r[b] for r in bycat.values()]
        rng=np.random.default_rng(1512);ci=np.quantile(rng.choice(catdiff,(5000,len(catdiff))).mean(1),[.025,.975]).tolist()
        contrasts[a+' vs '+b]=dict(source=compare(metrics[a],metrics[b]),macro=dict(delta=float(np.mean(catdiff)),ci=ci))
    means={k:float(np.concatenate(v).mean()) for k,v in metrics.items()}
    data=dict(means=means,contrasts=contrasts,categories=bycat,counts=counts,choices=choices)
    (root/'analysis.json').write_text(json.dumps(data,indent=2))
    h='<h2>E15.2 · Does the edit transfer to new categories?</h2><p>WebNLG provides facts and generated descriptions with human semantic-fidelity scores. All 223 inputs appear once in test across three folds. Each test fold has five categories unseen in both training and validation. Human scores run from 1–3; the model judges on 1–5. Evaluation uses their within-input rankings.</p>'
    h+=table(['Original','Fixed tie-break','Evolved tie-break','Full pairwise','Human tie-break reference'],[[fmt(means[k]) for k in ('original','fixed','evolved','full','oracle')]])
    h+=table(['Comparison','Across 223 sources [95% interval]','Average across 15 categories [95% interval]'],[[key,effect(v['source']),effect(v['macro'])] for key,v in contrasts.items()])
    h+='<details><summary>Performance in each unseen category</summary>'+table(['Category','Original','Fixed','Evolved','Full pairwise'],[[cat]+[fmt(row[k]) for k in ('original','fixed','evolved','full')] for cat,row in sorted(bycat.items())])+'</details><p class="small"><a href="../experiments/e12_repair_groups/TRANSFER.md">Transfer protocol</a> · <a href="https://gitlab.com/webnlg/webnlg-human-evaluation/-/blob/69bd106f34492ce2f33e36298ae8aeccf972e634/README.md">Official WebNLG human evaluation</a></p>'
    text=REPORT.read_text();assert '<h2>E15.2' not in text
    REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
