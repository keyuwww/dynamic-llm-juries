"""Test performance, room for repair, and the cost of preserving strict rankings."""
from collections import Counter,defaultdict
import json
import numpy as np
from report import D,REPORT,load,rho,pairs,compare,fmt,effect,table
from ties import prepare,ranked,PAIRS,e

def main():
    folder=D/'ties'; ledger=load(folder/'completion.json'); result={};lineage=[]
    for rec in ledger['decisions']:
        if not rec['admitted']:continue
        k=rec['task'];docs,base,plans=prepare(k)
        vals=defaultdict(list);costs=Counter();metric=defaultdict(Counter);sel=[]
        for slug,sp in plans.items():
            fr=load(folder/k/(slug+'-freeze.json'));t=load(folder/k/(slug+'-test.json'));sel.append(fr['selected'])
            dialogue=k in ('tc','pc')
            other=D if dialogue else e.HERE.parent/'e10_rubric_search/results'
            if dialogue:
                original=load(other/slug/'freeze.json')['arms']['behavior']['path'][2]
                second=load(other/slug/'test.json')[original]['scores']
            else:
                v=load(other/slug/'test.json')['guided']['pred']
                second={d:v[i*4:i*4+4] for i,d in enumerate(sp['test'])}
            rows=defaultdict(list)
            for d in sp['test']:
                y=docs[d]['gold'];p=base[d];a=t['standard'][d];b=t['selected'][d]
                estimates=dict(original=p,scalar=[x+.02*j for x,j in zip(p,second[d])],
                               fixed=ranked(p,a,True),evolved=ranked(p,b,True),unrestricted=ranked(p,a,False),
                               ceiling=[x+.02*j for x,j in zip(p,y)])
                orig=pairs(y,p)
                for key,pred in estimates.items():
                    rows[key].append(rho(y,pred));q=pairs(y,pred)
                    wrong_ties=sum(p[i]==p[j] and (pred[i]-pred[j])*(y[i]-y[j])<0 for i,j in PAIRS)
                    metric[key].update(new=int((~orig&q).sum()),broken=int((orig&~q).sum()),wrong_ties=int(wrong_ties))
                costs.update(contexts=1,candidates=4,tied_pairs=len(b),all_pairs=len(a),disagreed=sum(v['win']==.5 for key,v in a.items() if key in b),
                             invalid_tied=sum(v['valid'].count(False) for key,v in a.items() if key in b),
                             human_rankable_ties=sum(p[i]==p[j] and y[i]!=y[j] for i,j in PAIRS))
                assert not np.any(orig&~pairs(y,estimates['evolved']))
            for key,v in rows.items():vals[key].append(v)
            for j,h in enumerate(fr['history']):
                lineage.append([slug,j+1,h.get('doc','—'),h['note'] or 'Parent retained',fr['selected']])
        means={a:float(np.concatenate(v).mean()) for a,v in vals.items()}
        result[k]=dict(means=means,selected=sel,counts=metric,usage=costs,effects={a+' vs '+b:compare(vals[a],vals[b]) for a,b in [('evolved','fixed'),('fixed','original'),('evolved','original'),('evolved','unrestricted'),('fixed','scalar'),('scalar','original')]})
    (folder/'analysis.json').write_text(json.dumps(result,indent=2))
    h='<h2>E15 · Give an edit permission to break ties only</h2><p>Keep every strict ranking from the original judge. For two replies that tied, ask the judge which is better twice, swapping A and B. Compare a standard instruction with one that learned up to two lessons from training mistakes. Aggregate the votes within each tied group. Unrestricted pairwise judging compares all six pairs per context. The oracle perfectly resolves ties using the human labels and gives an upper reference for the chosen rule.</p>'
    h+=table(['Corpus','Original','Scalar tie-break','Fixed pairwise tie-break','Evolved tie-break','Unrestricted pairwise','Oracle tie-break'],[[k]+[fmt(r['means'][a]) for a in ('original','scalar','fixed','evolved','unrestricted','ceiling')] for k,r in result.items()])
    h+=table(['Corpus','Evolution alone Δρ [95% interval]','Fixed tie-break − original','Evolved − unrestricted','Selected lessons in each fold'],[[k,effect(v['effects']['evolved vs fixed']),effect(v['effects']['fixed vs original']),effect(v['effects']['evolved vs unrestricted']),str(v['selected'])] for k,v in result.items()])
    h+='<p>The scalar tie-break uses a second pointwise rubric. Agreement between the two orderings of a pair yields a strict vote; opposing votes cancel. Preserving every original strict ranking is guaranteed by the procedure. Its empirical benefit depends on whether it resolves ambiguous replies in the human-preferred direction.</p>'
    h+=table(['Corpus','Eligible human-ordered ties','New strict human-correct orders / original orders broken','Ties resolved incorrectly','Extra pair calls per context','Full pairwise calls per context','Fixed tie-break split votes'],[[k,v['usage']['human_rankable_ties'],f"{v['counts']['evolved']['new']} / {v['counts']['evolved']['broken']}",v['counts']['evolved']['wrong_ties'],f"{2*v['usage']['tied_pairs']/v['usage']['contexts']:.1f}",f"{2*v['usage']['all_pairs']/v['usage']['contexts']:.1f}",f"{v['usage']['disagreed']} / {v['usage']['tied_pairs']}"] for k,v in result.items()])
    h+=table(['Fixed pairwise on original ties','Correct human order','Wrong human order','Correct among resolved human-ordered ties'],[[k,v['counts']['fixed']['new'],v['counts']['fixed']['wrong_ties'],f"{100*v['counts']['fixed']['new']/max(1,v['counts']['fixed']['new']+v['counts']['fixed']['wrong_ties']):.1f}%"] for k,v in result.items()])
    h+='<p class="small">Restricted review also needs the four original pointwise scores per context. Unrestricted pairwise voting does not require those four calls. The estimates above count both orientations and assume uncached deployment. <a href="../experiments/e12_repair_groups/E15_PROTOCOL.md">Frozen protocol</a></p><details><summary>Examples and rules selected for tie-breaking</summary>'+table(['Task and fold','Round','Training case','Learned rule','Number selected'],lineage)+'</details>'
    text=REPORT.read_text();assert '<h2>E15' not in text
    REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
