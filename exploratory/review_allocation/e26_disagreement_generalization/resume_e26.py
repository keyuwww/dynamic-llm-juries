"""Budget-bounded recovery of unreturned requests after a stopped worker, if needed."""
import datetime as dt,gzip,hashlib,json,math,os,re,subprocess,sys,time
from pathlib import Path
import modal
from run_e26 import HERE,SPECS,RATE,auth,plan,image
app=modal.App('e26-disagreement-recovery')

def infer(name,jobs):
    import site
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    start=time.time();model,revision=SPECS[name]
    p=Path('/weights/hub')/('models--'+model)/'snapshots'/revision
    assert p.is_dir()
    opts={'mamba_ssm_cache_dtype':'float32'} if name!='llama' else {}
    llm=LLM(model=str(p),dtype='bfloat16',trust_remote_code=True,max_model_len=32768,max_num_seqs=128,
        gpu_memory_utilization=.90,enforce_eager=True,enable_prefix_caching=True,**opts)
    tok=llm.get_tokenizer()
    # Larger submission batches reduce idle time waiting for the last long response in each batch.
    # All prompts, seeds, model settings, and scoring remain unchanged.
    for i in range(0,len(jobs),1536):
        batch=jobs[i:i+1536];inputs=[];params=[]
        for h,seed,t in batch:
            ids=tok.apply_chat_template([dict(role='user',content=t)],add_generation_prompt=True,tokenize=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if isinstance(ids[0],list):ids=ids[0]
            assert len(ids)+4096<=32768
            inputs.append(dict(prompt_token_ids=list(ids)));params.append(SamplingParams(temperature=.7,max_tokens=4096,seed=seed))
        outs=llm.generate(inputs,params,use_tqdm=False);assert len(outs)==len(batch)
        yield [dict(h=h,seed=s,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,revision=revision,max_tokens=4096,elapsed=round(time.time()-start,2),recovery=True,submission_batch=1536) for (h,s,_),o in zip(batch,outs)]

def main(name,attempt):
    auth();path,jobs=plan(name)
    if not jobs:return
    tag=f'{name}-recovery-{attempt}';manifest=HERE/(tag+'-manifest.json');assert not manifest.exists()
    prior=json.loads((HERE/'billing.json').read_text())
    assert prior['runs'][name]['status']=='stopped', 'Never duplicate an in-flight model run'
    assert all(v['status']=='stopped' for k,v in prior['runs'].items() if k.startswith(name+'-recovery'))
    age=dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(prior['checked_at']);assert age.total_seconds()<120
    # Retain the prior buffer, and also allow two minutes for startup/teardown around this task.
    limit=min(1400,math.floor((20-prior['total_usd'])/RATE)-120-10)
    assert limit>=400, 'Insufficient remaining study allowance'
    reserve=(limit+120)*RATE
    obj=dict(model=name,timeout=limit,startup_seconds=120,reserve_usd=reserve,prior_total_usd=prior['total_usd'],requests=len(jobs),prompt_seed_keys_sha256=hashlib.sha256(json.dumps([(h,s) for h,s,t in jobs]).encode()).hexdigest(),protocol_sha256=hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest(),reason='Stopped worker; preserve cached calls and complete the unchanged sample',batch_size=1536)
    manifest.write_text(json.dumps(obj,indent=2));assert reserve+prior['total_usd']<=20
    vol='cj-hf-cache' if name=='nano' else 'hf-cache'
    worker=app.function(image=image.add_local_python_source('resume_e26'),gpu='H100',cpu=8,memory=32768,
        max_containers=1,scaledown_window=2,timeout=limit,volumes={'/weights':modal.Volume.from_name(vol)})(infer)
    print(tag,'missing requests',len(jobs),'timeout',limit,'reserve',reserve,flush=True)
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in worker.remote_gen(name,jobs):
            for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
            f.flush();print(tag,'saved',len(rows),'elapsed',rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main(sys.argv[1],int(sys.argv[2]))
