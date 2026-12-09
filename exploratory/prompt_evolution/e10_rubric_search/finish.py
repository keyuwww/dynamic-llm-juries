"""Continue the two registered studies serially under the original deadline."""
import os
import subprocess
import sys
import time
from pathlib import Path

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from run import DEADLINE
def main():
    result=BASE/'results/completion.json'
    while not result.exists():
        if time.time()>DEADLINE-120:raise SystemExit('Original deadline reached.')
        time.sleep(10)
    # run.py releases the ledger lock immediately after writing the completion record.
    env=dict(os.environ,HF_HUB_OFFLINE='1',LOKY_MAX_CPU_COUNT='2')
    for script in ['memory.py','locality.py','memory_report.py']:
        subprocess.run([sys.executable,str(BASE/script)],check=True,env=env,cwd=BASE,timeout=max(1,DEADLINE-time.time()))
if __name__=='__main__':main()
