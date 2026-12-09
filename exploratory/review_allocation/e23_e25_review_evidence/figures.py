import csv,gzip,json,os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/e21-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
HERE=Path(__file__).resolve().parent
FIG=HERE.parents[1]/'reports/figures'
PURPLE='#67429a';TEAL='#0f6c6b';ORANGE='#b65320';INK='#253c4a'
MODELS={'qwen':'Qwen 4B','llama':'Llama 3B'};TASK={'mbpp':'MBPP+','human':'HumanEval+'}
def read(n):return json.loads((HERE/n).read_text())
def save(f,n):
    f.savefig(FIG/('e23-e25-'+n+'.svg'),bbox_inches='tight',metadata={'Date':None});plt.close(f)
def run():
    plt.rcParams.update({'font.size':10,'svg.fonttype':'none','axes.spines.right':False,'axes.spines.top':False,'axes.spines.left':False,'axes.edgecolor':'#94a5aa','axes.labelcolor':INK,'legend.frameon':False})
    e=read('e23-results.json')
    f,ax=plt.subplots(figsize=(8.7,2.7),layout='constrained')
    for i,m in enumerate(MODELS):
        for off,k,col,lab,marker in [(-.13,'recovered',TEAL,'Credit recovered','o'),(.13,'lost',ORANGE,'Credit lost','D')]:
            d=e[m][k];ax.hlines(i+off,100*d['ci'][0],100*d['ci'][1],lw=2.4,color=col)
            ax.scatter(d['mean']*100,i+off,c=col,s=48,marker=marker,label=lab if i==0 else None,zorder=3)
    ax.set_yticks(range(2),list(MODELS.values()));ax.set_ylim(1.5,-.5);ax.axvline(0,ls=':',c='#70828c')
    ax.set_xlabel('Earlier disagreement minus agreement (percentage points)');ax.grid(axis='x',alpha=.16)
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.23),ncol=2);save(f,'repairs')
    f,axes=plt.subplots(2,2,figsize=(10.4,5.3),layout='constrained',sharex=True)
    methods=[('blind','Blind review',ORANGE),('random_ref','Judge + random test',PURPLE),('random_mech','Rule + random test',TEAL),('active_ref','Judge + selected test',PURPLE),('active_mech','Rule + selected test',TEAL)]
    for i,b in enumerate(TASK):
        d=read(b+'-results.json')
        for j,m in enumerate(MODELS):
            ax=axes[i,j];ax.set_title(TASK[b]+' · '+MODELS[m],loc='left',fontsize=11,fontweight='bold')
            for pos,(k,label,col) in enumerate(methods):
                x=100*d[m]['accuracy'][k];ax.hlines(pos,0,x,color='#dfe6e6',lw=2);ax.scatter(x,pos,s=38,c=col,zorder=3)
                ax.text(x+1.5,pos,f'{x:.1f}',va='center',fontsize=9,color=INK)
            ax.set_yticks(range(5),[r[1] for r in methods] if j==0 else ['']*5);ax.set_ylim(4.6,-.6)
            ax.grid(axis='x',alpha=.15);ax.set_xlim(0,109);ax.set_xticks([0,25,50,75,100]);ax.tick_params(axis='y',length=0)
            if i==1:ax.set_xlabel('Hidden-winner accuracy (%)')
    save(f,'methods')
    d=read('stress-results.json');controls=read('trust-controls.json')
    f,axes=plt.subplots(1,2,figsize=(9,3.95),sharey=True,layout='constrained')
    for ax,m in zip(axes,MODELS):
        r=d[m]['all'];x=np.linspace(0,1,101)
        for k,name,col,style in [('judge','Judge reads the reference',PURPLE,'-'),('mech','Follow the reference',TEAL,'--')]:
            y=(1-x)*r['means'][k+'_true']+x*r['means'][k+'_false'];ax.plot(x*100,y*100,color=col,ls=style,lw=2.6,label=name)
        ax.axhline(r['means']['blind']*100,color=ORANGE,lw=2,ls=':',label='Blind review')
        estimates=controls[m]['mixtures']
        ax.axhline(estimates['0']['controls']['output_without_ref']*100,color='#335ab0',ls='-.',lw=1.8,label='Actual outputs, reference withheld')
        ax.plot([100*float(k) for k in estimates],[100*v['controls']['agreement_guard'] for v in estimates.values()],color='#5b6067',ls=(0,(4,2,1,2,1,2)),lw=1.8,label='Keep agreeing blind votes, else follow reference')
        ax.set_title(MODELS[m],loc='left',fontweight='bold');ax.grid(alpha=.17)
        ax.set_xticks([0,25,50,75,100]);ax.set_xlim(0,100);ax.set_ylim(0,102);ax.set_xlabel('References deliberately wrong (%)')
    axes[0].set_ylabel('Hidden-winner accuracy (%)')
    handles,labs=axes[0].get_legend_handles_labels();f.legend(handles,labs,loc='outside lower center',ncol=2,fontsize=8.5)
    save(f,'reference-quality')
if __name__=='__main__':run()
