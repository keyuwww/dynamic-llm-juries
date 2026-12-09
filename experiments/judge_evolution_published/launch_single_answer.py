"""Exclusive-process entry point for the single-answer experiment."""
import fcntl
import os
from pathlib import Path
import sys
import single_answer_search as experiment

if __name__ == '__main__':
    out = experiment.DEFAULT_OUT
    if '--out' in sys.argv:
        out = Path(sys.argv[sys.argv.index('--out') + 1])
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'process.lock').open('a+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Another single-answer experiment process already holds the output lock')
        lock.seek(0)
        lock.truncate()
        lock.write(str(os.getpid()))
        lock.flush()
        experiment.main()
