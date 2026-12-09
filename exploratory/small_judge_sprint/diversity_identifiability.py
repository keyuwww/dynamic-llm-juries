"""Exact finite illustration: pairwise diversity does not identify jury quality.

All quantities are recomputed on explicit balanced-label synthetic populations.
This is an explanatory counterexample, not a new LLM benchmark or novelty claim.
"""
import itertools,json,sys,os
from pathlib import Path
from fractions import Fraction as F
import numpy as np,pandas as pd
from sklearn.metrics import cohen_kappa_score
H=Path(__file__).parent;sys.path.insert(0,str(H));from report_development import CSS
O=H/'diversity_identifiability';O.mkdir(exist_ok=True);R=H.parents[1]/'reports/small-judge-sprint'
populations={
 'A':{0:F(52,100),1:F(36,100),2:F(12,100),3:F(0)},
 'B':{0:F(48,100),1:F(48,100),2:F(0),3:F(4,100)}
}
results=[];allrows=[]
for name,mass in populations.items():
    rows=[];patterns=[]
    for bits in itertools.product([0,1],repeat=3):
        k=sum(bits);p=mass[k]/(1 if k in [0,3] else 3)
        patterns.append(dict(errors=list(bits),probability=str(p),n_errors=k))
        for gold in [0,1]:
            count=p*1000;assert count.denominator==1
            for _ in range(int(count)):
                rows.append(dict(pool=name,gold=gold,j0=gold^bits[0],j1=gold^bits[1],j2=gold^bits[2]))
    d=pd.DataFrame(rows);assert len(d)==2000
    acc=[float((d[f'j{i}']==d.gold).mean()) for i in range(3)];pairs=[]
    for i,j in itertools.combinations(range(3),2):
        ci=(d[f'j{i}']==d.gold).astype(int);cj=(d[f'j{j}']==d.gold).astype(int);observed=float((d[f'j{i}']==d[f'j{j}']).mean());chance=acc[i]*acc[j]+(1-acc[i])*(1-acc[j]);capa=(observed-chance)/(1-chance)
        pi=.2+.6*d[f'j{i}'].to_numpy();pj=.2+.6*d[f'j{j}'].to_numpy();ri=np.where(d.gold.to_numpy()==1,pi,1-pi).mean();rj=np.where(d.gold.to_numpy()==1,pj,1-pj).mean();soft_observed=float(np.mean(pi*pj+(1-pi)*(1-pj)));soft_chance=ri*rj+(1-ri)*(1-rj);soft_capa=(soft_observed-soft_chance)/(1-soft_chance)
        assert np.isclose(soft_capa,0,atol=1e-12)
        pairs.append(dict(i=i,j=j,kappa=float(cohen_kappa_score(d[f'j{i}'],d[f'j{j}'])),error_correlation=float(np.corrcoef(1-ci,1-cj)[0,1]),observed_agreement=observed,capa=capa,soft_individually_calibrated_top_probability=.8,soft_observed_agreement=soft_observed,soft_chance_agreement=float(soft_chance),soft_capa=float(soft_capa)))
    majority=(d[['j0','j1','j2']].sum(axis=1)>=2).astype(int);coverage=(d[['j0','j1','j2']].eq(d.gold,axis=0).any(axis=1)).mean()
    # A classifier with only the opinion triple cannot beat the modal label for each triple.
    best_by_opinions=d.groupby(['j0','j1','j2','gold']).size().groupby(level=[0,1,2]).max().sum()/len(d)
    result=dict(pool=name,individual_accuracies=acc,pairs=pairs,majority_accuracy=float((majority==d.gold).mean()),oracle_coverage=float(coverage),best_opinions_only_accuracy=float(best_by_opinions),error_count_mass={str(k):float(v) for k,v in mass.items()},patterns=patterns,n_finite_rows=len(d));results.append(result);allrows.extend(rows)
assert np.allclose(results[0]['individual_accuracies'],results[1]['individual_accuracies'])
for a,b in zip(results[0]['pairs'],results[1]['pairs']):
    for field in ['kappa','capa','error_correlation','observed_agreement']:assert np.isclose(a[field],b[field],atol=1e-12)
assert np.isclose(results[0]['majority_accuracy'],.88) and np.isclose(results[1]['majority_accuracy'],.96)
assert all(np.isclose(x['majority_accuracy'],x['best_opinions_only_accuracy']) for x in results)
pd.DataFrame(allrows).to_csv(O/'finite_populations.csv',index=False);(O/'metrics.json').write_text(json.dumps(dict(status='Exact synthetic illustration, not empirical LLM evidence',new_api_calls=0,new_api_cost=0,populations=results),indent=2))
os.environ.setdefault('MPLCONFIGDIR','/tmp/small-judge-mpl');import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
fig,axes=plt.subplots(1,2,figsize=(11,4.5),layout='constrained');x=np.arange(4)
for i,r in enumerate(results):axes[0].bar(x+(i-.5)*.32,[v*100 for v in r['error_count_mass'].values()],width=.32,label='Pool '+r['pool'],color=['#2875a9','#16856b'][i])
axes[0].set(xticks=x,xticklabels=['0','1','2','3'],xlabel='Number of judges wrong together',ylabel='Probability (%)',title='Same individual/pairwise statistics; different triples');axes[0].legend()
for i,r in enumerate(results):axes[1].bar(np.arange(2)+(i-.5)*.32,[r['oracle_coverage']*100,r['majority_accuracy']*100],width=.32,label='Pool '+r['pool'],color=['#2875a9','#16856b'][i])
axes[1].set(xticks=[0,1],xticklabels=['Oracle coverage','Actual majority'],ylim=(75,102),ylabel='Correct (%)',title='The preferred pool depends on the decision rule');axes[1].legend()
for ext in ['png','svg']:fig.savefig(R/'assets'/('pairwise_identifiability.'+ext),dpi=170)
plt.close(fig)
body='<div class="card"><b>Even knowing individual accuracy and every pairwise kappa does not determine jury accuracy.</b> Two exact three-judge populations below have identical individual and pairwise behavior, but majority accuracy differs by8points. Oracle coverage ranks them in the opposite order.</div><p class="tag">Exact synthetic illustration · zero model calls · not a new theoretical novelty claim</p><div class="scroll"><table><tr><th>Metric</th><th>PoolA</th><th>PoolB</th></tr><tr><td>Each individual judge’s accuracy</td><td>80%</td><td>80%</td></tr><tr><td>Every pair’s Cohenκ</td><td>0.36</td><td>0.36</td></tr><tr><td>Every pair’s error correlation</td><td>0</td><td>0</td></tr><tr><td>Every pair’s deterministic-label CAPA</td><td>0</td><td>0</td></tr><tr><td>At least one judge right: oracle coverage</td><td><b>100%</b></td><td>96%</td></tr><tr><td>Majority vote correct</td><td>88%</td><td><b>96%</b></td></tr><tr><td>Best possible classifier using only the three opinions</td><td>88%</td><td>96%</td></tr></table></div><img style="width:100%" src="assets/pairwise_identifiability.svg" alt="Error-count distributions differ despite matching pairwise metrics; oracle and majority rank the pools oppositely"><h2>How can the pairwise statistics be identical?</h2><p>LetK be the number of wrong judges on a question. In each pool, distribute probability equally among the three possible single-error patterns and among the three double-error patterns. Gold labels are balanced and errors flip the binary label.</p><div class="scroll"><table><tr><th>Number wrongK</th><th>PoolA probability</th><th>PoolB probability</th></tr><tr><td>0</td><td>0.52</td><td>0.48</td></tr><tr><td>1</td><td>0.36</td><td>0.48</td></tr><tr><td>2</td><td>0.12</td><td>0</td></tr><tr><td>3</td><td>0</td><td>0.04</td></tr></table></div><p>Both pools have E[K]=0.6, so every judge errs20% of the time. Every pair is jointly wrong4% of the time, giving zero pairwise error correlation. Their pairwise prediction agreement is68%; with balanced prediction marginals, Cohenκ=(0.68−0.5)/(1−0.5)=0.36. The deterministic-label CAPA chance term is0.8²+0.2²=0.68, so CAPA=0 in both.</p><p>Majority fails whenK≥2:12% forA and4% forB. Oracle selection fails only whenK=3:0% forA and4% forB. The missing information is how errors occur jointly across all three judges.</p><p>This also survives an individually calibrated soft-score variant: give each judge0.8 probability on its predicted class and0.2 on the other. Its top-label accuracy is80%; each pair’s soft CAPA remains0. The example does not depend on assigning overconfident0/1 probabilities.</p><h2>Why can’t an opinion-only selector reach PoolA’s100% oracle?</h2><p>When the three votes disagree in PoolA, the majority is right75% of the time. Nothing else in this construction distinguishes those cases. Even a selector that knows the exact distribution cannot recover which dissenting or majority judgment is correct on every item. We enumerate every opinion triple and its gold-label frequencies; majority is the optimal opinion-only classifier for both pools.</p><p><b>This is a limited construction.</b> A question, evidence, rationale or learned task profile could carry additional information. The illustration does not prove that a real LLM router cannot improve; it shows why oracle coverage and pairwise metrics alone cannot promise that it will.</p><h2>Implications for evolutionary judge selection</h2><ul><li>Evaluate the actual aggregation, correction or escalation rule on held-out source groups.</li><li>Track higher-order failure patterns and verified unique repairs as diagnostics.</li><li>Use kappa/CAPA as descriptive features, not a certificate of useful complementarity.</li><li>Compare against repeated sampling and a single stronger model at the same full cost.</li><li>Test whether question/evidence features predict which specialist is helpful; domain labels alone may not be enough.</li></ul><p>The broader relationship between diversity and ensemble accuracy is longstanding research: <a href="https://doi.org/10.1023/A:1022859003006">Kuncheva &amp; Whitaker, Machine Learning2003</a> studies pairwise and non-pairwise diversity measures. Our finite construction is an explanatory audit, not a claim to introduce that research direction.</p><h2>Reproduction</h2><pre>python experiments/small_judge_sprint/diversity_identifiability.py</pre><p>All results are computed exactly from explicit finite populations of2,000 balanced-label rows per pool; no random sampling uncertainty or LLM performance is implied. Saved CSV:<code>diversity_identifiability/finite_populations.csv</code>. <a href="evidence/diversity_identifiability.json">Portable metrics</a>.</p><p><a href="14-specialist-diversity.html">Empirical geometry/diversity study</a> · <a href="32-coevolution-lessons.html">AC/DC: coverage versus selection</a> · <a href="index.html">Research home</a></p>'
for a,b in [('by8points','by 8 points'),('PoolA','Pool A'),('PoolB','Pool B'),('Cohenκ','Cohen κ'),('LetK','Let K'),('wrongK','wrong K'),('errs20%','errs 20%'),('wrong4%','wrong 4%'),('is68%','is 68%'),('is0.8','is 0.8'),('whenK','when K'),('≥2:12%','≥2: 12%'),('forA','for A'),('and4%','and 4%'),('forB','for B'),('=3:0%','=3: 0%'),('A’s100%','A’s 100%'),('right75%','right 75%'),('Learning2003','Learning 2003'),('of2,000','of 2,000'),('judge0.8','judge 0.8'),('and0.2','and 0.2'),('is80%','is 80%'),('remains0','remains 0'),('overconfident0/1','overconfident 0/1')]:body=body.replace(a,b)
(R/'33-diversity-identifiability.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Same kappa, different jury accuracy</title><style>'+CSS+'</style></head><body><main><h1>Same kappa.<br>Different jury accuracy.</h1>'+body+'</main></body></html>')
print(json.dumps([{k:v for k,v in r.items() if k not in ['patterns']} for r in results],indent=2))
