"""Within-pair escalation and weighted transfer from case memory."""
from collections import Counter,defaultdict
import numpy as np,json
from report import D,REPORT,load,compare,effect,fmt,rho,table
from ties import prepare,ranked
def main():
    mem=D/'case-memory';res={}
    for dec in load(mem/'completion.json')['decisions']:
        if not dec['admitted']:continue
        k=dec['task'];dir=mem/k;root=D/('external' if k=='webnlg' else 'ties')
        if k=='webnlg':
            m=load(root/'manifest.json');docs=m['data'];plans=m['plans'];base=load(root/'baseline.json')['scores']
        else:docs,base,plans=prepare(k)
        vals=defaultdict(list);counts=defaultdict(Counter);category=defaultdict(list);n=0
        for slug,sp in plans.items():
            old=load(root/k/(slug+'-test.json'));f=load(dir/(slug+'-test.json'));n+=len(f['eligible']);g=defaultdict(list)
            for d in sp['test']:
                y=docs[d]['gold'];original=old['standard'][d];g['fixed'].append(rho(y,ranked(base[d],original,True)))
                for arm,v in f['arms'].items():
                    edges=original|v[d];g[arm].append(rho(y,ranked(base[d],edges,True)))
                    for edge,rv in v[d].items():
                        i,j=map(int,edge.split('-'))
                        if y[i]==y[j]:continue
                        sign=(y[i]-y[j])*(rv['win']-.5)
                        counts[arm].update(total=1,correct=int(sign>0),wrong=int(sign<0),split=int(sign==0))
                if k=='webnlg':category[docs[d]['category']].append(g['worked'][-1]-g['lesson'][-1])
            for a,v in g.items():vals[a].append(v)
        catmeans=[np.mean(v) for v in category.values()]
        catci=np.quantile(np.random.default_rng(161).choice(catmeans,(5000,len(catmeans))).mean(1),[.025,.975]).tolist() if catmeans else []
        res[k]=dict(means={a:float(np.concatenate(v).mean()) for a,v in vals.items()},counts=counts,eligible=n,effects={a+' vs '+b:compare(vals[a],vals[b]) for a,b in [('worked','lesson'),('worked','empty'),('lesson','empty'),('empty','fixed'),('worked','fixed')]},category_difference=float(np.mean(catmeans)) if catmeans else None,category_ci=catci)
    (mem/'analysis.json').write_text(json.dumps(res,indent=2))
    h='<h2 id="E16">E16 · Keep the worked example or distill it to one rule?</h2><p>Start with the fixed E15 procedure. If the original scores tied and swapping A/B changed which candidate won, ask a new two-order adjudicator. Only its memory changes: empty, a short lesson, or the same fully labeled training example. The full example also uses more input tokens.</p>'
    h+=table(['Corpus','Ambiguous pairs','Prior fixed judge','Extra review alone','Short lesson','Worked case','Worked − lesson [95% interval]'],[[k,v['eligible'],*[fmt(v['means'][a]) for a in ('fixed','empty','lesson','worked')],effect(v['effects']['worked vs lesson'])] for k,v in res.items()])
    h+=table(['Corpus','Evidence','Resolved correctly','Resolved incorrectly','Still split'],[[k,a,c['correct'],c['wrong'],c['split']] for k,r in res.items() for a,c in r['counts'].items()])
    if 'webnlg' in res:
        v=res['webnlg'];h+=f'<p>Across equally weighted unseen WebNLG categories, worked minus distilled was {v["category_difference"]:+.3f} [{v["category_ci"][0]:+.3f}, {v["category_ci"][1]:+.3f}].</p>'
    h+='<p class="small">A rare trigger limits the detectable change in overall rankings. Human-tied comparisons count as eligible for judging but are excluded from the correct/incorrect table. <a href="../experiments/e12_repair_groups/MEMORY_FORK.md">E16 protocol</a></p>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
