"""Live/final presentation report for train-selected schedule comparison."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import html
import io
import itertools
import json
import os
from pathlib import Path
import re
import sqlite3
import time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import prepare_rewardbench_fit as prep
import single_answer_search as s
import run_rewardbench_fit as r
from search_visuals import box,arrow,start,label
import prompt_annotation

OUT=prep.OUT
DEST=s.ROOT/'reports/train-fit-rewardbench.html'
ARM_LABELS={'guided_batch_4x3':'Guided 4×3','guided_sequential_12':'Guided seq-12',
            'unguided_batch_4x3':'Unguided 4×3','unguided_sequential_12':'Unguided seq-12'}
COLORS={a:('#c45a00' if a.startswith('guided_') else '#0284c7') for a in prep.ARMS}
COUNTER=itertools.count()


def read(path):return json.loads(path.read_text()) if path.exists() else None


def svg(fig,name):
    (OUT/'figures').mkdir(exist_ok=True)
    fig.savefig(OUT/'figures'/f'{name}.png',dpi=150,bbox_inches='tight')
    f=io.StringIO();fig.savefig(f,format='svg',bbox_inches='tight');plt.close(fig)
    text='<svg'+f.getvalue().split('<svg',1)[1];prefix=f'fitplot{next(COUNTER)}_'
    for key in set(re.findall(r'\bid="([^"]+)"',text)):
        text=text.replace(f'id="{key}"',f'id="{prefix}{key}"').replace(f'#{key}"',f'#{prefix}{key}"').replace(f'#{key})',f'#{prefix}{key})')
    return text


def score(rows,bench,category=None):
    if not rows:return None
    return s.score([x for x in rows if x['category']==category])[0] if category else r.metric(rows,bench)


def metric_summary(rows,bench):
    if not rows:return None
    negative=[x for x in rows if x['gold']==0];positive=[x for x in rows if x['gold']==1]
    return dict(score=score(rows,bench),accuracy=sum(x['correct'] for x in rows)/len(rows),n=len(rows),
                invalid=sum(not x['valid'] for x in rows),
                false_acceptance=sum(x['pred']==1 for x in negative)/len(negative),
                false_rejection=sum(x['pred']==0 for x in positive)/len(positive))


def procedure_diagrams():
    p='trainfit-workflow';v=[start(p,1080,270,'Training feedback and selection; held-out tests remain outside optimization')]
    nodes=[(15,55,190,['ORIGINAL PAPER PROMPT','Same starting instructions']),
           (245,55,220,['PROMPT REPOSITORY','Training-scored candidates']),
           (505,55,245,['120B MUTATION','Guided: training examples','Unguided: no examples']),
           (790,55,265,['9B EVALUATION','Full TRAIN set only'])]
    for x,y,w,lines in nodes:v.append(box(x,y,w,90,lines,'#fff7ed' if x==505 else '#f1f5f9',
                   '#c45a00' if x==505 else '#64748b',stacked=x==245,learning=x==505))
    for path in ['M205 100 H245','M465 100 H505','M750 100 H790','M922 145 V185 H355 V145']:
        v.append(arrow(path,p))
    v+=[label(640,210,'Select parents by TRAIN score; 12 proposals per search',12),
        box(15,190,400,60,['HELD-OUT TEST','Evaluate only after all 40 winners are frozen'],'#dcfce7','#15803d'),
        arrow('M245 135 H225 V190',p),'</svg>']
    p='trainfit-schedules';v+=[start(p,1080,220,'Four candidates over three rounds versus twelve sequential candidates')]
    v+=[box(15,25,260,65,['4 CANDIDATES × 3 ROUNDS','One parent frozen per round'],stacked=True)]
    for i in range(4):
        x=330+i*105;v += [arrow(f'M275 57 H295 V15 H{x+45} V30',p),box(x,30,90,50,[f'Child {i+1}']),
                    arrow(f'M{x+45} 80 V110 H770 V57 H785',p)]
    v += [box(785,25,275,65,['SCORE ALL FOUR → SELECT','Repeat for three rounds'])]
    v += [box(15,135,260,65,['12 SEQUENTIAL','Select after each proposal'])]
    for i,text in enumerate(['Child 1','Select','Child 2','Select','…','Child 12']):
        x=310+i*125;v.append(box(x,145,110,45,[text]))
        if i:v.append(arrow(f'M{x-15} 167 H{x}',p))
    v += [arrow('M275 167 H310',p),'</svg>']
    return '<section><h2>How the experiment works</h2>'+''.join(v)+'<p><b>Same candidate budget; different update timing.</b> Orange = guided, blue = unguided. Dashed/hatched = 4×3; solid/plain = sequential-12. Both schedules retain earlier prompts and use training-only selection.</p></section>'


def load_state_data(m):
    states={p.stem:read(p) for p in (OUT/'searches').glob('*.json')} if (OUT/'searches').exists() else {}
    data={};baselines={}
    for b in prep.BENCHES:
        baselines[b]={}
        for f in range(5):
            baselines[b][f]={}
            for model in (r.JUDGE,r.OPT):
                baselines[b][f][model]=read(r.eval_path(f'{b}__fold{f}__baseline',s.original(m),'test',model))
    for run,state in states.items():
        root=read(r.eval_path(run,s.original(m),'train',r.JUDGE))
        chosen=state.get('frozen')
        train=read(r.eval_path(run,chosen,'train',r.JUDGE)) if chosen else None
        test=read(r.eval_path(run,chosen,'test',r.JUDGE)) if chosen and (OUT/'global_freeze.json').exists() else None
        data[run]=dict(root=root,train=train,test=test)
    return states,data,baselines


def expert_train_reference(m,bench,fold,baselines):
    """After test completion, reuse the exact original-120B outputs by item.

    The immutable baseline request is identical in every fold. This is reporting
    only and never supplies examples or learned state to search.
    """
    if not all(baselines[bench][f][r.OPT] for f in range(5)):return None
    by={x['item']:x for f in range(5) for x in baselines[bench][f][r.OPT]}
    keys=[x['key'] for x in r.training_items(m,fold,bench)]
    return [by[k] for k in keys]


def learning_plot(states,data):
    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for ax,b,title in zip(axes,prep.BENCHES,['BFF finance','RewardBench · math/code macro']):
        ax.axhline(0,color='#64748b',ls=':',label='Original prompt')
        for arm in prep.ARMS:
            curves=[]
            for fold in range(5):
                run=f'{b}__fold{fold}__{arm}';state=states.get(run)
                if not state or not data[run]['root']:continue
                baseline=score(data[run]['root'],b);values=[baseline]
                for a in state['attempts']:values.append(max(values[-1],a.get('training_score',values[-1])))
                values=100*(np.array(values)-baseline);curves.append(values)
                ax.step(range(len(values)),values,where='post',color=COLORS[arm],alpha=.18,lw=1,
                        ls='--' if arm.endswith('batch_4x3') else '-')
            if len(curves)==5:
                n=min(map(len,curves));median=np.median(np.array([x[:n] for x in curves]),axis=0)
                ax.step(range(n),median,where='post',color=COLORS[arm],lw=2,
                        ls='--' if arm.endswith('batch_4x3') else '-',label=ARM_LABELS[arm])
        ax.axhline(2,color='#94a3b8',lw=1,label='+2 pp target');ax.set_xlim(0,12)
        ax.set_xlabel('Completed proposal attempts');ax.set_ylabel('Best TRAIN score gain (percentage points)')
        ax.set_title(title);ax.grid(alpha=.15);ax.legend(fontsize=7)
    fig.tight_layout();return svg(fig,'training-learning-curves')


def comparison_plot(m,states,data,baselines,phase):
    panels=[('bff',None,'BFF finance'),('rewardbench_reasoning',None,'RewardBench macro'),
            ('rewardbench_reasoning','math','RewardBench math'),('rewardbench_reasoning','code','RewardBench Python')]
    fig,axes=plt.subplots(2,2,figsize=(12,7),sharey=True)
    for ax,(b,cat,title) in zip(axes.flat,panels):
        base=[];expert=[]
        for fold in range(5):
            if phase=='test':root=baselines[b][fold][r.JUDGE];ref=baselines[b][fold][r.OPT]
            else:
                run=f'{b}__fold{fold}__{prep.ARMS[0]}';root=data.get(run,{}).get('root');ref=expert_train_reference(m,b,fold,baselines)
            if root:base.append(100*score(root,b,cat))
            if ref:expert.append(100*score(ref,b,cat))
        if len(base)==5:
            ax.bar(0,np.mean(base),color='#64748b',width=.7);ax.scatter(np.linspace(-.12,.12,5),base,s=12,color='#172554',zorder=5)
        else:ax.text(0,40,'Pending',ha='center',fontsize=8)
        for i,arm in enumerate(prep.ARMS,1):
            vals=[]
            for fold in range(5):
                run=f'{b}__fold{fold}__{arm}';rows=data.get(run,{}).get(phase)
                if rows:vals.append(100*score(rows,b,cat))
            if len(vals)==5:
                ax.bar(i,np.mean(vals),color=COLORS[arm],alpha=.85,width=.7,
                       hatch='///' if arm.endswith('batch_4x3') else None,edgecolor='white')
                ax.scatter(np.linspace(i-.12,i+.12,5),vals,s=12,c='#172554',zorder=5)
            else:ax.text(i,40,'Pending',ha='center',fontsize=8)
        if len(expert)==5:ax.axhline(np.mean(expert),color='#172554',ls='--',label='Original 120B');ax.legend(fontsize=8)
        ax.set_title(title);ax.set_xticks(range(5),['Original\n9B','Guided\n4×3','Guided\nseq-12','Unguided\n4×3','Unguided\nseq-12'])
        ax.set_ylim(0,100);ax.set_xlim(-.6,4.6);ax.grid(axis='y',alpha=.15);ax.set_ylabel(f'{phase.title()} score (%)')
    fig.tight_layout();return svg(fig,f'{phase}-comparison')


def paired_results(states,data,baselines):
    output={}
    for b in prep.BENCHES:
        for arm in prep.ARMS:
            fold_deltas=[];bootstrap=[];valid=np.ones(1000,dtype=bool)
            for fold in range(5):
                run=f'{b}__fold{fold}__{arm}';rows=data.get(run,{}).get('test');base=baselines[b][fold][r.JUDGE]
                if not rows or not base:break
                lookup={x['item']:x for x in base};assert set(lookup)=={x['item'] for x in rows}
                fold_deltas.append(100*(score(rows,b)-score(base,b)))
                groups=sorted({x['component'] for x in rows});cats=['finance'] if b=='bff' else ['math','code']
                nums=[];den=[];base_nums=[]
                for group in groups:
                    xs=[x for x in rows if x['component']==group]
                    nums.append([sum(x['correct'] for x in xs if x['category']==cat and x['gold']==gold) for cat in cats for gold in (0,1)])
                    den.append([sum(x['category']==cat and x['gold']==gold for x in xs) for cat in cats for gold in (0,1)])
                    base_nums.append([sum(lookup[x['item']]['correct'] for x in xs if x['category']==cat and x['gold']==gold) for cat in cats for gold in (0,1)])
                rng=np.random.default_rng(20261110+fold)
                weights=rng.multinomial(len(groups),np.full(len(groups),1/len(groups)),size=1000)
                ds=weights@np.array(den);valid&=(ds>0).all(axis=1)
                bootstrap.append(100*np.mean((weights@(np.array(nums)-np.array(base_nums)))/np.maximum(ds,1),axis=1))
            if len(fold_deltas)==5:
                draws=np.mean(np.array(bootstrap),axis=0)[valid]
                output[f'{b}/{arm}']=dict(fold_deltas_pp=fold_deltas,mean_delta_pp=float(np.mean(fold_deltas)),
                    positive_folds=sum(x>0 for x in fold_deltas),ci95_pp=np.percentile(draws,[2.5,97.5]).tolist() if len(draws) else None,
                    target_mean_2pp_and_4_positive_folds=np.mean(fold_deltas)>=2 and sum(x>0 for x in fold_deltas)>=4)
    return output


def build():
    m=read(OUT/'manifest.json');status=read(OUT/'run_status.json') or {};complete=bool(status.get('complete'))
    if complete and not (OUT/'final_verification.json').exists():
        from audit_rewardbench_fit import audit
        audit()
    states,data,baselines=load_state_data(m)
    cost=0.;new_calls=0;borrowed=0;interruption_allowance=0.
    if (OUT/'cache.sqlite').exists():
        db=sqlite3.connect(f'file:{OUT/"cache.sqlite"}?mode=ro',uri=True)
        new_calls,cost=db.execute('SELECT count(*),coalesce(sum(cost),0) FROM calls WHERE charged=1').fetchone()
        borrowed=db.execute('SELECT count(*) FROM calls WHERE charged=0').fetchone()[0]
        allowance=db.execute('SELECT value FROM metadata WHERE key=?',('interruption_allowance_usd',)).fetchone()
        interruption_allowance=float(allowance[0]) if allowance else 0.
        db.close()
    attempts=sum(len(x['attempts']) for x in states.values());frozen=sum(bool(x.get('frozen')) for x in states.values())
    result=paired_results(states,data,baselines)
    training_result={}
    for b in prep.BENCHES:
        for arm in prep.ARMS:
            deltas=[]
            for fold in range(5):
                row=data.get(f'{b}__fold{fold}__{arm}',{})
                if row.get('root') and row.get('train'):deltas.append(100*(score(row['train'],b)-score(row['root'],b)))
            if len(deltas)==5:
                training_result[f'{b}/{arm}']=dict(fold_deltas_pp=deltas,mean_delta_pp=float(np.mean(deltas)),
                    positive_folds=sum(x>0 for x in deltas),target_met=bool(np.mean(deltas)>=2 and sum(x>0 for x in deltas)>=4))
    summary=dict(complete=complete,stage=status.get('stage','preflight'),cost=cost,new_calls=new_calls,
                 interruption_allowance_usd=interruption_allowance,cost_upper_bound=cost+interruption_allowance,
                 borrowed_original_calls=borrowed,attempts=attempts,planned_attempts=480,frozen_searches=frozen,
                 results=result,training_results=training_result,generated=datetime.now().astimezone().isoformat())
    # Convert numpy values before JSON serialization.
    summary=json.loads(json.dumps(summary,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)))
    s.dump(OUT/'analysis_summary.json',summary)
    learn=learning_plot(states,data);train=comparison_plot(m,states,data,baselines,'train');test=comparison_plot(m,states,data,baselines,'test')
    esc=html.escape
    style='''body{margin:0;background:#f3f6fb;color:#1e293b;font:16px/1.6 system-ui}main{max-width:1180px;margin:28px auto;padding:28px;background:white;border-radius:18px}h1{font-size:36px;line-height:1.2}h2{margin-top:30px}h3{margin-bottom:8px}.banner{background:#eff6ff;border-left:4px solid #0284c7;padding:14px}.cards{display:flex;gap:16px;flex-wrap:wrap}.card{flex:1;background:#f1f5f9;padding:16px;border-radius:10px}.big{font-size:25px;font-weight:750}table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:9px;border-bottom:1px solid #e2e8f0;text-align:left}th{background:#eff6ff}svg{width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f8fafc;padding:14px;font:12px/1.6 ui-monospace,monospace}summary{cursor:pointer;font-weight:700;padding:8px}small{color:#64748b}.scroll{overflow:auto}@media(max-width:700px){main{margin:0;padding:16px}}'''
    parts=[f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Training fit and generalization · BFF + RewardBench</title><style>{style}</style></head><body><main><small>AC297r IDEAS · {esc(summary["generated"])}</small><h1>Can prompt evolution fit training data<br>and generalize to new questions?</h1>']
    parts.append(f'<p class="banner"><b>{"COMPLETE" if complete else "STOPPED — REVIEW REQUIRED" if status.get("error") else "RUNNING"}.</b> BFF + RewardBench math/Python · five grouped folds · guided versus unguided · 4×3 versus sequential-12. All selection uses <b>training</b> scores.</p>')
    parsing=read(OUT/'analysis_first_parser_repair_v1'/'summary.json')
    if parsing:
        gain=parsing['effects']['final_only']['rewardbench_reasoning/guided_batch_4x3']['mean_delta_pp']
        parts.append(f'<p class="banner"><b>Latest requested follow-up: analysis-first parsing-only repair.</b> '
                     f'Prompts and outputs are unchanged; no new model calls. Guided 4×3 RewardBench gain is '
                     f'<b>{gain:+.2f} pp</b> with the repaired parser versus +0.78 pp historically. '
                     '<a href="analysis-first-parsing-repair.html"><b>See the side-by-side corrected parsing analysis</b></a>. '
                     'The original experiment charts below preserve the historical parser and frozen selection decisions.</p>')
    if (s.ROOT/'reports/evolution-qualitative-analysis.html').exists():
        parts.append('<p><a href="evolution-qualitative-analysis.html"><b>Qualitative error audit and recommended next direction</b></a> — category-specific gains, rescues versus spoils, formatting sensitivity and expandable cases.</p>')
    if (s.ROOT/'reports/verdict-format-repair.html').exists():
        parts.append('<p><a href="verdict-format-repair.html"><b>Completed output-format diagnostic</b></a> — paired one-word and verdict-first reruns on original and frozen evolved criteria.</p>')
    parts.append(f'<div class="cards"><div class="card">Mutation attempts<div class="big">{attempts} / 480</div></div><div class="card">Frozen searches<div class="big">{frozen} / 40</div></div><div class="card">New model calls<div class="big">{new_calls:,}</div></div><div class="card">Token-cost estimate<div class="big">${cost:.2f} / ${m["budget"]}</div></div></div>')
    if status.get('error'):parts.append('<p class="banner">'+esc(status.get('detail','Execution stopped'))+'</p>')
    if interruption_allowance:
        parts.append(f'<p><small><b>Execution recovery:</b> interrupted training calls were archived and retried with identical settings. Completed calls were reused. An additional ${interruption_allowance:.3f} maximum possible charge is reserved within the original cap; total cost upper bound is ${cost+interruption_allowance:.2f}. The cause of the process interruption is unknown. Search rules, splits and test isolation are unchanged.</small></p>')
    parts.append(procedure_diagrams())
    parts.append('<h2>Source labels and leakage checks</h2><ul><li><b>Math:</b> 447 correct reference/error-generated pairs matched against PRM800K source records and error annotations.</li><li><b>Python:</b> 164 canonical/buggy pairs matched against HumanEvalPack. The same task signature is restored before each function body.</li><li><b>Grouping:</b> all answers, BFF conversation turns, exact duplicates and conservative near-duplicates stay together across train/test and benchmarks. Three near-duplicate links were merged before splitting.</li><li><b>Isolation:</b> each fold and condition starts from the original prompt. Every optimizer feedback key is checked against current training membership. All 40 winners freeze before any outer test calls.</li></ul>')
    audit=read(OUT/'split_audit.json')
    parts.append('<div class="scroll"><table><tr><th>Fold</th><th>Category</th><th>Training groups / questions / responses</th><th>Test groups / questions / responses</th></tr>')
    for f in audit['summary']:
        for c in ('finance','math','code'):
            a=f['counts']['train'][c];b=f['counts']['test'][c]
            parts.append(f'<tr><td>{f["fold"]+1}</td><td>{c}</td><td>{a["groups"]} / {a["questions"]} / {a["responses"]}</td><td>{b["groups"]} / {b["questions"]} / {b["responses"]}</td></tr>')
    parts.append('</table></div><p><small>Groups are independent source/duplicate components. Folds share training data; thin lines are fold trajectories, not independent datasets or confidence intervals. This public-data study remains exploratory.</small></p>')
    parts.append('<h2>Does the method fit training?</h2>'+learn+'<p>Thin lines: individual folds. Thick lines: median through the attempt completed by all five folds. Plotted gain uses the best training-scoring prompt available so far, including the original. It can stay flat; no improvement is assumed.</p>')
    trajectory_dir=OUT/'test_trajectories_v1'
    trajectory_status=read(trajectory_dir/'status.json') or {}
    if trajectory_status.get('complete'):
        trajectory_svg=(trajectory_dir/'train-test-by-attempt.svg').read_text()
        trajectory_svg='<svg'+trajectory_svg.split('<svg',1)[1]
        trajectory_svg=re.sub(r'id="([^"]+)"',r'id="trajectory_\1"',trajectory_svg)
        trajectory_svg=re.sub(r'url\(#([^)]*)\)',r'url(#trajectory_\1)',trajectory_svg)
        trajectory_svg=re.sub(r'xlink:href="#([^"]+)"',r'xlink:href="#trajectory_\1"',trajectory_svg)
        parts.append('<h2>Training and test performance by attempt</h2>'+trajectory_svg+
            '<p><b>Retrospective diagnostic:</b> after each attempt, score the best prompt available according to training performance alone. '
            'For 4×3, within-round points describe the best available candidate; the mutation parent still updates only after all four siblings. '
            '<b>There was no separate validation set.</b> Thick lines show the mean of five folds; thin lines show individual folds. '
            'Only the training curve is constrained to increase or stay flat. Test scores never selected prompts or changed the frozen search. '
            'Attempt 0 and 12 exactly reproduce the original baseline and final test results.</p>'+
            f'<p><small>Additional curve evaluations: {trajectory_status["new_calls"]:,} new 9B calls; '
            f'${trajectory_status["cost"]:.2f}. Combined cost upper bound including the original experiment and interruption allowance: '
            f'${trajectory_status["total_cost_upper_bound"]:.2f}, within the original $500 cap.</small></p>')
    parts.append('<h2>Training performance of frozen winners</h2>'+train+'<p>Bars are mean fold scores; dots show all five folds. Only fully frozen conditions are plotted. RewardBench macro equally weights math and code balanced accuracy. Original 120B training references appear after all baseline test queries are available, reusing the identical fixed-request outputs; they never influence search.</p>')
    if training_result:
        parts.append('<table><tr><th>Benchmark / condition</th><th>Mean paired TRAIN gain</th><th>Positive folds</th><th>Training-fit gate</th></tr>')
        for name,x in training_result.items():parts.append(f'<tr><td>{name}</td><td>{x["mean_delta_pp"]:+.2f} pp</td><td>{x["positive_folds"]}/5</td><td>{"Met" if x["target_met"] else "Not met"}</td></tr>')
        parts.append('</table><p><small>Training-fit gains are diagnostic selection scores, not evidence of generalization.</small></p>')
    parts.append('<h2>Generalization: held-out performance</h2>'+test+'<p><b>Pending means unmeasured.</b> No test score is used to mutate or select prompts. Navy dashed lines are original 120B test references, shown once all five fold references are available.</p>')
    if result:
        parts.append('<table><tr><th>Benchmark / condition</th><th>Mean paired gain</th><th>95% paired interval</th><th>Positive folds</th><th>+2 pp / 4-of-5 gate</th></tr>')
        for name,x in result.items():
            ci=x['ci95_pp'];parts.append(f'<tr><td>{name}</td><td>{x["mean_delta_pp"]:+.2f} pp</td><td>{ci[0]:+.2f} to {ci[1]:+.2f}</td><td>{x["positive_folds"]}/5</td><td>{"Met" if x["target_mean_2pp_and_4_positive_folds"] else "Not met"}</td></tr>')
        parts.append('</table><p><small>Intervals resample source groups within each outer fold and average paired fold changes, conditional on the fixed fitted prompts. They do not capture all search/development uncertainty. A gate result is not proof of a population guarantee.</small></p>')
    parts.append('<h2>Progress and exact evolved prompts</h2><div class="scroll"><table><tr><th>Run</th><th>Attempts</th><th>Winner</th><th>Train score</th></tr>')
    for run,state in sorted(states.items()):
        value=f'{100*state["training_score"]:.2f}%' if state.get('frozen') else 'Pending'
        parts.append(f'<tr><td>{run}</td><td>{len(state["attempts"])}/12</td><td>{state["frozen"]["id"] if state.get("frozen") else "Pending"}</td><td>{value}</td></tr>')
    parts.append('</table></div>')
    for run,state in sorted(states.items()):
        parts.append(f'<details><summary style="color:{COLORS[state["arm"]]}">{run} · prompt repository</summary>')
        for c in state['candidates']:
            parts.append(f'<details><summary>{c["id"]} ← {c.get("parent") or "original paper"}</summary><pre>{esc(json.dumps(c,ensure_ascii=False,indent=2))}</pre></details>')
        parts.append('</details>')
    parts.append('<details><summary>Shared optimizer prompt</summary><pre>'+esc(r.MUTATE)+'</pre></details>')
    first_train=set(m['folds'][0]['parts']['train'])
    parts.append(prompt_annotation.render(dict(original=m['original'],parts={'search':[x for x in m['items'] if x['key'] in first_train]})))
    parts.append('<h2>Interpretation and reproducibility</h2><ul><li>Training fit target: +2 pp mean improvement and positive change in at least 4/5 folds on each benchmark. Generalization requires the held-out counterpart, reported separately.</li><li>Matched unguided search measures improvement attributable to labeled feedback beyond trying multiple prompts. All four conditions are reported; no condition is chosen after seeing test scores.</li><li>Math reference/model style differences can support shortcuts. Source label verification is not a new independent expert annotation study.</li><li>This run covers within-category generalization only. Category-held-out transfer is a separately costed extension and is not marked complete here.</li></ul>')
    parts.append('<p><a href="https://app.notion.com/p/4140d7b14b7381f28cabf999b9d98637">Notion plan</a> · <a href="https://huggingface.co/datasets/allenai/reward-bench">RewardBench</a> · <a href="https://arxiv.org/html/2403.13787v2#S0.SS6">RewardBench source construction</a> · <a href="https://arxiv.org/html/2503.05061v3#A11.SS3">Original correctness prompt</a> · <a href="https://aclanthology.org/2023.emnlp-main.494/">ProTeGi</a></p><p><small>Artifacts: experiments/judge_evolution_published/results/train_fit_rewardbench_v2. Compressed SQLite stores exact requests, raw outputs/token IDs, settings and cost provenance. Historical original-prompt responses are reused only for identical requests and are not charged again. Learned prompts and feedback are isolated by run.</small></p></main></body></html>')
    temp=DEST.with_suffix(f'.{os.getpid()}.html.tmp');temp.write_text(''.join(parts));temp.replace(DEST)
    print(json.dumps({k:summary[k] for k in ['complete','stage','attempts','frozen_searches','new_calls','cost']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--watch',action='store_true');a=parser.parse_args()
    while True:
        build()
        status=read(OUT/'run_status.json') or {}
        if not a.watch or status.get('complete') or status.get('error'):break
        time.sleep(60)
