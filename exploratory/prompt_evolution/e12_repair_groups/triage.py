"""Exact comparison of which two of six pairwise reviews to purchase."""
from collections import defaultdict,Counter
from itertools import combinations
import json,random
import numpy as np
from report import D,REPORT,load,rho,pairs,compare,effect,fmt,table
from ties import prepare,PAIRS,e

def vote(scores,i,j):return .5+.5*np.sign(scores[i]-scores[j])
def state(a,b):
    if a==.5:return 'still tied' if b==.5 else 'resolved tie'
    if b==.5:return 'new tie'
    return 'strict reversal' if a!=b else 'stable strict'
def rank(original,model,indices):
    vals=original.copy();vals[list(indices)]=model[list(indices)]
    points=np.zeros(4)
    for (i,j),val in zip(PAIRS,vals):points[i]+=val;points[j]+=1-val
    return points
def main():
    allresults={};costcases=[]
    for rec in load(D/'ties/completion.json')['decisions']:
        if not rec['admitted']:continue
        task=rec['task'];dialogs=task in ('tc','pc')
        docs,base,plans=prepare(task)
        source=D if dialogs else e.HERE.parent/'e10_rubric_search/results'
        generic={};loc=D/'ties'/task
        for slug in plans:
            new=load(loc/(slug+'-test.json'))['standard'];assert not set(new)&set(generic);generic.update(new)
        stored=defaultdict(list);counts=defaultdict(Counter);fits=[]
        for slug,sp in plans.items():
            if dialogs:
                f=load(source/slug/'freeze.json')['arms']['behavior']
                dev=f['dev'][2]['scores'];test=load(source/slug/'test.json')[f['path'][2]]['scores']
            else:
                f=load(source/slug/'freeze.json')
                ds=load(source/slug/'guided.json')[f['best']['guided']]['pred']
                ts=load(source/slug/'test.json')['guided']['pred']
                dev={d:ds[4*i:4*i+4] for i,d in enumerate(sp['dev'])};test={d:ts[4*i:4*i+4] for i,d in enumerate(sp['test'])}
            assert not set(dev)&set(test)
            gains=defaultdict(list)
            for d,child in dev.items():
                for i,j in PAIRS:
                    y=vote(docs[d]['gold'],i,j)
                    if y==.5:continue
                    a=vote(base[d],i,j);b=vote(child,i,j);p=generic[d][f'{i}-{j}']['win']
                    gains[state(a,b)].append(float((2*y-1)*(p-a)))
            overall=np.mean([x for vs in gains.values() for x in vs])
            benefit={k:(sum(v)+4*overall)/(len(v)+4) for k,v in gains.items()}
            fits.append(dict(slug=slug,benefit=benefit,overall=overall,examples={k:len(v) for k,v in gains.items()}))
            fold=defaultdict(list)
            for d,child in test.items():
                y=docs[d]['gold'];a=np.array([vote(base[d],i,j) for i,j in PAIRS])
                b=[vote(child,i,j) for i,j in PAIRS]
                model=np.array([generic[d][f'{i}-{j}']['win'] for i,j in PAIRS]);baseline=pairs(y,base[d])
                order=list(range(6));random.Random(f'{slug}/{d}/15').shuffle(order)
                margin=[abs(base[d][i]-base[d][j]) for i,j in PAIRS]
                small=sorted(order,key=lambda z:margin[z])
                history=sorted(order,key=lambda z:(-benefit.get(state(a[z],b[z]),overall),margin[z]))
                subsets={idx:rank(a,model,idx) for k in range(7) for idx in combinations(range(6),k)}
                scores={idx:rho(y,p) for idx,p in subsets.items()}
                assert abs(scores[()]-rho(y,base[d]))<1e-10
                for k in range(7):
                    fold['random',k].append(float(np.mean([v for idx,v in scores.items() if len(idx)==k])))
                    for name,ordering in [('margin',small),('history',history)]:
                        idx=tuple(sorted(ordering[:k]));fold[name,k].append(scores[idx])
                        if k==2:
                            new=pairs(y,subsets[idx])
                            counts[name].update(repaired=int((new&~baseline).sum()),broke=int((~new&baseline).sum()))
            for key,v in fold.items():stored[key].append(v)
        means={k:[float(np.concatenate(stored[k,n]).mean()) for n in range(7)] for k in ('margin','history','random')}
        assert all(abs(means[k][6]-means['random'][6])<1e-10 for k in means)
        effects={key:compare(stored[a,i],stored[b,j]) for key,a,i,b,j in [
            ('history vs margin','history',2,'margin',2),('margin vs random','margin',2,'random',2),('equal cost','history',2,'margin',4),('history vs full','history',2,'margin',6),('margin2 vs full','margin',2,'margin',6)]}
        allresults[task]=dict(means=means,effects=effects,counts=counts,development_fits=fits)
    (D/'ties/triage.json').write_text(json.dumps(allresults,indent=2))
    h='<h2>E15.1 · Which two comparisons deserve a second look?</h2><p>Four replies form six pairs. Review two and keep the original verdicts for the other four. Compare the closest original scores, a priority learned from how the rubric changed earlier judgments, and the exact average of all 15 random choices.</p>'
    h+=table(['Corpus','Random 2','Closest 2','Edit history 2','History − closest [95% interval]','History 2 − closest 4 at equal total cost'],[[k,*[fmt(v['means'][s][2]) for s in ('random','margin','history')],effect(v['effects']['history vs margin']),effect(v['effects']['equal cost'])] for k,v in allresults.items()])
    h+='<div class="row">'
    colors={'margin':'#16766b','history':'#923b19','random':'#8052a1'}
    for task,r in allresults.items():
        values=list(r['means'].values());low=float(np.min(values))-.012;high=float(np.max(values))+.012
        def y(v):return 116-85*(v-low)/(high-low)
        h+=f'<section><b>{task}</b><svg viewBox="0 0 315 154" role="img" aria-label="Rank agreement against number of reviewed pairs">'
        for tick in [low,high]:
            h+=f'<text x="0" y="{y(tick)+4:.0f}">{tick:.2f}</text><path d="M38 {y(tick):.1f}h243" stroke="#d7dfdf"/>'
        for picker,color in colors.items():
            points=' '.join(f'{40+i*40},{y(v):.1f}' for i,v in enumerate(r['means'][picker]))
            h+=f'<polyline points="{points}" stroke="{color}" fill="none" stroke-width="2.5"/>'
        h+='<text x="37" y="142">0</text><text x="112" y="142">2</text><text x="191" y="142">4</text><text x="270" y="142">6</text></svg></section>'
    h+='</div><p class="small">Reviewed pairs per context · <b style="color:#16766b">closest scores</b> · <b style="color:#923b19">edit history</b> · <b style="color:#8052a1">random</b>. Each panel uses its own vertical scale.</p>'
    h+='<details><summary>Accuracy across all seven review budgets</summary>'+table(['Corpus','Picker']+[f'{i} pairs' for i in range(7)],[[k,s]+[fmt(x) for x in v['means'][s]] for k,v in allresults.items() for s in ('random','margin','history')])+'</details><p class="small">Four original calls plus two calls per reviewed pair. History also requires four child scores. If original and child scores are already cached, the incremental review budget is equal. <a href="../experiments/e12_repair_groups/TRIAGE.md">Triage protocol</a></p>'
    text=REPORT.read_text();assert '<h2>E15.1' not in text
    REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
