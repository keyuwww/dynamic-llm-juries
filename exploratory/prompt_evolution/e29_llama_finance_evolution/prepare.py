"""Offline data preparation; public labels never enter test prompts or selection."""
import ast,hashlib,json,random,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'experiments/judge_evolution_published'))
from leakage_guard import assert_disjoint,normalize

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def save(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix('.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=2));t.replace(p)
def read(p):return json.loads(Path(p).read_text())
def official():
 text=(HERE/'sources/general_utils.py').read_text();tree=ast.parse(text)
 names={'str_to_num','process_row','eval_program','program_tokenization'}
 nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
 scope={'all_ops':['add','subtract','multiply','divide','exp','greater','table_max','table_min','table_sum','table_average']}
 # Executes ONLY pinned publisher functions, never model-generated Python.
 exec(compile(ast.Module(body=nodes,type_ignores=[]),'official evaluator','exec'),scope)
 return scope
EVAL=official()
def execute(program,table):
 if not isinstance(program,str) or len(program)>4000:return 1,'n/a'
 # Prevent unbounded arithmetic; the official interpreter otherwise handles DSL only.
 if 'exp(' in program:
  for a,b in re.findall(r'exp\(([^,]+),\s*([^)]*)\)',program):
   try:
    if abs(float(b))>20:return 1,'n/a'
   except ValueError:return 1,'n/a'
 try:return EVAL['eval_program'](EVAL['program_tokenization'](program),table)
 except Exception:return 1,'n/a'
def payload(x):
 if x['bench']=='bff':return json.dumps(x['conv'],ensure_ascii=False)
 return '[Table]\n'+json.dumps(x['table'],ensure_ascii=False)+'\n[Text]\n'+x['context']+'\n[Instruction]\n'+'\n'.join(f'{i+1}. {q}' for i,q in enumerate(x['questions']))+'\nAnswer the final question, using earlier questions as context.'
def prepare():
 from bs4 import BeautifulSoup
 from sklearn.feature_extraction.text import TfidfVectorizer
 if (HERE/'manifest.json').exists():return read(HERE/'manifest.json')
 soup=BeautifulSoup((HERE/'sources/paper.html').read_text(),'html.parser')
 raw=soup.find(id='A8.SS4').select_one('.ltx_listing').get_text().split('"""')[1].strip()
 (HERE/'sources/convfinqa_initial_prompt.txt').write_text(raw)
 # Final conversational question, with no gold previous answers supplied.
 cf=[];bad=[]
 for part in ['train','dev']:
  for x in read(HERE/'sources'/f'{part}.json'):
   a=x['annotation'];program=a['turn_program'][-1];gold=a['exe_ans_list'][-1]
   flag,val=execute(program,x['table'])
   if flag or val!=gold:bad.append(x['id']);continue
   cf.append(dict(id=x['id'],bench='convfinqa',group=x['filename'],origin=part,table=x['table'],context='\n'.join(x['pre_text']+x['post_text']),questions=a['dialogue_break'],program=program,gold=gold))
 # Join identical full input/context across source IDs, then keep pages together.
 parent={x['group']:x['group'] for x in cf}
 def root(g):
  while parent[g]!=g:parent[g]=parent[parent[g]];g=parent[g]
  return g
 seen={}
 for x in cf:
  for k in [normalize(payload(x)),normalize(x['context']+json.dumps(x['table']))]:
   if k in seen:parent[root(x['group'])]=root(seen[k])
   else:seen[k]=x['group']
 for x in cf:x['group']=root(x['group'])
 devgroups=sorted({x['group'] for x in cf if x['origin']=='dev'});random.Random(28001).shuffle(devgroups)
 valgroups=set(devgroups[:len(devgroups)//2]);testgroups=set(devgroups)-valgroups
 cfparts={'train':[x for x in cf if x['origin']=='train' and x['group'] not in set(devgroups)],'validation':[x for x in cf if x['origin']=='dev' and x['group'] in valgroups],'test':[x for x in cf if x['origin']=='dev' and x['group'] in testgroups]}
 srcpath=ROOT/'experiments/judge_evolution_published/results/train_fit_rewardbench_v2/manifest.json';src=read(srcpath)
 by={x['key']:x for x in src['items'] if x['bench']=='bff'}
 outer=src['folds'][0]['parts'];train=[by[k] for k in outer['train'] if k in by];test=[by[k] for k in outer['test'] if k in by]
 groups=sorted({x['component'] for x in train});random.Random(28001).shuffle(groups);vg=set(groups[:max(1,len(groups)//5)])
 bp={'train':[x for x in train if x['component'] not in vg],'validation':[x for x in train if x['component'] in vg],'test':test}
 bcheck=assert_disjoint(bp)
 for xs in bp.values():
  for x in xs:x['id']=x['key'];x['group']=x['component']
 # Train-only retrieval. Exclude the whole source page, including for training queries.
 tr=cfparts['train'];vec=TfidfVectorizer(max_features=30000,ngram_range=(1,2),sublinear_tf=True)
 texts=[' '.join(x['questions'])+' '+x['context'] for x in tr];mat=vec.fit_transform(texts)
 for xs in cfparts.values():
  query=vec.transform([' '.join(x['questions'])+' '+x['context'] for x in xs]);sim=(query@mat.T).toarray()
  for x,scores in zip(xs,sim):
   order=sorted(range(len(tr)),key=lambda j:(-scores[j],tr[j]['id']))
   x['demos']=[tr[j]['id'] for j in order if tr[j]['group']!=x['group']][:5]
   assert len(x['demos'])==5
 for parts in [cfparts,bp]:
  sets=[{x['group'] for x in xs} for xs in parts.values()];assert all(not sets[i]&sets[j] for i in range(3) for j in range(i))
 # Cross-benchmark inputs/answers: contextual question text, and full BFF answers.
 cftexts={normalize(payload(x)) for xs in cfparts.values() for x in xs}
 assert not any(normalize(m['content']) in cftexts for xs in bp.values() for x in xs for m in x['conv'])
 m=dict(experiment='E29',created='2026-11-20',new_budget_usd=20,authorization='User approved new $20 cap in this thread',model='meta-llama/Llama-3.2-3B-Instruct',revision='0cb88a4f764b7a12671c53f0838cd831a0843b95',optimizer='openai/gpt-oss-120b:peft:131072',seeds=[2811,2822],rounds=20,population=8,batch=20,judge_temperature=0,judge_max_tokens=2048,optimizer_temperature=1,parts={'convfinqa':cfparts,'bff':bp},original_bff=src['original'],original_convfinqa=raw,bff_source_sha256=hashlib.sha256(srcpath.read_bytes()).hexdigest(),bff_audit=bcheck,excluded_convfinqa_gold_execution=bad,
 limitations=['Reduced population 8 vs published 50; no post-hoc surrogate local search.','Grammar-inspired section edit programs with mutation/crossover; not authors Alogos/PTC2 implementation.','TF-IDF retrieval; paper does not specify retrieval implementation.','ConvFinQA scores final conversation answer, not every turn; gold labels verified with official interpreter.','Document-page grouped dev split differs from paper random 210/211 split.','BFF historical outer fold0; previously inspected benchmark, not a fresh independent confirmation.','BFF has no in-context demonstrations in either search arm to preserve the original no-reference judging setting.','Two search seeds, one grouped split; cannot establish cross-split reliability.','BFF optimizer is 120B for error-guided edits; grammar paraphrases use target Llama as in paper; method comparison bundles optimizer choice.'])
 m['integrity']=digest(m);save(HERE/'manifest.json',m)
 counts={b:{p:dict(items=len(xs),groups=len({x['group'] for x in xs})) for p,xs in parts.items()} for b,parts in m['parts'].items()}
 save(HERE/'split_audit.json',dict(passed=True,counts=counts,excluded_convfinqa_invalid_gold=len(bad),checks=['BFF inherited exact/near duplicate components; no shared conversation, question, answer or reference across partitions','ConvFinQA same page/context never crosses partitions; train demonstrations exclude query page','Numeric target equality alone is not treated as leakage','No numerical program executed with Python eval']))
 print(json.dumps(counts,indent=2));return m
if __name__=='__main__':prepare()
