"""Fixed group-CV training; optional full refit only after its predeclared OOF gate."""
import json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).parent
while not (H/'distillation/consistency_queue_status.json').exists():time.sleep(30)
assert json.loads((H/'distillation/consistency_queue_status.json').read_text())['complete']
def train(variant):
 p=H/'distillation'/variant/'status.json'
 if p.exists():
  if json.loads(p.read_text()).get('complete'):return
  raise RuntimeError('Unfinished training attempt requires inspection')
 with (H/'finance_cv'/(variant+'_training.log')).open('a') as log:subprocess.run([sys.executable,str(H/'train_decision.py'),'--variant',variant],stdout=log,stderr=subprocess.STDOUT,check=True)
 print('CV TRAINED',variant,flush=True)
for fold in range(3):train('cv_finance_fold'+str(fold))
(H/'finance_cv/folds_training_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
while not (H/'finance_cv/gate.json').exists():time.sleep(30)
gate=json.loads((H/'finance_cv/gate.json').read_text());refit=bool(gate['refit_allowed'])
if refit:train('cv_finance_refit')
(H/'finance_cv/training_status.json').write_text(json.dumps(dict(complete=True,refit_trained=refit,finished=time.time())))
