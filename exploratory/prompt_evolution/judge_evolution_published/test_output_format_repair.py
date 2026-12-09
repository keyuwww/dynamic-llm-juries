"""Retrospective 2x2 output-format intervention, no prompt search or selection.

Original versus frozen guided-4x3 criteria, each with/without one shared format
appendix. Same 9B endpoint/renderer, seed, temperature and 8192-token allowance.
"""
import asyncio
import fcntl
import json
import os
from pathlib import Path
import time
import fit_engine
import run_rewardbench_fit as r
import single_answer_search as s
import prepare_rewardbench_fit as prep

BASE=prep.OUT
OUT=BASE/'output_format_repair_v1'
FORMAT='''[Fixed output format]
This section overrides earlier instructions about response format only. Keep the
same correctness criteria and evaluate the same assistant answer.
Give one concise analysis of at most 150 words. Do not repeat the analysis, list
alternative verdicts, quote these instructions, or print either verdict marker
inside the analysis. Then end with exactly one standalone final verdict line:
[[Correct]]
or
[[Incorrect]]
Choose only one of those two lines. Print that marker once in the entire output.
Do not add anything after the final verdict line.'''


def compile_prompt(candidate):
    return dict(candidate,id=candidate['id']+'__fixed_output',
                turn1=candidate['turn1']+'\n\n'+FORMAT,
                turn2=candidate['turn2']+'\n\n'+FORMAT)


async def main():
    OUT.mkdir(exist_ok=True)
    m=json.loads((BASE/'manifest.json').read_text())
    assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
    assert json.loads((BASE/'final_verification.json').read_text())['passed']
    freeze=json.loads((BASE/'global_freeze.json').read_text())
    states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    assert freeze['searches']=={k:s.digest(v) for k,v in states.items()}
    plan=dict(format_appendix=FORMAT,model=s.MODEL_IDS[r.JUDGE],renderer='qwen3_5_disable_thinking',
              temperature=0,seed=0,max_tokens=8192,source_freeze=freeze,
              scope='RewardBench math/Python, all five held-out folds, guided_batch_4x3',
              design='Retrospective 2x2; baseline+fixed and evolved+fixed both new; no search, no label changes',
              budget=30)
    path=OUT/'plan.json'
    if path.exists():assert json.loads(path.read_text())==plan
    else:s.dump(path,plan)
    engine=fit_engine.Engine(OUT,30);await engine.init()
    s.dump(OUT/'status.json',dict(complete=False,started=time.time(),budget=30))
    lookup={x['key']:x for x in m['items']};jobs=[]
    for fold in range(5):
        run=f'rewardbench_reasoning__fold{fold}__guided_batch_4x3';state=states[run]
        items=[lookup[k] for k in m['folds'][fold]['parts']['test'] if lookup[k]['bench']=='rewardbench_reasoning']
        for kind,candidate in [('original',s.original(m)),('evolved',state['frozen'])]:
            jobs.append((fold,run,kind,candidate,items))
    async def evaluate(fold,run,kind,candidate,items):
        path=OUT/'evaluations'/f'fold{fold}__{kind}__fixed.json'
        if path.exists():
            rows=json.loads(path.read_text());assert {x['item'] for x in rows}=={x['key'] for x in items};return
        compiled=compile_prompt(candidate)
        async def one(x):
            rec=await engine.call(r.JUDGE,s.messages(m,compiled,x),dict(phase='posthoc_output_format',run=run,kind=kind,item=x['key']))
            pred=s.parse_verdict(rec['response']['outputs'][0]['text'])
            return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],**pred,
                        correct=pred['valid'] and pred['pred']==x['gold'],hash=rec['hash'],cost=rec['cost'])
        rows=await asyncio.gather(*(one(x) for x in items));s.dump(path,rows)
        print(f'SAVED fold{fold} {kind}',flush=True)
    await asyncio.gather(*(evaluate(*j) for j in jobs))
    assert not engine.saved.unresolved()
    s.dump(OUT/'status.json',dict(complete=True,cost=engine.spent,
                                 new_calls=engine.saved.db.execute('SELECT count(*) FROM calls WHERE charged=1').fetchone()[0],
                                 finished=time.time(),source_freeze_unchanged=freeze==json.loads((BASE/'global_freeze.json').read_text())))
    print('COMPLETE',json.dumps(json.loads((OUT/'status.json').read_text())),flush=True)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
        asyncio.run(main())
