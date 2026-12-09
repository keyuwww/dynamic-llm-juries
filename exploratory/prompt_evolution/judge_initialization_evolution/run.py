"""Initialization evolution pilot: 2 judges x 2 tasks x 4 starts x 3 seeds.
All winners freeze before any evaluation-partition calls. Cache exact requests.
"""
import argparse,asyncio,collections,fcntl,hashlib,html,json,os,random,re,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'experiments/judge_evolution_published'))
sys.path.insert(0,str(ROOT/'experiments/judge_initialization_screen'))
import single_answer_search as s
import run_verdict_last as screen
import prepare_rewardbench_fit as prep
from leakage_guard import normalize
from engine import Engine,MODELS,RATES
OUT=HERE/'results/v1';STARTS=['A_empty','B_minimal','C_generic','D_published'];SEEDS=[11,22,33]
MUTATE='''Improve only the supplied mutable judging rubric for single-answer correctness.
The runner fixes task definition, verdict labels, input formatting and turn scope.
There are two rubric fields:
- turn1_rubric grades the assistant answer to the first user question; the runner
  supplies that question and candidate answer.
- turn2_rubric grades ONLY the final assistant answer in a two-turn conversation;
  the full conversation is supplied, and earlier turns are context, not targets.
Both fields are instructions, not questions, answers, input templates or outputs.
They are inserted in the USER message after a common SYSTEM task contract.
Each example uses ONE field and one normal judge call. RewardBench uses turn1;
BFF uses its recorded turn. The runner may make a verdict-only continuation if
analysis reaches the token cap without a usable final verdict; do not design
additional calls or tools. The common contract requests analysis followed by a
final [[Correct]] or [[Incorrect]], with no JSON requirement for the judge.
Use only supplied labeled TRAINING examples to learn general checking procedures.
Do not copy example-specific questions, answers, labels, numbers, item IDs or
reference solutions. Do not request tools, retrieval or weight changes.
You may rewrite, add or remove rubric instructions, including from an empty rubric.
Return JSON only: {"turn1_rubric":"...","turn2_rubric":"...",
"change_rationale":"..."}. Each rubric field must be at most 6000 characters.'''
FALLBACK='Stop the analysis now. Based on the question, candidate answer and analysis above, output ONLY [[Correct]] or [[Incorrect]]. Do not add any explanation.'

def dump(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp')
 with tmp.open('w') as f:json.dump(x,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
 tmp.replace(p)
def read(p):return json.loads(p.read_text())
def hashes():
 files=[Path(__file__),HERE/'engine.py',Path(screen.__file__),Path(s.__file__),ROOT/'experiments/judge_evolution_published/leakage_guard.py',ROOT/'experiments/llm_mediated_router/run.py',ROOT/'experiments/tinker_pool/common.py']
 return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
def prepare():
 path=OUT/'manifest.json'
 if path.exists():
  m=read(path);verify(m);return m
 src=read(prep.OUT/'manifest.json');prep.audit_folds(src);sc=read(screen.OUT/'manifest.json');train=set(src['folds'][0]['parts']['train']);test=set(src['folds'][0]['parts']['test'])
 items=list(sc['items']);keys={x['key'] for x in items};rng=random.Random(20261113)
 for g in [0,1]:
  pool=sorted([x for x in src['items'] if x['key'] in train and x['bench']=='bff' and x['gold']==g and x['key'] not in keys],key=lambda x:x['key']);rng.shuffle(pool)
  items+=pool[:10];keys|={x['key'] for x in pool[:10]}
 for cat in ['math','code']:
  groups=collections.defaultdict(list)
  for x in src['items']:
   if x['key'] in train and x['category']==cat:groups[x['qid']].append(x)
  choices=sorted(k for k,v in groups.items() if len(v)==2 and {x['gold'] for x in v}=={0,1} and not any(x['key'] in keys for x in v));rng.shuffle(choices)
  for q in choices[:5]:items+=sorted(groups[q],key=lambda x:x['key'])
 assert len(items)==200 and len({x['key'] for x in items})==200
 m=dict(protocol='initialization-evolution-v1',created=time.time(),models=MODELS,rates=RATES,budget=150,
  judge_temperature=0,judge_seed=0,judge_cap=8192,optimizer_temperature=1,optimizer_cap=8192,fallback_cap=128,
  fallback_policy='Only when normal generation consumes its 8192-token cap and lacks a valid final verdict; one continuation using original messages and generated analysis, no labels. Count errors after one failed continuation.',
  contract=screen.CONTRACT,mutate=MUTATE,fallback=FALLBACK,items=items,test_items=[x for x in src['items'] if x['key'] in test],original=src['original'],
  rubrics={k:sc['rubrics'][k] for k in STARTS},starts=STARTS,seeds=SEEDS,source_manifest=str(prep.OUT/'manifest.json'),source_integrity=src['integrity'],
  screen_manifest_integrity=sc['integrity'],screen_keys=sorted(x['key'] for x in sc['items']),code_hashes=hashes(),
  planned_searches=48,proposals_per_search=12,rounds=3,siblings=4,train_selection_only=True,
  authorization='Latest user explicitly requested next pilot stage after gate failure; this supersedes prior conditional gate. Preserve contrary screen results.',
  limitation='One historical grouped fold, small training subsets; exploratory. Three search seeds do not replicate data splits.')
 m['integrity']=s.digest(m);verify(m);dump(path,m);return m

def verify(m):
 assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
 assert m['code_hashes']==hashes(),'Code changed after freeze'
 src=read(Path(m['source_manifest']));assert src['integrity']==m['source_integrity'];prep.audit_folds(src)
 allowed=set(src['folds'][0]['parts']['train']);forbidden=set(src['folds'][0]['parts']['test'])
 assert all(x['key'] in allowed and x['key'] not in forbidden for x in m['items'])
 assert not {x['component'] for x in m['items']}&{x['component'] for x in m['test_items']}
 assert set(m['screen_keys'])<={x['key'] for x in m['items']}
 for cat,n in [('finance',100),('math',50),('code',50)]:
  xs=[x for x in m['items'] if x['category']==cat];assert len(xs)==n and sum(x['gold'] for x in xs)==n//2

def messages(m,c,x):
 if c.get('original_reference'):return s.messages(m,s.original(m),x)
 rubric=c['turn1_rubric'] if x['turn']==1 else c['turn2_rubric']
 return [dict(role='system',content=m['contract']),dict(role='user',content='[Judging rubric]\n'+rubric+'\n\n[Input]\n'+screen.body(m,x))]
def parse(text):return screen.parse(text)
def metric(rows,bench,pre=False):
 field='pre_correct' if pre else 'correct'
 def ba(z):return sum(sum(r[field] for r in z if r['gold']==g)/sum(r['gold']==g for r in z) for g in [0,1])/2
 return ba(rows) if bench=='bff' else sum(ba([r for r in rows if r['category']==cat]) for cat in ['math','code'])/2

def select(candidates,results,bench):
 assert all(c['id'] in results for c in candidates)
 return min(candidates,key=lambda c:(-metric(results[c['id']],bench),len(c['turn1_rubric'])+len(c['turn2_rubric']),c['attempt']))
def decode(text):
 raw=text.strip()
 if raw.startswith('```'):raw=re.sub(r'^```(?:json)?\s*|\s*```$','',raw)
 d=json.loads(raw)
 for k in ['turn1_rubric','turn2_rubric']:
  if not isinstance(d.get(k),str) or len(d[k])>6000:raise ValueError('Invalid rubric')
 if not isinstance(d.get('change_rationale'),str):raise ValueError('Missing rationale')
 return {k:d[k] for k in ['turn1_rubric','turn2_rubric','change_rationale']}

def feedback(m,rows,bench,seed):
 lookup={x['key']:x for x in m['items']};rng=random.Random(seed);chosen=[];seen=set();cats=['finance'] if bench=='bff' else ['math','code']
 for correct,limit in [(False,6),(True,2)]:
  pools={cat:[r for r in rows if r['category']==cat and bool(r['correct'])==correct] for cat in cats}
  for p in pools.values():rng.shuffle(p)
  for i in range(limit):
   options=[r for r in pools[cats[i%len(cats)]] if r['component'] not in seen]
   if not options:options=[r for pool in pools.values() for r in pool if r['component'] not in seen]
   if options:r=options[0];chosen.append(r);seen.add(r['component'])
 # Fill a shortage with any remaining distinct-source controls/errors.
 remaining=list(rows);rng.shuffle(remaining)
 for r in remaining:
  if len(chosen)>=8:break
  if r['component'] not in seen:chosen.append(r);seen.add(r['component'])
 assert all(r['item'] in lookup and lookup[r['item']]['bench']==bench for r in chosen)
 packets=[dict(conversation=lookup[r['item']]['conv'],target_turn=lookup[r['item']]['turn'],gold_verdict='Correct' if r['gold'] else 'Incorrect',judge_output=r['judgment_text']) for r in chosen]
 return packets,[r['item'] for r in chosen]

async def judge(engine,m,c,x,meta,model):
 msgs=messages(m,c,x);rec=await engine.call(model,msgs,meta);text=rec['response']['outputs'][0]['text'];first=parse(text);last=first;second=None
 if not first['valid'] and rec['response']['n_out']>=m['judge_cap']:
  continuation=msgs+[dict(role='assistant',content=text),dict(role='user',content=m['fallback'])]
  second=await engine.call(model,continuation,dict(**meta,fallback=True,primary_hash=rec['hash']),max_tokens=m['fallback_cap'])
  last=parse(second['response']['outputs'][0]['text'])
 final_text=text+ ('\n[Verdict continuation]\n'+second['response']['outputs'][0]['text'] if second else '')
 return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],hash=rec['hash'],fallback_hash=second['hash'] if second else None,
  pre_valid=first['valid'],pre_pred=first['pred'],pre_correct=first['valid'] and first['pred']==x['gold'],valid=last['valid'],pred=last['pred'],correct=last['valid'] and last['pred']==x['gold'],
  fallback_used=second is not None,judgment_text=final_text,primary_tokens=rec['response']['n_out'],cost=rec['cost']+(second['cost'] if second else 0))

async def evaluate(engine,m,c,xs,phase,run,model):
 path=OUT/'evaluations'/run/f'{c["id"]}_{phase}.json'
 if path.exists():
  rows=read(path);assert {r['item'] for r in rows}=={x['key'] for x in xs};return rows
 rows=await asyncio.gather(*(judge(engine,m,c,x,dict(run=run,phase=phase,item=x['key'],candidate=c['id']),model) for x in xs))
 dump(path,rows);return rows

async def search(engine,m,model,bench,initial,seed):
 run=f'{model}__{bench}__{initial}__seed{seed}';path=OUT/'searches'/f'{run}.json';a,b=m['rubrics'][initial]
 state=read(path) if path.exists() else dict(run=run,model=model,bench=bench,initial=initial,seed=seed,candidates=[dict(id='root',turn1_rubric=a,turn2_rubric=b,attempt=0)],attempts=[],frozen=None)
 if state['frozen']:return
 xs=[x for x in m['items'] if x['bench']==bench];results={}
 for c in state['candidates']:results[c['id']]=await evaluate(engine,m,c,xs,'train',run,model)
 while len(state['attempts'])<12:
  attempt=len(state['attempts'])+1
  if (attempt-1)%4==0:parent=select(state['candidates'],results,bench)
  else:
   parent_id=state['attempts'][4*((attempt-1)//4)]['parent'];parent=next(c for c in state['candidates'] if c['id']==parent_id)
  optseed=int(s.digest([model,bench,seed,attempt])[:8],16)%(2**31-1)
  packet,keys=feedback(m,results[parent['id']],bench,optseed)
  rec=await engine.call('optimizer',[dict(role='system',content=m['mutate']),dict(role='user',content=json.dumps(dict(task='Finance correctness' if bench=='bff' else 'Math and Python correctness',parent={k:parent[k] for k in ['turn1_rubric','turn2_rubric']},training_examples=packet),ensure_ascii=False))],dict(run=run,phase='optimizer',attempt=attempt,parent=parent['id'],feedback_keys=keys),seed=optseed)
  entry=dict(attempt=attempt,round=(attempt+3)//4,parent=parent['id'],optimizer_hash=rec['hash'],feedback_keys=keys,optimizer_seed=optseed)
  try:
   child=decode(rec['response']['outputs'][0]['text']);child.update(id=f'a{attempt:02}',attempt=attempt,parent=parent['id'])
   for example in packet:
    for msg in example['conversation']:
     v=normalize(msg['content'])
     if len(v)>=60 and any(v in normalize(child[k]) for k in ['turn1_rubric','turn2_rubric']):raise ValueError('Copied example')
   duplicate=any(all(child[k]==c[k] for k in ['turn1_rubric','turn2_rubric']) for c in state['candidates'])
   if duplicate:entry['status']='duplicate'
   else:
    results[child['id']]=await evaluate(engine,m,child,xs,'train',run,model);state['candidates'].append(child);entry.update(status='evaluated',candidate=child['id'],score=metric(results[child['id']],bench))
  except (ValueError,KeyError,TypeError) as e:entry.update(status='invalid',error=str(e)[:200])
  state['attempts'].append(entry);dump(path,state);print('SEARCH',run,attempt,entry['status'],flush=True)
 winner=select(state['candidates'],results,bench);state.update(frozen=winner,frozen_at=time.time(),training_score=metric(results[winner['id']],bench));dump(path,state)

async def main(action):
 m=prepare()
 if action=='check':print('Frozen protocol and source-group audit passed');return
 engine=Engine(OUT,m['budget']);await engine.init()
 # Tokenize starting prompts before any new sampling. Existing exact requests reuse cache.
 lengths=[]
 for model in ['4b','9b']:
  for x in m['items']:
   for initial in STARTS:
    a,b=m['rubrics'][initial];msgs=messages(m,dict(turn1_rubric=a,turn2_rubric=b),x);p=engine.clients[model].renderer.build_generation_prompt(msgs);n=p.length() if callable(p.length) else p.length;assert n+8192<=65536;lengths.append(n)
 dump(OUT/'preflight.json',dict(passed=True,max_root_input=max(lengths),root_requests=len(lengths),gross_training_primary_calls=62400,gross_optimizer_calls=576,gross_test_primary_calls=13838,cap=150,extra_fallback_calls='Only capped primary calls lacking valid verdict; max128 output tokens'))
 dump(OUT/'status.json',dict(stage='search',complete=False,started=time.time(),cap=150))
 await asyncio.gather(*(search(engine,m,model,bench,initial,seed) for model in ['4b','9b'] for bench in ['bff','rewardbench_reasoning'] for initial in STARTS for seed in SEEDS))
 states={p.stem:read(p) for p in (OUT/'searches').glob('*.json')};assert len(states)==48 and all(st['frozen'] and len(st['attempts'])==12 for st in states.values())
 freeze=dict(timestamp=time.time(),searches={k:s.digest(v) for k,v in states.items()})
 path=OUT/'global_freeze.json'
 if path.exists():assert read(path)['searches']==freeze['searches']
 else:dump(path,freeze)
 dump(OUT/'status.json',dict(stage='test',complete=False,cost=engine.spent,cap=150))
 for model in ['4b','9b']:
  for bench in ['bff','rewardbench_reasoning']:
   xs=[x for x in m['test_items'] if x['bench']==bench]
   for initial in STARTS:
    a,b=m['rubrics'][initial];await evaluate(engine,m,dict(id=initial,turn1_rubric=a,turn2_rubric=b),xs,'test',f'{model}__{bench}__starts',model)
   await evaluate(engine,m,dict(id='original_reference',original_reference=True),xs,'test',f'{model}__{bench}__reference',model)
   for st in states.values():
    if st['model']==model and st['bench']==bench:await evaluate(engine,m,st['frozen'],xs,'test',st['run'],model)
 dump(OUT/'status.json',dict(stage='complete',complete=True,cost=engine.spent,cap=150,finished=time.time()));print('COMPLETE',engine.spent,flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('action',choices=['check','run']);a=parser.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 with (OUT/'process.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
  try:asyncio.run(main(a.action))
  except Exception as e:dump(OUT/'status.json',dict(stage='stopped',complete=False,error=type(e).__name__,detail=str(e)[:300],stopped=time.time()));raise
