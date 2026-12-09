"""Validate frozen inputs, complete response coverage and v1 preservation."""
import hashlib,json
from pathlib import Path
import run
P=run.HERE/'results/matched_original_prompt_v2'
def read(f):return json.loads(f.read_text())
def main():
 a=read(P/'execution_authorization.json');manifest=read(P/'manifest.json');requests=read(P/'requests.json');raw={r['request_hash']:r for r in map(json.loads,(P/'responses.jsonl').read_text().splitlines())};status=read(P/'run_status.json')
 assert status['complete'] and set(raw)==set(requests) and not status['failed'] and not status['budget_skips']
 assert all(hashlib.sha256((P/f).read_bytes()).hexdigest()==h for f,h in a['sha256'].items())
 assert all(hashlib.sha256((P.parent/f).read_bytes()).hexdigest()==h for f,h in a['historical_artifact_sha256'].items())
 old=read(P.parent/'validation_combined_v1/manifest.json');assert old['splits']==manifest['splits'];assert len(old['cases'])==len(manifest['cases'])
 for x,y in zip(old['cases'],manifest['cases']):
  assert all(x[k]==y[k] for k in x if k!='request_hash');assert x['request_hash']==y['previous_request_hash']
  current=requests[y['request_hash']]['messages'][-1]['content'].split('CURRENT ITEM (no human label supplied)\n')[-1];assert 'HUMAN PREFERENCE:' not in current
 for h,r in raw.items():
  assert sum(len(s['tokens']) for s in r['response']['raw_response']['sequences'])==r['response']['n_out']
  assert abs(r['cost']-(r['response']['n_in']*.33+r['response']['n_out']*.84)/1e6)<1e-10
 cost=sum(r['cost'] for r in raw.values());assert cost<=a['new_budget_cap']
 audit=dict(complete=True,unique_requests=len(raw),appearances=len(manifest['cases']),new_cost=cost,cap=a['new_budget_cap'],inputs_unchanged=True,v1_artifacts_unchanged=True,splits_and_examples_unchanged=True,current_reference_labels_hidden=True,raw_output_token_accounting_verified=True,invalid_unique=sum(not r['valid'] for r in raw.values()),unclean_unique=sum(not r['response']['outputs'][0]['clean'] for r in raw.values()),provider_failures=0)
 run.dump(P/'completion_audit.json',audit);print(json.dumps(audit,indent=2))
if __name__=='__main__':main()
