import json,time,subprocess,sys
from pathlib import Path
H=Path(__file__).parent
while not (H/'finance_cv/training_status.json').exists():time.sleep(30)
assert json.loads((H/'finance_cv/training_status.json').read_text())['complete']
for script in ['archive_checkpoints.py','reconcile_retention.py','checkpoint_inventory.py']:
 with (H/'distillation/final_archive.log').open('a') as log:subprocess.run([sys.executable,str(H/script)],stdout=log,stderr=subprocess.STDOUT,check=True)
(H/'distillation/final_archive_status.json').write_text(json.dumps(dict(complete=True,finished=time.time())))
