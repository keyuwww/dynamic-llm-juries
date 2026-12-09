"""Same remote judge, same answers, same seeds. Swap only response header letters."""
import gzip,hashlib,json,os,sys
from pathlib import Path
import modal
from run_modal import image,infer
HERE=Path(__file__).resolve().parent
app=modal.App('e21-header-control')
@app.function(image=image.add_local_python_source('run_modal'),gpu='H100',cpu=8,memory=32768,timeout=2100,max_containers=1,scaledown_window=2,volumes={'/weights':modal.Volume.from_name('hf-cache')})
def run_headers(model,jobs):
    yield from infer.get_raw_f()(model,jobs)
def relabel(t):
    a='\n[RESPONSE A]\n';b='\n[RESPONSE B]\n'
    assert t.count(a)==t.count(b)==1 and '\n[INTERMEDIATE HEADER]\n' not in t
    return t.replace(a,'\n[INTERMEDIATE HEADER]\n').replace(b,a).replace('\n[INTERMEDIATE HEADER]\n',b)
def jobs_for(model):
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    prompts=json.loads(gzip.decompress((HERE/'prompts.json.gz').read_bytes()))
    keys={h for r in pairs for h in r['hashes'][2:]}
    mapping={h:relabel(prompts[h]) for h in sorted(keys)}
    assert all(relabel(t)==prompts[h] for h,t in mapping.items())
    path=HERE/(model+'-headers.jsonl')
    existing={(r['h'],r['seed']) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    return path,[(hashlib.sha256(t.encode()).hexdigest(),s,t) for h,t in mapping.items() for s in (2101,2102) if (hashlib.sha256(t.encode()).hexdigest(),s) not in existing]
def main(model):
    assert model in ('qwen','llama')
    for l in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=l.partition('=')
        name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if name:os.environ.setdefault(name,v.strip().strip('"').strip("'"))
    path,jobs=jobs_for(model)
    if not jobs:return
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in run_headers.remote_gen(model,jobs):
            for row in rows:f.write(json.dumps(row)+'\n')
            f.flush();print(model,'headers saved',len(rows),rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main(sys.argv[1])
