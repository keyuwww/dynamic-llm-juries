"""Separate repaired content errors from position consistency; development only."""
import json,sys
from pathlib import Path
import pandas as pd,numpy as np
H=Path(__file__).parent;sys.path.insert(0,str(H));from eligibility import frame,items
O=H/'error_transitions';O.mkdir(exist_ok=True);d=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));m=json.loads((H/'manifest.json').read_text());rows=[];shared=[];matrices=[]
for b,student in [('bffpair','topk_choice_only_expanded_ep1'),('alpacafarm','topk_binary_hard_preference_ep1')]:
 z=d[d.bench==b];base=z[z.model=='topk_base4b'];new=z[z.model==student];a=base.groupby('pair_id').agg(base_correct=('correct','sum'),group=('group','first'));c=new.groupby('pair_id').agg(student_correct=('correct','sum'));p=a.join(c);p['base_state']=p.base_correct.map({0:'both_wrong',1:'position_inconsistent',2:'both_correct'});p['student_state']=p.student_correct.map({0:'both_wrong',1:'position_inconsistent',2:'both_correct'});table=pd.crosstab(p.base_state,p.student_state).reindex(index=['both_wrong','position_inconsistent','both_correct'],columns=['both_wrong','position_inconsistent','both_correct'],fill_value=0);matrices.append(dict(bench=b,student=student,n_pairs=len(p),groups=p.group.nunique(),matrix=table.to_dict(),base_both_wrong=int((p.base_correct==0).sum()),student_both_wrong=int((p.student_correct==0).sum()),complete_content_repairs=int(((p.base_correct==0)&(p.student_correct==2)).sum()),complete_regressions=int(((p.base_correct==2)&(p.student_correct==0)).sum())))
 p.reset_index().assign(bench=b).to_json(O/(b+'_pair_transitions.jsonl'),orient='records',lines=True)
 lookup=new.set_index('item_key')
 for x in items(m,b):
  js=x['judges'];allparsed=all(v['source_parsed'] for v in js.values());allwrong=allparsed and all(v['verdict']!=x['gold'] for v in js.values());r=lookup.loc[x['key']];row=dict(bench=b,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],all_eight_parsed=allparsed,all_eight_cached_wrong=allwrong,student_correct=bool(r.correct),student_probability_A=float(r.probability_A),cached_wrong_count=sum(v['source_parsed'] and v['verdict']!=x['gold'] for v in js.values()));rows.append(row)
  if allwrong:shared.append(dict(**row,question=x['question'],a=x['a'],b=x['b'],gold=x['gold'],teacher_judgments=js))
summary=[]
for b in ['bffpair','alpacafarm']:
 z=pd.DataFrame(rows);z=z[(z.bench==b)&z.all_eight_cached_wrong];summary.append(dict(bench=b,all_eight_wrong_presentations=len(z),groups=z.group.nunique(),pairs=z.pair_id.nunique(),student_repairs=int(z.student_correct.sum()),repaired_groups=z[z.student_correct].group.nunique(),caveat='Historical prompts differ from new student; benchmark agreement does not certify factual truth. Both orders are clustered.'))
(O/'transition_summary.json').write_text(json.dumps(matrices,indent=2));(O/'shared_error_summary.json').write_text(json.dumps(summary,indent=2));(O/'shared_error_cases.json').write_text(json.dumps(shared,indent=2));pd.DataFrame(rows).to_json(O/'item_audit.jsonl',orient='records',lines=True);print(json.dumps(matrices+summary,indent=2))
