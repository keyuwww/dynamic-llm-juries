import gzip,hashlib,json,sys
from pathlib import Path
import modal
from remote_cpu import HERE,auth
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
def read(p):return json.loads(gzip.decompress(p.read_bytes()))
def plan(bench):
    pairs=read(HERE/(bench+'-pairs.json.gz'));texts=read(HERE/(bench+'-prompts.json.gz'))
    s=2401 if bench=='mbpp' else 2501
    wanted={(h,z) for r in pairs for k,hs in r['hashes'].items() for h in hs for z in ([s,s+1] if k=='blind' else [s+1])}
    assert all(hashlib.sha256(t.encode()).hexdigest()==h and len(t)<18000 for h,t in texts.items())
    return [(h,z,texts[h]) for h,z in sorted(wanted)]
def main(bench,model):
    auth();assert bench in ['mbpp','human']
    if bench=='human':assert (HERE/'E25-freeze.md').is_file()
    jobs=plan(bench);path=HERE/(bench+'-'+model+'.jsonl')
    used={(r['h'],r['seed']) for r in map(json.loads,path.open())} if path.exists() else set()
    todo=[j for j in jobs if j[:2] not in used]
    assert len(todo)+len(used)==len(jobs)
    if not todo:return
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in {'qwen':qwen,'llama':llama}[model].remote_gen(todo):
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush();print(bench,model,'saved',len(rows),flush=True)
if __name__=='__main__':main(*sys.argv[1:])
