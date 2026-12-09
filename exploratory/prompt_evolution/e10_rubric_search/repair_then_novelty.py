"""Replay quarantined selections from exact cached calls, then run frozen E11 studies."""
import fcntl
import os
import subprocess
import sys
import time
from run import HERE,OUT,DEADLINE,load,save

def main():
    audit=HERE/'audit/pre_parser_fix';completion=OUT/'completion.json'
    if not (audit/'archive.json').exists():
        while not completion.exists():
            if time.time()>DEADLINE-300:raise RuntimeError('deadline before drain')
            time.sleep(10)
        with (OUT/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            objs=[OUT/k for k in load(OUT/'manifest.json')['plans']]+[completion]
            for src in objs:
                assert src.exists() and not (audit/src.name).exists()
                src.rename(audit/src.name)
            save(audit/'archive.json',dict(reason='Original score parser missed the scale in template echoes; all derived files invalidated.',files=[p.name for p in objs]))
    env=dict(os.environ,HF_HUB_OFFLINE='1',LOKY_MAX_CPU_COUNT='2')
    for script,marker in [('run.py',completion),('memory.py',OUT/'memory/completion.json'),('locality.py',OUT/'memory/final_ledger.json'),('replay.py',OUT/'memory/replay/completion.json'),('replay_report.py',None)]:
        if marker and marker.exists():continue
        subprocess.run([sys.executable,str(HERE/script)],cwd=HERE,env=env,check=True,timeout=max(1,DEADLINE-time.time()))
if __name__=='__main__':main()
