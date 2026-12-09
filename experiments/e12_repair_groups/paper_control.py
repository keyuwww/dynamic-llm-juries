"""Same-article matched AutoCalibrate comparison with equal-review controls."""
from collections import defaultdict
import random,json,numpy as np
from report import D,REPORT,load,rho,compare,fmt,effect,table,HERE
from triage import rank,vote
from ties import PAIRS,ranked,prepare
def main():
    root=HERE.parent/'e10_rubric_search/results';m=load(root/'manifest.json');out={}
    for k in ('newsroom','summeval'):
        dest=D/'ties'/k
        if not (dest/'complete.json').exists():continue
        docs,p,plans=prepare(k);vals=defaultdict(list);chosen=[];ac_pairs=0;orig_pairs=0
        for slug,sp in plans.items():
            f=load(root/slug/'freeze.json');t=load(root/slug/'test.json');ac=t[f['selected']['auto']]['pred'];chosen.append(f['selected']['auto'])
            paired=load(dest/(slug+'-test.json'));vs=defaultdict(list)
            for num,d in enumerate(sp['test']):
                y=docs[d]['gold'];a=np.asarray(p[d]);b=np.array(ac[4*num:4*num+4])
                v=paired['standard'][d];edges=np.array([v[f'{i}-{j}']['win'] for i,j in PAIRS])
                shuffled=list(range(6));random.Random(slug+'/'+d+'/15').shuffle(shuffled)
                def two(s):
                    z=np.array([vote(s,i,j) for i,j in PAIRS]);ix=sorted(shuffled,key=lambda n:abs(s[PAIRS[n][0]]-s[PAIRS[n][1]]))[:2]
                    return rank(z,edges,ix)
                orig_pairs+=sum(a[i]==a[j] for i,j in PAIRS);ac_pairs+=sum(b[i]==b[j] for i,j in PAIRS)
                arms=dict(original=a,auto=b,original_ties=ranked(a,v,True),auto_ties=ranked(b,v,True),evolved_ties=ranked(a,paired['selected'][d],True),original_two=two(a),auto_two=two(b))
                for key,s in arms.items():vs[key].append(rho(y,s))
            for key,x in vs.items():vals[key].append(x)
        out[k]=dict(means={key:float(np.concatenate(v).mean()) for key,v in vals.items()},choices=chosen,original_pair_count=int(orig_pairs),auto_pair_count=int(ac_pairs),
                    effects={a+' vs '+b:compare(vals[a],vals[b]) for a,b in [('evolved_ties','auto'),('evolved_ties','auto_ties'),('original_two','auto_two'),('auto_ties','auto'),('original_ties','auto_ties')]})
    (D/'ties/paper_control.json').write_text(json.dumps(out,indent=2))
    if not out:return
    h='<h2>E15.3 · Does the gain survive a matched calibration control?</h2><p>Reuse E10’s validation-selected AutoCalibrate-style rubric on the exact same summary articles. Give its judgments the same pairwise review options. Reviewing any ties costs more when the rubric produces more ties. The two-review comparison fixes cost at four scalar calls plus four pairwise calls per article.</p>'
    h+=table(['Corpus','AutoCalibrate-style alone','With fixed tie-break','Evolved tie-break on original','Evolved − calibrated alone','Evolved − calibrated + tie-break'],[[k,*[fmt(r['means'][a]) for a in ('auto','auto_ties','evolved_ties')],effect(r['effects']['evolved_ties vs auto']),effect(r['effects']['evolved_ties vs auto_ties'])] for k,r in out.items()])
    h+=table(['Matched two-review budget','Original scalar + 2 reviews','Calibrated scalar + 2 reviews','Difference [95% interval]'],[[k,fmt(r['means']['original_two']),fmt(r['means']['auto_two']),effect(r['effects']['original_two vs auto_two'])] for k,r in out.items()])
    h+='<p class="small">Historical cross-study comparison using a reduced 9B adaptation. <a href="e10-rubric-search.html">Exact calibration setup</a> · <a href="../experiments/e12_repair_groups/PAPER_CONTROL.md">Comparison protocol</a></p>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
