"""Render standalone vector figures for the report and manuscript."""
import json,os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e21-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
FIG=HERE.parents[1]/'reports/figures'
MODELS={'qwen':'Qwen 3.5 4B','llama':'Llama 3.2 3B'}
BENCH={'ppe':'PPE MMLU-Pro','helpsteer':'HelpSteer2-Preference'}
PURPLE='#61489b';ORANGE='#bf591f';BLUE='#177187'
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#293e4b','svg.fonttype':'none','axes.edgecolor':'#92a1a8','legend.frameon':False})
def save(fig,name):
    fig.savefig(FIG/('e21-'+name+'.svg'),format='svg',bbox_inches='tight',metadata={'Date':None});plt.close(fig)
def run():
    curves=pd.read_csv(HERE/'budget-curves.csv')
    model_names=dict(MODELS)
    if (HERE/'nano-budget-curves.csv').exists():
        curves=pd.concat([curves,pd.read_csv(HERE/'nano-budget-curves.csv')])
        model_names['nano']='Nemotron 3 Nano'
    fig,axes=plt.subplots(len(model_names),2,figsize=(9,2.6*len(model_names)),layout='constrained',sharex=True)
    for ax,(m,b) in zip(axes.flat,[(m,b) for m in model_names for b in BENCH]):
        g=curves[(curves.model==m)&(curves.bench==b)]
        for col,label,color,style in [('target','Disagreement first',PURPLE,'-'),('random','Uniform random',ORANGE,'--')]:
            ax.plot(g.budget*100,g[col]*100,style,marker='o',ms=4,color=color,label=label)
        ax.axvline(25,color='#a5afb4',lw=.9,ls=':');ax.set_title(f'{model_names[m]} · {BENCH[b]}',loc='left',fontsize=11)
        ax.grid(axis='y',alpha=.18);ax.set_xticks([0,25,50,75,100])
    for ax in axes[-1,:]:ax.set_xlabel('Pairs given two additional votes (%)')
    for ax in axes[:,0]:ax.set_ylabel('Winner accuracy (%)')
    axes[0,0].legend(fontsize=8,loc='best');save(fig,'budget')
    mech=json.loads((HERE/'mechanism.json').read_text())
    model_names=dict(MODELS,nano='Nemotron 3 Nano')
    cells=[(m,b) for m in model_names for b in BENCH if m+'/'+b in mech]
    fig,ax=plt.subplots(figsize=(9,2+len(cells)*.44),layout='constrained')
    labels=[]
    for i,(m,b) in enumerate(cells):
        labels.append(model_names[m]+' · '+BENCH[b])
        for key,offset,col,label in [('reuse',-.14,PURPLE,'Review the original votes'),('independent',.14,BLUE,'Review a fresh set of votes')]:
            r=mech[m+'/'+b]['average'][key];y=i+offset;lo,hi=np.array(r['ci'])*100
            ax.hlines(y,lo,hi,color=col,linewidth=2.5);ax.scatter(r['mean']*100,y,color=col,s=35,label=label if i==0 else None,zorder=2)
    ax.axvline(0,ls=':',c='#596c76');ax.set_yticks(range(len(cells)),labels);ax.invert_yaxis()
    ax.set_xlabel('Disagreement-first minus random review (percentage points; paired 95% CI)')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.24),ncol=2);save(fig,'independent-draw')
    risk=json.loads((HERE/'risk.json').read_text())
    fig,ax=plt.subplots(figsize=(9,2+len(cells)*.47),layout='constrained')
    for i,(m,b) in enumerate(cells):
        for key,offset,color,marker,label in [('risk',-.13,ORANGE,'o','Error on a fresh decision'),('value',.13,BLUE,'D','Gain from reviewing that decision')]:
            r=risk[m+'/'+b][key];lo,hi=np.array(r['ci'])*100;y=i+offset
            ax.hlines(y,lo,hi,color=color,linewidth=2)
            ax.scatter(r['mean']*100,y,c=color,marker=marker,s=36,label=label if i==0 else None,zorder=2)
    ax.axvline(0,ls=':',c='#596c76');ax.grid(axis='x',alpha=.16)
    ax.set_yticks(range(len(cells)),labels);ax.invert_yaxis()
    ax.set_xlabel('Earlier split minus earlier agreement (percentage points)')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.22),ncol=2)
    save(fig,'risk-and-review')
    dev=json.loads((HERE/'dev-summary.json').read_text());states=['split-first','split-second','missing','agree']
    fig,ax=plt.subplots(figsize=(8,3.5),layout='constrained')
    for col,offset,c,label in [('repeat',-.18,PURPLE,'Repeat the comparison'),('switch',.18,ORANGE,'Grade answers separately')]:
        vals=[100*dev[s][col]['mean'] for s in states]
        ax.barh(np.arange(4)+offset,vals,height=.32,color=c,label=label)
    ax.axvline(0,c='#596c76',lw=.9);ax.set_yticks(np.arange(4),['Both chose first position','Both chose second position','Missing original verdict','Same candidate won'])
    ax.invert_yaxis();ax.set_xlabel('Net accuracy points within the group');ax.legend(loc='upper center',bbox_to_anchor=(.5,-.21),ncol=2)
    save(fig,'development')
if __name__=='__main__':run()
