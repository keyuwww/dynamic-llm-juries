"""Run the two bounded BF16 judge arms. Local controller performs no inference."""
import gzip,hashlib,json,os,sys,time
from pathlib import Path
import modal
HERE=Path(__file__).resolve().parent
SPECS={'qwen':('Qwen--Qwen3.5-4B','851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a'),
       'llama':('meta-llama--Llama-3.2-3B-Instruct','0cb88a4f764b7a12671c53f0838cd831a0843b95')}
SEEDS=(2101,2102,2103)
app=modal.App('e21-review-allocation')
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
       .env({'HF_HOME':'/weights','HF_XET_HIGH_PERFORMANCE':'1','VLLM_LOGGING_LEVEL':'WARNING',
             'PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
       .run_commands('python -c "import vllm; print(vllm.__version__)"'))
@app.function(image=image,gpu='H100',cpu=8,memory=32768,scaledown_window=2,timeout=4200,max_containers=1,volumes={'/weights':modal.Volume.from_name('hf-cache')})
def infer(name,jobs):
    import site
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    start=time.time();model,revision=SPECS[name]
    p=Path('/weights/hub')/('models--'+model)/'snapshots'/revision
    if not p.is_dir():raise ValueError('Pinned revision absent')
    options={'mamba_ssm_cache_dtype':'float32'} if name=='qwen' else {}
    llm=LLM(model=str(p),dtype='bfloat16',trust_remote_code=True,max_model_len=16384,max_num_seqs=128,gpu_memory_utilization=.90,enforce_eager=True,enable_prefix_caching=True,**options)
    tok=llm.get_tokenizer()
    for i in range(0,len(jobs),384):
        batch=jobs[i:i+384];inputs=[];params=[]
        for h,seed,t in batch:
            ids=tok.apply_chat_template([{'role':'user','content':t}],add_generation_prompt=True,tokenize=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if isinstance(ids[0],list):ids=ids[0]
            if len(ids)+1024>16384:raise ValueError('Context too long')
            inputs.append(dict(prompt_token_ids=list(ids)))
            params.append(SamplingParams(temperature=.7,max_tokens=1024,seed=seed))
        out=llm.generate(inputs,params,use_tqdm=False)
        assert len(out)==len(batch)
        yield [dict(h=h,seed=seed,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,revision=revision,elapsed=round(time.time()-start,2)) for (h,seed,_),o in zip(batch,out)]
def plan(name):
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    prompts=json.loads(gzip.decompress((HERE/'prompts.json.gz').read_bytes()))
    path=HERE/(name+'.jsonl')
    used={(r['h'],r['seed']) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    keys={(h,s) for r in pairs for i,h in enumerate(r['hashes']) for s in (SEEDS if i>=2 else SEEDS[:1])}
    assert used<=keys and all(hashlib.sha256(t.encode()).hexdigest()==h for h,t in prompts.items())
    return path,[(h,s,prompts[h]) for h,s in sorted(keys-used)]
def main(name):
    assert name in SPECS
    sys.path.insert(0,str(HERE.parent/'judge_confidence'))
    # Read only Modal credential fields on the controller.
    for line in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=line.partition('=');target={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if target:os.environ.setdefault(target,v.strip().strip('"').strip("'"))
    path,jobs=plan(name)
    if not jobs:return
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in infer.remote_gen(name,jobs):
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush();print(name,'saved',len(rows),rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main(sys.argv[1])
