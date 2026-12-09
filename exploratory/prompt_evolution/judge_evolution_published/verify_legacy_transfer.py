"""Offline verification of the separately frozen legacy method."""
import json
import transfer_legacy as t
p=t.OUT
m=json.loads((p/'manifest.json').read_text());s=json.loads((p/'run_status.json').read_text());assert s['complete']
rows=t.r.readjsonl(p/'evaluations.jsonl');calls={r['hash']:r for r in t.r.readjsonl(p/'calls.jsonl')};requests={r['hash']:r for r in t.r.readjsonl(p/'requests.jsonl')};assert set(calls)<=set(requests)
historical_requests={r['hash']:r for r in t.r.readjsonl(t.OLD/'requests.jsonl')};historical_evaluations=t.r.readjsonl(t.OLD/'evaluations.jsonl')
for b,c in m['candidates'].items():
 old=json.loads((t.OLD/f'frozen_{b}.json').read_text())['winners']['workflow'];assert c['first']==old['first'] and c['final']==old['final'];items={x['key']:x for x in m['test_parts'][b]}
 prior=next(r for r in historical_evaluations if r['bench']==b and r['phase']=='test' and r['candidate']==old['id']);current=next(r for r in rows if r['bench']==b)
 for historical_hash,current_hash in zip(prior['call_hashes'],current['call_hashes']):assert historical_requests[historical_hash]['config']['messages'][0]['content']==requests[current_hash]['config']['messages'][0]['content']
 for model in t.r.MODELS:
  rs=[r for r in rows if r['bench']==b and r['model']==model];assert len(rs)==len(items);assert {r['item_key'] for r in rs}==set(items)
 for r in [r for r in rows if r['bench']==b]:
  x=items[r['item_key']];h1,h2=r['call_hashes'];evidence=calls[h1]['response']['outputs'][0]['text'];assert requests[h1]['config']['messages']==t.messages(c,x);assert requests[h2]['config']['messages']==t.messages(c,x,evidence);parsed=t.r.base.parsefinal(calls[h2]['response']['outputs'][0]['text']);assert parsed['pred']==r['pred'] and parsed['valid']==r['valid'];assert r['correct']==(r['pred']==x['gold']);assert all(calls[h]['timestamp']>=m['frozen_at'] for h in [h1,h2]);assert requests[h1]['config']['max_tokens']==4096 and requests[h2]['config']['max_tokens']==8192;assert abs(r['cost']-sum(calls[h]['cost'] for h in [h1,h2]))<1e-10
assert abs(s['known_cost']-sum(c['cost'] for c in calls.values()))<1e-9
result=dict(passed=True,final_predictions=len(rows),unique_calls=len(calls),known_cost=s['known_cost'],checks=['Full system prompts byte-identical to historical actual test requests','Three models on both identical benchmark test sets','Exact prompt reconstruction with complete contexts and no human labels','Native legacy parser and score reproduction','Freeze precedes every legacy inference call','Current equal token allowances','Token-cost reconciliation']);t.r.dump(p/'verification.json',result);print(json.dumps(result,indent=2))
