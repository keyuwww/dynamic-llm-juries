"""Remote, resumable collection only. No inference runs in the local controller."""
import gzip,hashlib,json,os,sys,time
from pathlib import Path
import modal
HERE=Path(__file__).resolve().parent
SEEDS=(2601,2602,2603)
SPECS={
    'qwen':('Qwen--Qwen3.5-4B','851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a'),
    'llama':('meta-llama--Llama-3.2-3B-Instruct','0cb88a4f764b7a12671c53f0838cd831a0843b95'),
    'nano':('nvidia--NVIDIA-Nemotron-3-Nano-30B-A3B-BF16','bf77c3174f68ad409e1c2aa60daeb46e32d1c606')}
LIMITS={'qwen':3000,'llama':700,'nano':2200}
RATE=.001097+8*.0000131+32*.00000222
app=modal.App('e26-disagreement-generalization')
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
       .env({'HF_HOME':'/weights','HF_XET_HIGH_PERFORMANCE':'1','VLLM_LOGGING_LEVEL':'WARNING',
             'PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
       .run_commands('python -c "import vllm; print(vllm.__version__)"')
       .add_local_python_source('run_e26'))
resources=dict(image=image,gpu='H100',cpu=8,memory=32768,max_containers=1,scaledown_window=2)

def infer(name,jobs):
    import site
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    start=time.time();model,revision=SPECS[name]
    p=Path('/weights/hub')/('models--'+model)/'snapshots'/revision
    if not p.is_dir():raise ValueError('Pinned revision absent')
    options={'mamba_ssm_cache_dtype':'float32'} if name!='llama' else {}
    llm=LLM(model=str(p),dtype='bfloat16',trust_remote_code=True,max_model_len=32768,
        max_num_seqs=128,gpu_memory_utilization=.90,enforce_eager=True,enable_prefix_caching=True,**options)
    tok=llm.get_tokenizer()
    for i in range(0,len(jobs),384):
        batch=jobs[i:i+384];inputs=[];params=[]
        for h,seed,t in batch:
            ids=tok.apply_chat_template([dict(role='user',content=t)],add_generation_prompt=True,tokenize=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if isinstance(ids[0],list):ids=ids[0]
            if len(ids)+4096>32768:raise ValueError('Context too long')
            inputs.append(dict(prompt_token_ids=list(ids)))
            params.append(SamplingParams(temperature=.7,max_tokens=4096,seed=seed))
        outs=llm.generate(inputs,params,use_tqdm=False);assert len(outs)==len(batch)
        yield [dict(h=h,seed=s,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,revision=revision,max_tokens=4096,elapsed=round(time.time()-start,2)) for (h,s,_),o in zip(batch,outs)]

@app.function(**resources,timeout=3000,volumes={'/weights':modal.Volume.from_name('hf-cache')})
def qwen(jobs):
    from run_e26 import infer
    yield from infer('qwen',jobs)

@app.function(**resources,timeout=700,volumes={'/weights':modal.Volume.from_name('hf-cache')})
def llama(jobs):
    from run_e26 import infer
    yield from infer('llama',jobs)

@app.function(**resources,timeout=2200,volumes={'/weights':modal.Volume.from_name('cj-hf-cache')})
def nano(jobs):
    from run_e26 import infer
    yield from infer('nano',jobs)

def auth():
    for line in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=line.partition('=');target={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if target:os.environ.setdefault(target,v.strip().strip('"').strip("'"))

def plan(name):
    prompts=json.loads(gzip.decompress((HERE/'prompts.json.gz').read_bytes()))
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    audit=json.loads((HERE/'audit.json').read_text())
    assert len(pairs)==1292 and hashlib.sha256((HERE/'pairs.json.gz').read_bytes()).hexdigest()==audit['pairs_sha256']
    assert all(hashlib.sha256(t.encode()).hexdigest()==h for h,t in prompts.items())
    path=HERE/(name+'.jsonl')
    rows=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
    used={(r['h'],r['seed']) for r in rows}
    assert len(used)==len(rows) and all(r['max_tokens']==4096 and r['revision']==SPECS[name][1] for r in rows)
    keys={(h,s) for h in prompts for s in SEEDS};assert used<=keys
    jobs=[(h,s,prompts[h]) for p in sorted(pairs,key=lambda r:r['id']) for s in SEEDS for h in p['hashes'] if (h,s) not in used]
    assert len(jobs)==len(keys-used)
    return path,jobs

def main(name):
    assert name in SPECS
    previous=json.loads((HERE.parent/'e23_e25_review_evidence/billing.json').read_text())['total_usd']
    reserve=sum(LIMITS.values())*RATE+360*RATE+.25
    assert previous+reserve<20
    path,jobs=plan(name)
    if not jobs:return
    if path.exists() and path.stat().st_size:
        # An interrupted run needs an updated, explicit reservation, never an automatic paid repeat.
        permit=HERE/('restart-'+name+'.json')
        assert permit.exists() and json.loads(permit.read_text())['approved_remaining_usd']>=LIMITS[name]*RATE+.2
    (HERE/(name+'-manifest.json')).write_text(json.dumps(dict(model=name,revision=SPECS[name][1],requests=len(jobs),protocol_sha256=hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest(),prompt_sha256=hashlib.sha256((HERE/'prompts.json.gz').read_bytes()).hexdigest(),new_initial_reserve=reserve,previous_usd=previous),indent=2))
    auth();worker={'qwen':qwen,'llama':llama,'nano':nano}[name]
    print(name,'planned',len(jobs),'calls',flush=True)
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in worker.remote_gen(jobs):
            for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
            f.flush();print(name,'saved',len(rows),'elapsed',rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main(sys.argv[1])
