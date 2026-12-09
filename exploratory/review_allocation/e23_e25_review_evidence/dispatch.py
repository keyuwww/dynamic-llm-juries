import gzip,hashlib,json,sys
from pathlib import Path
import modal
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from run_modal import image,infer
app=modal.App('e24-e25-evidence-review')
image=image.add_local_python_source('run_modal')
resources=dict(image=image,gpu='H100',cpu=8,memory=32768,volumes={'/weights':modal.Volume.from_name('hf-cache')},max_containers=1,scaledown_window=2)
@app.function(**resources,timeout=1500)
def qwen(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('qwen',jobs)
@app.function(**resources,timeout=1000)
def llama(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('llama',jobs)
def main(bench,model):
    from remote_cpu import auth
    from collect import plan
    auth();assert bench in ['mbpp','human']
    if bench=='human':assert (HERE/'E25-freeze.md').is_file()
    jobs=plan(bench);extra_keys=set()
    if bench=='human':
        from e25_oracle import extra_jobs
        extra=extra_jobs();extra_keys={j[:2] for j in extra};jobs+=extra
    path=HERE/(bench+'-'+model+'.jsonl')
    used={(r['h'],r['seed']) for r in map(json.loads,path.open())} if path.exists() else set()
    extra_path=HERE/(bench+'-'+model+'-oracle.jsonl')
    if extra_keys and extra_path.exists():used.update((r['h'],r['seed']) for r in map(json.loads,extra_path.open()))
    todo=[j for j in jobs if j[:2] not in used]
    assert len(todo)+len(used)==len(jobs)
    if not todo:return
    from contextlib import ExitStack
    with ExitStack() as stack:
        stack.enter_context(modal.enable_output());stack.enter_context(app.run());f=stack.enter_context(path.open('a'))
        oracle=stack.enter_context(extra_path.open('a')) if extra_keys else None
        for rows in {'qwen':qwen,'llama':llama}[model].remote_gen(todo):
            for r in rows:
                handle=oracle if (r['h'],r['seed']) in extra_keys else f
                handle.write(json.dumps(r)+'\n')
            if oracle:oracle.flush()
            f.flush();print(bench,model,'saved',len(rows),flush=True)
if __name__=='__main__':main(*sys.argv[1:])
