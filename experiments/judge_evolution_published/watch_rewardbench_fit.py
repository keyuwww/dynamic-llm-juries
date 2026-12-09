"""Reload report code each minute; never performs model calls."""
import fcntl
import importlib
import os
import time
import traceback
import report_rewardbench_fit as report

if __name__=='__main__':
    with (report.OUT/'report.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
        while True:
            try:
                importlib.reload(report);report.build()
                status=report.read(report.OUT/'run_status.json') or {}
                if status.get('complete') or status.get('error'):break
            except Exception:traceback.print_exc()
            time.sleep(60)
