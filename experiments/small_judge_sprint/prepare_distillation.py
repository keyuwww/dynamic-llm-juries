"""Offline TRAIN-only distillation data. Does not initialize models or spend credits."""
import json,collections
from pathlib import Path
HERE=Path(__file__).resolve().parent;m=json.loads((HERE/'manifest.json').read_text());out=HERE/'distillation';out.mkdir(exist_ok=True);datasets={'labels':[],'teacher_rationale':[]};excluded=[]
SYSTEM='Evaluate which response better satisfies the actual user request. Prioritize substantive correctness when the question is factual or numerical; respect the requested intent for subjective or creative tasks. Do not invent missing assumptions or prefer position, length or confidence. Return JSON with final_decision A or B and a concise rationale. Current human labels are not available at evaluation.'
for b in ['bffpair','alpacafarm']:
 for x in m['parts'][b+'/train']:
  messages=[{'role':'system','content':SYSTEM},{'role':'user','content':'QUESTION\n'+x['question']+'\nRESPONSE A\n'+x['a']+'\nRESPONSE B\n'+x['b']}];gold='A' if x['gold'] else 'B';base={'bench':b,'item_key':x['key'],'group':x['group'],'messages':messages}
  datasets['labels'].append(dict(base,target=json.dumps({'final_decision':gold,'rationale':''})))
  choices=[j for j in ['gpt-oss-120b','deepseek-v3.1'] if x['judges'][j]['source_parsed'] and x['judges'][j]['verdict']==x['gold']]
  if not choices:excluded.append({'bench':b,'item_key':x['key'],'reason':'No correct strong cached teacher'});continue
  j=choices[0];r=x['judges'][j]['rationale'];datasets['teacher_rationale'].append(dict(base,teacher=j,target=json.dumps({'final_decision':gold,'rationale':r[:1400]},ensure_ascii=False),teacher_rationale_excerpted=len(r)>1400))
# Keep only complete pair-order sets in teacher supervision to avoid selection-induced A/B imbalance.
counts=collections.Counter((x['bench'], x['item_key'].rsplit('|',1)[0]) for x in datasets['teacher_rationale'])
datasets['teacher_rationale']=[x for x in datasets['teacher_rationale'] if counts[(x['bench'],x['item_key'].rsplit('|',1)[0])]==2]
# A matched label-only subset isolates teacher rationale from sample selection.
keys={x['item_key'] for x in datasets['teacher_rationale']};datasets['labels_matched']=[x for x in datasets['labels'] if x['item_key'] in keys]
for name,rows in datasets.items():
 (out/(name+'.jsonl')).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows))
meta={'datasets':{n:{'n':len(xs),'groups':len({(x['bench'],x['group']) for x in xs}),'bench_counts':dict(collections.Counter(x['bench'] for x in xs))} for n,xs in datasets.items()},'excluded':excluded,'tokenization_pending':True,'training_started':False,'test_used':False,'notes':['Teacher excerpts may contain incorrect reasoning despite matching the gold verdict.','Rationales are excerpted to 1400 characters and excerpts are explicitly marked.','Match label-only and teacher-rationale subsets before attributing effects to rationale supervision.']};(out/'data_manifest.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta['datasets'],indent=2))
