"""E29: cache-first reduced-budget grammar search and error-guided comparison."""
import asyncio,copy,hashlib,json,os,random,re,sys,time
from pathlib import Path
from prepare import HERE,ROOT,read,save,digest,execute,payload
SECTIONS=['persona','task','checks','output']
RATE=.001097+8*.0000131+32*.00000222

def env():
 for line in (ROOT/'.env').read_text().splitlines():
  if not line.strip() or line.lstrip().startswith('#'):continue
  k,_,v=line.partition('=');k=k.strip();v=v.strip().strip('"').strip("'")
  os.environ.setdefault({'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET'}.get(k,k),v)
def append(path,x):
 with path.open('a') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def parse_json(t):
 dec=json.JSONDecoder();found=[];i=0
 while i<len(t):
  if t[i]=='{':
   try:
    obj,end=dec.raw_decode(t[i:]);found.append(obj);i+=end;continue
   except ValueError:pass
  i+=1
 if not found:raise ValueError('Missing JSON object')
 return found[-1]
def score(text,x):
 if x['bench']=='bff':
  matches=re.findall(r'\[\[(Correct|Incorrect)\]\]',text,re.I);pred=int(matches[-1].lower()=='correct') if matches else None
  return dict(valid=pred is not None,pred=pred,correct=pred==x['gold'])
 try:
  j=parse_json(text);prog=j['Formula'];flag,val=execute(prog,x['table'])
  return dict(valid=not bool(flag),pred=val,correct=not flag and val==x['gold'],program=prog)
 except (KeyError,ValueError,TypeError):return dict(valid=False,pred=None,correct=False)
def metric(rows,bench):
 if bench=='convfinqa':return sum(r['correct'] for r in rows)/len(rows)
 groups=[[r for r in rows if r['gold']==g] for g in (0,1)]
 assert all(groups),'Both labels required for balanced accuracy'
 return sum(sum(r['correct'] for r in z)/len(z) for z in groups)/2

def base(m,bench):
 if bench=='convfinqa':
  raw=m['original_convfinqa'];p=raw.split('\n\n',1);a,b=p[1].split('## [Task Constraints]',1);b,c=b.split('## [Output Constraints]',1)
  return dict(id='original',sections=[p[0],a,'## [Task Constraints]'+b,'## [Output Constraints]'+c],demos=list(range(5)),ops=[])
 o=m['original_bff']
 return dict(id='original',sections=[o['1']['instructions'],o['2']['system']],demos=[],ops=[])
def messages(m,c,x,by):
 if x['bench']=='convfinqa':
  demos=[]
  for j in c['demos']:
   e=by[x['demos'][j]]
   assert e['origin']=='train' and e['group']!=x['group']
   demos.append(payload(e)+'\n'+json.dumps({'Formula':e['program'],'Answer':e['gold']}))
  body=(m['original_convfinqa'] if c['id']=='original' else '\n\n'.join(c['sections']))+'\n\n'+('\n[Training demonstrations]\n'+'\n\n'.join(demos) if demos else '')+'\n\n[Current case]\n'+payload(x)
  return [dict(role='user',content=body)]
 turn=str(x['turn']);o=m['original_bff'][turn];conv=x['conv']
 if turn=='1':
  inp=o['template'].format(question=conv[0]['content'],answer=conv[-1]['content'])
  return [dict(role='system',content=o['system']),dict(role='user',content=c['sections'][0]+inp)]
 inp=o['template'].format(question_1=conv[0]['content'],answer_1=conv[1]['content'],question_2=conv[2]['content'],answer_2=conv[3]['content'])
 return [dict(role='system',content=c['sections'][1]),dict(role='user',content=inp)]

class Runner:
 def __init__(self,m,worker):
  self.m=m;self.worker=worker;self.started=time.time();self.cache={};self.optcost=0;self.opt=None
  budget=read(HERE/'budget_reconciliation.json') if (HERE/'budget_reconciliation.json').exists() else {}
  self.prior=budget.get('prior_modal_estimate',0);self.optimizer_cap=budget.get('optimizer_total_cap',4);self.reserve_seconds=budget.get('reserve_seconds',900);self.replay_only=False
  for l in (HERE/'calls.jsonl').read_text().splitlines() if (HERE/'calls.jsonl').exists() else []:
   r=json.loads(l);self.cache[r['hash']]=r;self.optcost+=r.get('cost',0)
  self.by={b:{x['id']:x for xs in p.values() for x in xs} for b,p in m['parts'].items()}
 def guard(self,stop=True):
  elapsed=time.time()-self.started
  # Reserve the maximum in-flight call and shutdown, all optimizer costs, and $1 buffer.
  gpu=self.prior+elapsed*RATE
  save(HERE/'billing.json',dict(cap=20,optimizer_estimate=self.optcost,modal_lifetime_estimate=gpu,total_estimate=self.optcost+gpu,includes_old_budget=False,updated=time.time()))
  if stop and self.prior+(elapsed+self.reserve_seconds)*RATE+self.optimizer_cap+1>20:raise RuntimeError('New $20 hard reservation reached')
 def calls(self,jobs):
  pending={}
  for j in jobs:
   j=dict(j,model=self.m['model'],revision=self.m['revision'],backend='vllm-0.33.0-bf16',context=32768)
   h=digest(j);j['hash']=h
   if h not in self.cache:pending[h]=j
  missing=list(pending.values())
  if missing and self.replay_only:raise RuntimeError('Saved generation replay requested an uncached judge call')
  for i in range(0,len(missing),96):
   self.guard();batch=missing[i:i+96]
   for j in batch:append(HERE/'requests.jsonl',j)
   call=self.worker.generate.spawn(batch)
   append(HERE/'dispatches.jsonl',dict(call=call.object_id,hashes=[j['hash'] for j in batch],time=time.time()))
   rows=call.get();assert {r['hash'] for r in rows}=={j['hash'] for j in batch}
   for r in rows:self.cache[r['hash']]=r;append(HERE/'calls.jsonl',r)
  keys=[digest(dict(j,model=self.m['model'],revision=self.m['revision'],backend='vllm-0.33.0-bf16',context=32768)) for j in jobs]
  return [self.cache[h] for h in keys]
 def evaluate(self,candidates,xs,phase,run):
  jobs=[];pairs=[]
  for c in candidates:
   for x in xs:
    jobs.append(dict(messages=messages(self.m,c,x,self.by[x['bench']]),max_tokens=2048,temperature=0,seed=0));pairs.append((c,x))
  outs=self.calls(jobs);res={c['id']:[] for c in candidates}
  for (c,x),r in zip(pairs,outs):res[c['id']].append(dict(item=x['id'],group=x['group'],gold=x['gold'],hash=r['hash'],**score(r['text'],x)))
  save(HERE/'evaluations'/run/f'{phase}.json',res);return res
 def paraphrase(self,text,short=False):
  instruction=('Shorten the supplied text while preserving its meaning.' if short else 'Paraphrase the supplied text while preserving its meaning.')+' Return JSON with key "answer" only. Text to edit:\n'+text
  r=self.calls([dict(messages=[dict(role='user',content=instruction)],max_tokens=1024,temperature=0,seed=0)])[0]
  try:
   s=parse_json(r['text'])['answer'];assert isinstance(s,str) and 0<len(s)<=6000;return s
  except (ValueError,KeyError,AssertionError,TypeError):return text
 def grammar_child(self,parents,rng,ident):
  a,b=parents;c=copy.deepcopy(a);c['id']=ident;c['parent']=[a['id'],b['id']]
  # Section-wise subtree crossover: an edit chain for one section comes from either parent.
  if rng.random()<.5:
   j=rng.randrange(len(c['sections']));c['sections'][j]=b['sections'][j];c['ops'].append(dict(op='crossover',section=j,donor=b['id']))
  j=rng.randrange(len(c['sections']));op=rng.choice(['paraphrase','shorten','swap','remove','duplicate','drop_section','demo_order'])
  text=c['sections'][j];chunks=re.split(r'(?<=[.!?])\s+|\n\n+',text);chunks=[x for x in chunks if x]
  if op in ('paraphrase','shorten') and chunks:
   k=rng.randrange(len(chunks));chunks[k]=self.paraphrase(chunks[k],op=='shorten');c['sections'][j]=' '.join(chunks)
  elif op=='swap' and len(chunks)>1:
   u,v=rng.sample(range(len(chunks)),2);chunks[u],chunks[v]=chunks[v],chunks[u];c['sections'][j]=' '.join(chunks)
  elif op=='remove' and len(chunks)>1:chunks.pop(rng.randrange(len(chunks)));c['sections'][j]=' '.join(chunks)
  elif op=='duplicate' and chunks:chunks.insert(rng.randrange(len(chunks)+1),rng.choice(chunks));c['sections'][j]=' '.join(chunks)
  elif op=='drop_section' and len(c['sections'])==4 and j!=1:c['sections'][j]=''
  elif op=='demo_order' and c['demos']:
   rng.shuffle(c['demos'])
   if len(c['demos'])>1 and rng.random()<.5:c['demos'].pop()
  c['ops'].append(dict(op=op,section=j))
  if sum(map(len,c['sections']))>12000:c['sections']=copy.deepcopy(a['sections']);c['invalid_edit']=True
  return c
 async def init_opt(self):
  if self.opt:return
  sys.path.insert(0,str(ROOT/'experiments/llm_mediated_router'))
  import importlib.util
  spec=importlib.util.spec_from_file_location('e29_router_transport',HERE/'transport.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  RecordingChat=mod.RecordingChat
  import tinker
  self.service=tinker.ServiceClient();self.opt=await asyncio.to_thread(RecordingChat,dict(model=self.m['optimizer']),self.service,'on')
 async def error_children(self,parents,rows,xs,rng,run,g):
  await self.init_opt();examples=[];lookup={x['id']:x for x in xs}
  wrong=[r for r in rows if not r['correct']];right=[r for r in rows if r['correct']];rng.shuffle(wrong);rng.shuffle(right)
  for r in wrong[:4]+right[:2]:
   x=lookup[r['item']];examples.append(dict(conversation=x['conv'],turn=x['turn'],gold=x['gold'],judge_output=self.cache[r['hash']]['text']))
  system='Improve judging instructions using labeled TRAINING mistakes and successes. Preserve previous useful checks. Judge only the final assistant answer (second turn when present). Keep verdicts [[Correct]] and [[Incorrect]] after analysis. Do not copy question-specific facts, numbers, answers, IDs or examples into the instructions. No tools or additional calls. Return JSON {"children":[{"turn1":"...","turn2":"...","reason":"..."}, ...]} containing exactly '+str(len(parents))+' distinct children, one per corresponding parent, at most 1800 characters per field.'
  msgs=[dict(role='system',content=system),dict(role='user',content=json.dumps(dict(parents=[p['sections'] for p in parents],training_examples=examples)))]
  seed=rng.randrange(2**30);cfg=dict(model=self.m['optimizer'],messages=msgs,seed=seed,max_tokens=8192,temperature=1,renderer=self.opt.renderer_name);h=digest(cfg)
  if h in self.cache:r=self.cache[h]
  else:
   if self.replay_only:raise RuntimeError('Saved generation replay requested an uncached optimizer call')
   self.guard();prompt=self.opt.renderer.build_generation_prompt(msgs);n=prompt.length() if callable(prompt.length) else prompt.length
   worst=(n*.33+8192*.84)/1e6
   if self.optcost+worst>self.optimizer_cap:raise RuntimeError('Optimizer subcap reached')
   append(HERE/'requests.jsonl',dict(hash=h,**cfg,exact_input_tokens=n))
   response=await self.opt.chat(msgs,max_tokens=8192,temperature=1,seed=seed)
   r=dict(hash=h,text=response['outputs'][0]['text'],response=response,cost=(response['n_in']*.33+response['n_out']*.84)/1e6)
   self.cache[h]=r;append(HERE/'calls.jsonl',r);self.optcost+=r['cost']
  try:children=parse_json(r['text'])['children'];assert len(children)==len(parents)
  except (ValueError,KeyError,AssertionError,TypeError):children=[]
  out=[]
  for i,p in enumerate(parents):
   c=copy.deepcopy(p);c.update(id=f'g{g:02}c{i:02}',parent=[p['id']],optimizer_hash=h)
   try:
    z=children[i];fields=[z['turn1'],z['turn2']]
    assert all(isinstance(t,str) and 0<len(t)<=6000 and '[[Correct]]' in t and '[[Incorrect]]' in t for t in fields)
    assert all(not (len(msg['content'])>80 and msg['content'] in t) for e in examples for msg in e['conversation'] for t in fields)
    c['sections']=fields;c['reason']=z.get('reason','')
   except (IndexError,KeyError,AssertionError,TypeError):c['invalid_edit']=True
   out.append(c)
  return out
 async def search(self,bench,method,seed):
  run=f'{bench}-{method}-{seed}';statepath=HERE/'searches'/f'{run}.json'
  if statepath.exists() and read(statepath).get('frozen'):return read(statepath)
  previous=read(statepath) if statepath.exists() else None
  self.replay_only=bool(previous)
  rng=random.Random(seed);parts=self.m['parts'][bench];original=base(self.m,bench);elite=original
  val0=self.evaluate([original],parts['validation'],'original-validation',run);best=metric(val0['original'],bench)
  state=dict(run=run,bench=bench,method=method,seed=seed,rounds=[],candidates={'original':original},best_validation=best)
  pop=[original]
  if method=='grammar':pop += [self.grammar_child([original,original],rng,f'init{i}') for i in range(7)]
  # Error-guided initialization gets scored original feedback, then eight children.
  for g in range(1,self.m['rounds']+1):
   self.replay_only=bool(previous and g<=len(previous['rounds']))
   self.guard();pool=parts['train']
   if bench=='bff':xs=rng.sample([x for x in pool if x['gold']==0],10)+rng.sample([x for x in pool if x['gold']==1],10)
   else:xs=rng.sample(pool,20)
   if len(pop)==1 and method=='error':
    rr=self.evaluate(pop,xs,f'g{g:02}-initial-feedback',run)
    pop=await self.error_children([original]*7,rr['original'],xs,rng,run,0);pop=[original]+pop
   results=self.evaluate(pop,xs,f'g{g:02}-train',run);scores={c['id']:metric(results[c['id']],bench) for c in pop}
   winner=max(pop,key=lambda c:(scores[c['id']],-len(''.join(c['sections']))))
   vr=self.evaluate([winner],parts['validation'],f'g{g:02}-validation',run);vs=metric(vr[winner['id']],bench)
   if vs>best:elite=copy.deepcopy(winner);best=vs
   state['candidates'].update({c['id']:c for c in pop});state['rounds'].append(dict(generation=g,train_scores=scores,training_items=[x['id'] for x in xs],candidate=winner['id'],validation=vs,elite=elite['id'],best_validation=best));state['best_validation']=best
   if previous and g<=len(previous['rounds']):assert state['rounds'][-1]==previous['rounds'][g-1],'Resume changed a saved selection decision'
   else:save(statepath,state)
   print(run,'round',g,'train',round(scores[winner['id']],3),'validation',round(vs,3),'best',round(best,3),flush=True)
   if g==self.m['rounds']:break
   self.replay_only=bool(previous and g<len(previous['rounds']))
   def tournament():return max(rng.sample(pop,min(2,len(pop))),key=lambda c:scores[c['id']])
   if method=='grammar':children=[self.grammar_child([tournament(),tournament()],rng,f'g{g:02}c{i:02}') for i in range(7)]
   else:children=await self.error_children([tournament() for _ in range(7)],results[winner['id']],xs,rng,run,g)
   pop=[copy.deepcopy(elite)]+children
  state.update(frozen=elite,frozen_at=time.time());save(statepath,state);return state
 async def all(self):
  states=[]
  for seed in self.m['seeds']:
   for bench,method in [('convfinqa','grammar'),('bff','grammar'),('bff','error')]:states.append(await self.search(bench,method,seed))
  save(HERE/'freeze.json',dict(searches=[dict(run=s['run'],winner=s['frozen']['id'],prompt=s['frozen']) for s in states],time=time.time(),manifest=self.m['integrity']))
  # No test call occurs before ALL six searches are frozen.
  for s in states:
   candidates=[base(self.m,s['bench'])]
   if s['frozen']['id']!='original':candidates.append(s['frozen'])
   self.evaluate(candidates,self.m['parts'][s['bench']]['test'],'final-test',s['run'])
  save(HERE/'status.json',dict(state='primary_complete',time=time.time()))

def main():
 env()
 import remote
 m=read(HERE/'manifest.json');assert m['integrity']==digest({k:v for k,v in m.items() if k!='integrity'})
 # Cache resumptions require explicit reconciliation of previous Modal session costs.
 assert not (HERE/'run_start.json').exists(),'Existing run; reconcile lifetime/budget before restart'
 save(HERE/'run_start.json',dict(start=time.time(),cap=20,code_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')}))
 import modal
 runner=None
 try:
  with modal.enable_output(),remote.app.run():
   runner=Runner(m,remote.Llama());asyncio.run(runner.all())
 except BaseException as e:
  save(HERE/'status.json',dict(state='stopped',error=type(e).__name__,detail=str(e)[:400],time=time.time()));raise
 finally:
  if runner:runner.guard(stop=False)
if __name__=='__main__':main()
