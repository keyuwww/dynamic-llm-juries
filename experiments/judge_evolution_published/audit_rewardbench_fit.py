"""Final audit of frozen selection, cache provenance, labels and held-out output."""
import csv
import hashlib
import json
import sqlite3
import zlib
from pathlib import Path
import single_answer_search as s
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r


def audit():
    out=prep.OUT;m=json.loads((out/'manifest.json').read_text());prep.audit_folds(m)
    assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
    freeze=json.loads((out/'global_freeze.json').read_text())
    states={p.stem:json.loads(p.read_text()) for p in (out/'searches').glob('*.json')}
    assert len(states)==40 and {k:s.digest(v) for k,v in states.items()}==freeze['searches']
    for name,sha in json.loads((out/'code_freeze.json').read_text()).items():
        assert hashlib.sha256((s.HERE/name).read_bytes()).hexdigest()==sha
    db=sqlite3.connect(f'file:{out/"cache.sqlite"}?mode=ro',uri=True)
    assert db.execute('SELECT count(*) FROM requests WHERE state!="complete"').fetchone()[0]==0
    count,cost=db.execute('SELECT count(*),sum(cost) FROM calls WHERE charged=1').fetchone()
    status=json.loads((out/'run_status.json').read_text());assert status['complete'] and abs(cost-status['cost'])<1e-6 and cost<=m['budget']
    allowance_row=db.execute('SELECT value FROM metadata WHERE key=?',('interruption_allowance_usd',)).fetchone()
    allowance=float(allowance_row[0]) if allowance_row else 0.
    interrupted=[]
    for path in out.glob('interruption_*.json'):
        archived=json.loads(path.read_text())
        assert abs(archived['maximum_possible_cost']-sum(x['maximum_possible_cost'] for x in archived['unknown_dispatches']))<1e-9
        interrupted.extend(archived['unknown_dispatches'])
    assert abs(allowance-sum(x['maximum_possible_cost'] for x in interrupted))<1e-9
    assert cost+allowance<=m['budget']
    for x in interrupted:
        assert x['request']['meta']['phase']=='train' and s.digest(x['request']['config'])==x['hash']
        assert db.execute('SELECT 1 FROM calls WHERE hash=?',(x['hash'],)).fetchone()
    feedback_checks=0
    for blob, in db.execute('SELECT payload FROM calls WHERE model=? AND charged=1',(r.OPT,)):
        rec=json.loads(zlib.decompress(blob))
        if rec['meta']['phase']!='optimizer':continue
        meta=rec['meta'];bench,fold,arm=meta['run'].split('__');fold=int(fold.replace('fold',''))
        r.assert_feedback(m,fold,bench,meta['feedback_keys']);feedback_checks+=1
        qblob=db.execute('SELECT payload FROM requests WHERE hash=?',(rec['hash'],)).fetchone()[0]
        request=json.loads(zlib.decompress(qblob));assert s.digest(request['config'])==rec['hash']
        packet=json.loads(request['config']['messages'][1]['content'])
        assert ('training_examples' in packet)==arm.startswith('guided_')
    exported=[]
    for run,state in states.items():
        assert len(state['attempts'])==12 and state['frozen']
        results={c['id']:json.loads(r.eval_path(run,c,'train',r.JUDGE).read_text()) for c in state['candidates']}
        assert r.select(state['candidates'],results,state['bench'])['id']==state['frozen']['id']
        path=r.eval_path(run,state['frozen'],'test',r.JUDGE);assert path.stat().st_mtime>=freeze['timestamp']
        rows=json.loads(path.read_text());allowed=set(m['folds'][state['fold']]['parts']['test'])
        assert {x['item'] for x in rows}=={x['key'] for x in m['items'] if x['key'] in allowed and x['bench']==state['bench']}
        for row in rows:exported.append(dict(run=run,bench=state['bench'],fold=state['fold'],arm=state['arm'],**row))
    with (out/'heldout_predictions.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(exported[0]));writer.writeheader();writer.writerows(exported)
    result=dict(passed=True,searches=40,proposal_attempts=480,new_calls=count,cost=cost,
                interruption_allowance_usd=allowance,cost_upper_bound=cost+allowance,interrupted_train_dispatches=len(interrupted),
                independent_source_fold_audit=True,all_winners_training_selected=True,
                all_test_artifacts_after_global_freeze=True,optimizer_feedback_audited=feedback_checks,
                exact_request_hashes_verified=True,code_and_manifest_checksums_verified=True,
                completed_dispatches=True,heldout_predictions=len(exported))
    s.dump(out/'final_verification.json',result);db.close();return result


if __name__=='__main__':print(json.dumps(audit(),indent=2))
