import hashlib
import json
import sys
from pathlib import Path
import modal

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from run_modal import image, infer
sys.path.insert(0,str(HERE.parent/'e23_e25_review_evidence'))
app=modal.App('e25-no-execution-advice')
image=image.add_local_python_source('run_modal')
resources=dict(image=image,gpu='H100',cpu=8,memory=32768,volumes={'/weights':modal.Volume.from_name('hf-cache')},max_containers=1,scaledown_window=2)

@app.function(**resources,timeout=120)
def teacher(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('llama',jobs)

@app.function(**resources,timeout=600)
def judge(jobs):
    from run_modal import infer
    yield from infer.get_raw_f()('qwen',jobs)

def main(model):
    from remote_cpu import auth
    auth()
    name='teacher-prompts.json' if model=='llama' else 'qwen-prompts.json'
    prompts=json.loads((HERE/name).read_text())
    assert all(hashlib.sha256(t.encode()).hexdigest()==h for h,t in prompts.items())
    seeds=[25100] if model=='llama' else [25101,25102,25103]
    jobs=[(h,s,t) for h,t in sorted(prompts.items()) for s in seeds]
    path=HERE/(model+'.jsonl')
    used={(r['h'],r['seed']) for r in map(json.loads,path.open())} if path.exists() else set()
    assert used<={(h,s) for h,s,_ in jobs}
    remaining=[job for job in jobs if job[:2] not in used]
    if not remaining:return
    with modal.enable_output(),app.run(),path.open('a') as stream:
        for batch in {'llama':teacher,'qwen':judge}[model].remote_gen(remaining):
            for row in batch:stream.write(json.dumps(row)+'\n')
            stream.flush();print(model,'saved',len(batch),flush=True)

if __name__=='__main__':main(sys.argv[1])
