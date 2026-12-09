"""Prepare, explicitly launch, and collect the private Modal replication."""
import argparse
import asyncio
import json
import sqlite3
import sys
import tarfile
import io
from pathlib import Path
import time
import single_answer_search as s
import prepare_rewardbench_fit as prep

BASE=prep.OUT;OUT=BASE/'model_strength_modal_v1'


def auth():
    sys.path.insert(0,str(s.ROOT/'experiments/judge_confidence'))
    from jc_common import modal_env
    assert modal_env(),'Modal credentials missing'
    sys.path.insert(0,str(s.ROOT/'experiments/tinker_pool'))
    from common import load_env
    load_env()


def export_prior():
    dest=OUT/'prior_120b.sqlite'
    if dest.exists():return dest
    src=sqlite3.connect(f'file:{BASE/"cache.sqlite"}?mode=ro',uri=True)
    dst=sqlite3.connect(dest)
    dst.executescript('CREATE TABLE calls(hash TEXT PRIMARY KEY,model TEXT,cost REAL,charged INTEGER,payload BLOB);CREATE TABLE requests(hash TEXT PRIMARY KEY,payload BLOB,state TEXT,worst REAL);')
    with dst:
        for h,model,cost,blob in src.execute('SELECT hash,model,cost,payload FROM calls WHERE model="gpt-oss-120b"'):
            req=src.execute('SELECT payload FROM requests WHERE hash=?',(h,)).fetchone()[0]
            dst.execute('INSERT INTO calls VALUES(?,?,?,?,?)',(h,model,cost,0,blob))
            dst.execute('INSERT INTO requests VALUES(?,?,?,?)',(h,req,'complete',0))
    dst.close();src.close();return dest


def deploy():
    auth();import os,modal
    assert os.environ.get('TINKER_API_KEY')
    # Only the optimizer's key is supplied to CPU orchestration, never the .env.
    modal.Secret.objects.create('judge-evolution-optimizer-v1',{'TINKER_API_KEY':os.environ['TINKER_API_KEY']},allow_existing=True)
    import modal_strength_controller as c
    prior=export_prior()
    with c.results.batch_upload(force=True) as upload:
        upload.put_file(BASE/'manifest.json','/source_manifest.json')
        upload.put_file(prior,'/prior_120b.sqlite')
    with modal.enable_output():
        c.app.deploy()
    s.dump(OUT/'controller_deployment.json',dict(app='judge-evolution-strength-controller-v1',prepared=time.time(),full_runs_started=False))


def launch():
    auth();import modal
    import modal_evolution_gpu as g
    summaries={key:json.loads((OUT/key/'preflight_summary.json').read_text()) for key in g.SPECS}
    # A conservative projection uses full gross call counts and twice measured
    # original-prompt runtime, plus optimizer and other overhead. No cache savings
    # are required to make this estimate fit the original remaining allocation.
    projected=sum(x['gross_train_gpu_usd'] for x in summaries.values())*2*1.2+50
    remaining=500-247.598118357-.09198309-10
    if projected>remaining:raise RuntimeError(f'Modal conservative projection ${projected:.2f} exceeds remaining allocation ${remaining:.2f}; no full runs launched')
    existing=OUT/'cloud_calls.json'
    if existing.exists():raise RuntimeError('Cloud calls already recorded; poll/resume them instead of launching duplicates')
    with modal.enable_output():g.app.deploy()
    fn=modal.Function.from_name('judge-evolution-strength-controller-v1','run_one')
    records={}
    for key in g.SPECS:
        call=fn.spawn(key);records[key]=dict(function_call_id=call.object_id,started=time.time())
        s.dump(existing,dict(models=records,conservative_projection_usd=projected,remaining_allocation=remaining,
                             original_total_cap=500,optimizer_cap_per_model=15,controller_hours_per_model=18))
    print(json.dumps(json.loads(existing.read_text())),flush=True)


def poll():
    auth();import modal
    fn=modal.Function.from_name('judge-evolution-strength-controller-v1','snapshot')
    records=json.loads((OUT/'cloud_calls.json').read_text())
    for key in records['models']:
        raw=fn.remote(key)
        if raw:
            dest=OUT/key;dest.mkdir(exist_ok=True)
            with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:tar.extractall(dest,filter='data')
        status=dest/'run_status.json' if raw else None
        print(key,json.loads(status.read_text()) if status and status.exists() else 'Preparing',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['deploy','launch','poll']);args=p.parse_args()
    OUT.mkdir(exist_ok=True)
    {'deploy':deploy,'launch':launch,'poll':poll}[args.command]()
