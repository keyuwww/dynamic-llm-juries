"""Matched paired-order controls, queued after the earlier binary controls."""
import json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).parent
while not (H/'distillation/binary_queue_status.json').exists():time.sleep(30)
assert json.loads((H/'distillation/binary_queue_status.json').read_text())['complete']
for v in ['binary_paired_hard_preference','binary_consistency_preference']:
 p=H/'distillation'/v/'status.json'
 if p.exists():
  if json.loads(p.read_text()).get('complete'):continue
  raise RuntimeError('Incomplete run requires inspection')
 with (H/'distillation'/(v+'_training.log')).open('a') as log:subprocess.run([sys.executable,str(H/'train_decision.py'),'--variant',v],stdout=log,stderr=subprocess.STDOUT,check=True)
 print('COMPLETE',v,flush=True)
(H/'distillation/consistency_queue_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
