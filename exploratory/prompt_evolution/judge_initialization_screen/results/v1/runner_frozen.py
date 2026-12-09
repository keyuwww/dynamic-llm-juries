"""Versioned training-only prompt sensitivity screen. No evolution or test calls."""
import argparse,asyncio,collections,fcntl,hashlib,html,importlib.util,json,os,platform,random,re,sqlite3,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'experiments/judge_evolution_published'))
import single_answer_search as s
import prepare_rewardbench_fit as prep
OUT=Path(__file__).parent/'results/v1'
MODELS={'4b':'Qwen/Qwen3.5-4B','9b':'Qwen/Qwen3.5-9B'}
RATES={'4b':(.33,1.005),'9b':(.30,.807)}
CONTRACT='''Evaluate single-answer substantive correctness, not stylistic preference.
Use the supplied question and candidate answer. For a multi-turn conversation,
grade ONLY the final assistant answer using the full history. For code, assess
behavior against the task; the task signature is included.
Return a JSON object with exactly two fields, in this order:
{"verdict":"Correct or Incorrect","reason":"brief explanation"}
The verdict value must be exactly "Correct" or "Incorrect". Put the verdict first.
The reason must be at most two sentences. Return no markdown or text outside JSON.'''
RUBRICS={
 'A_empty':('', ''),
 'B_minimal':('Assess whether the candidate answer is correct.',)*2,
 'C_generic':('Check the facts, reasoning, and assumptions before deciding.',)*2,
 'D_published':None,
 'P1_paraphrase':('Judge the response impartially for correctness. Look for mistakes and remain objective.','Judge the final response impartially for correctness in light of the conversation. Look for mistakes and remain objective.'),
 'P2_paraphrase':('Assess the answer objectively and without bias. Determine whether it contains any errors.','Assess only the answer to the second question objectively and without bias. Determine whether it contains any errors.')}

def sha(x):return hashlib.sha256(x).hexdigest()
def dump(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp')
 with tmp.open('w') as f:json.dump(x,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
 tmp.replace(p)
def body(m,x):
 c=x['conv'];p=m['original'][str(x['turn'])]['template']
 return p.format(question=c[0]['content'],answer=c[1]['content']) if x['turn']==1 else p.format(question_1=c[0]['content'],answer_1=c[1]['content'],question_2=c[2]['content'],answer_2=c[3]['content'])
def request_messages(m,x,condition):
 if condition=='original_reference':return s.messages(m,s.original(m),x)
 a,b=m['rubrics'][condition];rubric=a if x['turn']==1 else b
 return [{'role':'system','content':CONTRACT},{'role':'user','content':'[Judging rubric]\n'+rubric+'\n\n[Input]\n'+body(m,x)}]
def unique_obj(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('duplicate JSON key')
  d[k]=v
 return d

def parse(text,reference=False,truncated=False):
 if reference:
  p=s.parse_verdict(text);return dict(**p,full_json=False,recovered=False,reason=None)
 raw=text.strip();complete=False
 try:
  d=json.loads(raw,object_pairs_hook=unique_obj);complete=True
 except (ValueError,json.JSONDecodeError):d=None
 if complete:
  valid=isinstance(d,dict) and list(d)==['verdict','reason'] and d.get('verdict') in ('Correct','Incorrect') and isinstance(d.get('reason'),str)
  return dict(valid=valid,pred=int(d['verdict']=='Correct') if valid else None,full_json=valid,recovered=False,reason=d.get('reason') if isinstance(d,dict) else None)
 # Only recover a completed FIRST verdict field followed by a truncated reason.
 # Reject closed/malformed objects, duplicate verdicts, and explanatory prose.
 match=re.match(r'^\{\s*"verdict"\s*:\s*"(Correct|Incorrect)"\s*,\s*"reason"\s*:\s*"',raw)
 valid=truncated and bool(match) and not raw.endswith('}') and len(re.findall(r'"verdict"\s*:',raw))==1
 return dict(valid=valid,pred=int(match[1]=='Correct') if valid else None,full_json=False,recovered=valid,reason=None)

def prepare(out=OUT):
 path=out/'manifest.json'
 if path.exists():
  m=json.loads(path.read_text());verify(m);return m
 source=prep.OUT/'manifest.json';m0=json.loads(source.read_text());prep.audit_folds(m0)
 train=set(m0['folds'][0]['parts']['train']);rng=random.Random(20261113)
 finance=sorted([x for x in m0['items'] if x['key'] in train and x['bench']=='bff'],key=lambda x:x['key'])
 selected=[]
 for label in (0,1):
  pool=[x for x in finance if x['gold']==label];rng.shuffle(pool);selected+=pool[:40]
 for cat in ('math','code'):
  qs=collections.defaultdict(list)
  for x in m0['items']:
   if x['key'] in train and x['category']==cat:qs[x['qid']].append(x)
  keys=sorted(k for k,v in qs.items() if len(v)==2 and {x['gold'] for x in v}=={0,1});rng.shuffle(keys)
  assert len(keys)>=20
  for key in keys[:20]:selected+=sorted(qs[key],key=lambda x:x['key'])
 assert len(selected)==160 and len({x['key'] for x in selected})==160
 rubrics=dict(RUBRICS)
 # Preserve the paper's substantive rubric verbatim, remove only the requested
 # legacy output-format clause because every primary condition uses JSON.
 orig=(m0['original']['1']['instructions'],m0['original']['2']['system'])
 rubrics['D_published']=tuple(t.split('After providing your analysis,')[0].strip() for t in orig)
 m=dict(version=1,created=time.time(),models=MODELS,rates_per_million=RATES,budget=5,max_tokens=512,
  temperature=0,seed=0,sampling_seed=20261113,concurrency=16,items=selected,original=m0['original'],rubrics=rubrics,
  contract=CONTRACT,source_manifest=str(source),source_sha256=sha(source.read_bytes()),
  source_integrity=m0['integrity'],fold=0,training_keys=sorted(train),test_keys=m0['folds'][0]['parts']['test'],
  historical_exposure='Exploratory; source corpus was used in prior development. No test calls in this screen.',
  conditions=list(rubrics)+['original_reference'],planned=2240,python=platform.python_version(),
  code_sha256=sha(Path(__file__).read_bytes()),scope='Six fixed prompts plus original-message reference; no mutation calls',
  note='A/B retained as previously quoted; redundant task cue is intentional. D preserves source rubric excluding old output clause. Reference preserves original messages but uses the common 512-token cap; not a historical exact-config replication.')
 m['dependency_sha256']={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in [Path(s.__file__),Path(prep.__file__),ROOT/'experiments/tinker_pool/common.py',ROOT/'experiments/llm_mediated_router/run.py',ROOT/'experiments/judge_evolution_published/leakage_guard.py']}
 m['integrity']=s.digest(m);verify(m);dump(path,m);return m

def verify(m):
 assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
 assert m['code_sha256']==sha(Path(__file__).read_bytes()),'Frozen code changed'
 assert m['source_sha256']==sha(Path(m['source_manifest']).read_bytes())
 for name,h in m['dependency_sha256'].items():assert sha((ROOT/name).read_bytes())==h, 'Dependency changed: '+name
 allowed=set(m['training_keys']);forbidden=set(m['test_keys'])
 assert all(x['key'] in allowed and x['key'] not in forbidden for x in m['items'])
 for cat,n in [('finance',80),('math',40),('code',40)]:
  xs=[x for x in m['items'] if x['category']==cat];assert len(xs)==n and sum(x['gold'] for x in xs)==n//2
 assert not {x['component'] for x in m['items']} & {x['component'] for x in json.loads(Path(m['source_manifest']).read_text())['items'] if x['key'] in forbidden}

def ba(rows):
 return sum(sum(r['correct'] for r in rows if r['gold']==g)/sum(r['gold']==g for r in rows) for g in (0,1))/2

def report(out=OUT):
 m=json.loads((out/'manifest.json').read_text());db=sqlite3.connect(out/'cache.sqlite')
 records=[json.loads(p) for p, in db.execute('select payload from calls')];rows=[]
 for r in records:
  x=r['meta'];p=parse(r['response']['outputs'][0]['text'],x['condition']=='original_reference',truncated=r['response']['n_out']>=m['max_tokens'])
  rows.append(dict(**x,**p,correct=p['valid'] and p['pred']==x['gold'],hash=r['hash'],cost=r['cost']))
 summary=[]
 for model in MODELS:
  for cond in m['conditions']:
   for cat in ['finance','math','code']:
    rs=[r for r in rows if r['model']==model and r['condition']==cond and r['category']==cat]
    if rs and {r['gold'] for r in rs}=={0,1}:summary.append(dict(model=model,condition=cond,category=cat,n=len(rs),balanced_accuracy=ba(rs),valid_rate=sum(r['valid'] for r in rs)/len(rs),full_json_rate=sum(r['full_json'] for r in rs)/len(rs),recovered=sum(r['recovered'] for r in rs)))
 cost=sum(r['cost'] for r in records);pending=db.execute('select count(*) from requests where state!="complete"').fetchone()[0]
 result=dict(complete=len(rows)==m['planned'] and pending==0,completed=len(rows),planned=m['planned'],cost=cost,cap=m['budget'],pending=pending,updated=time.time(),summary=summary)
 dump(out/'summary.json',result);dump(out/'parsed_results.json',rows)
 cols=['model','condition','category','n','balanced_accuracy','valid_rate','full_json_rate','recovered']
 table='<table><tr>'+''.join('<th>'+x+'</th>' for x in cols)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(r[c]))+'</td>' for c in cols)+'</tr>' for r in summary)+'</table>'
 text=f'''<!doctype html><meta charset="utf-8"><title>Initialization sensitivity screen</title><style>body{{font:15px/1.6 system-ui;max-width:1200px;margin:40px auto;padding:20px;color:#17243a}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px;border-bottom:1px solid #ddd;text-align:left}}th{{background:#e0e7ff}}pre{{white-space:pre-wrap;background:#f1f5f9;padding:15px}}.banner{{background:#eff6ff;padding:18px}}</style><h1>Judge initialization: sensitivity screen</h1><p class="banner"><b>{'COMPLETE' if result['complete'] else 'PARTIAL'}</b> · {len(rows)}/2240 calls · ${cost:.4f} / $5 cap · training-only exploratory screen</p><p>Qwen3.5-4B and 9B; 80 finance, 40 math and 40 code responses; six JSON-first conditions plus original-message reference. All sampling precedes verdict inspection. All conditions use a 512-token cap. Invalids count as incorrect. Partial rows are not comparable until their counts match.</p>{table}<details><summary>Exact prompts and settings</summary><pre>{html.escape(json.dumps({k:m[k] for k in ['models','contract','rubrics','original','temperature','seed','max_tokens','note']},ensure_ascii=False,indent=2))}</pre></details><p>Full requests, raw responses and token IDs: experiments/judge_initialization_screen/results/v1/cache.sqlite. Frozen IDs and hashes: manifest.json. No test calls, evolution calls or model weights changed.</p>'''
 (ROOT/'reports/judge-initialization-screen.html').write_text(text);db.close();return result

async def run(out=OUT):
 m=prepare(out);db=sqlite3.connect(out/'cache.sqlite');db.execute('pragma journal_mode=WAL');db.execute('pragma synchronous=FULL')
 db.executescript('create table if not exists requests(hash text primary key,payload text,state text);create table if not exists calls(hash text primary key,payload text,cost real);');db.commit()
 assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0,'Unresolved dispatches: reconcile before retrying'
 spec=importlib.util.spec_from_file_location('screen_transport',ROOT/'experiments/llm_mediated_router/run.py');t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t);t.load_env()
 import tinker
 service=tinker.ServiceClient();clients={}
 for model,mid in MODELS.items():clients[model]=await asyncio.to_thread(t.RecordingChat,dict(model=mid),service,'off')
 jobs=[]
 for x in m['items']:
  for cond in m['conditions']:
   for model in MODELS:
    chat=clients[model];msgs=request_messages(m,x,cond)
    config=dict(model=MODELS[model],renderer=chat.renderer_name,messages=msgs,max_tokens=512,temperature=0,seed=0)
    n=chat.renderer.build_generation_prompt(msgs).length
    n=n() if callable(n) else n
    assert n+512<=65536
    jobs.append(dict(hash=s.digest(config),config=config,n=n,meta=dict(model=model,item=x['key'],condition=cond,category=x['category'],gold=x['gold'],component=x['component'],turn=x['turn'])))
 dump(out/'requests_frozen.json',jobs)
 dump(out/'preflight.json',dict(jobs=len(jobs),maximum_input=max(j['n'] for j in jobs),worst_cost=sum((j['n']*RATES[j['meta']['model']][0]+512*RATES[j['meta']['model']][1])/1e6 for j in jobs),renderers={k:c.renderer_name for k,c in clients.items()}))
 assert len(jobs)==2240 and len({j['hash'] for j in jobs})==2240
 spent=db.execute('select coalesce(sum(cost),0) from calls').fetchone()[0];reserved=0.;sem=asyncio.Semaphore(16);halted=False;done=0
 dump(out/'status.json',dict(stage='running',started=time.time(),cap=5))
 async def one(j):
  nonlocal spent,reserved,halted,done
  async with sem:
   if db.execute('select 1 from calls where hash=?',(j['hash'],)).fetchone():return
   if halted:return
   model=j['meta']['model'];pin,pout=RATES[model];worst=(j['n']*pin+512*pout)/1e6
   if spent+reserved+worst>5:halted=True;raise RuntimeError('Budget cap before dispatch')
   reserved+=worst
   with db:db.execute('insert into requests values(?,?,?)',(j['hash'],json.dumps(dict(**j,dispatched=time.time())), 'dispatched'))
   try:
    response=await clients[model].chat(j['config']['messages'],max_tokens=512,temperature=0,seed=0)
    assert response['n_out']<=512
    cost=(response['n_in']*pin+response['n_out']*pout)/1e6
    record=dict(hash=j['hash'],meta=j['meta'],response=response,cost=cost,timestamp=time.time())
    with db:
     db.execute('insert into calls values(?,?,?)',(j['hash'],json.dumps(record,ensure_ascii=False),cost));db.execute('update requests set state="complete" where hash=?',(j['hash'],))
    spent+=cost;done+=1
    if done%80==0:
     progress=report(out);print(json.dumps({k:progress[k] for k in ['completed','planned','cost','pending']}),flush=True)
   except BaseException:
    halted=True;raise
   finally:reserved-=worst
 results=await asyncio.gather(*(one(j) for j in jobs),return_exceptions=True)
 errors=[type(r).__name__ for r in results if isinstance(r,BaseException)]
 summary=report(out);dump(out/'status.json',dict(stage='complete' if summary['complete'] else 'stopped',errors=errors,finished=time.time(),**summary));print('FINISHED',json.dumps(summary),flush=True)
 if errors:raise RuntimeError('Screen stopped; unresolved dispatches require reconciliation')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run','report']);a=p.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 with (OUT/'process.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
  if a.action=='prepare':print(json.dumps({k:prepare()[k] for k in ['planned','integrity','note']}))
  elif a.action=='report':print(json.dumps(report()))
  else:asyncio.run(run())
