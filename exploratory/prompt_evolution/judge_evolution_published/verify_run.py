"""Offline integrity checks; never dispatches model calls."""
import importlib.util,json
from pathlib import Path
H=Path(__file__).resolve().parent;P=H/'results/v4'
spec=importlib.util.spec_from_file_location('published',H/'run_published.py');runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
def read(p):return json.loads(p.read_text())
def lines(p):return [json.loads(l) for l in p.open()]
def main():
 status=read(P/'run_status.json');assert status['complete'] and status['diagnostics_complete'];m=read(P/'manifest.json');gate=read(P/'freeze_gate.json');calls={r['hash']:r for r in lines(P/'calls.jsonl')};requests={r['hash']:r for r in lines(P/'requests.jsonl')};rows=lines(P/'evaluations.jsonl');assert set(calls)<=set(requests)
 expected=0
 for b in ['bffpair','alpacafarm']:
  parts={phase:m['parts'][b+'/'+phase] for phase in ['search','validation','test']};groups=[{x['group'] for x in v} for v in parts.values()];assert not groups[0]&groups[1] and not groups[0]&groups[2] and not groups[1]&groups[2]
  candidates={c['id']:c for c in read(P/f'candidates_{b}.json')};assert len(candidates)==5 and 'original' in candidates;frozen=read(P/f'frozen_{b}.json');assert runner.sha(frozen['winners'])==gate['winner_hashes'][b]
  assert frozen['frozen_at']<=gate['timestamp'];ids={'original'}|{c['id'] for c in frozen['winners'].values()}
  diagnostic=read(P/'diagnostic_frozen_alpacafarm.json') if b=='alpacafarm' else None
  if diagnostic:ids |= {c['id'] for c in diagnostic['winners'].values()}
  for model in runner.MODELS:
   for cid in ids:
    rs=[r for r in rows if r['bench']==b and r['phase']==('diagnostic_test' if diagnostic and cid!='original' else 'test') and r['model']==model and r['candidate']==cid];assert {r['item_key'] for r in rs}=={x['key'] for x in parts['test']};assert len(rs)==len(parts['test']);expected+=len(rs)
  for r in [r for r in rows if r['bench']==b]:
   x=next(x for x in parts['search' if r['phase']=='feasibility' else 'test' if r['phase']=='diagnostic_test' else r['phase']] if x['key']==r['item_key']);c=candidates[r['candidate']];hs=r['call_hashes'];assert len(hs)==(1 if c['flow']=='single' else 2);evidence=calls[hs[0]]['response']['outputs'][0]['text'] if len(hs)==2 else None
   assert requests[hs[-1]]['config']['messages']==runner.messages(c,x,evidence)
   parsed=runner.parse(calls[hs[-1]]['response']['outputs'][0]['text'],b);assert parsed['pred']==r['pred'] and parsed['valid']==r['valid'];assert r['correct']==(r['pred']==r['gold']);assert x['gold']==r['gold'];assert abs(sum(calls[h]['cost'] for h in hs)-r['cost'])<1e-10
   if r['phase'] in ['test','diagnostic_test']:
    assert all(calls[h]['timestamp']>=gate['timestamp'] for h in hs)
    if diagnostic:assert all(calls[h]['timestamp']>=diagnostic['frozen_at'] for h in hs)
  for q in requests.values():
   if q['meta']['phase'] in ['optimizer','optimizer_repair'] and q['meta']['bench']==b:
    payload=json.loads(q['config']['messages'][1]['content']);allowed={x['body'] for x in parts['search']};assert all(e['input'] in allowed for parent in payload['feedback'] for e in parent['examples'])
 assert abs(sum(c['cost'] for c in calls.values())-status['known_cost'])<1e-8
 test=[r for r in rows if r['phase'] in ['test','diagnostic_test']];assert len(test)==expected
 result=dict(passed=True,cached_calls=len(calls),unique_test_predictions=len(test),checks=['Disjoint source groups and paired order coverage','Both benchmarks frozen before all test calls','All selected procedures covered on all three models','Optimizer feedback restricted to search examples','Exact inference-message reconstruction without current labels','Saved verdict parser and accuracy reproduction','Per-call and per-item cost reconciliation']);(P/'verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
