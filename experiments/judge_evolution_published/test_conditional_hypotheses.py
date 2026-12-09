"""Conditional paired source-group permutation tests; no model calls.

Main statistic: mean fold change in balanced accuracy, equal math/code weighting.
Each sign flip swaps original/evolved outcomes for a whole source component.
"""
import json,csv,math
from pathlib import Path
import numpy as np
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r
import single_answer_search as s
BASE=prep.OUT;OUT=BASE/'conditional_accuracy_v1'
m=json.loads((BASE/'manifest.json').read_text());lookup={x['key']:x for x in m['items']}
rows=list(csv.DictReader((BASE/'analysis_first_parser_repair_v1'/'predictions.csv').open()))

def holm(values):
 order=sorted(range(len(values)),key=lambda i:values[i]);out=[None]*len(values);prior=0.
 for rank,i in enumerate(order):
  prior=max(prior,min(1.,values[i]*(len(values)-rank)));out[i]=prior
 return out

def test(bench,arm,mask,seed,draws=200000):
 a={x['item']:x for x in rows if x['bench']==bench and x['condition']=='baseline/'+r.JUDGE and x['item'] not in mask}
 b={x['item']:x for x in rows if x['bench']==bench and x['condition']==arm and x['item'] not in mask};assert set(a)==set(b)
 cats=['finance'] if bench=='bff' else ['math','code'];counts={}
 for key,x in a.items():
  cell=(int(x['fold']),lookup[key]['category'],int(x['gold']));counts[cell]=counts.get(cell,0)+1
 contributions={}
 for key,x in a.items():
  cell=(int(x['fold']),lookup[key]['category'],int(x['gold']));diff=int(b[key]['new_correct']=='True')-int(x['new_correct']=='True')
  group=lookup[key]['component'];contributions[group]=contributions.get(group,0)+100*diff/(5*2*len(cats)*counts[cell])
 v=np.array([x for x in contributions.values() if abs(x)>1e-15]);observed=sum(contributions.values())
 if not len(v):p2=p1=1.
 else:
  rng=np.random.default_rng(seed);extreme=positive=0
  for start in range(0,draws,5000):
   n=min(5000,draws-start);signs=rng.integers(0,2,(n,len(v)),dtype=np.int8)*2-1;sim=signs@v
   extreme+=int(np.sum(np.abs(sim)>=abs(observed)-1e-12));positive+=int(np.sum(sim>=observed-1e-12))
  p2=(extreme+1)/(draws+1);p1=(positive+1)/(draws+1)
 return dict(mean_gain_pp=observed,p_two_sided=p2,p_positive_one_sided=p1,responses=len(a),
             source_components=len(contributions),nonzero_components=len(v),permutations=draws,
             null='Original/evolved prediction labels exchangeable within each source component, conditional on fitted models and fixed subset')

results=[]
for name in ['full','exclude_12','exclude_source_groups','common_valid_all_methods']:
 subset=json.loads((OUT/(name+'.json')).read_text());mask=set(subset['excluded_items'])
 for bench in (prep.BENCHES if name=='full' else ['rewardbench_reasoning']):
  for arm in prep.ARMS:
   value=test(bench,arm,mask,20261113+len(results));assert abs(value['mean_gain_pp']-subset['effects'][bench+'/'+arm]['mean_delta_pp'])<1e-9
   results.append(dict(subset=name,bench=bench,arm=arm,**value))
rb=[i for i,x in enumerate(results) if x['bench']=='rewardbench_reasoning']
for i,p in zip(rb,holm([results[i]['p_two_sided'] for i in rb])):results[i]['holm_16_rb_comparisons']=p
primary=[i for i,x in enumerate(results) if x['subset']=='full']
for i,p in zip(primary,holm([results[i]['p_two_sided'] for i in primary])):results[i]['holm_8_full_benchmark_conditions']=p
selected=[i for i,x in enumerate(results) if x['bench']=='rewardbench_reasoning' and x['arm']=='guided_batch_4x3']
for i,p in zip(selected,holm([results[i]['p_two_sided'] for i in selected])):results[i]['holm_4_subsets_guided4x3']=p
artifact=dict(method='Paired source-component sign-flip permutation; 200,000 Monte Carlo draws with +1 correction',
              metric='Mean of five fold changes in category/class-balanced accuracy, percentage points',alpha=.05,
              primary_family='8 full-data benchmark × method comparisons',exploratory_family='16 RewardBench method × subset comparisons',
              caveats=['Outcome-selected exclusion masks are post-hoc; nominal p-values are conditional diagnostics, not confirmatory evidence.',
                       'Overlapping training folds and fitted prompt/development uncertainty are not captured by conditional prediction-level permutation.',
                       'Testing improvement above zero differs from establishing improvement of at least 2 percentage points.'],results=results)
s.dump(OUT/'hypothesis_tests.json',artifact)
for x in results:
 if x['arm']=='guided_batch_4x3' and x['bench']=='rewardbench_reasoning':print(json.dumps(x),flush=True)
print('Smallest raw RB p',min(results[i]['p_two_sided'] for i in rb),'smallest Holm16',min(results[i]['holm_16_rb_comparisons'] for i in rb),flush=True)
