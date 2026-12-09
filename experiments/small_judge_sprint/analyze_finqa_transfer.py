"""All frozen and secondary FinQA conditions, plus explicitly post-hoc policies."""
import json,sys,hashlib
from pathlib import Path
import pandas as pd,numpy as np
H=Path(__file__).parent;sys.path.insert(0,str(H));from analyze_primary import paired_interval,order_stats
from prepare_finqa_transfer import execute
from playbook import e
O=H/'finqa_transfer';m=json.loads((O/'manifest.json').read_text());resolution=json.loads((O/'resolved_subset.json').read_text());assert all(json.loads((O/p).read_text())['complete'] for p in ['status.json','calculation_status.json','native20_status.json']);initial=pd.read_json(O/'predictions.jsonl',lines=True);calc=pd.read_json(O/'calculation_predictions.jsonl',lines=True);native20=pd.read_json(O/'native20_predictions.jsonl',lines=True);bridge=pd.read_json(O/'bridge_predictions.jsonl',lines=True);bridge['model']='gpt20_native_bounded_bridge_POSTHOC';bridge['posthoc']=True;raw=pd.concat([initial,calc,native20],ignore_index=True);assert len(raw)==256 and not raw.duplicated(['model','item_key']).any();assert raw.groupby('model').size().eq(32).all();teacher=raw[raw.model=='gpt120_native_2048'].set_index('item_key');derived=[]
for model in ['base4b_calculation512','finance_student_calculation512','gpt20_native_2048']:
 z=raw[raw.model==model].copy().reset_index(drop=True);mask=~z.valid;z['model']=model+'_invalid_to120_POSTHOC'
 for i in z.index[mask]:
  t=teacher.loc[z.loc[i,'item_key']];z.loc[i,['pred','correct','valid']]=[t.pred,t.correct,t.valid];z.loc[i,'cost']+=t.cost;z.loc[i,'n_in']+=t.n_in;z.loc[i,'n_out']+=t.n_out
 z['fallback']=mask;z['posthoc']=True;derived.append(z)
allp=pd.concat([raw,bridge]+derived,ignore_index=True);rows=[]
for model,z in allp.groupby('model'):
 rows.append(dict(model=model,n=len(z),groups=z.group.nunique(),accuracy=float(z.correct.mean()),valid=float(z.valid.mean()),mean_output_tokens=float(z.n_out.mean()),cost_per1000=float(z.cost.mean()*1000),cap_count=int(z.hit_token_cap.sum()),**order_stats(z),posthoc='POSTHOC' in model,secondary=model in list(calc.model.unique())+list(native20.model.unique()) or 'POSTHOC' in model))
contrasts=[]
for a,b in [('finance_student_fast','base4b_fast'),('finance_student_fast','gpt120_native_2048'),('finance_student_calculation512','base4b_calculation512'),('finance_student_calculation512','gpt120_native_2048'),('gpt20_native_2048','finance_student_calculation512'),('base4b_calculation512','base4b_fast')]:
 x=raw[raw.model==a];y=raw[raw.model==b];delta,ci=paired_interval(x,y);contrasts.append(dict(a=a,b=b,delta=delta,group95=ci,status='Exploratory; sixteen report-source clusters; no multiple-comparison guarantee'))
# Reconstruct full input from original raw fields, excluding all QA annotations.
source={r['id']:r for r in json.loads((O/'data/test.json').read_text())};keys=set(resolution['selected_item_keys']);xs={x['key']:x for x in m['items'] if x['key'] in keys};assert len({x['document_group'] for x in m['selected']})==16
for x in xs.values():
 s=source[x['source_id']];q='FINANCIAL REPORT EXCERPT\n'+'\n'.join(s['pre_text'])+'\nTABLE (all rows, no supporting-row annotations)\n'+json.dumps(s.get('table_ori',s['table']),ensure_ascii=False)+'\n'+'\n'.join(s['post_text'])+'\nQUESTION\n'+s['qa']['question'];assert q==x['question']
requests={r['hash']:r for r in map(json.loads,(H/'inference/requests.jsonl').open())};calls={r['hash']:r for r in map(json.loads,(H/'inference/calls.jsonl').open()) if r['meta'].get('phase','').startswith('finqa_')};calc_prompt=json.loads((O/'calculation_protocol.json').read_text())['prompt'];total=0
for r in raw.to_dict('records'):
 req=requests[r['call_hash']];x=xs[r['item_key']];expected_prompt=calc_prompt if 'calculation512' in r['model'] else m['system'];assert req['config']['messages']==[dict(role='system',content=expected_prompt),dict(role='user',content=e.itemtext(x))];call=calls[r['call_hash']];assert abs(call['cost']-r['cost'])<1e-12;total+=r['cost']
out=dict(conditions=rows,contrasts=contrasts,new_unique_requests=len(calls),new_inference_gross_cost=total,raw_condition_rows=len(raw),source_hash=hashlib.sha256((O/'data/test.json').read_bytes()).hexdigest(),input_reconstruction_passed=256,primary_unchanged=True,interpretation='FinQA-derived synthetic scalar-pair task; not official FinQA leaderboard accuracy. Additional computation/native20 and all bridge/cascade policies are separately labeled secondary or post-hoc.');(O/'metrics.json').write_text(json.dumps(out,indent=2));allp.to_json(O/'all_and_derived_predictions.jsonl',orient='records',lines=True);print(pd.DataFrame(rows)[['model','accuracy','valid','cost_per1000']].to_string(index=False));print('FinQA transfer cost',total)
