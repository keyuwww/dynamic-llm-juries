"""Persistent CPU orchestration for two private, batched Modal judge workers.

Full runs are dispatched explicitly by launch(), never by importing this module.
"""
import asyncio
import gzip
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import modal
import modal_evolution_gpu as gpu

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
app=modal.App('judge-evolution-strength-controller-v1')
results=modal.Volume.from_name('judge-evolution-strength-results-v1',create_if_missing=True)
weights=gpu.weights
SOURCE_FILES=['run_rewardbench_fit.py','fit_engine.py','fit_modal_engine.py','prepare_rewardbench_fit.py',
              'single_answer_search.py','leakage_guard.py','modal_evolution_gpu.py']
image=gpu.image.pip_install('tinker==0.39.0','tinker-cookbook==0.6.1','pandas>=2','pyarrow>=14')
for name in SOURCE_FILES:
    image=image.add_local_file(HERE/name,'/root/repo/experiments/judge_evolution_published/'+name)
image=image.add_local_file(HERE/'modal_strength_controller.py','/root/repo/experiments/judge_evolution_published/modal_strength_controller.py')
image=image.add_local_file(REPO/'experiments/llm_mediated_router/run.py','/root/repo/experiments/llm_mediated_router/run.py')
image=image.add_local_file(REPO/'experiments/tinker_pool/common.py','/root/repo/experiments/tinker_pool/common.py')


def bundle(out):
    tmp=out/'report_bundle.tgz.tmp';dest=out/'report_bundle.tgz'
    selected=list(out.glob('*.json'))+list((out/'searches').glob('*.json'))
    for folder in (out/'evaluations').glob('*'):
        selected.extend(folder.glob('original_train_*.json'));selected.extend(folder.glob('*_test_*.json'))
    for path in (out/'searches').glob('*.json'):
        state=json.loads(path.read_text())
        if state.get('frozen'):
            # Existing search state records identify model in the manifest.
            model=json.loads((out/'manifest.json').read_text())['judge_model']
            file=out/'evaluations'/state['run']/f'{state["frozen"]["id"]}_train_{model}.json'
            if file.exists():selected.append(file)
    with tarfile.open(tmp,'w:gz') as tar:
        for path in sorted(set(selected)):
            if path.is_file():tar.add(path,arcname=str(path.relative_to(out)))
    tmp.replace(dest)


async def execute(model):
    import hashlib
    import fcntl
    sys.path.insert(0,'/root/repo/experiments/judge_evolution_published')
    import single_answer_search as s
    import prepare_rewardbench_fit as prep
    import run_rewardbench_fit as r
    import fit_modal_engine as engine
    out=Path('/results')/model;out.mkdir(exist_ok=True)
    lock=(out/'process.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    source=json.loads(Path('/results/source_manifest.json').read_text())
    assert source['integrity']==s.digest({k:v for k,v in source.items() if k!='integrity'})
    m=dict(source);m.update(protocol='model-strength-modal-v1',judge_model=model,budget=15,
                           models={model:gpu.SPECS[model]['model'],'gpt-oss-120b':s.MODEL_IDS['gpt-oss-120b']},
                           source_integrity=source['integrity'],backend='Modal vLLM BF16 non-thinking',
                           gpu_spec=gpu.SPECS[model],optimizer_api_budget_usd=15,
                           controller_wall_hours_cap=18,
                           tie_breaker='Historical per-token price proxy; actual GPU time cost reported separately')
    m['integrity']=s.digest({k:v for k,v in m.items() if k!='integrity'})
    path=out/'manifest.json'
    if path.exists():assert json.loads(path.read_text())==m
    else:s.dump(path,m)
    code={name:hashlib.sha256((Path('/root/repo/experiments/judge_evolution_published')/name).read_bytes()).hexdigest()
          for name in SOURCE_FILES+['modal_strength_controller.py']}
    cf=out/'extension_code_freeze.json'
    if cf.exists():assert json.loads(cf.read_text())==code,'Extension code changed after freeze'
    else:s.dump(cf,code)
    prep.prepare=lambda:m;r.OUT=out;r.JUDGE=model
    engines=[]
    class RecordedEngine(engine.Engine):
        def __init__(self,*args):super().__init__(*args);engines.append(self)
    r.Engine=RecordedEngine;engine.CHECKPOINT=results.commit
    started=time.time()
    async def monitor():
        while True:
            states=[json.loads(p.read_text()) for p in (out/'searches').glob('*.json')]
            progress=dict(model=model,attempts=sum(len(x['attempts']) for x in states),
                          frozen=sum(bool(x.get('frozen')) for x in states),elapsed_seconds=time.time()-started,
                          optimizer_cost=engines[0].spent if engines else 0,updated=time.time())
            s.dump(out/'controller_progress.json',progress);bundle(out);await asyncio.to_thread(results.commit)
            print(json.dumps(progress),flush=True);await asyncio.sleep(90)
    watcher=asyncio.create_task(monitor())
    try:
        await asyncio.wait_for(r.main('run'),18*3600)
        states=[json.loads(p.read_text()) for p in (out/'searches').glob('*.json')]
        freeze=json.loads((out/'global_freeze.json').read_text())
        assert len(states)==40 and all(len(x['attempts'])==12 and x.get('frozen') for x in states)
        assert freeze['searches']=={x['run']:s.digest(x) for x in states}
        for state in states:
            training={c['id']:json.loads(r.eval_path(state['run'],c,'train',model).read_text()) for c in state['candidates']}
            assert r.select(state['candidates'],training,state['bench'])['id']==state['frozen']['id']
            testfile=r.eval_path(state['run'],state['frozen'],'test',model)
            rows=json.loads(testfile.read_text());allowed=set(m['folds'][state['fold']]['parts']['test'])
            assert {x['item'] for x in rows}=={x['key'] for x in m['items'] if x['key'] in allowed and x['bench']==state['bench']}
            assert testfile.stat().st_mtime>=freeze['timestamp']
        prep.audit_folds(m)
        assert not engines[0].saved.unresolved()
        s.dump(out/'final_verification.json',dict(passed=True,searches=40,attempts=480,
                    training_selected=True,heldout_membership_verified=True,global_freeze_verified=True,
                    completed_dispatches=True,optimizer_cost=engines[0].spent,
                    cpu_controller_elapsed_seconds=time.time()-started,
                    compute_cost_kind='GPU/CPU time is separate from token-equivalent selection proxy'))
    except BaseException as e:
        s.dump(out/'run_status.json',dict(complete=False,stage='stopped',error=type(e).__name__,detail=str(e)[:400],stopped=time.time()))
        raise
    finally:
        watcher.cancel()
        try:await watcher
        except asyncio.CancelledError:pass
        for eng in engines:await eng.close()
        bundle(out);await asyncio.to_thread(results.commit);lock.close()
    return json.loads((out/'run_status.json').read_text())


# A named secret is created explicitly by the local launch helper. Neither the
# local .env nor Modal credentials are copied into the application image.
@app.function(image=image,volumes={'/results':results,'/weights':weights},cpu=4,memory=12288,
              timeout=19*3600,max_containers=2,secrets=[modal.Secret.from_name('judge-evolution-optimizer-v1')])
def run_one(model):
    if model not in gpu.SPECS:raise ValueError('Unknown judge')
    return asyncio.run(execute(model))


@app.function(image=modal.Image.debian_slim(python_version='3.13'),volumes={'/results':results},timeout=600)
def snapshot(model):
    results.reload()
    path=Path('/results')/model/'report_bundle.tgz'
    return path.read_bytes() if path.exists() else None
