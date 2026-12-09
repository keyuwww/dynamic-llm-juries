"""Refresh the report once a minute and once after run completion or failure."""
import fcntl
import importlib
import time
import traceback
import build_single_answer_report as report

if __name__ == '__main__':
    with (report.OUT/'report_watcher.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            try:
                importlib.reload(report)
                report.build()
                status = report.load(report.OUT/'run_status.json') or {}
                if status.get('complete') or status.get('error'):
                    break
            except Exception:
                traceback.print_exc()
            time.sleep(60)
