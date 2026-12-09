"""Per-generation train metrics reconstructed solely from cached judgments."""
import csv
import json
import numpy as np
import matplotlib.pyplot as plt
import single_answer_search as s
from method_palette import COLORS


def calculate(out,states):
    records=[]
    for run,state in sorted(states.items()):
        b,method,seed=run.split('_');data={}
        for c in state['candidates']:
            phases={p:json.loads((out/'evaluations'/f'{run}_{c["id"]}_{p}_qwen3.5-9b.json').read_text()) for p in ('search','validation')}
            assert {r['item'] for r in phases['search']}.isdisjoint(r['item'] for r in phases['validation'])
            data[c['id']]={'rank':s.score(phases['validation'])}
            for p,rows in phases.items():
                data[c['id']][p]=dict(accuracy=100*sum(r['correct'] for r in rows)/len(rows),balanced_accuracy=100*s.score(rows)[0])
        for attempt in range(len(state['attempts'])+1):
            entry=state['attempts'][attempt-1] if attempt else {'status':'original'}
            cid='original' if attempt==0 else (f'a{attempt:02d}' if entry['status']=='evaluated' else entry.get('duplicate_of'))
            available=[c for c in state['candidates'] if c.get('attempt',0)<=attempt]
            incumbent=sorted(available,key=lambda c:data[c['id']]['rank'],reverse=True)[0]['id']
            row=dict(run=run,bench=b,method=method,seed=int(seed),attempt=attempt,
                     generation=(attempt+3)//4 if method=='beam' else attempt,
                     status=entry['status'],candidate=cid,parent=entry.get('parent'),incumbent=incumbent)
            for prefix,key in [('candidate',cid),('incumbent',incumbent)]:
                for phase in ('search','validation'):
                    for metric in ('accuracy','balanced_accuracy'):
                        row[f'{prefix}_{phase}_{metric}']=data[key][phase][metric] if key else None
            if entry['status']=='evaluated':
                assert abs(data[cid]['search']['balanced_accuracy']/100-entry['search'])<1e-10
                assert abs(data[cid]['validation']['balanced_accuracy']/100-entry['validation'])<1e-10
            records.append(row)
        if state.get('frozen'):
            assert records[-1]['incumbent']==state['frozen']['id']
    s.dump(out/'train_generation_metrics.json',records)
    with (out/'train_generation_metrics.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    return records


def plot(records,metric='accuracy',mode='candidate'):
    fig,axes=plt.subplots(1,2,figsize=(12,4.3),sharey=True)
    for ax,b,title in zip(axes,s.BENCHES,['BFF-Bench','Corrected MT-Bench']):
        base=next(r[f'{mode}_search_{metric}'] for r in records if r['bench']==b and r['attempt']==0)
        ax.axhline(base,color=COLORS['original'],ls='--',lw=1.5,label=f'Original 9B: {base:.1f}%')
        for method in s.METHODS:
            curves=[]
            for seed in s.SEEDS:
                rows=sorted([r for r in records if r['bench']==b and r['method']==method and r['seed']==seed],key=lambda r:r['attempt'])
                values=np.array([r[f'{mode}_search_{metric}'] if r[f'{mode}_search_{metric}'] is not None else np.nan for r in rows])
                curves.append(values);ax.plot(range(len(values)),values,color=COLORS[method],alpha=.22,lw=1)
            n=min(map(len,curves));median=np.median(np.array([v[:n] for v in curves]),axis=0)
            ax.plot(range(n),median,color=COLORS[method],lw=2.3,
                    ls={'greedy':'-','beam':'--','pareto':'-.'}[method],
                    label={'greedy':'Greedy','beam':'Beam-style','pareto':'GEPA-style'}[method])
        ax.set_title(title);ax.set_xlim(0,24);ax.set_ylim(0,100);ax.set_xticks([0,4,8,12,16,20,24])
        ax.set_xlabel('Proposal attempt (0 = original; 4 attempts per beam round)')
        ax.set_ylabel('Train / search '+('accuracy (%)' if metric=='accuracy' else 'balanced accuracy (%)'))
        ax.grid(alpha=.15);ax.legend(fontsize=8,loc='lower left')
    fig.tight_layout();return fig
