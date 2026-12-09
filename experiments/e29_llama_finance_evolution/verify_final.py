"""Verify completed artifacts against the frozen protocol; no model calls."""
import json,time,hashlib
from prepare import HERE,read,digest,save
from run import base,messages,score,metric

def main():
 m=read(HERE/'manifest.json');assert m['integrity']==digest({k:v for k,v in m.items() if k!='integrity'})
 assert read(HERE/'status.json')['state']=='primary_complete'
 freeze=read(HERE/'freeze.json');assert len(freeze['searches'])==6
 cache={r['hash']:r for r in map(json.loads,(HERE/'calls.jsonl').read_text().splitlines())}
 dispatch={}
 for d in map(json.loads,(HERE/'dispatches.jsonl').read_text().splitlines()):
  for h in d['hashes']:dispatch.setdefault(h,d['time'])
 counts=[];test_hashes=set()
 for entry in freeze['searches']:
  s=read(HERE/'searches'/f'{entry["run"]}.json')
  assert len(s['rounds'])==20 and s['frozen']==entry['prompt'] and s['frozen_at']<=freeze['time']
  parts=m['parts'][s['bench']];groups=[{x['group'] for x in xs} for xs in parts.values()]
  assert all(not groups[i]&groups[j] for i in range(3) for j in range(i))
  by={x['id']:x for xs in parts.values() for x in xs};items=parts['test']
  results=read(HERE/'evaluations'/s['run']/'final-test.json')
  candidates=[base(m,s['bench'])]+([s['frozen']] if s['frozen']['id']!='original' else [])
  assert set(results)=={c['id'] for c in candidates}
  for c in candidates:
   rows=results[c['id']];assert [r['item'] for r in rows]==[x['id'] for x in items]
   for r,x in zip(rows,items):
    job=dict(messages=messages(m,c,x,by),max_tokens=2048,temperature=0,seed=0,model=m['model'],revision=m['revision'],backend='vllm-0.33.0-bf16',context=32768)
    h=digest(job);assert r['hash']==h and h in cache
    assert dispatch[h]>=freeze['time'],'A test request preceded global selection freeze'
    rescored=score(cache[h]['text'],x)
    assert r['gold']==x['gold'] and r['correct']==rescored['correct'] and r['valid']==rescored['valid']
    test_hashes.add(h)
   counts.append(dict(run=s['run'],prompt=c['id'],n=len(rows),score=metric(rows,s['bench'])))
 bill=read(HERE/'billing.json');assert bill['total_estimate']<=20 and bill['optimizer_estimate']<=.5
 save(HERE/'verification.json',dict(passed=True,time=time.time(),completed_searches=6,generations=120,unique_held_out_requests=len(test_hashes),estimated_usd=bill['total_estimate'],checks=['All six selections frozen before every test dispatch','No source groups shared across train/validation/test','Exact request hashes match frozen prompts, inputs, model and decoding settings','Every saved test score independently recomputed from its raw output','All expected test items present in every comparison','Cumulative estimated budget below $20'],results=counts,code_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ['run.py','prepare.py','verify_final.py']}))
 print('Verified six searches, 120 generations, and',len(test_hashes),'unique held-out requests.')
if __name__=='__main__':main()
