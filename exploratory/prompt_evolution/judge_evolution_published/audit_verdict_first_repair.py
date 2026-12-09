import pathlib,sqlite3,json,zlib,sys,re
sys.path.insert(0,'experiments/judge_evolution_published');import single_answer_search as s;import run_rewardbench_fit as r;import test_verdict_first_repair as v
p=r.OUT;m=json.loads((p/'manifest.json').read_text());lookup={x['key']:x for x in m['items']};db=sqlite3.connect(str(v.OUT/'cache.sqlite'));states={f.stem:json.loads(f.read_text()) for f in (p/'searches').glob('*.json')};checks=0;means={k:[] for k in ['original','evolved']}
for f in range(5):
 run=f'rewardbench_reasoning__fold{f}__guided_batch_4x3'
 for kind in ['original','evolved']:
  rows=json.loads((v.OUT/'evaluations'/f'fold{f}__{kind}__verdict_first.json').read_text());candidate=s.original(m) if kind=='original' else states[run]['frozen'];allowed=set(m['folds'][f]['parts']['test']);totals={cat:{g:[0,0] for g in [0,1]} for cat in ['math','code']}
  assert len({x['item'] for x in rows})==len(rows)
  for row in rows:
   key=row['item'];x=lookup[key];assert key in allowed and row['gold']==x['gold'] and row['component']==x['component']
   req=json.loads(zlib.decompress(db.execute('select payload from requests where hash=?',(row['hash'],)).fetchone()[0]));call=json.loads(zlib.decompress(db.execute('select payload from calls where hash=?',(row['hash'],)).fetchone()[0]));cfg=req['config'];assert s.digest(cfg)==row['hash']==call['hash'];assert cfg['model']=='Qwen/Qwen3.5-9B' and cfg['renderer']=='qwen3_5_disable_thinking' and cfg['max_tokens']==384 and cfg['temperature']==0 and cfg['seed']==0
   assert cfg['messages']==s.messages(m,v.compile_prompt(candidate),x)
   text=call['response']['outputs'][0]['text'];first=text.strip().splitlines()[0].strip() if text.strip() else '';valid=first.casefold() in ['correct','incorrect'];pred=1 if first.casefold()=='correct' else 0 if first.casefold()=='incorrect' else None
   assert valid==row['valid'] and pred==row['pred'] and row['correct']==(valid and pred==x['gold'])
   totals[x['category']][x['gold']][0]+=int(row['correct']);totals[x['category']][x['gold']][1]+=1;checks+=1
  independent=sum(totals[cat][g][0]/totals[cat][g][1] for cat in ['math','code'] for g in [0,1])/4;assert abs(independent-r.metric(rows,'rewardbench_reasoning'))<1e-12;means[kind].append(independent)
result=dict(passed=True,item_checks=checks,request_hashes_verified=True,messages_and_model_settings_verified=True,fold_and_gold_alignment_verified=True,independent_first_line_parser_agrees=True,independent_macro_scores={k:100*sum(v)/5 for k,v in means.items()},design_issues=['new instructions appended rather than replacing prior format instructions','output cap changed from 8192 to 384'])
(v.OUT/'independent_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
