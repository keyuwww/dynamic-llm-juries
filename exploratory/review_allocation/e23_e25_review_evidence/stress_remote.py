import gzip,json,sys
from pathlib import Path
import modal
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from run_modal import image,infer
app=modal.App('e25-reference-quality')
@app.function(image=image.add_local_python_source('run_modal'),gpu='H100',cpu=8,memory=32768,volumes={'/weights':modal.Volume.from_name('hf-cache')},max_containers=1,scaledown_window=2,timeout=900)
def judge(model,jobs):
    from run_modal import infer
    yield from infer.get_raw_f()(model,jobs)
def main(model):
    from remote_cpu import auth
    from pairs import load,digest
    auth();assert model in ('qwen','llama')
    path=HERE/('human-'+model+'-stress.jsonl');texts=load('human-stress-prompts.json.gz')
    assert all(digest(t)==h for h,t in texts.items())
    done={r['h'] for r in map(json.loads,path.open())} if path.exists() else set()
    todo=[(h,2502,t) for h,t in sorted(texts.items()) if h not in done];assert len(todo)+len(done)==len(texts)
    if not todo:return
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in judge.remote_gen(model,todo):
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush();print('Saved',len(rows),flush=True)
if __name__=='__main__':main(sys.argv[1])
