"""Offline conservative new-spend and preservation audit for this sprint only."""
import json,collections,datetime,hashlib
from pathlib import Path
H=Path(__file__).parent
read=lambda p:[json.loads(s) for s in p.open()] if p.exists() else []
calls=read(H/'inference/calls.jsonl');assert len({r['hash'] for r in calls})==len(calls),'Duplicate new-call hashes need reconciliation'
ni=sum(r['cost'] for r in calls);train=read(H/'distillation/training_ledger.jsonl');nt=sum(r['cost_upper'] for r in train);inventory=json.loads((H/'distillation/checkpoint_inventory.json').read_text());ret=json.loads((H/'distillation/retention_reconciliation.json').read_text());days={r['path']:r['retention_days'] for r in ret['records']};source_inventory=[r for r in inventory if '/external_weights/' not in r['tinker_path']];storage=sum((r['size_bytes'] or 0)/1e9*.1*days[r['tinker_path']]/30 for r in source_inventory);archives=read(H/'distillation/archive_ledger.jsonl');export_storage=sum(sum(f['size'] for f in r['files'])/1e9*.1*r.get('cloud_export_retention_days',7)/30 for r in archives);forecast=storage+export_storage
warmup_storage=sum((r['size_bytes'] or 0) for r in source_inventory)/1e9*.1/30
# TTL reconciliation restarts source-checkpoint retention. Reserve one full source
# inventory day for all already elapsed storage (the sprint is only ten hours).
# External exports are not reset; their full original TTL already covers elapsed time.
forecast+=warmup_storage
for row in archives:
 folder=Path(row['local_folder'])
 for f in row['files']:
  p=folder/f['relative'];assert p.stat().st_size==f['size'];assert hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256']
status=[]
for p in (H/'distillation').glob('*/status.json'):
 r=json.loads(p.read_text())
 if r.get('complete') and r.get('model_id'):status.append(r)
primary=json.loads((H/'primary/preflight.json').read_text());primary_remaining=0 if (H/'primary/status.json').exists() and json.loads((H/'primary/status.json').read_text()).get('complete') else primary['total_one_token_cost'];failures=read(H/'inference/failures.jsonl');out=dict(asof_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),unique_new_successful_calls=len(calls),new_inference_gross_usd=ni,training_reserved_upper_usd=nt,completed_training_runs=len(status),locally_archived_adapters=len(archives),cloud_only_adapters=4,source_checkpoint_storage_forecast=storage,temporary_export_storage_forecast=export_storage,total_storage_forecast=forecast,total_recorded_and_storage_forecast=ni+nt+forecast,remaining_frozen_primary_exact_cost=primary_remaining,primary_fallback_allowance=.05 if primary_remaining else 0,total_finish_forecast=ni+nt+forecast+primary_remaining+(.05 if primary_remaining else 0),hard_caps=dict(inference=12,training=7,storage_unknown=1,total=20),api_failure_types=dict(collections.Counter(r['type'] for r in failures)),assumptions=['Gross full-token sampling rates; cache discounts not used to expand budget','Custom-loss training reserved at twice standard processed-token rate','Includes a known pre-dispatch training reservation conservatively','Storage uses full TTL from reconciliation plus full export retention; decimal GB and30daymonth at.10/GB-month','Original experiment spending excluded; historical cached calls incur zero new API expense','Not an invoice; storage/unknown allowance retains buffer above the projected retained storage'])
requests={r['hash']:r for r in read(H/'inference/requests.jsonl')};failed_reserve=0
success_hashes={r['hash'] for r in calls};failure_hashes={r['hash'] for r in failures}
orphaned=set(requests)-success_hashes-failure_hashes
assert not orphaned and not success_hashes-set(requests)
out['request_ledger_integrity']=dict(unique_requests=len(requests),unique_successful_responses=len(success_hashes),explicit_failed_attempt_records=len(failures),unique_failed_request_hashes=len(failure_hashes),failed_hashes_later_completed_successfully=len(failure_hashes&success_hashes),requests_without_success_or_recorded_failure=len(orphaned),successes_without_saved_request=0)
for failure in failures:
 request=requests[failure['hash']];assert failure['meta']['phase']=='AB_probability_train_pilot'
 # All three were 4B score-API validation/serialization errors. Reserve full requested
 # work anyway; do not assert that server-side failures are certainly unbilled.
 failed_reserve+=(request['exact_input_tokens']*.33+request['config']['max_tokens']*1.005)/1e6
out.update(failed_attempt_worst_token_reserve=failed_reserve,elapsed_storage_one_day_reserve=warmup_storage,total_recorded_and_storage_forecast=ni+nt+forecast+failed_reserve,total_finish_forecast=out['total_finish_forecast']+failed_reserve)
out['assumptions'].append('Three failed scoring attempts additionally reserved at their full requested token cost; this is conservative, not evidence they were billed')
out['assumptions'].append('Adds one full source-inventory day to cover storage elapsed before the latest TTL reset; exports use full original TTL without reset')
amendment=H/'budget_amendment.json';caps=json.loads(amendment.read_text())['new_caps'] if amendment.exists() else dict(inference=12,training=7,storage_unknown=1);out['hard_caps']=dict(caps,total=20)
assert abs(sum(caps.values())-20)<1e-8
assert ni+failed_reserve<=caps['inference']+1e-8 and nt<=caps['training']+1e-8 and forecast<=caps['storage_unknown']+1e-8 and out['total_finish_forecast']<=20+1e-8
(H/'final_budget_audit.json').write_text(json.dumps(out,indent=2));(H/'distillation/storage_forecast.json').write_text(json.dumps(dict(total_projected_storage_usd=forecast,source_projected_storage_usd=storage,export_projected_storage_usd=export_storage,elapsed_source_storage_reserve=warmup_storage,archived_models=len(archives),source_checkpoints=len(source_inventory),cloud_only_refit_days=180,assumption=out['assumptions'][3]),indent=2));print(json.dumps(out,indent=2))
