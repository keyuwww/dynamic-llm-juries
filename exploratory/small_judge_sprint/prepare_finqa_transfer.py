"""FinQA-derived controlled scalar pairs, frozen before inference; no training."""
import json,re,random,hashlib,datetime,sys,collections
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from eligibility import canon
O=H/'finqa_transfer'
def execute(program):
 steps=re.findall(r'(add|subtract|multiply|divide|exp)\(([^(),]+),\s*([^(),]+)\)',program);assert 1<=len(steps)<=6
 assert re.sub(r'\s+','',program)==','.join(f'{op}({a.strip()},{b.strip()})' for op,a,b in steps).replace(' ','')
 values=[]
 def val(s):
  s=s.strip()
  if re.fullmatch(r'#\d+',s):return values[int(s[1:])]
  if s.startswith('const_'):s=s[6:].replace('m','-')
  assert re.fullmatch(r'-?\d+(?:\.\d+)?',s);return D(s)
 for op,a,b in steps:
  a,b=val(a),val(b)
  if op=='add':v=a+b
  elif op=='subtract':v=a-b
  elif op=='multiply':v=a*b
  elif op=='divide':v=a/b
  else:assert b==int(b) and abs(b)<=10;v=a**int(b)
  assert v.is_finite() and abs(v)<D('1e15');values.append(v)
 return values[-1],len(steps)
def main():
 if (O/'manifest.json').exists():raise SystemExit('FinQA candidate sample already frozen')
 raw=O/'data/test.json';assert hashlib.sha256(raw.read_bytes()).hexdigest()=='831dbfb2e785dbc227f895ce3f24046433467aec67b09db2bd6ac7692a8a30dc';data=json.loads(raw.read_text());local=json.loads((H/'manifest.json').read_text());known={canon(x['question']) for vs in local['parts'].values() for x in vs};localcv=json.loads((H/'finance_cv/manifest.json').read_text());known|={canon(x['question']) for vs in localcv['parts'].values() for x in vs};eligible=[];rejected=collections.Counter()
 for x in data:
  qa=x['qa'];answer=str(qa.get('answer','')).strip().replace(',','').replace('$','').replace(' ','')
  if not re.fullmatch(r'-?\d+(?:\.\d+)?%?',answer):rejected['nonnumeric_or_empty_answer']+=1;continue
  if canon(qa['question']) in known:rejected['exact_local_question_overlap']+=1;continue
  try:
   result,steps=execute(qa['program']);provided=D(str(qa['exe_ans']));assert abs(result-provided)<=max(D('.0001'),abs(result)*D('.00001'));mult=D(100) if answer.endswith('%') else D(1);parsed=D(answer.rstrip('%'));digits=len(answer.rstrip('%').split('.')[1]) if '.' in answer else 0;assert abs(result*mult-parsed)<=D('.5')*(D(10)**(-digits))+max(D('.00001'),abs(parsed)*D('.00001'));value=result*mult;assert abs(value)>=D('.01');precision=D('.000001') if abs(value)<D('.05') else D('.01');right=value.quantize(precision,rounding=ROUND_HALF_UP);wrong=(value*D('1.1')).quantize(precision,rounding=ROUND_HALF_UP);assert right!=wrong
  except (AssertionError,ValueError,ArithmeticError,IndexError):rejected['unsupported_or_inconsistent_program_answer']+=1;continue
  suffix='%' if mult==100 else '';correct=f'The answer is {right}{suffix}.';distractor=f'The answer is {wrong}{suffix}.';context='FINANCIAL REPORT EXCERPT\n'+'\n'.join(x['pre_text'])+'\nTABLE (all rows, no supporting-row annotations)\n'+json.dumps(x.get('table_ori',x['table']),ensure_ascii=False)+'\n'+'\n'.join(x['post_text'])+'\nQUESTION\n'+qa['question'];eligible.append(dict(source_id=x['id'],document_group='/'.join(x['id'].split('/')[:2]),question=context,original_question=qa['question'],correct_response=correct,distractor_response=distractor,gold_program=qa['program'],program_steps=steps,executed_value=str(result),qa_executed_value=str(provided),original_answer=qa['answer'],units_multiplier=str(mult),scalar_precision=str(precision)))
 rng=random.Random(55801);rng.shuffle(eligible);chosen=[];seen=set()
 for x in eligible:
  if x['document_group'] not in seen:chosen.append(x);seen.add(x['document_group'])
  if len(chosen)==16:break
 assert len(chosen)==16;positions=[0,1]*8;rng.shuffle(positions);items=[]
 for i,(x,position) in enumerate(zip(chosen,positions)):
  a,b=(x['correct_response'],x['distractor_response']) if position else (x['distractor_response'],x['correct_response'])
  for order in [0,1]:items.append(dict(bench='finqa_derived',key=f'finqa-{i:02}|o{order}',pair_id=f'finqa-{i:02}',group=x['document_group'],order=order,question=x['question'],a=a if order==0 else b,b=b if order==0 else a,gold=position if order==0 else 1-position,source_id=x['source_id']))
 f=json.loads((H/'primary/freeze.json').read_text());manifest=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),seed=55801,source='https://github.com/czyssrs/FinQA/blob/0f16e2867befa6840783e58be38c9efb9229d742/dataset/test.json',source_commit='0f16e2867befa6840783e58be38c9efb9229d742',source_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),source_git_blob_sha1='59958c7c3bb3b21f4dff6bc912a0fe0ae710aee0',paper='https://aclanthology.org/2021.emnlp-main.300/',source_records=len(data),eligible=len(eligible),rejections=dict(rejected),selected=chosen,items=items,system=f['system'],finance_student=f['primary_students']['bffpair'],finance_sampler=next(c['model_path'] for c in f['small_conditions'] if c['name']==f['primary_students']['bffpair']),conditions=['base4b_fast','finance_student_fast','gpt20_fast','gpt120_fast','gpt120_native_2048'],max_native_tokens=2048,cost_policy='Preflight first16 sources on all conditions; if exact worst token cost exceeds remaining cap, use fixed first8; abort if8 exceeds. Freeze resolved subset before any output.',pair_construction='Same wording and units; correct scalar from independently executed supported gold program versus deterministic10percent multiplicative perturbation. This is not official FinQA QA evaluation.',source_context='Full pre_text, table_ori and post_text; qa.answer/program/exe_ans/gold_inds/steps/retrieval annotations never included in model input.',interpretation='Exploratory external transfer after primary inspection; no checkpoint/model selection; public pretraining contamination possible; tiny synthetic-answer task is not natural response judging.',primary_unchanged=True)
 (O/'manifest.json').write_text(json.dumps(manifest,indent=2));(O/'manifest.sha256').write_text(hashlib.sha256((O/'manifest.json').read_bytes()).hexdigest());print(json.dumps({k:v for k,v in manifest.items() if k not in ['items','selected','system']},indent=2))
if __name__=='__main__':main()
