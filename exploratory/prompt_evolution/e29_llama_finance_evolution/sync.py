"""Download committed artifacts and refresh the local report. No model calls."""
import json,time,os,sys,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import modal
from prepare import HERE,read,save
from run import env
env()
V=modal.Volume.from_name('e29-finance-artifacts')
TRACK=HERE/'sync_state.json'
def once():
 prior=read(TRACK) if TRACK.exists() else {};now=dict(prior)
 entries=list(V.iterdir('/',recursive=True))
 allowed={'billing.json','status.json','cloud_started.json','freeze.json','calls.jsonl','requests.jsonl','dispatches.jsonl'}
 def fetch(e):
  name=e.path.lstrip('/');rel=Path(name)
  if '..' in rel.parts:return
  if name not in allowed and not name.startswith(('evaluations/','searches/')):return
  if name.endswith('.tmp') or e.type.name!='FILE':return
  stamp=[e.mtime,e.size]
  if prior.get(name)==stamp:return
  dst=HERE/rel;dst.parent.mkdir(parents=True,exist_ok=True);tmp=dst.with_suffix(dst.suffix+f'.{os.getpid()}.download')
  with tmp.open('wb') as f:
   for chunk in V.read_file(e.path):f.write(chunk)
  tmp.replace(dst);now[name]=stamp
 with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,entries))
 save(TRACK,now)
 cfg=dict(os.environ,MPLCONFIGDIR='/private/tmp/e29-matplotlib')
 subprocess.run([sys.executable,str(HERE/'report.py')],check=True,env=cfg)
 return read(HERE/'status.json').get('state') if (HERE/'status.json').exists() else None
if __name__=='__main__':
 while True:
  try:
   state=once()
   if '--watch' not in sys.argv or (HERE/'cloud_started.json').exists() and state in ('primary_complete','stopped'):break
  except Exception as e:
   print(type(e).__name__,str(e)[:250],flush=True)
   if '--watch' not in sys.argv:raise
  time.sleep(60)
