"""Sequentially train predeclared controls after expanded run; each job enforces shared caps."""
import json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).resolve().parent
while not json.loads((H/'distillation/labels_expanded/status.json').read_text()).get('complete'):
 time.sleep(30)
for v in ['labels_finance','labels_preference','rationale_first']:
 p=H/'distillation'/v/'status.json'
 if p.exists():
  if json.loads(p.read_text()).get('complete'):continue
  raise RuntimeError('An unfinished control needs inspection; no duplicate training is allowed')
 with (H/'distillation'/(v+'_training.log')).open('a') as log:
  subprocess.run([sys.executable,str(H/'train_distill.py'),'--variant',v,'--epochs','1'],stdout=log,stderr=subprocess.STDOUT,check=True)
 print('FINISHED CONTROL',v,flush=True)
(H/'distillation/control_queue_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
