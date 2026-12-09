"""Launch the controller detached after explicit budget reconciliation."""
import time,sys
from prepare import HERE,save
from run import env
env()
import modal,remote
if __name__=='__main__':
 with modal.enable_output(),remote.app.run(detach=True):
  c=remote.controller.spawn(resume='--resume' in sys.argv);save(HERE/'cloud_dispatch.json',dict(call=c.object_id,time=time.time(),app=remote.app.app_id));print('Detached controller:',c.object_id,flush=True)
