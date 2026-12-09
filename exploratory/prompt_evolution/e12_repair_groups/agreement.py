"""Post-hoc human agreement audit. No adaptive rule or selection uses these labels."""
from collections import Counter,defaultdict
from itertools import combinations
import json,numpy as np
from report import D,HERE,load,rho,table,REPORT

def main():
    manifest=load(D/'manifest.json');out={}
    for task,docs in manifest['data'].items():
        lookup={r['context'].strip():r for r in load(HERE/(task+'.json'))}
        votes={}
        for d,row in docs.items():
            src=lookup[row['context']]
            # Recover the vector by both response and its known mean in the event of duplicates.
            per=[]
            for r in row['replies']:
                hits=[x['Overall'] for x in src['responses'] if x['response'].strip()==r['text'] and abs(np.mean(x['Overall'])-r['gold'])<1e-7]
                assert hits and all(h==hits[0] for h in hits);per.append(hits[0])
            votes[d]=np.array(per)
        def support(d,i,j):
            a=votes[d];delta=a[i]-a[j];human=np.sign(delta.sum())
            return int(np.sum(delta*human>0)) if human else 0
        annotate_each=[]
        for mat in votes.values():
            annotate_each.extend(rho(mat[:,v],np.delete(mat,v,axis=1).mean(1)) for v in range(3))
        teach=defaultdict(Counter);test=defaultdict(Counter)
        for fold in range(3):
            slug=f'{task}-{fold}';f=load(D/slug/'freeze.json');scores=load(D/slug/'test.json')
            for method,arm in f['arms'].items():
                for r in arm['rounds']:
                    for role in ('anchor','partner'):
                        d=r[role];x=f['incidents'][d]
                        teach[method,role].update([support(d,x['i'],x['j'])])
            for d in manifest['plans'][slug]['test']:
                v=votes[d];gold=v.mean(1);original=np.array(scores['']['scores'][d])
                options={'original':original}
                for method,arm in f['arms'].items():
                    options[method]=scores[arm['path'][arm['selected']]]['scores'][d]
                for i,j in combinations(range(4),2):
                    direction=np.sign(gold[i]-gold[j])
                    if direction==0:continue
                    label=support(d,i,j)
                    for name,p in options.items():
                        test[name,label].update(n=1,correct=int(direction*(p[i]-p[j])>0))
        out[task]=dict(human_vs_other_two=float(np.mean(annotate_each)),
                       training={'/'.join(k):dict(v) for k,v in teach.items()},
                       test={k[0]+'/'+str(k[1]):dict(v) for k,v in test.items()})
    (D/'agreement.json').write_text(json.dumps(out,indent=2))
    h='<details><summary>How often did the humans agree on the teaching examples?</summary><p>Post-hoc check. Each reply had three annotators. A preferred reply can have the larger mean without all three people strictly preferring it. Counts below concern partner selections over folds and rounds; cases may recur. The human comparison is one annotator’s within-conversation rank correlation against the mean of the other two. It is a reliability reference, not a ceiling.</p>'+table(['Corpus','Picker','Strictly preferred by all 3','By 2','By 1','Human vs other two ρ'],[[k,a,row.get(3,0),row.get(2,0),row.get(1,0),f"{r['human_vs_other_two']:.3f}"] for k,r in out.items() for a,row in r['training'].items() if a.endswith('partner')])+'</details>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
