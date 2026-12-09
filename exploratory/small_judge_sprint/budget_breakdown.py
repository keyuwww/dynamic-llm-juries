"""Auditable attribution of new token costs; no calls or billing mutations."""
import json,csv,collections
from pathlib import Path
H=Path(__file__).resolve().parent;O=H/'reproducibility';O.mkdir(exist_ok=True)
budget=json.loads((H/'final_budget_audit.json').read_text())
phases=collections.defaultdict(lambda:dict(successful_requests=0,input_tokens=0,output_tokens=0,cost_usd=0.))
seen=set()
for line in (H/'inference/calls.jsonl').open():
    r=json.loads(line);assert r['hash'] not in seen;seen.add(r['hash'])
    z=phases[r['meta']['phase']];z['successful_requests']+=1;z['cost_usd']+=r['cost'];z['input_tokens']+=r['response']['n_in'];z['output_tokens']+=r['response']['n_out']
training=collections.defaultdict(lambda:dict(reserved_steps=0,processed_tokens=0,cost_upper_usd=0.))
for line in (H/'distillation/training_ledger.jsonl').open():
    r=json.loads(line);z=training[r['variant']];z['reserved_steps']+=1;z['processed_tokens']+=r['tokens'];z['cost_upper_usd']+=r['cost_upper']
inference=[dict(phase=k,**v) for k,v in sorted(phases.items(),key=lambda kv:-kv[1]['cost_usd'])]
trains=[dict(variant=k,**v) for k,v in sorted(training.items(),key=lambda kv:-kv[1]['cost_upper_usd'])]
assert len(seen)==budget['unique_new_successful_calls']
assert abs(sum(r['cost_usd'] for r in inference)-budget['new_inference_gross_usd'])<1e-9
assert abs(sum(r['cost_upper_usd'] for r in trains)-budget['training_reserved_upper_usd'])<1e-9
out=dict(status='Offline reconciliation of unique saved calls and conservative training reservations; not an invoice',
         inference_by_phase=inference,training_by_variant=trains,
         successful_requests=len(seen),total_input_tokens=sum(r['input_tokens'] for r in inference),total_output_tokens=sum(r['output_tokens'] for r in inference),
         inference_gross_usd=budget['new_inference_gross_usd'],training_upper_usd=budget['training_reserved_upper_usd'],
         failed_attempt_reserve_usd=budget['failed_attempt_worst_token_reserve'],storage_forecast_usd=budget['total_storage_forecast'],total_forecast_usd=budget['total_finish_forecast'],
         limitations=['Phase attribution is mutually exclusive for new API costs; reports may reuse the same saved call across several analyses',
                      'Training is reserved upper-cost accounting and includes a known pre-dispatch reservation; do not interpret every reserved step as a completed optimizer update',
                      'A selected candidate training-only break-even excludes search, failed branches, storage, label creation and human/engineering effort',
                      'Historical cached judgments cost zero new credits to analyze but are charged at full all-member runtime cost in deployment comparisons'])
(O/'budget_breakdown.json').write_text(json.dumps(out,indent=2)+'\n')
for name,rows in [('inference_by_phase.csv',inference),('training_by_variant.csv',trains)]:
    with (O/name).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
print(json.dumps({k:v for k,v in out.items() if k not in ['inference_by_phase','training_by_variant','limitations']},indent=2))
