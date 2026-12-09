import fcntl,importlib,time,traceback
import report
with (report.r.OUT/'report.lock').open('a+') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 while True:
  try:
   importlib.reload(report);result=report.build()
   if result and (result['complete'] or result['stage']=='stopped'):break
  except Exception:traceback.print_exc()
  time.sleep(60)
