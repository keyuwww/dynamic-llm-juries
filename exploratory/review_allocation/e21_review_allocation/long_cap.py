"""Bounded sensitivity to incomplete verdicts. Retain the original 1,024-token endpoint."""
import gzip,json,hashlib,os,sys,time
from pathlib import Path
import modal
from run_modal import image,SPECS
HERE=Path(__file__).resolve().parent
app=modal.App('e21-length-sensitivity')
@app.function(image=image.add_local_python_source('run_modal'),gpu='H100',cpu=8,memory=32768,timeout=2100,max_containers=1,scaledown_window=2,volumes={'/weights':modal.Volume.from_name('hf-cache')})
def generate(jobs):
    import site
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    start=time.time();model,rev=SPECS['qwen'];p=Path('/weights/hub')/('models--'+model)/'snapshots'/rev
    llm=LLM(model=str(p),dtype='bfloat16',trust_remote_code=True,max_model_len=16384,max_num_seqs=128,gpu_memory_utilization=.90,enforce_eager=True,enable_prefix_caching=True,mamba_ssm_cache_dtype='float32')
    tok=llm.get_tokenizer()
    for i in range(0,len(jobs),512):
        batch=jobs[i:i+512];inputs=[];params=[]
        for h,s,t in batch:
            ids=tok.apply_chat_template([dict(role='user',content=t)],tokenize=True,add_generation_prompt=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if isinstance(ids[0],list):ids=ids[0]
            if len(ids)+4096>16384:raise ValueError('context limit')
            inputs.append(dict(prompt_token_ids=list(ids)));params.append(SamplingParams(seed=s,temperature=.7,max_tokens=4096))
        outs=llm.generate(inputs,params,use_tqdm=False);assert len(outs)==len(batch)
        yield [dict(h=h,seed=s,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,elapsed=time.time()-start,revision=rev) for (h,s,t),o in zip(batch,outs)]
def plan():
    load=lambda n:json.loads(gzip.decompress((HERE/n).read_bytes()))
    pairs=load('pairs.json.gz');prompts=load('prompts.json.gz')
    bench={h:r['bench'] for r in pairs for h in r['hashes'][2:]}
    source=[json.loads(l) for l in (HERE/'qwen.jsonl').open()]
    assert len(source)==len(pairs)*8
    direct=[r for r in source if r['h'] in bench]
    hashing=lambda r:hashlib.sha256(('E21-cap|'+str(r['seed'])+r['h']).encode()).hexdigest()
    targets=sorted([r for r in direct if r['finish']=='length'],key=hashing)
    controls=[]
    for b in sorted(set(bench.values())):
        controls+=sorted((r for r in direct if bench[r['h']]==b and r['finish']!='length'),key=hashing)[:50]
    jobs=[(r['h'],r['seed'],prompts[r['h']]) for r in controls+targets]
    assert len({(h,s) for h,s,_ in jobs})==len(jobs)
    return jobs
def main():
    for line in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=line.partition('=');name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if name:os.environ.setdefault(name,v.strip().strip('"').strip("'"))
    path=HERE/'long-cap.jsonl';jobs=plan()
    seen={(r['h'],r['seed']) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    todo=[r for r in jobs if tuple(r[:2]) not in seen]
    if not todo:return
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in generate.remote_gen(todo):
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush();print('long cap saved',len(rows),rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main()
