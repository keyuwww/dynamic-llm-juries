"""Zero-new-call paired reference diagnostic, development families only.
Reference availability is privileged information, not a deployable reference-free improvement.
"""
import json,sys,hashlib
from pathlib import Path
import pandas as pd
H=Path(__file__).parent;sys.path.insert(0,str(H));from report_development import interval
from playbook import e
O=H/'reference_audit';O.mkdir(exist_ok=True);m=json.loads((H/'finance_cv/manifest.json').read_text());dev={x['key']:x for part in m['parts'].values() for x in part};assert len(dev)==746;source=H.parents[1]/'experiments/tinker_pool/bffpair_results_max4096/judgments.jsonl';rows=[]
for r in e.readjsonl(source):
 if r['item_id'] not in dev or r['condition'] not in ['none','human']:continue
 x=dev[r['item_id']];assert int(r['gold'])==x['gold'];valid=bool(r['n_parsed']);pred=int((r.get('vote_share') or 0)>.5) if valid else None;rows.append(dict(model=r['judge'],condition=r['condition'],bench='bffpair',item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],pred=pred,valid=valid,correct=pred==x['gold'],cost=r['cost'],n_in=r['n_in'],n_out=r['n_out']))
d=pd.DataFrame(rows);assert not d.duplicated(['model','condition','item_key']).any();out=[]
for model,z in d.groupby('model'):
 a=z[z.condition=='none'];b=z[z.condition=='human'];assert len(a)==len(b)==746;delta,lo,hi=interval(b,a);out.append(dict(model=model,n=746,groups=49,none_accuracy=float(a.correct.mean()),reference_accuracy=float(b.correct.mean()),delta=float(delta),delta_group95=[float(lo),float(hi)],none_cost_per1000=float(a.cost.mean()*1000),reference_cost_per1000=float(b.cost.mean()*1000),source_cost_basis='historical recorded configuration/rates; reference construction excluded',new_api_cost=0))
audit=json.loads((H/'source_label_audit/audit.json').read_text());labels={r['item_key']:r['audited_gold'] for r in audit['auxiliary_item_labels']};review=d[d.item_key.isin(labels)].copy();review['audited_correct']=review.pred==review.item_key.map(labels);case=review.groupby(['model','condition']).agg(official_agreement=('correct','mean'),audited_arithmetic_agreement=('audited_correct','mean'),n=('correct','size')).reset_index();d.to_json(O/'development_predictions.jsonl',orient='records',lines=True);pd.DataFrame(out).to_json(O/'metrics.json',orient='records',indent=2);case.to_json(O/'portfolio_case_metrics.json',orient='records',indent=2);(O/'provenance.json').write_text(json.dumps(dict(source=str(source),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),new_calls=0,primary_unused=True,selection='All49nonprimaryfinancefamilies; two explicitly audited pairs reported separately',limitations='Historical prompt intervention; reference text may contain errors. Not a reference-free deployment result; targeted audit cannot estimate overall label noise.'),indent=2));print(pd.DataFrame(out).to_string(index=False));print(case.to_string(index=False))
