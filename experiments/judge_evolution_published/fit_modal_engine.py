"""Batched Modal judges + cached Tinker optimizer; separate cost ledgers."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import time
import fit_engine
import single_answer_search as s

CHECKPOINT=None


class Engine:
    def __init__(self,out,budget):
        self.out=out;self.saved=fit_engine.Cache(out);self.budget=budget
        self.calls,self.spent=self.saved.totals();self.pending={};self.q=asyncio.Queue()
        self.opt_sem=asyncio.Semaphore(12);self.lock=asyncio.Lock();self.reserved=0.;self.halted=False
        self.saved.db.execute('CREATE TABLE IF NOT EXISTS gpu_batches(id TEXT PRIMARY KEY, hashes TEXT, complete INTEGER)')
        self.saved.db.commit();self.dispatcher=None

    async def init(self):
        import tinker
        import modal_evolution_gpu as gpu
        self.model=json.loads((self.out/'manifest.json').read_text())['judge_model']
        prior=self.out.parent/'prior_120b.sqlite'
        self.prior=sqlite3.connect(f'file:{prior}?mode=ro',uri=True) if prior.exists() else None
        import modal
        self.spec=gpu.SPECS[self.model]
        self.worker=modal.Cls.from_name('judge-evolution-gpu-v1','Judge')(model_key=self.model)
        from transformers import AutoTokenizer
        from types import SimpleNamespace
        tokenizer=await asyncio.to_thread(AutoTokenizer.from_pretrained,self.spec['model'],revision=self.spec['revision'],trust_remote_code=True)
        class Renderer:
            def build_generation_prompt(_,messages):
                ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=False)
                if hasattr(ids,'keys'):ids=ids['input_ids']
                if ids and isinstance(ids[0],list):
                    if len(ids)!=1:raise ValueError('Expected one prompt')
                    ids=ids[0]
                if len(ids)+8192>16384:raise RuntimeError('Judge context cap; no truncation')
                return SimpleNamespace(length=lambda:len(ids))
        self.clients={self.model:SimpleNamespace(renderer=Renderer())}
        spec=importlib.util.spec_from_file_location('modal_evolution_transport',s.ROOT/'experiments/llm_mediated_router/run.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        assert os.environ.get('TINKER_API_KEY'),'Optimizer key not supplied'
        self.service=tinker.ServiceClient()
        self.opt=await asyncio.to_thread(module.RecordingChat,dict(model=s.MODEL_IDS['gpt-oss-120b']),self.service,'on')
        # Recover returned batches by durable Modal FunctionCall IDs before any new dispatch.
        await self.recover()
        if self.saved.unresolved():raise RuntimeError('Unresolved optimizer or GPU dispatch; reconcile before resuming')
        s.dump(self.out/'renderers.json',{self.model:'HF apply_chat_template(enable_thinking=False)',
                                         'gpt-oss-120b':self.opt.renderer_name})
        self.dispatcher=asyncio.create_task(self.dispatch())

    def config(self,model,messages,seed):
        if model==self.model:
            return dict(model=self.spec['model'],revision=self.spec['revision'],backend='modal-vllm-0.33.0',
                        dtype='bfloat16',messages=messages,enable_thinking=False,max_tokens=8192,temperature=0,seed=0,
                        max_model_len=16384,mamba_ssm_cache_dtype='float32')
        return dict(model=s.MODEL_IDS[model],renderer=self.opt.renderer_name,messages=messages,max_tokens=8192,
                    temperature=.7 if seed is not None else 0,seed=seed if seed is not None else 0)

    async def call(self,model,messages,meta,seed=None):
        assert model in (self.model,'gpt-oss-120b')
        cfg=self.config(model,messages,seed);key=s.digest(cfg)
        if self.prior is not None and key not in self.saved and model=='gpt-oss-120b':
            old=self.prior.execute('SELECT payload FROM calls WHERE hash=?',(key,)).fetchone()
            if old:
                request=self.prior.execute('SELECT payload FROM requests WHERE hash=?',(key,)).fetchone()
                req=fit_engine.unpack(request[0]);assert s.digest(req['config'])==key
                self.saved.request(key,dict(req,cache_source='Exact prior optimizer/reference request'),0)
                self.saved.save(key,fit_engine.unpack(old[0]),charged=0)
                self.calls+=1
        if key in self.saved:return self.saved[key]
        if key not in self.pending:
            self.pending[key]=asyncio.create_task(self.one(key,model,cfg,meta))
        task=self.pending[key]
        try:return await task
        finally:
            if task.done() and self.pending.get(key) is task:self.pending.pop(key,None)

    async def one(self,key,model,cfg,meta):
        if self.halted:raise RuntimeError('Dispatch halted')
        if model==self.model:
            future=asyncio.get_running_loop().create_future()
            await self.q.put((key,cfg,meta,future));return await future
        async with self.opt_sem:
            prompt=self.opt.renderer.build_generation_prompt(cfg['messages']);n=prompt.length() if callable(prompt.length) else prompt.length
            if n+8192>131072:raise RuntimeError('Optimizer context cap')
            worst=(n*.33+8192*.84)/1e6
            async with self.lock:
                if self.spent+self.reserved+worst>self.budget:raise RuntimeError('Optimizer budget cap')
                self.reserved+=worst;self.saved.request(key,dict(hash=key,config=cfg,meta=meta,timestamp=time.time()),worst)
            try:
                result=await self.opt.chat(cfg['messages'],max_tokens=8192,temperature=cfg['temperature'],seed=cfg['seed'])
                cost=(result['n_in']*.33+result['n_out']*.84)/1e6
                rec=dict(hash=key,model=model,meta=meta,response=result,cost=cost,timestamp=time.time())
                self.saved.save(key,rec);self.spent+=cost;self.calls+=1
                return rec
            except BaseException:
                self.halted=True;raise
            finally:self.reserved-=worst

    def finish_batch(self,batch_id,result):
        # GPU cost is time-based. `cost` below is a documented token-cost proxy
        # used ONLY for the inherited training tie-breaker, never the GPU invoice.
        rates={ 'qwen3.5-4b':(.33,1.005),'nemotron3-nano-30b':(.195,.495)}
        pin,pout=rates[self.model]
        for row in result['rows']:
            key=row['hash']
            if key in self.saved:continue
            req=fit_engine.unpack(self.saved.db.execute('SELECT payload FROM requests WHERE hash=?',(key,)).fetchone()[0])
            response=dict(outputs=[dict(text=row['text'],n_out=row['n_out'],termination=row['finish_reason'])],
                          n_in=row['n_in'],n_out=row['n_out'],renderer='HF non-thinking',raw_response=row)
            rec=dict(hash=key,model=self.model,meta=req['meta'],response=response,
                     cost=(row['n_in']*pin+row['n_out']*pout)/1e6,cost_kind='token-equivalent tie-break proxy, not GPU bill',timestamp=time.time())
            self.saved.save(key,rec,charged=0);self.calls+=1
        with self.saved.db:self.saved.db.execute('UPDATE gpu_batches SET complete=1 WHERE id=?',(batch_id,))
        s.dump(self.out/'gpu_latest.json',{k:v for k,v in result.items() if k!='rows'})
        s.dump(self.out/'progress.json',dict(calls=self.calls,optimizer_cost=self.spent,
                                           latest_gpu_session_seconds=result['session_seconds'],updated=time.time()))

    async def recover(self):
        import modal
        for batch_id,hashes in self.saved.db.execute('SELECT id,hashes FROM gpu_batches WHERE complete=0').fetchall():
            result=await modal.FunctionCall.from_id(batch_id).get.aio()
            assert set(json.loads(hashes))=={x['hash'] for x in result['rows']}
            self.finish_batch(batch_id,result)

    async def dispatch(self):
        while True:
            batch=[await self.q.get()]
            await asyncio.sleep(.02)
            while len(batch)<256:
                try:batch.append(self.q.get_nowait())
                except asyncio.QueueEmpty:break
            try:
                requests=[]
                for key,cfg,meta,_ in batch:
                    self.saved.request(key,dict(hash=key,config=cfg,meta=meta,timestamp=time.time()),0)
                    requests.append(dict(hash=key,messages=cfg['messages']))
                call=await self.worker.generate.spawn.aio(requests)
                with self.saved.db:self.saved.db.execute('INSERT INTO gpu_batches VALUES(?,?,0)',(call.object_id,json.dumps([x['hash'] for x in requests])))
                if CHECKPOINT:await asyncio.to_thread(CHECKPOINT)
                result=await call.get.aio()
                assert {x['hash'] for x in requests}=={x['hash'] for x in result['rows']}
                self.finish_batch(call.object_id,result)
                if CHECKPOINT:await asyncio.to_thread(CHECKPOINT)
                for key,_,_,future in batch:
                    if not future.done():future.set_result(self.saved[key])
                print(f'GPU batch {len(batch)}; saved={self.calls}; optimizer=${self.spent:.3f}',flush=True)
            except BaseException as e:
                self.halted=True
                for _,_,_,future in batch:
                    if not future.done():future.set_exception(e)
                # Pending callers must not hang if a GPU batch fails.
                while not self.q.empty():
                    _,_,_,future=self.q.get_nowait()
                    if not future.done():future.set_exception(e)
                return

    async def close(self):
        if self.dispatcher:
            self.dispatcher.cancel()
            try:await self.dispatcher
            except asyncio.CancelledError:pass
