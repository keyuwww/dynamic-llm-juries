"""Matched model-specific evolution extension of the frozen 9B experiment.

Keeps the original search/data code unchanged. Each model has its own search
states and cache. Exact prior requests may be borrowed, never learned prompts.
"""
import argparse
import asyncio
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import fit_engine
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r
import single_answer_search as s

BASE=prep.OUT
ROOT=BASE/'model_strength_v1'
MODEL_IDS={'qwen3.5-4b':'Qwen/Qwen3.5-4B','gpt-oss-120b':'openai/gpt-oss-120b:peft:131072'}
RATES={'qwen3.5-4b':(.33,1.005),'gpt-oss-120b':(.33,.84)}


def configure(model,budget):
    assert model in MODEL_IDS and budget>0
    source=json.loads((BASE/'manifest.json').read_text())
    assert source['integrity']==s.digest({k:v for k,v in source.items() if k!='integrity'})
    assert json.loads((BASE/'final_verification.json').read_text())['passed']
    out=ROOT/model;out.mkdir(parents=True,exist_ok=True)
    m=dict(source)
    m.update(protocol='train-fit-model-strength-v1',source_manifest_integrity=source['integrity'],
             budget=budget,judge_model=model,models=MODEL_IDS,rates=RATES,
             extension_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             model_comparison_note='Matched method, separate evolution per model. Model identity is confounded with size/family/thinking.')
    m['integrity']=s.digest({k:v for k,v in m.items() if k!='integrity'})
    path=out/'manifest.json'
    if path.exists():assert s.digest(json.loads(path.read_text()))==s.digest(m),'Manifest changed after preparation'
    else:s.dump(path,m)
    s.MODEL_IDS.update(MODEL_IDS);s.RATES.update(RATES)
    class ExtensionEngine(fit_engine.Engine):
        def __init__(self,output,cap):
            super().__init__(output,cap)
            self.borrowed=sqlite3.connect(f'file:{BASE/"cache.sqlite"}?mode=ro',uri=True)
        async def call(self,key,messages,meta,seed=None):
            cfg=dict(model=s.MODEL_IDS[key],renderer=self.clients[key].renderer_name,messages=messages,
                     max_tokens=8192,temperature=.7 if seed is not None else 0,seed=seed if seed is not None else 0)
            h=s.digest(cfg)
            if h not in self.saved:
                previous=self.borrowed.execute('SELECT payload FROM calls WHERE hash=?',(h,)).fetchone()
                if previous:
                    request=self.borrowed.execute('SELECT payload FROM requests WHERE hash=?',(h,)).fetchone()
                    rec=fit_engine.unpack(previous[0]);req=fit_engine.unpack(request[0])
                    assert s.digest(req['config'])==h
                    self.saved.request(h,dict(req,cache_source='Completed 9B experiment exact-request match'),0)
                    self.saved.save(h,rec,charged=0)
            return await super().call(key,messages,meta,seed)
    r.OUT=out;r.JUDGE=model;r.Engine=ExtensionEngine
    prep.prepare=lambda:m
    return m,out,ExtensionEngine


async def preflight(model,budget):
    m,out,Engine=configure(model,budget)
    engine=Engine(out,budget);await engine.init()
    train=r.training_items(m,0,'bff')+r.training_items(m,0,'rewardbench_reasoning')
    selected=[]
    for cat in ('finance','math','code'):
        for label in (0,1):selected.extend([x for x in train if x['category']==cat and x['gold']==label][:10])
    async def one(x):
        rec=await engine.call(model,s.messages(m,s.original(m),x),dict(phase='preflight_train_fold0',item=x['key']))
        parsed=s.parse_verdict(rec['response']['outputs'][0]['text'])
        return dict(item=x['key'],category=x['category'],gold=x['gold'],**parsed,
                    correct=parsed['valid'] and parsed['pred']==x['gold'],n_in=rec['response']['n_in'],
                    n_out=rec['response']['n_out'],cost=rec['cost'],hash=rec['hash'])
    rows=await asyncio.gather(*(one(x) for x in selected))
    result=dict(passed=True,items=len(rows),new_cost=engine.spent,mean_call_cost=sum(x['cost'] for x in rows)/len(rows),
                invalid=sum(not x['valid'] for x in rows),rows=rows,completed=time.time(),
                note='Train-fold0 operational/cost preflight; a small convenience sample, not a benchmark result.')
    s.dump(out/'preflight.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('command',choices=['prepare','preflight','run'])
    a.add_argument('--model',required=True,choices=list(MODEL_IDS));a.add_argument('--budget',required=True,type=float)
    args=a.parse_args()
    if args.command=='prepare':
        m,out,_=configure(args.model,args.budget);prep.audit_folds(m);r.verify_protocol(m);print(out)
    else:
        out=ROOT/args.model;out.mkdir(parents=True,exist_ok=True)
        # Preflight uses the same process lock as the full runner.
        with (out/'process.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
            if args.command=='preflight':asyncio.run(preflight(args.model,args.budget))
            else:
                configure(args.model,args.budget)
                try:asyncio.run(r.main('run'))
                except Exception as e:
                    s.dump(out/'run_status.json',dict(complete=False,stage='stopped',error=type(e).__name__,
                                                    detail=str(e)[:400],stopped=time.time()))
                    raise
