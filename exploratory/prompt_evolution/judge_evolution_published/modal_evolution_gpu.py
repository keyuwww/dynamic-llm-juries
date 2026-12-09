"""Private, bounded GPU preflight and reusable batched inference on Modal.

Only public checkpoint files and requested benchmark prompts enter GPU workers.
The GPU image receives no local credentials or Tinker API key.
"""
import modal

SPECS={
    'qwen3.5-4b':dict(model='Qwen/Qwen3.5-4B',revision='851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a'),
    'nemotron3-nano-30b':dict(model='nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16',revision='bf77c3174f68ad409e1c2aa60daeb46e32d1c606'),
}
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
       .env({'HF_HOME':'/weights','HF_XET_HIGH_PERFORMANCE':'1','VLLM_LOGGING_LEVEL':'WARNING',
             'PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
       .run_commands('python -c "import vllm; print(vllm.__version__)"'))
weights=modal.Volume.from_name('judge-evolution-model-weights-v1',create_if_missing=True)
app=modal.App('judge-evolution-gpu-v1')


@app.function(image=image,volumes={'/weights':weights},timeout=1800,cpu=4,memory=8192,max_containers=1)
def cache_weights():
    import time
    from huggingface_hub import snapshot_download
    start=time.time();paths={}
    for key,spec in SPECS.items():
        paths[key]=snapshot_download(spec['model'],revision=spec['revision'])
    weights.commit()
    return dict(paths=paths,elapsed=time.time()-start)


@app.cls(image=image,gpu='H100',volumes={'/weights':weights},timeout=1800,
         startup_timeout=900,scaledown_window=30,max_containers=2,cpu=8,memory=32768)
class Judge:
    model_key:str=modal.parameter()

    @modal.enter()
    def load(self):
        import time,site,sys,os
        # The registry's packages live in the system Python dist-packages.
        # Process its .pth files too (PYTHONPATH alone omits Cutlass DSL paths).
        site.addsitedir('/usr/local/lib/python3.12/dist-packages')
        os.environ['PYTHONPATH']=':'.join(sys.path)
        from vllm import LLM
        start=time.time();self.started=start;self.batches=0
        spec=SPECS[self.model_key]
        self.llm=LLM(model=spec['model'],revision=spec['revision'],tokenizer_revision=spec['revision'],
                     trust_remote_code=True,dtype='bfloat16',max_model_len=16384,max_num_seqs=128,
                     gpu_memory_utilization=.90,enforce_eager=True,enable_prefix_caching=True,
                     mamba_ssm_cache_dtype='float32')
        self.tokenizer=self.llm.get_tokenizer();self.load_seconds=time.time()-start

    @modal.method()
    def generate(self,requests):
        import time
        from vllm import SamplingParams
        start=time.time()
        # Preflight sessions never keep a GPU alive indefinitely.
        if time.time()-self.started>24*3600:raise RuntimeError('GPU session lifetime cap')
        prompts=[]
        for req in requests:
            ids=self.tokenizer.apply_chat_template(req['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=False)
            if hasattr(ids,'keys'):ids=ids['input_ids']
            if ids and isinstance(ids[0],list):
                if len(ids)!=1:raise ValueError('Expected one tokenized prompt')
                ids=ids[0]
            ids=[int(x) for x in ids]
            if len(ids)+8192>16384:raise RuntimeError('Context preflight failed; no truncation allowed')
            prompts.append(dict(prompt_token_ids=ids))
        outputs=self.llm.generate(prompts,SamplingParams(temperature=0,max_tokens=8192,seed=0),use_tqdm=False)
        rows=[]
        for req,prompt,output in zip(requests,prompts,outputs):
            seq=output.outputs[0]
            rows.append(dict(hash=req['hash'],text=seq.text,prompt_token_ids=prompt['prompt_token_ids'],
                             token_ids=list(seq.token_ids),finish_reason=seq.finish_reason,
                             n_in=len(prompt['prompt_token_ids']),n_out=len(seq.token_ids)))
        self.batches+=1
        return dict(rows=rows,seconds=time.time()-start,load_seconds=self.load_seconds,
                    session_seconds=time.time()-self.started,batch_number=self.batches,
                    spec=SPECS[self.model_key],dtype='bfloat16',vllm='0.33.0',gpu='H100')
