"""Validation-selected evolution: search-only learning feedback, validation-only selection.
Historical run_published.py and its results remain unchanged.
"""
import argparse,asyncio,copy,hashlib,importlib.util,json,re,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];SOURCES=HERE/'sources';OUT=HERE/'results/validation_selection_v1'
spec=importlib.util.spec_from_file_location('legacy_evolution',ROOT/'experiments/judge_evolution/run.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
dump=base.dump;append=base.append;readjsonl=base.readjsonl;sha=base.sha;MODELS=base.MODELS
POLICY='validation_parents_and_final_v1'

def readjsonl(p):
 if not p.exists():return []
 return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]

def original(b):
 if b=='bffpair':
  one=json.loads((SOURCES/'bff_turn1.json').read_text());two=json.loads((SOURCES/'bff_turn2.json').read_text())
  return dict(id='original',family='single',flow='single',system=one['system'],system_turn2=two['system'],guidelines='',first='',generation=0,parent=None)
 raw=(SOURCES/'alpaca_gpt4_paper.txt').read_text();system=raw.split('<|im_start|>system\n')[1].split('<|im_end|>')[0].rstrip();user=raw.split('<|im_start|>user\n')[1].split('<|im_end|>')[0]
 # Published b5 template -> single comparison. Preserve every original demonstration and guideline,
 # change only the target-batch instructions, retain original target numbering.
 prefix=user.split('## Annotation starts below')[0]
 guidelines=prefix+'## Annotation starts below\nNow is your turn. I will give you one example.\nSelect the preferred answer by saying only Output (a) or Output (b), without explanation.\n\n'
 return dict(id='original',family='single',flow='single',system=system,system_turn2=system,guidelines=guidelines,first='',generation=0,parent=None)

def prepare():
 if (OUT/'manifest.json').exists():
  saved=json.loads((OUT/'manifest.json').read_text())
  if saved.get('selection_policy')!=POLICY:raise RuntimeError('Selection policy mismatch: use a new output directory; historical runs cannot be resumed under new rules.')
  return saved
 old=json.loads((ROOT/'experiments/judge_evolution/results/baseline_v3/manifest.json').read_text());m=copy.deepcopy(old)
 full={x['id']:x for x in json.loads((SOURCES/'bff_full_conversations.json').read_text())}
 for part,xs in m['parts'].items():
  for x in xs:
   if x['bench']=='bffpair':
    f=full[x['key']];assert f['gold']==x['gold'];ca=f['conv_a'];cb=f['conv_b'];assert ca[-1]['content']==x['a'] and cb[-1]['content']==x['b']
    assert len(ca)==len(cb) and len(ca) in [2,4]
    if len(ca)==2:
     template=json.loads((SOURCES/'bff_turn1.json').read_text())['user_template'];body=template.format(question=ca[0]['content'],answer_a=ca[1]['content'],answer_b=cb[1]['content'])
    else:
     assert ca[0]['content']==cb[0]['content'] and ca[2]['content']==cb[2]['content']
     template=json.loads((SOURCES/'bff_turn2.json').read_text())['user_template'];body=template.format(question_1=ca[0]['content'],question_2=ca[2]['content'],answer_a_1=ca[1]['content'],answer_a_2=ca[3]['content'],answer_b_1=cb[1]['content'],answer_b_2=cb[3]['content'])
    x['turn']=len(ca)//2;x['body']=body;x['question_only']='\n\n'.join(m['content'] for m in ca if m['role']=='user')
   else:
    x['turn']=1;x['question_only']=x['question'];x['body']=f"## Example 5\n\n### Instruction 5:\n{x['question']}\n\n### Output (a) for example 5:\n{x['a']}\n\n### Output (b) for example 5:\n{x['b']}\n\n### Which is best for example 5, Output (a) or Output (b)?:\n"
 m.update(version='validation-selection-v1',selection_policy=POLICY,parent_selection='Validation accuracy across all available generations within family plus original fallback; lower cost breaks ties.',final_selection='Same validation ranking as parent selection; no search shortlist.',validation_feedback='Only scalar validation scores used locally for selection. Optimizer feedback examples, labels and errors come only from search.',created=time.time(),budget=15,generations=2,conditions=['original','selected_single','selected_workflow'],note='Corrected exploratory rerun: same group-disjoint partition as prior run, whose test aggregate results have already been seen. Not an untouched confirmatory test. BFF original K7/K8 with distinct conversation histories; AlpacaFarm 2023 greedy GPT4 guidelines/demonstrations with target batch 5→1 only. Original eligible for validation-based parent and final selection in both families. All children are validated immediately; no search-accuracy shortlist. No manual workflow seed. No human reference at inference. No weight updates.',settings=dict(temperature=0,seed=0,small_final_tokens=8192,small_evidence_tokens=4096,large_tokens=8192,optimizer_tokens=8192),sources_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES.iterdir() if p.is_file()})
 for b in ['bffpair','alpacafarm']:
  gs=[{x['group'] for x in m['parts'][b+'/'+phase]} for phase in ['search','validation','test']];assert not gs[0]&gs[1] and not gs[0]&gs[2] and not gs[1]&gs[2]
 dump(OUT/'manifest.json',m);dump(OUT/'original_candidates.json',{b:original(b) for b in ['bffpair','alpacafarm']});return m

def parse(text,b):
 if b=='bffpair':
  tokens=re.findall(r'\[\[([AB])\]\]',text);valid=bool(tokens) and len(set(tokens))==1;pred=int(tokens[-1]=='A') if valid else None
 else:
  # The original published parser accepts a line beginning Output (a)/(b).
  tokens=re.findall(r'(?:^|\n)\s*Output \(([ab])\)',text);valid=len(tokens)==1;pred=int(tokens[0]=='a') if valid else None
 return dict(pred=pred,valid=valid,markers=tokens)

def messages(c,x,evidence=None):
 sysmsg=c['system_turn2'] if x['turn']==2 else c['system'];user=c['guidelines']+x['body']
 if evidence is not None:user+='\n\nPreliminary analysis from a separate call; verify it, since it may be wrong:\n'+evidence
 return [dict(role='system',content=sysmsg),dict(role='user',content=user)]

async def evaluate(engine,c,items,model,phase):
 saved={(r['bench'],r['phase'],r['candidate'],r['model'],r['item_key']):r for r in readjsonl(OUT/'evaluations.jsonl')}
 async def one(x):
  key=(x['bench'],phase,c['id'],model,x['key'])
  if key in saved:return saved[key]
  hashes=[];evidence=None
  if c['flow']!='single':
   prompt=x['body'] if c['flow']=='pair_first' else 'User request (and available question history):\n'+x['question_only']
   first=[dict(role='system',content=c['first']),dict(role='user',content=prompt)]
   r=await engine.call(model,first,4096,dict(phase=phase,bench=x['bench'],candidate=c['id'],stage='evidence',item=x['key']));hashes.append(r['hash']);evidence=r['response']['outputs'][0]['text']
  r=await engine.call(model,messages(c,x,evidence),8192,dict(phase=phase,bench=x['bench'],candidate=c['id'],stage='final',item=x['key']));hashes.append(r['hash']);parsed=parse(r['response']['outputs'][0]['text'],x['bench'])
  rec=dict(bench=x['bench'],phase=phase,candidate=c['id'],family=c['family'],flow=c['flow'],generation=c['generation'],model=model,item_key=x['key'],group=x['group'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],correct=parsed['pred']==x['gold'],**parsed,call_hashes=hashes,cost=sum(engine.saved[h]['cost'] for h in hashes),input_tokens=sum(engine.saved[h]['response']['n_in'] for h in hashes),output_tokens=sum(engine.saved[h]['response']['n_out'] for h in hashes),clean=all(engine.saved[h]['response']['outputs'][0]['clean'] for h in hashes))
  append(OUT/'evaluations.jsonl',rec);return rec
 rows=await asyncio.gather(*(one(x) for x in items));print(f'EVAL {items[0]["bench"]} {phase} {model} {c["id"]} n={len(rows)} acc={sum(r["correct"] for r in rows)/len(rows):.4f} valid={sum(r["valid"] for r in rows)}/{len(rows)}',flush=True);return rows

def decode(text,b):
 obj,_=json.JSONDecoder().raw_decode(text[text.index('{'):]);cs=obj['candidates'];assert len(cs)==2 and {c['family'] for c in cs}=={'single','workflow'}
 for c in cs:
  for src,dst in [('final_turn_one','system'),('final_turn_two','system_turn2'),('user_guidelines','guidelines'),('evidence_instructions','first')]:c[dst]=c.pop(src)
  assert c['flow'] in ['single','question_first','pair_first'];assert (c['family']=='single')==(c['flow']=='single')
  for field in ['system','system_turn2','guidelines','first']:assert isinstance(c[field],str) and len(c[field])<=16000
  assert c['system'] and c['system_turn2'];assert c['flow']=='single' or len(c['first'])>=20
  required=['[[A]]','[[B]]'] if b=='bffpair' else ['Output (a)','Output (b)']
  if b=='alpacafarm':
   assert c['system']==c['system_turn2'], 'AlpacaFarm has only ONE conversation turn. Both final fields must be identical human-preference instructions.'
   assert not any(t in c[f] for t in ['[[A]]','[[B]]'] for f in ['system','system_turn2','guidelines']), 'AlpacaFarm must NEVER request BFF-style [[A]] or [[B]] markers.'
  assert not any('{{' in c[f] for f in ['system','system_turn2','guidelines','first']), 'Return executable instructions only; the runner supplies the item, do not include unresolved double-brace templates.'
  for field in ['system','system_turn2']:
   assert all(token in c[field] for token in required), f'{field} must contain both final verdict markers: {required}'
   assert not re.search(r'do not (?:provide|output|make) (?:a )?final (?:verdict|decision)',c[field],re.I),f'{field} is the FINAL JUDGING CALL, not evidence stage'
 return cs

def validation_winner(candidates,validation_rows,family):
 pool=[c for c in candidates if c['family']==family or c['id']=='original']
 if not pool:raise ValueError('No eligible candidates for '+family)
 missing=[c['id'] for c in pool if not validation_rows.get(c['id'])]
 if missing:raise RuntimeError('Cannot select before validation: '+', '.join(missing))
 return max(pool,key=lambda c:base.score(validation_rows[c['id']]))

async def evolve(engine,m,b):
 path=OUT/f'candidates_{b}.json';cs=json.loads(path.read_text()) if path.exists() else [original(b)];search=m['parts'][b+'/search'];validation=m['parts'][b+'/validation'];scores={};val={}
 for c in cs:
  scores[c['id']]=await evaluate(engine,c,search,'qwen3.5-9b','search')
  val[c['id']]=await evaluate(engine,c,validation,'qwen3.5-9b','validation')
 for gen in range(1,m['generations']+1):
  if any(c['generation']==gen for c in cs):continue
  parents={fam:validation_winner(cs,val,fam) for fam in ['single','workflow']};feedback=[]
  # Record the validation-only selection locally; never expose validation examples to the optimizer.
  history=OUT/f'selection_history_{b}.jsonl'
  if not any(r['generation']==gen for r in readjsonl(history)):
   append(history,dict(generation=gen,timestamp=time.time(),policy=POLICY,pool=[c['id'] for c in cs],parents={fam:c['id'] for fam,c in parents.items()},validation_scores={cid:base.score(rows) for cid,rows in val.items()}))
  for fam,c in parents.items():
   rs=scores[c['id']];bad=[r for r in rs if not r['correct']];good=[r for r in rs if r['correct']]
   examples=[];seen=set()
   for r in bad[:6]+good[:2]:
    if r['pair_id'] in seen:continue
    seen.add(r['pair_id']);x=next(x for x in search if x['key']==r['item_key']);examples.append(dict(input=x['body'],turn=x['turn'],human_preference='A' if r['gold'] else 'B',judge_output=engine.saved[r['call_hashes'][-1]]['response']['outputs'][0]['text'],correct=r['correct']))
    if len(examples)==4:break
   feedback.append(dict(family_to_improve=fam,parent=c,search_accuracy=base.score(rs)[0],examples=examples))
  system='''Refine an LLM judge starting from the ORIGINAL BENCHMARK PAPER prompt using DEVELOPMENT feedback only. Preserve the task described in the ACTIVE BENCHMARK instruction below. You may revise judging criteria, reasoning instructions, demonstrations/guidelines, and the procedure. Propose TWO children: single (one call) and workflow (two calls). No tools, external sources, model training, more than two inference calls, memorized questions, labels, IDs or model names. Workflow first stage may see only the question/history (question_first) or both responses (pair_first); final stage sees original input plus that fallible analysis. Do not claim first-stage evidence is trusted. Final output format MUST match the ACTIVE BENCHMARK contract below. The evaluator uses the same final parser for all candidates. IMPORTANT: final_turn_one and final_turn_two are BOTH FINAL ADJUDICATION prompts, for dataset CONVERSATION turn 1 versus 2; neither is an evidence stage. Each MUST require the benchmark final verdict markers. Set equal for AlpacaFarm. user_guidelines is editable user-role prefatory instructions; original item body remains fixed. evidence_instructions is the ONLY first-stage evidence prompt, empty for single. Every instruction string <=16000 characters. Return valid JSON only, with exactly: {"candidates":[{"family":"single","flow":"single","final_turn_one":"...","final_turn_two":"...","user_guidelines":"...","evidence_instructions":"","change_rationale":"..."},{"family":"workflow","flow":"pair_first","final_turn_one":"...","final_turn_two":"...","user_guidelines":"...","evidence_instructions":"...","change_rationale":"..."}]}. Use explicit, executable checks. Concise general instructions are preferable to copying large demonstrations. This is bounded refinement, not a reproduction of Promptbreeder or AutoCalibrate.'''
  system += ('\nACTIVE BENCHMARK: BFF pairwise correctness. final_turn_one judges conversation question 1; final_turn_two judges conversation question 2 using full histories. BOTH final prompts must demand a short explanation followed by [[A]] or [[B]]. evidence_instructions alone controls workflow stage 1.' if b=='bffpair' else '\nACTIVE BENCHMARK: ALPACAFARM HUMAN PREFERENCE. There is only ONE conversation turn; final_turn_one and final_turn_two MUST BE EXACTLY IDENTICAL preference-judging instructions. Do NOT judge a separate correctness task or ask for [[A]]/[[B]]. Both final prompts MUST demand ONLY Output (a) or Output (b), no rationale. A in development labels means Output (a), B means Output (b). Prioritize the original user request, helpfulness, factuality, naturalness and human preference. Only evidence_instructions controls workflow stage 1, and it may reason; the final stage must return the original native choice format.')
  r=await engine.call('gpt-oss-120b',[dict(role='system',content=system),dict(role='user',content=json.dumps(dict(benchmark=b,generation=gen,original_prompt=original(b),feedback=feedback),ensure_ascii=False))],8192,dict(phase='optimizer',bench=b,generation=gen))
  proposal_messages=[dict(role='system',content=system),dict(role='user',content=json.dumps(dict(benchmark=b,generation=gen,original_prompt=original(b),feedback=feedback),ensure_ascii=False))]
  for attempt in range(3):
   try:
    children=decode(r['response']['outputs'][0]['text'],b);break
   except Exception as e:
    append(OUT/'optimizer_rejections.jsonl',dict(hash=r['hash'],bench=b,generation=gen,attempt=attempt,error=str(e)))
    if attempt==2:raise
    proposal_messages += [dict(role='assistant',content=r['response']['outputs'][0]['text']),dict(role='user',content='Structural validation failed: '+str(e)+'. Correct the proposal. Both final_turn_one AND final_turn_two must make a final decision. They are dataset conversation turns, NOT workflow stages. Only evidence_instructions is the evidence-stage prompt. Return the complete corrected JSON.')]
    r=await engine.call('gpt-oss-120b',proposal_messages,8192,dict(phase='optimizer_repair',bench=b,generation=gen,attempt=attempt+1))
  for c in children:c.update(id=f'g{gen}_{c["family"]}',generation=gen,parent=parents[c['family']]['id'],optimizer_hash=r['hash'])
  cs+=children;dump(path,cs)
  for c in children:
   scores[c['id']]=await evaluate(engine,c,search,'qwen3.5-9b','search')
   val[c['id']]=await evaluate(engine,c,validation,'qwen3.5-9b','validation')
 # No search-score shortlist: all candidates across generations remain eligible.
 winners={fam:validation_winner(cs,val,fam) for fam in ['single','workflow']}
 dump(OUT/f'frozen_{b}.json',dict(frozen_at=time.time(),winners=winners,validation_scores={k:base.score(v) for k,v in val.items()},selection_policy=POLICY,selection='Validation accuracy for BOTH parent and final selection across all generations; lower cost breaks accuracy ties; stable order breaks exact ties. Original eligible in both families. No search shortlist.'))
 return winners

async def main(a):
 global OUT
 OUT=Path(a.out);base.OUT=OUT;m=prepare();print('PARTITIONS',json.dumps({k:dict(n=len(v),groups=len({x['group'] for x in v})) for k,v in m['parts'].items()}),flush=True)
 if a.action=='prepare':return
 engine=base.Engine(a.budget);await engine.init()
 for model in MODELS:
  for b in ['bffpair','alpacafarm']:
   rows=await evaluate(engine,original(b),m['parts'][b+'/search'][:2],model,'feasibility')
   if not all(r['valid'] for r in rows):raise RuntimeError('Original-prompt development feasibility failed; inspect saved outputs before broad dispatch')
 winners={}
 for b in ['bffpair','alpacafarm']:
  frozen=OUT/f'frozen_{b}.json';winners[b]=json.loads(frozen.read_text())['winners'] if frozen.exists() else await evolve(engine,m,b)
 if not (OUT/'freeze_gate.json').exists():dump(OUT/'freeze_gate.json',dict(timestamp=time.time(),winner_hashes={b:sha(w) for b,w in winners.items()}))
 for b in ['bffpair','alpacafarm']:
  for model in MODELS:
   for c in {c['id']:c for c in [original(b),winners[b]['single'],winners[b]['workflow']]}.values():await evaluate(engine,c,m['parts'][b+'/test'],model,'test')
 dump(OUT/'run_status.json',dict(complete=True,completed_unique_calls=len(engine.saved),known_cost=engine.spent,failures=engine.failures,finished=time.time()));print('COMPLETE',len(engine.saved),engine.spent,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);p.add_argument('--out',default=str(OUT));p.add_argument('--budget',type=float,default=15);asyncio.run(main(p.parse_args()))
