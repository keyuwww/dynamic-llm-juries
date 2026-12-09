"""Offline component/order audit of the completed matched-procedure experiment.

Outcome-informed diagnostics only. No new outputs, parsing-score substitutions or
changes to the original experiment. Explanations are not assumed faithful.
"""
import json,sys,re,os
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
import pandas as pd,numpy as np
from sklearn.metrics import roc_auc_score
H=Path(__file__).parent;sys.path.insert(0,str(H));from procedure_tools import arithmetic
O=H/'procedure_control';m=json.loads((O/'manifest.json').read_text());items={x['key']:x for x in m['items']};rows=[json.loads(x) for x in (O/'predictions.jsonl').open()];hashes={x['call_hash'] for x in rows};calls={x['hash']:x for x in map(json.loads,(H/'inference/calls.jsonl').open()) if x['hash'] in hashes};assert len(calls)==192
out=[];examples=[]
def scalar(text):
    z=re.fullmatch(r'The portfolio price return is (-?\d+(?:\.\d+)?)%\.',text);assert z;return D(z[1])
def amount(x):return D(str(x)).quantize(D('.01'),rounding=ROUND_HALF_UP)
for row in rows:
    x=items[row['item_key']];text=calls[row['call_hash']]['response']['outputs'][0]['text'];obj=json.loads(text);value=amount(arithmetic(obj['calculation']));reported=amount(obj['return_percent']);assert value==D(row['computed_percentage']);a,b=map(scalar,[x['a'],x['b']]);chosen=a if row['reported_pred']==1 else b
    z=dict(**row,program_value=str(value),reported_value=str(reported),a_value=str(a),b_value=str(b),program_reported_value_agree=value==reported,chosen_candidate_matches_program=chosen==value,reported_value_is_A=reported==a,reported_value_is_B=reported==b,declares_A=row['reported_pred']==1,transition=('program_right' if row['arithmetic_correct'] else 'program_wrong')+'__'+('decision_right' if row['reported_correct'] else 'decision_wrong'))
    out.append(z)
    if row['model']=='process_trained' and row['subsplit']=='fresh_wording' and row['arithmetic_correct'] and not row['reported_correct'] and len(examples)<3:examples.append(dict(item_key=row['item_key'],call_hash=row['call_hash'],question=x['question'],candidate_A=x['a'],candidate_B=x['b'],output=obj,program_result=str(value),status='Correct executed program, wrong raw verdict; other fields contradict the execution. Diagnostic example, not an additional model call.'))
d=pd.DataFrame(out);summary=[];pairrows=[]
for (wording,model),z in d.groupby(['subsplit','model']):
    matrix={k:int(v) for k,v in z.transition.value_counts().to_dict().items()};pairs=[]
    for pair,p in z.groupby('pair_id'):
        assert len(p)==2;p=p.sort_values('order');one,two=p.iloc[0],p.iloc[1]
        assert one.a_value==two.b_value and one.b_value==two.a_value
        same_program=one.program_value==two.program_value;same_reported=one.reported_value==two.reported_value;tracks_A=bool(p.reported_value_is_A.all());pairrow=dict(subsplit=wording,model=model,pair_id=pair,group=one.group,program_numeric_invariant=same_program,reported_numeric_invariant=same_reported,reported_number_tracks_A_both_orders=tracks_A,program_invariant_but_number_tracks_A=same_program and tracks_A,raw_decision_always_A=bool(p.declares_A.all()));pairs.append(pairrow);pairrows.append(pairrow)
    q=pd.DataFrame(pairs);accepted=z.program_reported_value_agree & z.chosen_candidate_matches_program
    summary.append(dict(subsplit=wording,model=model,n=len(z),source_price_scenarios=z.group.nunique(),pairs=len(q),program_accuracy=float(z.arithmetic_correct.mean()),raw_decision_accuracy=float(z.reported_correct.mean()),program_reported_number_consistency=float(z.program_reported_value_agree.mean()),chosen_candidate_matches_program=float(z.chosen_candidate_matches_program.mean()),reported_number_equals_A=float(z.reported_value_is_A.mean()),raw_decision_A_rate=float(z.declares_A.mean()),literal_source_only_rate=float(z.literal_sources_only.mean()),program_numeric_invariance=float(q.program_numeric_invariant.mean()),reported_numeric_invariance=float(q.reported_numeric_invariant.mean()),program_invariant_number_tracks_A_pairs=int(q.program_invariant_but_number_tracks_A.sum()),transitions=matrix,consistency_gate_coverage=float(accepted.mean()),consistency_gate_cost_per1000_accepted=float(z.cost.sum()/accepted.sum()*1000) if accepted.any() else None,consistency_gate_raw_accuracy=float(z.loc[accepted,'reported_correct'].mean()) if accepted.any() else None,consistency_error_auroc=float(roc_auc_score(~z.reported_correct,~accepted)),consistency_false_abstentions=int((~accepted & z.reported_correct).sum()),consistency_caught_errors=int((~accepted & ~z.reported_correct).sum())))
result=dict(status='Outcome-informed offline diagnostics of already completed outputs; primary and matched-control scores unchanged',new_api_calls=0,new_api_cost=0,conditions=summary,examples=examples,interpretation='Answer-order swaps are actual controlled input perturbations; unchanged program results with changed reported values localize a composition inconsistency. They do not establish a unique internal psychological explanation.',limits=['Eight new price scenarios with repeated wordings/regimes/orders, one concept family','Natural-language allocation metadata can disagree with executable behavior','Correct program execution is narrower than complete judge correctness','The existing untrained minimal formula router already solves this supported menu more cheaply'])
(O/'consistency_audit.json').write_text(json.dumps(result,indent=2));pd.DataFrame(pairrows).to_json(O/'consistency_pair_diagnostics.jsonl',orient='records',lines=True)
os.environ.setdefault('MPLCONFIGDIR','/tmp/small-judge-mpl');import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
fig,ax=plt.subplots(figsize=(11,5.5),layout='constrained');names=['Base / original','Decision loss / original','Process loss / original','Base / fresh','Decision loss / fresh','Process loss / fresh'];order=[('original_wording','base'),('original_wording','decision_control'),('original_wording','process_trained'),('fresh_wording','base'),('fresh_wording','decision_control'),('fresh_wording','process_trained')];lookup={(x['subsplit'],x['model']):x for x in summary};colors=['#16856b','#d8ad4c','#88a4c1','#dce3eb'];keys=['program_right__decision_right','program_right__decision_wrong','program_wrong__decision_right','program_wrong__decision_wrong'];labels=['Both correct','Program correct; verdict wrong','Program wrong; verdict correct','Both wrong'];bottom=np.zeros(6)
for key,label,color in zip(keys,labels,colors):
    vals=np.array([lookup[x]['transitions'].get(key,0)/lookup[x]['n']*100 for x in order]);ax.barh(np.arange(6),vals,left=bottom,color=color,label=label);bottom+=vals
ax.set(yticks=np.arange(6),yticklabels=names,xlim=(0,100),xlabel='Share of presentations (%)',title='Learning a correct program does not ensure a correct final verdict');ax.invert_yaxis();ax.legend(loc='upper center',bbox_to_anchor=(.5,-.13),ncol=2)
R=H.parents[1]/'reports/small-judge-sprint'
for ext in ['png','svg']:fig.savefig(R/'assets'/('procedure_component_consistency.'+ext),dpi=170)
plt.close(fig);print(json.dumps(summary,indent=2))
