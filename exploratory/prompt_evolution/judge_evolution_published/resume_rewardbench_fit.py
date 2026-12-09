"""Recover interrupted training dispatches without changing frozen search code.

Unreturned requests are preserved verbatim. Their maximum possible cost is
reserved separately, so retrying cannot exceed the original total budget.
This wrapper does not change prompts, splits, seeds, selection or test timing.
"""
import fcntl
import json
import os
import runpy
import sqlite3
import sys
import time
import zlib
import fit_engine
import prepare_rewardbench_fit as prep


def reconcile():
    out=prep.OUT
    with (out/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=sqlite3.connect(out/'cache.sqlite')
        rows=db.execute('SELECT hash,payload,worst FROM requests WHERE state!="complete"').fetchall()
        if rows:
            records=[dict(hash=h,request=json.loads(zlib.decompress(p)),maximum_possible_cost=w) for h,p,w in rows]
            assert all(x['request']['meta']['phase']=='train' for x in records), 'Only interrupted training judgments may be retried here'
            assert all(db.execute('SELECT 1 FROM calls WHERE hash=?',(h,)).fetchone() is None for h,_,_ in rows)
            archive=out/f'interruption_{time.time_ns()}.json'
            payload=dict(timestamp=time.time(),reason='Processes disappeared without a recorded exception; cause unknown',
                         recovered_completed_calls=db.execute('SELECT count(*) FROM calls').fetchone()[0],
                         unknown_dispatches=records,maximum_possible_cost=sum(w for _,_,w in rows))
            with archive.open('x') as f:
                json.dump(payload,f,indent=2);f.flush();os.fsync(f.fileno())
            prior=db.execute('SELECT value FROM metadata WHERE key=?',('interruption_allowance_usd',)).fetchone()
            allowance=(float(prior[0]) if prior else 0)+payload['maximum_possible_cost']
            with db:
                db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',('interruption_allowance_usd',str(allowance)))
                for h,_,_ in rows:db.execute('DELETE FROM requests WHERE hash=? AND state!="complete"',(h,))
            print(f'Archived {len(rows)} interrupted training dispatches; cumulative unknown-cost allowance ${allowance:.9f}',flush=True)
        db.close()


BaseEngine=fit_engine.Engine
class RecoveryEngine(BaseEngine):
    def __init__(self,out,budget=500):
        super().__init__(out,budget)
        row=self.saved.db.execute('SELECT value FROM metadata WHERE key=?',('interruption_allowance_usd',)).fetchone()
        allowance=float(row[0]) if row else 0
        self.budget=budget-allowance
        print(f'Resuming exact-request cache; recorded spend ${self.spent:.6f}; unknown-cost allowance ${allowance:.6f}; effective cap ${self.budget:.6f}',flush=True)


if __name__=='__main__':
    reconcile()
    fit_engine.Engine=RecoveryEngine
    sys.argv=[str(prep.s.HERE/'run_rewardbench_fit.py'),'run']
    runpy.run_path(sys.argv[0],run_name='__main__')
