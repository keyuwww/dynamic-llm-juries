"""Disk-backed exact-request cache; bounded memory and conservative spending cap."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
import zlib
import single_answer_search as s
MODELS={"4b":"Qwen/Qwen3.5-4B","9b":"Qwen/Qwen3.5-9B","optimizer":"openai/gpt-oss-120b:peft:131072"}
RATES={"4b":(.33,1.005),"9b":(.30,.807),"optimizer":(.33,.84)}


def pack(x):return zlib.compress(json.dumps(x,ensure_ascii=False).encode(),3)
def unpack(x):return json.loads(zlib.decompress(x))


class Cache:
    def __init__(self,out):
        out.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(out/'cache.sqlite')
        self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS requests(hash TEXT PRIMARY KEY, payload BLOB NOT NULL, state TEXT NOT NULL, worst REAL NOT NULL);
          CREATE TABLE IF NOT EXISTS calls(hash TEXT PRIMARY KEY, model TEXT NOT NULL, cost REAL NOT NULL, charged INTEGER NOT NULL, payload BLOB NOT NULL);
          CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT);''');self.db.commit()
    def __contains__(self,key):return self.db.execute('SELECT 1 FROM calls WHERE hash=?',(key,)).fetchone() is not None
    def __getitem__(self,key):
        row=self.db.execute('SELECT payload FROM calls WHERE hash=?',(key,)).fetchone()
        if row is None:raise KeyError(key)
        return unpack(row[0])
    def request(self,key,record,worst):
        self.db.execute('INSERT INTO requests VALUES(?,?,?,?)',(key,pack(record),'dispatched',worst));self.db.commit()
    def save(self,key,record,charged=1):
        with self.db:
            self.db.execute('INSERT INTO calls VALUES(?,?,?,?,?)',(key,record['model'],record['cost'],charged,pack(record)))
            self.db.execute('UPDATE requests SET state=? WHERE hash=?',('complete',key))
    def totals(self):
        return self.db.execute('SELECT count(*),coalesce(sum(CASE WHEN charged=1 THEN cost ELSE 0 END),0) FROM calls').fetchone()
    def import_originals(self):
        if self.db.execute('SELECT 1 FROM metadata WHERE key="original_cache_imported"').fetchone():return
        requests={}
        for line in (s.DEFAULT_OUT/'requests.jsonl').open():
            r=json.loads(line)
            if r['meta'].get('candidate')=='original' or r['meta'].get('phase')=='smoke':requests[r['hash']]=r
        n=0
        for line in (s.DEFAULT_OUT/'calls.jsonl').open():
            r=json.loads(line);key=r['hash']
            if key not in requests or key in self:continue
            assert s.digest(requests[key]['config'])==key
            rec=dict(requests[key],cache_source='single_answer_v1 original prompt; historical cost not charged again')
            self.request(key,rec,0);self.save(key,r,charged=0);n+=1
        with self.db:self.db.execute('INSERT INTO metadata VALUES(?,?)',('original_cache_imported',str(n)))
    def unresolved(self):return self.db.execute('SELECT hash FROM requests WHERE state!="complete"').fetchall()


class Engine:
    def __init__(self,out,budget=150):
        self.out=out;self.saved=Cache(out);self.sources=[]
        for path,compressed in [(s.ROOT/"experiments/judge_initialization_screen/results/v2_verdict_last/cache.sqlite",False),(s.HERE/"results/train_fit_rewardbench_v2/cache.sqlite",True)]:
            if path.exists():self.sources.append((sqlite3.connect(f"file:{path}?mode=ro",uri=True),compressed,str(path)))
        self.calls,self.spent=self.saved.totals();self.budget=budget;self.reserved=0.
        self.pending={};self.clients={};self.sem=asyncio.Semaphore(48);self.lock=asyncio.Lock();self.halted=False
    async def init(self):
        if self.saved.unresolved():raise RuntimeError('Unresolved prior dispatch: reconcile before resuming; no automatic re-spend')
        spec=importlib.util.spec_from_file_location('fit_transport',s.ROOT/'experiments/llm_mediated_router/run.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.load_env()
        if not os.environ.get('TINKER_API_KEY'):raise RuntimeError('TINKER_API_KEY missing')
        import tinker
        self.service=tinker.ServiceClient()
        for model in MODELS:
            self.clients[model]=await asyncio.to_thread(module.RecordingChat,dict(model=MODELS[model]),self.service,'on' if model=='optimizer' else 'off')
        s.dump(self.out/'renderers.json',{k:c.renderer_name for k,c in self.clients.items()})
    async def call(self,model,messages,meta,seed=None,max_tokens=8192):
        config=dict(model=MODELS[model],renderer=self.clients[model].renderer_name,messages=messages,
                    max_tokens=max_tokens,temperature=1.0 if seed is not None else 0,seed=seed if seed is not None else 0)
        key=s.digest(config)
        if key in self.saved:return self.saved[key]
        for db,compressed,path in self.sources:
            row=db.execute('SELECT payload FROM calls WHERE hash=?',(key,)).fetchone()
            if not row:continue
            raw=db.execute('SELECT payload FROM requests WHERE hash=?',(key,)).fetchone()
            request=unpack(raw[0]) if compressed else json.loads(raw[0])
            if s.digest(request['config'])!=key:raise RuntimeError('Historical cache hash mismatch')
            record=unpack(row[0]) if compressed else json.loads(row[0])
            record.update(model=model,meta=meta,borrowed_from=path)
            self.saved.request(key,dict(hash=key,config=config,meta=meta,borrowed_from=path),0)
            self.saved.save(key,record,charged=0)
            return record
        if key not in self.pending:self.pending[key]=asyncio.create_task(self._call(key,model,config,meta))
        task=self.pending[key]
        try:return await task
        finally:
            if task.done() and self.pending.get(key) is task:self.pending.pop(key,None)
    async def _call(self,key,model,config,meta):
        async with self.sem:
            if self.halted:raise RuntimeError('Dispatch halted after earlier error')
            chat=self.clients[model];prompt=chat.renderer.build_generation_prompt(config['messages'])
            n=prompt.length() if callable(prompt.length) else prompt.length
            if n+config['max_tokens']>(131072 if model=='optimizer' else 65536):raise RuntimeError('Context cap before dispatch')
            pin,pout=RATES[model];worst=(n*pin+config['max_tokens']*pout)/1e6
            async with self.lock:
                if self.spent+self.reserved+worst>self.budget:raise RuntimeError('Hard spending cap before dispatch')
                if shutil.disk_usage(self.out).free<2_000_000_000:raise RuntimeError('Disk reserve before dispatch')
                self.reserved+=worst
                self.saved.request(key,dict(hash=key,config=config,meta=meta,exact_input_tokens=n,timestamp=time.time()),worst)
            try:
                result=await chat.chat(config['messages'],max_tokens=config['max_tokens'],temperature=config['temperature'],seed=config['seed'])
                if result['n_out']>config['max_tokens']:raise RuntimeError('Provider exceeded output allowance')
                rec=dict(hash=key,model=model,response=result,meta=meta,timestamp=time.time(),
                         cost=(result['n_in']*pin+result['n_out']*pout)/1e6)
                async with self.lock:
                    self.saved.save(key,rec);self.calls+=1;self.spent+=rec['cost']
                    if self.calls%250==0:
                        print(f'CALLS {self.calls} new_spend=${self.spent:.3f}',flush=True)
                        s.dump(self.out/'progress.json',dict(calls=self.calls,cost=self.spent,cap=self.budget,updated=time.time()))
                return rec
            except BaseException as e:
                self.halted=True
                detail=str(e).replace(os.environ.get('TINKER_API_KEY','__missing__'),'[REDACTED]')[:500]
                s.append(self.out/'failures.jsonl',dict(hash=key,error=type(e).__name__,detail=detail,meta=meta))
                raise
            finally:
                async with self.lock:self.reserved-=worst
