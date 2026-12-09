"""Pinned, bounded Modal worker. No local model inference."""
import modal
app=modal.App('e29-llama-finance-evolution')
image=(modal.Image.from_registry('vllm/vllm-openai:v0.33.0',add_python='3.12').entrypoint([])
 .env({'HF_HOME':'/weights','VLLM_LOGGING_LEVEL':'WARNING','PYTHONPATH':'/usr/local/lib/python3.12/dist-packages:/usr/local/lib/python3.12/site-packages'})
 .run_commands('python -c "import vllm; print(vllm.__version__)"'))
@app.cls(image=image,gpu='H100',cpu=8,memory=32768,volumes={'/weights':modal.Volume.from_name('hf-cache')},max_containers=1,scaledown_window=300,timeout=900,startup_timeout=600)
class Llama:
 @modal.enter()
 def load(self):
  import os,site,sys,time
  from pathlib import Path
  self.started=time.time();site.addsitedir('/usr/local/lib/python3.12/dist-packages');os.environ['PYTHONPATH']=':'.join(sys.path)
  from vllm import LLM
  p=Path('/weights/hub/models--meta-llama--Llama-3.2-3B-Instruct/snapshots/0cb88a4f764b7a12671c53f0838cd831a0843b95')
  assert p.is_dir(),'Pinned cached weights absent'
  self.llm=LLM(model=str(p),dtype='bfloat16',max_model_len=32768,max_num_seqs=128,gpu_memory_utilization=.9,enforce_eager=True,enable_prefix_caching=True)
  self.tok=self.llm.get_tokenizer()
 @modal.method()
 def generate(self,jobs):
  import time
  from vllm import SamplingParams
  if time.time()-self.started>12000:raise RuntimeError('Worker lifetime cap')
  inputs=[];params=[]
  for j in jobs:
   ids=self.tok.apply_chat_template(j['messages'],tokenize=True,add_generation_prompt=True)
   if hasattr(ids,'keys'):ids=ids['input_ids']
   if isinstance(ids[0],list):ids=ids[0]
   if len(ids)+j['max_tokens']>32768:raise ValueError('Context overflow; no silent truncation')
   inputs.append({'prompt_token_ids':ids});params.append(SamplingParams(temperature=j['temperature'],seed=j['seed'],max_tokens=j['max_tokens']))
  out=self.llm.generate(inputs,params,use_tqdm=False)
  return [dict(hash=j['hash'],text=o.outputs[0].text,n_in=len(o.prompt_token_ids),n_out=len(o.outputs[0].token_ids),finish=o.outputs[0].finish_reason,session_seconds=time.time()-self.started) for j,o in zip(jobs,out)]


import os,sys,json,time,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1] if modal.is_local() else Path('/repo')
volume=modal.Volume.from_name('e29-finance-artifacts',create_if_missing=True)
controller_image=(modal.Image.debian_slim(python_version='3.13')
 .pip_install('modal==1.6.4','tinker==0.39.2','tinker-cookbook==0.7.0','pandas==3.1.1','numpy==2.5.5'))
if modal.is_local():
 controller_image=(controller_image.add_local_dir(HERE,remote_path='/seed/e29',ignore=['calls.jsonl','requests.jsonl','dispatches.jsonl','evaluations/**','searches/**','*.log','*.download','__pycache__/**'])
)
@app.function(image=controller_image,cpu=1,memory=2048,timeout=12500,
 volumes={'/repo/experiments/e29_llama_finance_evolution':volume},
 secrets=[modal.Secret.from_dict({'TINKER_API_KEY':os.environ.get('TINKER_API_KEY','unused-in-worker')})])
def controller(resume=False):
 import shutil,threading,asyncio,importlib.util
 path=Path('/repo/experiments/e29_llama_finance_evolution')
 if resume:
  old=json.loads((path/'status.json').read_text());assert old['state']=='stopped'
  assert not (path/'resume_started.json').exists(),'Resume already attempted; reconcile before another retry'
  bill=json.loads((path/'billing.json').read_text());budget=json.loads(Path('/seed/e29/budget_reconciliation.json').read_text())
  assert budget['prior_modal_estimate']>=bill['modal_lifetime_estimate']+300*.00127284
  cached={json.loads(line)['hash'] for line in (path/'calls.jsonl').read_text().splitlines()}
  for line in (path/'dispatches.jsonl').read_text().splitlines():assert set(json.loads(line)['hashes'])<=cached,'Uncollected paid dispatch; recover first'
  backup=path/'before_resume';backup.mkdir(exist_ok=True)
  shutil.copytree(path/'searches',backup/'searches',dirs_exist_ok=True)
  for name in ['billing.json','status.json','cloud_started.json','budget_reconciliation.json']:shutil.copyfile(path/name,backup/name)
  for source in Path('/seed/e29').glob('*.py'):shutil.copyfile(source,path/source.name)
  shutil.copyfile('/seed/e29/budget_reconciliation.json',path/'budget_reconciliation.json')
  (path/'resume_started.json').write_text(json.dumps({'time':time.time(),'prior_billing':bill}))
 else:
  if (path/'cloud_started.json').exists():raise RuntimeError('Controller already started; reconcile before any retry')
  shutil.copytree('/seed/e29',path,dirs_exist_ok=True)
 sys.path.insert(0,str(path))
 # Do not inherit the locally imported modules and their local paths.
 for name in ['prepare','run']:sys.modules.pop(name,None)
 import run as execution
 execution.HERE=path
 manifest=execution.read(path/'manifest.json')
 assert manifest['integrity']==execution.digest({k:v for k,v in manifest.items() if k!='integrity'})
 execution.save(path/'cloud_started.json',dict(time=time.time(),hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in path.glob('*.py')}))
 execution.save(path/'status.json',dict(state='running',time=time.time(),controller='Modal'))
 runner=execution.Runner(manifest,Llama());done=threading.Event()
 def sync():
  while not done.wait(45):
   try:volume.commit()
   except Exception as e:print('Artifact commit pending:',type(e).__name__,flush=True)
 thread=threading.Thread(target=sync,daemon=True);thread.start()
 try:asyncio.run(runner.all())
 except BaseException as e:
  execution.save(path/'status.json',dict(state='stopped',error=type(e).__name__,detail=str(e)[:400],time=time.time()));raise
 finally:
  runner.guard(stop=False);done.set();thread.join(timeout=10);volume.commit()
 return execution.read(path/'status.json')

