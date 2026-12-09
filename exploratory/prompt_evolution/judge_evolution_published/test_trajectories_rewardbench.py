"""Post-search diagnostic of train-selected incumbents; never test-selects.

Separate cache and accounting leave the completed experiment unchanged. The
original global freeze must still match every search before dispatching calls.
"""
import argparse
import asyncio
import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import fit_engine
import run_rewardbench_fit as r
import single_answer_search as s
import prepare_rewardbench_fit as prep

BASE=prep.OUT
OUT=BASE/'test_trajectories_v1'
ARMS=prep.ARMS
LABELS=['Guided 4×3','Guided seq-12','Unguided 4×3','Unguided seq-12']


def plan():
    m=json.loads((BASE/'manifest.json').read_text())
    assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'})
    frozen=json.loads((BASE/'global_freeze.json').read_text())['searches']
    states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    assert frozen=={k:s.digest(v) for k,v in states.items()}
    assert json.loads((BASE/'final_verification.json').read_text())['passed']
    jobs={};steps=[]
    for run,state in sorted(states.items()):
        candidates=state['candidates']
        training={c['id']:json.loads(r.eval_path(run,c,'train',r.JUDGE).read_text()) for c in candidates}
        for attempt in range(13):
            eligible=[c for c in candidates if c['id']=='original' or c['attempt']<=attempt]
            chosen=r.select(eligible,training,state['bench'])
            if attempt==12:assert chosen['id']==state['frozen']['id']
            key=run+'/'+chosen['id'];jobs[key]=dict(run=run,candidate=chosen,bench=state['bench'],fold=state['fold'])
            steps.append(dict(run=run,bench=state['bench'],fold=state['fold'],arm=state['arm'],attempt=attempt,
                              candidate=chosen['id'],job=key,train_score=r.metric(training[chosen['id']],state['bench'])))
    return m,jobs,steps


class Engine(fit_engine.Engine):
    def __init__(self,budget):
        super().__init__(OUT,budget)
        self.previous=sqlite3.connect(f'file:{BASE/"cache.sqlite"}?mode=ro',uri=True)
    async def call(self,model,messages,meta,seed=None):
        cfg=dict(model=s.MODEL_IDS[model],renderer=self.clients[model].renderer_name,messages=messages,
                 max_tokens=8192,temperature=0,seed=0)
        key=s.digest(cfg)
        old=self.previous.execute('SELECT payload FROM calls WHERE hash=?',(key,)).fetchone()
        if old:return fit_engine.unpack(old[0])
        return await super().call(model,messages,meta,seed)


async def run():
    OUT.mkdir(exist_ok=True);m,jobs,steps=plan()
    old_cost=json.loads((BASE/'final_verification.json').read_text())['cost_upper_bound']
    # Extra trajectory work has a $40 cap and also stays inside the original $500.
    budget=min(40.,m['budget']-old_cost);assert budget>0
    frozen=dict(original_search_hash=json.loads((BASE/'global_freeze.json').read_text()),steps=steps,
                implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                budget=budget,selection='Full training score then lower cost; test never used for selection',
                diagnostic='Retrospective test curve, not an independent confirmatory experiment')
    path=OUT/'plan.json'
    if path.exists():assert json.loads(path.read_text())==frozen
    else:s.dump(path,frozen)
    engine=Engine(budget);await engine.init()
    s.dump(OUT/'status.json',dict(complete=False,started=time.time(),budget=budget))
    lookup={x['key']:x for x in m['items']}
    async def evaluate(key,job):
        dest=OUT/'evaluations'/f'{job["run"]}__{job["candidate"]["id"]}.json'
        keys=[k for k in m['folds'][job['fold']]['parts']['test'] if lookup[k]['bench']==job['bench']]
        if dest.exists():
            rows=json.loads(dest.read_text());assert {x['item'] for x in rows}==set(keys);return
        async def one(k):
            x=lookup[k]
            call=await engine.call(r.JUDGE,s.messages(m,job['candidate'],x),dict(phase='posthoc_test_curve',run=job['run'],candidate=job['candidate']['id'],item=k))
            pred=s.parse_verdict(call['response']['outputs'][0]['text'])
            return dict(item=k,component=x['component'],category=x['category'],gold=x['gold'],**pred,
                        correct=pred['valid'] and pred['pred']==x['gold'],hash=call['hash'],cost=call['cost'])
        rows=await asyncio.gather(*(one(k) for k in keys))
        s.dump(dest,rows)
    await asyncio.gather(*(evaluate(k,j) for k,j in jobs.items()))
    for step in steps:
        rows=json.loads((OUT/'evaluations'/f'{step["run"]}__{step["candidate"]}.json').read_text())
        step['test_score']=r.metric(rows,step['bench'])
    for step in steps:
        root=next(x for x in steps if x['run']==step['run'] and x['attempt']==0)
        for phase in ('train','test'):step[phase+'_gain_pp']=100*(step[phase+'_score']-root[phase+'_score'])
    # Endpoints must reproduce the previously reported test scores exactly.
    states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    for step in steps:
        if step['attempt'] not in (0,12):continue
        c=s.original(m) if step['attempt']==0 else states[step['run']]['frozen']
        source_run=f'{step["bench"]}__fold{step["fold"]}__baseline' if step['attempt']==0 else step['run']
        baseline=json.loads(r.eval_path(source_run,c,'test',r.JUDGE).read_text())
        assert abs(step['test_score']-r.metric(baseline,step['bench']))<1e-12
    with (OUT/'scores_by_attempt.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(steps[0]));w.writeheader();w.writerows(steps)
    s.dump(OUT/'scores_by_attempt.json',steps)
    plot(steps)
    paid_count=engine.saved.db.execute('SELECT count(*) FROM calls WHERE charged=1').fetchone()[0]
    s.dump(OUT/'status.json',dict(complete=True,new_calls=paid_count,cost=engine.spent,
                                original_cost_upper_bound=old_cost,total_cost_upper_bound=old_cost+engine.spent,
                                endpoint_checks_passed=True,curve_points=len(steps),finished=time.time()))
    print('COMPLETE',json.dumps(json.loads((OUT/'status.json').read_text())),flush=True)


def plot(steps):
    fig,axes=plt.subplots(2,2,figsize=(12,8),sharex=True)
    for col,(bench,title) in enumerate(zip(prep.BENCHES,['BFF Finance','RewardBench · math/code macro'])):
        for row,phase in enumerate(('train','test')):
            ax=axes[row,col]
            for arm,name in zip(ARMS,LABELS):
                curves=[];color='#c45a00' if arm.startswith('guided_') else '#0284c7';ls='--' if arm.endswith('batch_4x3') else '-'
                for fold in range(5):
                    selected=sorted([x for x in steps if x['bench']==bench and x['arm']==arm and x['fold']==fold],key=lambda x:x['attempt'])
                    assert [x['attempt'] for x in selected]==list(range(13))
                    vals=[x[phase+'_gain_pp'] for x in selected];curves.append(vals)
                    ax.step(range(13),vals,where='post',color=color,ls=ls,alpha=.16,lw=.9)
                ax.step(range(13),np.mean(curves,axis=0),where='post',color=color,ls=ls,lw=2.3,label=name)
            ax.axhline(0,color='#64748b',ls=':',lw=1);ax.axhline(2,color='#94a3b8',ls=':',lw=1)
            ax.set_title(title+' · '+phase.title());ax.set_ylabel('Balanced accuracy gain (pp)')
            ax.set_xticks(range(13));ax.set_xlim(0,12);ax.grid(alpha=.15)
            if row==1:ax.set_xlabel('Completed proposal attempts')
    fig.legend(*axes[0,1].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,.035))
    fig.suptitle('Training-selected prompts: training and held-out test trajectories',fontsize=15,fontweight='bold')
    fig.text(.5,.012,'Thick lines: mean of five folds. Thin lines: individual folds. No validation set. Test curves are retrospective diagnostics.',ha='center',fontsize=9,color='#475569')
    fig.tight_layout(rect=(0,.09,1,.95))
    fig.savefig(OUT/'train-test-by-attempt.png',dpi=180);fig.savefig(OUT/'train-test-by-attempt.svg')
    plt.close(fig)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(run())
