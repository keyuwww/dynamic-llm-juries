"""Complete the previously omitted 4B C2 control, without any new evolution or selection."""
import asyncio,hashlib,importlib.util,json,shutil,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('judge_evolution_runtime',HERE/'run.py');runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)
OUT=runtime.OUT
async def main():
 m=json.loads((OUT/'manifest.json').read_text());snap=OUT/'c2_4b_completion';snap.mkdir(exist_ok=True)
 if not (snap/'authorization.json').exists():
  for name in ['run_status.json','report_metrics.json','condition_metrics.csv','completion_audit.json','evaluations.jsonl']:
   if (OUT/name).exists():shutil.copyfile(OUT/name,snap/('before_'+name))
  runtime.dump(snap/'authorization.json',dict(authorized_request='Also include 4B to make it complete.',created=time.time(),model='qwen3.5-4b',candidate='manual_workflow',condition='C2',phase='test',items={b:len(m['parts'][b+'/test']) for b in ['bffpair','alpacafarm']},frozen_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in OUT.glob('frozen_*.json')},note='Post-run control completion authorized after original held-out results. Existing procedures, partitions, settings and parsing are unchanged; no retuning.'))
 auth=json.loads((snap/'authorization.json').read_text());engine=runtime.Engine(14.70);before=set(engine.saved);spent_before=engine.spent
 runtime.load_env()
 import tinker
 engine.clients['qwen3.5-4b']=await asyncio.to_thread(runtime.RecordingChat,runtime.MODELS['qwen3.5-4b'],tinker.ServiceClient(),'off')
 for b in ['bffpair','alpacafarm']:
  await runtime.evaluate(engine,runtime.SEEDS[3],m['parts'][b+'/test'],'qwen3.5-4b','test')
 assert all(hashlib.sha256((OUT/name).read_bytes()).hexdigest()==digest for name,digest in auth['frozen_sha256'].items())
 rows=[r for r in runtime.readjsonl(OUT/'evaluations.jsonl') if r['model']=='qwen3.5-4b' and r['candidate']=='manual_workflow' and r['phase']=='test'];assert len(rows)==128
 added=[r for h,r in engine.saved.items() if h not in before]
 assert all(r['model']=='qwen3.5-4b' and r['meta']['candidate']=='manual_workflow' and r['meta']['phase']=='test' for r in added)
 runtime.dump(snap/'completion.json',dict(complete=True,finished=time.time(),new_unique_calls=len(added),new_cost=engine.spent-spent_before,total_active_cost=engine.spent,total_saved_calls=len(engine.saved),new_evaluation_records=len(rows),benchmarks={b:dict(n=len([r for r in rows if r['bench']==b]),accuracy=sum(r['correct'] for r in rows if r['bench']==b)/len([r for r in rows if r['bench']==b])) for b in ['bffpair','alpacafarm']},frozen_procedures_unchanged=True))
 old=json.loads((OUT/'run_status.json').read_text());old.update(complete=True,completed_unique_calls=len(engine.saved),known_cost=engine.spent,c2_4b_completed=time.time());runtime.dump(OUT/'run_status.json',old)
 print('C2_4B_COMPLETE',json.dumps(json.loads((snap/'completion.json').read_text())),flush=True)
if __name__=='__main__':asyncio.run(main())
