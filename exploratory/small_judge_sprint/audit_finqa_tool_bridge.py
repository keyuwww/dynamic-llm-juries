"""Outcome-informed, zero-call bridge of saved arithmetic requests; not confirmation."""
import json,sys,re,time,hashlib
from pathlib import Path
from decimal import Decimal as D
import pandas as pd
from transformers import AutoTokenizer
H=Path(__file__).parent;sys.path.insert(0,str(H));from bounded_tool_bridge import python_block,run_arithmetic_block,choose_scalar
O=H/'finqa_transfer';m=json.loads((O/'manifest.json').read_text());xs={x['key']:x for x in m['items']};rows=[json.loads(s) for s in (O/'native20_predictions.jsonl').open()];keys={x['call_hash'] for x in rows};calls={r['hash']:r for r in map(json.loads,(H/'inference/calls.jsonl').open()) if r['hash'] in keys};tok=AutoTokenizer.from_pretrained('openai/gpt-oss-20b',local_files_only=True);out=[];repairs=[]
for r in rows:
 z=dict(r,original_valid=r['valid'],original_correct=r['correct'],bridge_used=False)
 if not r['valid']:
  x=xs[r['item_key']];tokens=calls[r['call_hash']]['response']['raw_response']['sequences'][0]['tokens'];decoded=tok.decode(tokens);start=time.perf_counter()
  try:
   code=python_block(decoded);allowed={D(s.replace(',','')) for s in re.findall(r'-?\d[\d,]*(?:\.\d+)?',x['question'])}|{D(0),D(1),D(100)};value,used=run_arithmetic_block(code,allowed);pred=choose_scalar(value,x['a'],x['b']);z.update(pred=pred,valid=True,correct=pred==x['gold'],bridge_used=True);repairs.append(dict(item_key=r['item_key'],group=r['group'],code=code,numeric_result=str(value),literal_values=used,pred=pred,gold=x['gold'],correct=pred==x['gold'],execution_ms=(time.perf_counter()-start)*1000,scope='Arithmetic-only raw tool block and strict scalar-answer schema; no gold in execution or selection'))
  except (ValueError,AssertionError,ArithmeticError,SyntaxError) as exc:z['bridge_failure']=type(exc).__name__
 out.append(z)
# Safety/contract checks intentionally cover operations the bridge must refuse.
blocked=0
for code in ['import os\n1','__import__("os")','x=1\nx.__class__','[1][0]','while True: pass','2**100000','True','1/0','999+1']:
 try:run_arithmetic_block(code,{D(0),D(1),D(2),D(100)});raise RuntimeError('An unsupported block was accepted')
 except (ValueError,AssertionError,ArithmeticError,SyntaxError):blocked+=1
assert blocked==9
(O/'bridge_predictions.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in out));(O/'bridge_repairs.json').write_text(json.dumps(repairs,indent=2));result=dict(status='Post hoc outcome-informed workflow repair on saved outputs, not an independently confirmed improvement',new_api_cost=0,model='gpt20_native_2048_plus_bounded_arithmetic_bridge',n=len(out),groups=len({r['group'] for r in out}),original_accuracy=sum(r['correct'] for r in rows)/len(rows),bridged_accuracy=sum(r['correct'] for r in out)/len(out),repaired_presentations=len(repairs),repaired_source_groups=len({r['group'] for r in repairs}),runtime_cost_per1000=sum(r['cost'] for r in out)/len(out)*1000,unsupported_safety_blocks_rejected=blocked,allowed='Short scalar arithmetic assignments/expressions with source-present numeric literals and constants0,1,100; no ordinary Python execution',limitations=['Only one source question supplies the two repaired requests','Correct arithmetic does not certify operator semantics','Strict scalar candidates differ from free-form BFF answers','No independent fresh-domain or formal risk guarantee','This is a standard tool-handling baseline, not a novel evolutionary algorithm'],code_sha256=hashlib.sha256((H/'bounded_tool_bridge.py').read_bytes()).hexdigest());(O/'bridge_metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
