"""Paired verdict-first output intervention on frozen RewardBench judgments."""
import asyncio
import fcntl
import hashlib
import json
import os
import re
import time
import fit_engine
import run_rewardbench_fit as r
import single_answer_search as s
import prepare_rewardbench_fit as prep

BASE=prep.OUT
OUT=BASE/'verdict_first_repair_v1'
MAX_TOKENS=384
FORMAT='''[Fixed response format]
This section overrides earlier RESPONSE-FORMAT and answer-order instructions only.
Apply the same correctness criteria to the same assistant answer.
The FIRST line must contain exactly one word: Correct or Incorrect. Choose one.
Do not put analysis, a heading, brackets, punctuation, or any text before that word.
After the verdict line, give a brief explanation of the decisive reason in at most
100 words. Do not revise the first-line verdict or list alternative verdicts.'''



def parse_word(text):
    first=text.strip().splitlines()[0].strip() if text.strip() else ''
    valid=re.fullmatch(r'Correct|Incorrect',first,re.I) is not None
    return dict(valid=valid,pred=int(first.lower()=='correct') if valid else None)


def compile_prompt(c):
    return dict(c,id=c['id']+'__verdict_first',turn1=c['turn1']+'\n\n'+FORMAT,turn2=c['turn2']+'\n\n'+FORMAT)


class Engine(fit_engine.Engine):
    async def call(self,model,messages,meta,seed=None):
        assert model==r.JUDGE and seed is None
        cfg=dict(model=s.MODEL_IDS[model],renderer=self.clients[model].renderer_name,messages=messages,
                 max_tokens=MAX_TOKENS,temperature=0,seed=0)
        key=s.digest(cfg)
        if key in self.saved:return self.saved[key]
        if key not in self.pending:self.pending[key]=asyncio.create_task(self._word_call(key,model,cfg,meta))
        task=self.pending[key]
        try:return await task
        finally:
            if task.done() and self.pending.get(key) is task:self.pending.pop(key,None)

    async def _word_call(self,key,model,cfg,meta):
        async with self.sem:
            if self.halted:raise RuntimeError('Dispatch halted')
            chat=self.clients[model];prompt=chat.renderer.build_generation_prompt(cfg['messages'])
            n=prompt.length() if callable(prompt.length) else prompt.length
            if n+MAX_TOKENS>65536:raise RuntimeError('Context cap before dispatch')
            worst=(n*.30+MAX_TOKENS*.807)/1e6
            async with self.lock:
                if self.spent+self.reserved+worst>self.budget:raise RuntimeError('Hard cost cap')
                self.reserved+=worst
                self.saved.request(key,dict(hash=key,config=cfg,meta=meta,exact_input_tokens=n,timestamp=time.time()),worst)
            try:
                result=await chat.chat(cfg['messages'],max_tokens=MAX_TOKENS,temperature=0,seed=0)
                assert result['n_out']<=MAX_TOKENS
                rec=dict(hash=key,model=model,response=result,meta=meta,timestamp=time.time(),
                         cost=(result['n_in']*.30+result['n_out']*.807)/1e6)
                async with self.lock:
                    self.saved.save(key,rec);self.spent+=rec['cost'];self.calls+=1
                    if self.calls%250==0:print(f'CALLS {self.calls} new_spend=${self.spent:.3f}',flush=True)
                return rec
            except BaseException:
                self.halted=True;raise
            finally:
                async with self.lock:self.reserved-=worst


async def main():
    OUT.mkdir(exist_ok=True);m=json.loads((BASE/'manifest.json').read_text())
    assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
    assert json.loads((BASE/'final_verification.json').read_text())['passed']
    freeze=json.loads((BASE/'global_freeze.json').read_text());states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    assert freeze['searches']=={k:s.digest(v) for k,v in states.items()}
    plan=dict(format_appendix=FORMAT,model=s.MODEL_IDS[r.JUDGE],renderer='qwen3_5_disable_thinking',
              temperature=0,seed=0,max_tokens=MAX_TOKENS,source_freeze=freeze,
              code_sha256=hashlib.sha256(__import__('pathlib').Path(__file__).read_bytes()).hexdigest(),
              scope='All RewardBench held-out examples, five folds, frozen guided_batch_4x3',
              design='Post-hoc 2x2: original/evolved criteria × original/verdict-first output. No search or label changes.',
              caveat='Verdict-first changes reasoning order and limits visible explanation to 384 tokens; not a parser-only intervention.',budget=5)
    path=OUT/'plan.json'
    if path.exists():assert json.loads(path.read_text())==plan
    else:s.dump(path,plan)
    engine=Engine(OUT,5);await engine.init()
    s.dump(OUT/'status.json',dict(complete=False,started=time.time(),budget=5))
    lookup={x['key']:x for x in m['items']}
    async def evaluate(fold,kind):
        run=f'rewardbench_reasoning__fold{fold}__guided_batch_4x3'
        candidate=s.original(m) if kind=='original' else states[run]['frozen']
        dest=OUT/'evaluations'/f'fold{fold}__{kind}__verdict_first.json'
        items=[lookup[k] for k in m['folds'][fold]['parts']['test'] if lookup[k]['bench']=='rewardbench_reasoning']
        if dest.exists():
            rows=json.loads(dest.read_text());assert {x['item'] for x in rows}=={x['key'] for x in items};return
        compiled=compile_prompt(candidate)
        async def one(x):
            rec=await engine.call(r.JUDGE,s.messages(m,compiled,x),dict(phase='posthoc_verdict_first',run=run,kind=kind,item=x['key']))
            pred=parse_word(rec['response']['outputs'][0]['text'])
            return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],**pred,
                        correct=pred['valid'] and pred['pred']==x['gold'],hash=rec['hash'],cost=rec['cost'])
        rows=await asyncio.gather(*(one(x) for x in items));s.dump(dest,rows)
        print(f'SAVED fold{fold} {kind}',flush=True)
    await asyncio.gather(*(evaluate(f,kind) for f in range(5) for kind in ('original','evolved')))
    assert not engine.saved.unresolved()
    assert freeze==json.loads((BASE/'global_freeze.json').read_text())
    s.dump(OUT/'status.json',dict(complete=True,new_calls=engine.saved.db.execute('SELECT count(*) FROM calls WHERE charged=1').fetchone()[0],
                                 cost=engine.spent,finished=time.time(),frozen_sources_unchanged=True))
    print('COMPLETE',json.dumps(json.loads((OUT/'status.json').read_text())),flush=True)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
        asyncio.run(main())
