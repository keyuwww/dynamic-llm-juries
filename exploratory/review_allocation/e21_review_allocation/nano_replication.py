"""Single bounded original-Nano transfer run, then E20's missing repeat votes if time permits."""
import gzip,hashlib,json,os,time
from pathlib import Path
import modal
from run_modal import image
HERE=Path(__file__).resolve().parent
MODEL='NVIDIA-Nemotron-3-Nano-30B-A3B-BF16'
REV='bf77c3174f68ad409e1c2aa60daeb46e32d1c606'
app=modal.App('e21-nano-replication')
@app.function(image=image.add_local_python_source('run_modal'),gpu='H100',cpu=8,memory=32768,max_containers=1,scaledown_window=2,timeout=4200,volumes={'/weights':modal.Volume.from_name('cj-hf-cache')})
def generate(jobs):
    import site,sys
    start=time.time();site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
    from vllm import LLM,SamplingParams
    p=Path('/weights/hub')/('models--nvidia--'+MODEL)/'snapshots'/REV
    llm=LLM(model=str(p),trust_remote_code=True,dtype='bfloat16',max_model_len=32768,max_num_seqs=128,gpu_memory_utilization=.91,enforce_eager=True,enable_prefix_caching=True,mamba_ssm_cache_dtype='float32')
    tok=llm.get_tokenizer()
    for i in range(0,len(jobs),768):
        subset=jobs[i:i+768];inputs=[];params=[]
        for h,seed,study,t in subset:
            msg=[dict(role='user',content=t)];limit=4096 if study=='E20' else 1024
            if study=='E20':
                # E20 modal fresh baseline used the rendered text as vLLM input.
                inputs.append(tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True,enable_thinking=False))
            else:
                ids=tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=True,enable_thinking=False)
                if hasattr(ids,'keys'):ids=ids['input_ids']
                if isinstance(ids[0],list):ids=ids[0]
                if len(ids)+limit>32768:raise ValueError('context limit')
                inputs.append(dict(prompt_token_ids=list(ids)))
            params.append(SamplingParams(temperature=.7,seed=seed,max_tokens=limit))
        outs=llm.generate(inputs,params,use_tqdm=False);assert len(outs)==len(subset)
        yield [dict(h=h,seed=seed,study=study,text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,revision=REV,elapsed=time.time()-start) for (h,seed,study,_),o in zip(subset,outs)]
def jobs():
    data=[]
    for study,folder in [('E21',HERE),('E20',HERE.parent/'e20_review_transfer')]:
        load=lambda n:json.loads(gzip.decompress((folder/n).read_bytes()))
        prompt=load('prompts.json.gz');fields={}
        for r in load('pairs.json.gz'):
            for i,h in enumerate(r['hashes']):
                seeds=([2101] if i<2 else [2101,2102,2103]) if study=='E21' else ([] if i<2 else [20201117])
                for s in seeds:fields[h,s]=(i<2 or s==2103)
        for h,s in sorted(fields,key=lambda x:(fields[x],x)):
            data.append((h,s,study,prompt[h]))
    return data
def main():
    for l in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=l.partition('=');name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if name:os.environ.setdefault(name,v.strip().strip('"').strip("'"))
    data=jobs()
    outputs={'E21':HERE/'nano.jsonl','E20':HERE/'nano-e20-repeat.jsonl'}
    used={(r['h'],r['seed'],r['study']) for p in outputs.values() if p.exists() for r in map(json.loads,p.read_text().splitlines())}
    todo=[x for x in data if x[:3] not in used]
    if not todo:return
    with modal.enable_output(),app.run():
        for rows in generate.remote_gen(todo):
            for study,p in outputs.items():
                with p.open('a') as f:
                    for r in rows:
                        if r['study']==study:f.write(json.dumps(r)+'\n')
            print('Nano saved',len(rows),rows[-1]['elapsed'],flush=True)
if __name__=='__main__':main()
