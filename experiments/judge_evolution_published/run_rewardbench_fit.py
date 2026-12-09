"""Train-selected 4x3 vs sequential-12, guided vs unguided, five outer folds."""
import argparse
import asyncio
import fcntl
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path
import single_answer_search as s
import prepare_rewardbench_fit as prep
from fit_engine import Engine
from leakage_guard import normalize

OUT=prep.OUT
JUDGE='qwen3.5-9b';OPT='gpt-oss-120b'
MUTATE='''Improve the supplied single-answer correctness judge instructions.
Preserve substantive correctness as the objective, not stylistic preference.
Learn general checking procedures; do not embed example questions, answers, labels,
specific numbers, item IDs, model identities or reference solutions in the prompt.
This is ONE model call per judgment: no tools, code execution, retrieval, extra
calls or weight updates. The runner supplies the actual question and answer.
Turn1 instructions precede that input in the USER message; turn2 instructions are
the SYSTEM message and judge only the FINAL answer using the full conversation.
For code, the supplied answer already includes its task signature. Check behavior
against the task, not whether it copies the canonical implementation.
Request analysis followed by exactly one final [[Correct]] or [[Incorrect]].
Each instruction field must contain both literal verdict markers and be <=6000
characters. Return JSON only: {"turn1":"instructions", "turn2":"instructions",
"change_rationale":"general reason for revision"}.
If training examples are supplied, use their observed errors and correct controls.
If none are supplied, propose a useful general variation from the task definition
and parent instructions alone. Never invent labeled observations.'''


def metric(rows,bench):
    if bench=='bff':return s.score(rows)[0]
    return sum(s.score([r for r in rows if r['category']==c])[0] for c in ('math','code'))/2


def rank(rows,bench):return metric(rows,bench),-sum(r['cost'] for r in rows)/len(rows)


def training_items(m,fold,bench):
    allowed=set(m['folds'][fold]['parts']['train'])
    return [x for x in m['items'] if x['key'] in allowed and x['bench']==bench]


def assert_feedback(m,fold,bench,keys):
    allowed={x['key'] for x in training_items(m,fold,bench)}
    if not set(keys)<=allowed:raise ValueError('Feedback includes held-out, foreign-fold or wrong-benchmark data')


def select(cs,results,bench):
    if any(c['id'] not in results for c in cs):raise RuntimeError('Cannot select unevaluated prompt')
    return sorted(cs,key=lambda c:rank(results[c['id']],bench),reverse=True)[0]


def parent_for_attempt(state,results,bench,arm,attempt):
    if arm.endswith('batch_4x3') and (attempt-1)%4:
        first=4*((attempt-1)//4)
        parent=state['attempts'][first]['parent']
        return next(c for c in state['candidates'] if c['id']==parent)
    return select(state['candidates'],results,bench)


def eval_path(run,c,phase,model):return OUT/'evaluations'/run/f'{c["id"]}_{phase}_{model}.json'


async def evaluate(engine,m,c,items,phase,run,model=JUDGE):
    path=eval_path(run,c,phase,model)
    if path.exists():
        rows=json.loads(path.read_text())
        if {r['item'] for r in rows}!={x['key'] for x in items}:raise RuntimeError('Cached evaluation membership mismatch')
        return rows
    async def one(x):
        result=await engine.call(model,s.messages(m,c,x),dict(run=run,phase=phase,item=x['key'],candidate=c['id']))
        parsed=s.parse_verdict(result['response']['outputs'][0]['text'])
        return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],
                    **parsed,correct=parsed['valid'] and parsed['pred']==x['gold'],hash=result['hash'],cost=result['cost'])
    all_rows=await asyncio.gather(*(one(x) for x in items),return_exceptions=True)
    errors=[r for r in all_rows if isinstance(r,BaseException)]
    if errors:raise RuntimeError(f'Evaluation failed: {type(errors[0]).__name__}; saved responses remain cached')
    s.dump(path,all_rows);return all_rows


def feedback(engine,m,fold,bench,rows,items,seed):
    rng=random.Random(seed);lookup={x['key']:x for x in items};chosen=[];groups=set()
    categories=['finance'] if bench=='bff' else ['math','code']
    for correct,cap in [(True,2),(False,6)]:
        pools={cat:[r for r in rows if bool(r['correct'])==correct and r['category']==cat] for cat in categories}
        for pool in pools.values():rng.shuffle(pool)
        for i in range(cap):
            cat=categories[i%len(categories)]
            candidates=[r for r in pools[cat] if r['component'] not in groups]
            if not candidates:candidates=[r for pool in pools.values() for r in pool if r['component'] not in groups]
            if not candidates:continue
            r=candidates[0];groups.add(r['component']);chosen.append(r)
    assert_feedback(m,fold,bench,[r['item'] for r in chosen])
    # Keys are retained in audit metadata, never shown to the optimizer.
    packet=[dict(conversation=lookup[r['item']]['conv'],target_turn=lookup[r['item']]['turn'],
                 correctness_label='Correct' if r['gold'] else 'Incorrect',
                 judge_output=engine.saved[r['hash']]['response']['outputs'][0]['text']) for r in chosen]
    return packet,[r['item'] for r in chosen]


async def search(engine,m,bench,fold,arm):
    run=f'{bench}__fold{fold}__{arm}';path=OUT/'searches'/f'{run}.json'
    state=json.loads(path.read_text()) if path.exists() else dict(run=run,bench=bench,fold=fold,arm=arm,
              candidates=[s.original(m)],attempts=[],frozen=None)
    if state.get('frozen'):return
    items=training_items(m,fold,bench);results={}
    for c in state['candidates']:results[c['id']]=await evaluate(engine,m,c,items,'train',run)
    for attempt in range(len(state['attempts'])+1,13):
        parent=parent_for_attempt(state,results,bench,arm,attempt)
        seed=int(s.digest([bench,fold,attempt])[:8],16)%(2**31-1)
        packet=[];keys=[]
        if arm.startswith('guided_'):packet,keys=feedback(engine,m,fold,bench,results[parent['id']],items,seed)
        assert_feedback(m,fold,bench,keys)
        user=dict(task='Financial correctness' if bench=='bff' else 'Math and Python code correctness',
                  parent={k:parent[k] for k in ('turn1','turn2')})
        if packet:user['training_examples']=packet
        result=await engine.call(OPT,[dict(role='system',content=MUTATE),dict(role='user',content=json.dumps(user,ensure_ascii=False))],
                    dict(run=run,phase='optimizer',attempt=attempt,parent=parent['id'],feedback_keys=keys),seed=seed)
        entry=dict(attempt=attempt,round=(attempt+3)//4 if arm.endswith('batch_4x3') else attempt,
                   parent=parent['id'],optimizer_hash=result['hash'],feedback_keys=keys)
        try:
            child=s.decode_mutation(result['response']['outputs'][0]['text'])
            child.update(id=f'a{attempt:02d}',attempt=attempt,parent=parent['id'])
            for ex in packet:
                for message in ex['conversation']:
                    text=normalize(message['content'])
                    if len(text)>=60 and any(text in normalize(child[k]) for k in ('turn1','turn2')):
                        raise ValueError('Candidate copies training example')
        except (ValueError,KeyError,TypeError) as e:
            entry.update(status='invalid',error=str(e)[:300]);child=None
        if child:
            duplicate=next((c for c in state['candidates'] if s.candidate_hash(c)==s.candidate_hash(child)),None)
            if duplicate:entry.update(status='duplicate',duplicate_of=duplicate['id'])
            else:
                rows=await evaluate(engine,m,child,items,'train',run)
                results[child['id']]=rows;state['candidates'].append(child)
                entry.update(status='evaluated',candidate=child['id'],training_score=metric(rows,bench))
        state['attempts'].append(entry);s.dump(path,state)
        print(f'SEARCH {run} {attempt}/12 {entry["status"]}',flush=True)
    winner=select(state['candidates'],results,bench)
    state.update(frozen=winner,frozen_at=time.time(),training_score=metric(results[winner['id']],bench))
    s.dump(path,state)


def verify_protocol(m):
    assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
    prep.audit_folds(m)
    path=OUT/'code_freeze.json'
    current={name:hashlib.sha256((s.HERE/name).read_bytes()).hexdigest() for name in
             ['run_rewardbench_fit.py','fit_engine.py','prepare_rewardbench_fit.py','leakage_guard.py','single_answer_search.py']}
    if path.exists() and json.loads(path.read_text())!=current:raise RuntimeError('Code changed after freeze; use versioned amendment')
    s.dump(path,current)


async def main(command):
    m=prep.prepare();verify_protocol(m)
    if command=='check':print('Frozen data and protocol checks passed');return
    if (OUT/'global_freeze.json').exists():
        frozen=json.loads((OUT/'global_freeze.json').read_text())['searches']
        current={p.stem:s.digest(json.loads(p.read_text())) for p in (OUT/'searches').glob('*.json')}
        if current!=frozen:raise RuntimeError('A frozen search artifact changed; refuse post-test search')
    engine=Engine(OUT,m['budget']);await engine.init()
    if not (OUT/'token_preflight.json').exists():
        lengths=[]
        for x in m['items']:
            prompt=engine.clients[JUDGE].renderer.build_generation_prompt(s.messages(m,s.original(m),x))
            n=prompt.length() if callable(prompt.length) else prompt.length
            if n+8192>65536:raise RuntimeError('Original input exceeds judge context')
            lengths.append(dict(item=x['key'],category=x['category'],input_tokens=n))
        s.dump(OUT/'token_preflight.json',dict(passed=True,items=len(lengths),max_input=max(x['input_tokens'] for x in lengths),items_detail=lengths))
    # First real calls check both domains and both labels using TRAIN-only items.
    if not (OUT/'smoke.json').exists():
        checks=[]
        for bench,category in [('bff','finance'),('rewardbench_reasoning','math'),('rewardbench_reasoning','code')]:
            xs=[x for x in training_items(m,0,bench) if x['category']==category]
            for label in (0,1):
                x=next(x for x in xs if x['gold']==label)
                call=await engine.call(JUDGE,s.messages(m,s.original(m),x),dict(phase='smoke',item=x['key']))
                checks.append(s.parse_verdict(call['response']['outputs'][0]['text'])['valid'])
        if not all(checks):raise RuntimeError('Smoke verdict contract failure')
        s.dump(OUT/'smoke.json',dict(passed=True,checks=6,cost=engine.spent))
    if command=='smoke':return
    s.dump(OUT/'run_status.json',dict(complete=False,stage='search',started=time.time(),cap=m['budget']))
    all_runs=await asyncio.gather(*(search(engine,m,b,f,arm) for b in prep.BENCHES for f in range(5) for arm in prep.ARMS),return_exceptions=True)
    if any(isinstance(x,BaseException) for x in all_runs):raise RuntimeError('A search failed; no test evaluations dispatched')
    states=[json.loads(p.read_text()) for p in (OUT/'searches').glob('*.json')]
    assert len(states)==40 and all(x.get('frozen') and len(x['attempts'])==12 for x in states)
    freeze=dict(timestamp=time.time(),searches={x['run']:s.digest(x) for x in states})
    if not (OUT/'global_freeze.json').exists():s.dump(OUT/'global_freeze.json',freeze)
    else:assert json.loads((OUT/'global_freeze.json').read_text())['searches']==freeze['searches']
    s.dump(OUT/'run_status.json',dict(complete=False,stage='test',cost=engine.spent,cap=m['budget']))
    lookup={x['key']:x for x in m['items']}
    for bench in prep.BENCHES:
        for fold in range(5):
            xs=[lookup[k] for k in m['folds'][fold]['parts']['test'] if lookup[k]['bench']==bench]
            for model in (JUDGE,OPT):
                await evaluate(engine,m,s.original(m),xs,'test',f'{bench}__fold{fold}__baseline',model)
            for state in [x for x in states if x['bench']==bench and x['fold']==fold]:
                await evaluate(engine,m,state['frozen'],xs,'test',state['run'])
    s.dump(OUT/'run_status.json',dict(complete=True,stage='complete',calls=engine.calls,cost=engine.spent,cap=m['budget'],finished=time.time()))
    print(f'COMPLETE calls={engine.calls} new_spend=${engine.spent:.4f}',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['check','smoke','run']);args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'process.lock').open('a+') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('Another experiment owns this output directory')
        lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
        try:asyncio.run(main(args.command))
        except Exception as e:
            s.dump(OUT/'run_status.json',dict(complete=False,stage='stopped',error=type(e).__name__,detail=str(e)[:400],stopped=time.time()))
            print(f'STOPPED {type(e).__name__}: {str(e)[:400]}',flush=True);sys.exit(1)
