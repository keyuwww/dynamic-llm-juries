"""Bounded remote generators using E21's identical inference implementation."""
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path
import modal

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from run_modal import image, infer
app=modal.App('e22-independent-review-confirmation')
image=image.add_local_python_source('run_modal')
resources=dict(image=image,gpu='H100',cpu=8,memory=32768,max_containers=1,scaledown_window=2,volumes={'/weights':modal.Volume.from_name('hf-cache')})

@app.function(**resources,timeout=2500)
def qwen(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('qwen',jobs)

@app.function(**resources,timeout=1500)
def llama(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('llama',jobs)

def main(name):
    for line in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=line.partition('=')
        target={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if target:os.environ.setdefault(target,v.strip().strip('"').strip("'"))
    prompts=json.loads(gzip.decompress((HERE/'prompts.json.gz').read_bytes()))
    assert len(prompts)==2400 and all(hashlib.sha256(t.encode()).hexdigest()==h for h,t in prompts.items())
    path=HERE/(name+'.jsonl')
    done={(r['h'],r['seed']) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    expected={(h,s) for h in prompts for s in [2201,2202,2203]}
    assert done<=expected
    jobs=[(h,s,prompts[h]) for h,s in sorted(expected-done)]
    if not jobs:return
    worker={'qwen':qwen,'llama':llama}[name]
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in worker.remote_gen(jobs):
            for row in rows:f.write(json.dumps(row)+'\n')
            f.flush();print(name,'saved',len(rows),rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main(sys.argv[1])
