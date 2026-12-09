"""Bounded ephemeral original-Nemotron BF16 worker. Public benchmark inputs only."""
import modal
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
       .env({'HF_HOME':'/weights','HF_XET_HIGH_PERFORMANCE':'1','VLLM_LOGGING_LEVEL':'WARNING',
             'PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
       .run_commands('python -c "import vllm; print(vllm.__version__)"'))
app=modal.App('e20-original-nemotron-transfer')
vol=modal.Volume.from_name('judge-evolution-model-weights-v1')
revision='bf77c3174f68ad409e1c2aa60daeb46e32d1c606'
@app.function(image=image,gpu='H100',volumes={'/weights':vol},cpu=8,memory=32768,max_containers=1,timeout=2850,scaledown_window=2)
def infer(jobs,deadline):
    import os,time,site,sys
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    t0=time.time()
    if t0>=deadline-150:return
    model_path='/weights/hub/models--nvidia--NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/snapshots/'+revision
    llm=LLM(model=model_path,trust_remote_code=True,dtype='bfloat16',max_model_len=32768,
            max_num_seqs=128,gpu_memory_utilization=.91,enforce_eager=True,enable_prefix_caching=True,mamba_ssm_cache_dtype='float32')
    tok=llm.get_tokenizer()
    params=SamplingParams(temperature=.7,seed=20201116,max_tokens=4096)
    yield {'load_seconds':time.time()-t0,'revision':revision,'gpu':'H100','vllm':'0.33.0'}
    for off in range(0,len(jobs),96):
        if time.time()>=min(deadline-100,t0+2750):break
        hashes=[];inputs=[];rows=[]
        for k,text in jobs[off:off+96]:
            ids=tok.apply_chat_template([{'role':'user','content':text}],tokenize=True,add_generation_prompt=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if ids and isinstance(ids[0],list):ids=ids[0]
            if len(ids)+4096>32768:
                rows.append(dict(h=k,error='input exceeds context cap'));continue
            hashes.append(k);inputs.append(dict(prompt_token_ids=list(ids)))
        for h,out in zip(hashes,llm.generate(inputs,params,use_tqdm=False)):
            seq=out.outputs[0];rows.append(dict(h=h,text=seq.text,n_in=len(out.prompt_token_ids),n_out=len(seq.token_ids),stop=seq.finish_reason))
        yield dict(rows=rows,worker_seconds=time.time()-t0)
def main():
    import time,json,sys
    from prepare import EX,HERE,load,seq,DEADLINE
    sys.path.insert(0,str(EX/'judge_confidence'))
    from jc_common import modal_env
    assert modal_env()
    import sqlite3
    c=sqlite3.connect(HERE/'hosted.sqlite')
    assert c.execute("select debit from jobs where model='__gpu_reserve__'").fetchone()[0]==6.50
    prompts=load('prompts.json.gz')
    pairs=sorted(load('pairs.json.gz'),key=lambda r:seq('modal|'+r['id']))
    path=HERE/'nano-bf16.jsonl'
    have={r['h'] for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    order={}
    for missing in [True,False]:
        for r in pairs:
            for h,cache in zip(r['hashes'],r['cached']):
                if (cache is None)==missing and h not in have:order[h]=prompts[h]
    print('GPU requested',len(order),flush=True)
    with app.run(),path.open('a') as f,(HERE/'gpu-events.jsonl').open('a') as events:
        for event in infer.remote_gen(list(order.items()),DEADLINE):
            rows=event.pop('rows',[])
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush()
            event.update(timestamp=time.time(),count=len(rows))
            events.write(json.dumps(event)+'\n');events.flush()
            print(event,flush=True)
if __name__=='__main__':main()
