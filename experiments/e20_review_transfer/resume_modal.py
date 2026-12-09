"""Resume original Nano; run Llama 3B as a separate BF16 backend condition."""
import gzip,hashlib,json,os,time,sys
from pathlib import Path
import modal
here=Path(__file__).resolve().parent
for line in ((here.parents[1]/'.env').read_text().splitlines() if __name__=='__main__' else []):
    key,_,val=line.partition('=')
    name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(key.strip())
    if name:os.environ.setdefault(name,val.strip().strip('"').strip("'"))
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
       .env({'HF_HOME':'/weights','HF_XET_HIGH_PERFORMANCE':'1','VLLM_LOGGING_LEVEL':'WARNING',
             'PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
       .run_commands('python -c "import vllm; print(vllm.__version__)"'))

revision='bf77c3174f68ad409e1c2aa60daeb46e32d1c606'
app=modal.App('e20-resume-transfer')
@app.function(image=image,gpu='H100',cpu=8,memory=32768,timeout=3600,max_containers=1,scaledown_window=2,volumes={'/nano':modal.Volume.from_name('cj-hf-cache'),'/llama':modal.Volume.from_name('hf-cache')})
def run(kind,jobs):
    import site,sys
    site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    nano=kind=='nano'
    folder=Path('/nano/hub/models--nvidia--NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/snapshots' if nano else '/llama/hub/models--meta-llama--Llama-3.2-3B-Instruct/snapshots')
    snapshots=sorted(folder.iterdir());p=folder/revision if nano else snapshots[-1]
    assert p.is_dir(),(str(p),[d.name for d in snapshots])
    extra=dict(mamba_ssm_cache_dtype='float32') if nano else {}
    llm=LLM(model=str(p),dtype='bfloat16',trust_remote_code=True,max_model_len=32768,max_num_seqs=128,gpu_memory_utilization=.91,enforce_eager=True,enable_prefix_caching=True,**extra)
    tok=llm.get_tokenizer()
    batch_size=768 if nano else 96
    for i in range(0,len(jobs),batch_size):
        batch=jobs[i:i+batch_size]
        prompts=[tok.apply_chat_template([dict(role='user',content=t)],tokenize=False,add_generation_prompt=True,enable_thinking=False) for _,t in batch]
        outs=llm.generate(prompts,SamplingParams(temperature=.7,seed=20201116,max_tokens=4096),use_tqdm=False)
        yield [dict(h=h,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),stop=o.outputs[0].finish_reason,revision=p.name) for (h,_),o in zip(batch,outs)]
def main(kind):
    load=lambda n:json.loads(gzip.decompress((here/n).read_bytes()))
    path=here/(kind+'-bf16.jsonl'); prompts=load('prompts.json.gz')
    seen={json.loads(l)['h'] for l in path.read_text().splitlines()} if path.exists() else set()
    pairs=load('pairs.json.gz');order={}
    for missing in [True,False]:
        for r in pairs:
            for h,c in zip(r['hashes'],r['cached']):
                if (c is None)==missing and h not in seen:order[h]=prompts[h]
    with modal.enable_output(),app.run(),path.open('a') as f:
        for rows in run.remote_gen(kind,list(order.items())):
            for r in rows:f.write(json.dumps(r)+'\n')
            f.flush()
            print(kind,len(rows),flush=True)
if __name__=='__main__':main(sys.argv[1])
