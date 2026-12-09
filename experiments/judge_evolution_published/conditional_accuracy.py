"""Post-hoc conditional accuracy with identical item masks across all methods."""
import pathlib,json,csv,collections
import report_rewardbench_fit as rep
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r
p=prep.OUT;m=json.loads((p/'manifest.json').read_text());lookup={x['key']:x for x in m['items']}
rows=[]
for x in csv.DictReader((p/'analysis_first_parser_repair_v1'/'predictions.csv').open()):
 rows.append(dict(bench=x['bench'],fold=int(x['fold']),condition=x['condition'],item=x['item'],component=lookup[x['item']]['component'],category=lookup[x['item']]['category'],gold=int(x['gold']),valid=x['new_valid']=='True',pred=int(x['new_pred']) if x['new_pred'] else None,correct=x['new_correct']=='True',cost=0))
changes=json.loads((p/'qualitative_v1'/'changed_examples.json').read_text());spoils={x['key'] for x in changes if x['arm']=='guided_batch_4x3' and x['kind']=='spoil' and not x['evolved_valid']}
exclude12={x['item'] for x in rows if x['bench']=='rewardbench_reasoning' and x['condition']=='guided_batch_4x3' and x['item'] in spoils and not x['valid']};assert len(exclude12)==12
union={x['item'] for x in rows if not x['valid']};groups={lookup[k]['component'] for k in exclude12};groupmask={k for k,x in lookup.items() if x['component'] in groups}
results={}
for label,mask in [('full',set()),('exclude_12',exclude12),('exclude_source_groups',groupmask),('common_valid_all_methods',union)]:
 data={};baselines={};absolute={}
 for b in prep.BENCHES:
  baselines[b]={}
  for f in range(5):
   baselines[b][f]={model:[x for x in rows if x['bench']==b and x['fold']==f and x['condition']=='baseline/'+model and x['item'] not in mask] for model in [r.JUDGE,r.OPT]}
   for arm in prep.ARMS:data[f'{b}__fold{f}__{arm}']={'test':[x for x in rows if x['bench']==b and x['fold']==f and x['condition']==arm and x['item'] not in mask]}
  for cond in ['baseline/'+r.JUDGE,'baseline/'+r.OPT]+list(prep.ARMS):
   vals=[(baselines[b][f][cond.split('/')[1]] if cond.startswith('baseline/') else data[f'{b}__fold{f}__{cond}']['test']) for f in range(5)]
   absolute[b+'/'+cond]=dict(mean_score=sum(r.metric(x,b) for x in vals)/5,n=sum(len(x) for x in vals),plain_accuracy=sum(y['correct'] for x in vals for y in x)/sum(len(x) for x in vals))
 effects=rep.paired_results({},data,baselines)
 results[label]=dict(excluded_items=sorted(mask),absolute=absolute,effects=effects)
 print(label,'excluded',dict(collections.Counter(lookup[k]['bench'] for k in mask)),flush=True)
 print('RewardBench original/evolved:',absolute['rewardbench_reasoning/baseline/qwen3.5-9b'],absolute['rewardbench_reasoning/guided_batch_4x3'],flush=True)
 print('RewardBench effects:',{k:{z:v[z] for z in ['mean_delta_pp','ci95_pp','positive_folds']} for k,v in effects.items() if k.startswith('reward')},flush=True)
 out=p/'conditional_accuracy_v1';out.mkdir(exist_ok=True)
 (out/(label+'.json')).write_text(json.dumps(results[label],indent=2,default=lambda x:x.item()))
