"""Sequential follow-up controls; every child reserves its complete job before dispatch."""
import json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).parent
while not json.loads((H/'distillation/choice_only_expanded/status.json').read_text()).get('complete'):time.sleep(30)
for v in ['binary_hard_preference','binary_soft_preference','labels_matched_seed43']:
 p=H/'distillation'/v/'status.json'
 if p.exists():
  if json.loads(p.read_text()).get('complete'):continue
  raise RuntimeError('Incomplete prior control requires inspection')
 cmd=[sys.executable,str(H/('train_distill.py' if v=='labels_matched_seed43' else 'train_decision.py')),'--variant',v]
 if v=='labels_matched_seed43':cmd+=['--epochs','1','--seed','43']
 with (H/'distillation'/(v+'_training.log')).open('a') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
 print('COMPLETE CONTROL',v,flush=True)
(H/'distillation/binary_queue_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
