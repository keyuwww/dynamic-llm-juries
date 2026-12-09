import json,time,subprocess,sys
from pathlib import Path
H=Path(__file__).parent
while not (H/'inference_followup_status.json').exists():time.sleep(30)
assert json.loads((H/'inference_followup_status.json').read_text())['complete']
with (H/'bounded_reasoning.log').open('a') as f:subprocess.run([sys.executable,str(H/'bounded_reasoning_pilot.py')],stdout=f,stderr=subprocess.STDOUT,check=True)
(H/'post_cv_inference_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
