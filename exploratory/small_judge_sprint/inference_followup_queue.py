"""One inference driver at a time: finish new loss controls, then group-CV evaluation."""
import json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).parent
while not (H/'distillation/consistency_queue_status.json').exists():time.sleep(30)
assert json.loads((H/'distillation/consistency_queue_status.json').read_text())['complete']
for script,log in [('topk_validation.py','calibration/topk_followup.log'),('evaluate_finance_cv.py','finance_cv/evaluation.log')]:
 with (H/log).open('a') as f:subprocess.run([sys.executable,str(H/script)],stdout=f,stderr=subprocess.STDOUT,check=True)
 print('COMPLETED',script,flush=True)
(H/'inference_followup_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
