"""Export actual saved results as labeled, publication-compatible SVG/PNG figures."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import numpy as np
from method_style import COLORS
NAMES={'Standard':'Before: standard prompt','Searched rubric/skill':'After: searched rubric / skill','Manual workflow':'Control: hand-written workflow','Searched workflow':'After: searched workflow'}
MODELS=['qwen3.5-9b','qwen3.5-4b','gpt-oss-120b'];SHORT={'qwen3.5-9b':'Qwen 9B\nSearch target','qwen3.5-4b':'Qwen 4B\nFrozen transfer','gpt-oss-120b':'GPT-OSS 120B\nLarge-model comparison'}
TITLES={'bffpair':'BFF pairwise','alpacafarm':'AlpacaFarm'}
plt.rcParams.update({'font.family':'Helvetica Neue','font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.titleweight':'bold','axes.labelcolor':'#405069','xtick.color':'#405069','ytick.color':'#405069','text.color':'#172536','figure.facecolor':'white','axes.facecolor':'white'})
def save(fig,out,name):
 fig.savefig(out/(name+'.svg'),bbox_inches='tight',facecolor='white'); svg_path=out/(name+'.svg'); svg_path.write_text(svg_path.read_text().replace("font-family: 'Helvetica Neue'","font-family: system-ui, sans-serif"));fig.savefig(out/(name+'.png'),dpi=160,bbox_inches='tight',facecolor='white');plt.close(fig)
def make_charts(metrics,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True);cs=metrics['conditions'];files={}
 for b in TITLES:
  rows=[c for c in cs if c['bench']==b];lookup={(c['model'],c['condition']):c for c in rows};fig,ax=plt.subplots(figsize=(12,6.3));fig.subplots_adjust(left=.065,right=.985,top=.81,bottom=.30)
  display={k:v for k,v in COLORS.items() if k!='Manual workflow'};positions=np.arange(3)*1.65;w=.27;offsets=np.array([-1,0,1])*w
  for k,(condition,color) in enumerate(display.items()):
   for i,model in enumerate(MODELS):
    c=lookup.get((model,condition));x=positions[i]+offsets[k]
    if c is None:
     ax.text(x,5,'Not run',rotation=90,ha='center',va='bottom',fontsize=8,color='#8994a6');continue
    value=c['accuracy']*100;ax.bar(x,value,w*.90,color=color,zorder=3)
    ax.text(x,value+2,f'{value:.1f}%',ha='center',va='bottom',fontsize=9,fontweight='bold',bbox={'facecolor':'white','edgecolor':'none','pad':.7,'alpha':.9},zorder=7)
  large=rows[0]['large_accuracy']*100
  ax.axhline(large,color=COLORS['Standard'],lw=2,ls=(0,(6,3)),zorder=4)
  ax.set_ylim(0,102);ax.set_xlim(-.67,positions[-1]+.67);ax.set_yticks(np.arange(0,101,20));ax.set_yticklabels([f'{v}%' for v in range(0,101,20)]);ax.set_ylabel('Agreement with benchmark labels');ax.set_xticks(positions);ax.set_xticklabels([SHORT[m] for m in MODELS],fontsize=12);ax.grid(axis='y',color='#e7edf4',zorder=0);ax.tick_params(length=0)
  handles=[Patch(facecolor=v,label=NAMES[k]) for k,v in display.items()];handles += [Line2D([0],[0],color=COLORS['Standard'],lw=2,ls='--',label=f'Fresh 120B standard: {large:.1f}%')]
  fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.03),ncol=2,frameon=False,fontsize=11,columnspacing=2,handlelength=3)
  fig.suptitle(f'{TITLES[b]} — original judge versus each method',x=.065,ha='left',fontsize=17,y=.98,fontweight='bold');fig.text(.065,.91,'Each bar is a separate condition on the SAME held-out items; methods are not sequential training stages.',fontsize=10,color='#5d6e83');fig.text(.065,.875,f'{rows[0]["n"]} A/B presentations · {rows[0]["groups"]} source groups · 0–100% scale · dashed line = fresh 120B standard on these SAME test items.',fontsize=9,color='#5d6e83')
  name=f'{b}-before-after';save(fig,out,name);files[name]=out/(name+'.svg')
  # Paired changes: uncertainty belongs to paired source-group estimates, not independent bars.
  q=[lookup[(model,c)] for model in MODELS for c in ['Searched rubric/skill','Searched workflow'] if (model,c) in lookup];fig,ax=plt.subplots(figsize=(12,5.8));fig.subplots_adjust(left=.28,right=.90,top=.82,bottom=.16);yy=np.arange(len(q))[::-1]
  for y,c in zip(yy,q):
   lo,hi=np.array(c['delta_ci'])*100;x=c['delta']*100;color=COLORS[c['condition']];ax.plot([lo,hi],[y,y],color=color,lw=2.7);ax.plot([lo,lo],[y-.09,y+.09],color=color);ax.plot([hi,hi],[y-.09,y+.09],color=color);ax.scatter([x],[y],s=65,color=color,zorder=3);ax.text(33,y,f'{x:+.1f} pp',va='center',ha='left',fontweight='bold',fontsize=10,color=color)
  ax.axvline(0,color='#64748b',lw=1.2,ls='--');ax.set_xlim(-30,32);ax.set_xticks(np.arange(-30,31,10));ax.set_yticks(yy);ax.set_yticklabels([f'{c["model"].replace("qwen3.5-","Qwen ").replace("gpt-oss-120b","GPT-OSS 120B")} · '+c['condition'].replace('Searched rubric/skill','rubric / skill').replace('Manual workflow','manual workflow').replace('Searched workflow','searched workflow') for c in q],fontsize=9);ax.grid(axis='x',color='#e7edf4');ax.tick_params(length=0);ax.set_xlabel('Accuracy change versus the SAME model before adaptation (percentage points)');fig.suptitle(f'{TITLES[b]} — improvement or regression?',x=.04,ha='left',fontsize=17,y=.98,fontweight='bold');fig.text(.04,.89,'Dots = paired accuracy change; whiskers = 95% source-group bootstrap interval. Crossing zero means an uncertain gain.',fontsize=9.5,color='#5d6e83');fig.text(.04,.025,'Exploratory intervals from one search run; no multiple-comparison correction. This is not an equivalence test.',fontsize=9,color='#5d6e83');name=f'{b}-paired-gains';save(fig,out,name);files[name]=out/(name+'.svg')
 # Separate optimization trajectories from final evaluation; no mixing cohorts on one line.
 fig,axes=plt.subplots(1,2,figsize=(12,4.6));fig.subplots_adjust(left=.065,right=.96,top=.74,bottom=.22,wspace=.20)
 for ax,b in zip(axes,TITLES):
  history=[r for r in metrics['evolution_history'] if r['bench']==b and r['phase']=='search']
  for fam,col,label in [('single',COLORS['Searched rubric/skill'],'Rubric / skill'),('workflow',COLORS['Searched workflow'],'Workflow')]:
   values=[100*max(r['accuracy'] for r in history if r['family']==fam and r['generation']<=g and r['candidate']!='standard') for g in [0,1,2]];ax.plot([0,1,2],values,marker='o',color=col,label=label,lw=2.5)
   for x,y in enumerate(values):
    other=max(r['accuracy']*100 for r in history if r['family']!=fam and r['generation']<=x and r['candidate']!='standard'); offset=12 if y>other or (y==other and fam=='single') else -18; ax.annotate(f'{y:.1f}%',(x,y),xytext=(0,offset),textcoords='offset points',ha='center',fontsize=9,color=col)
  standard=next(r['accuracy']*100 for r in history if r['candidate']=='standard');ax.axhline(standard,color=COLORS['Standard'],ls='--',label='Standard prompt');ax.set_title(TITLES[b],fontsize=12);ax.set_xticks([0,1,2],['Seeds','Mutation 1','Mutation 2']);ax.set_ylim(0,105);ax.set_yticks([0,25,50,75,100]);ax.set_yticklabels(['0%','25%','50%','75%','100%']);ax.grid(axis='y',color='#e7edf4');ax.tick_params(length=0)
 axes[0].set_ylabel('Best-so-far SEARCH accuracy');fig.suptitle('What changed during evolution?',x=.065,ha='left',fontsize=17,y=.98,fontweight='bold');fig.text(.065,.875,'Search scores only. A flat line means no improvement over the best retained seed; validation selects the final procedure.',fontsize=9.5,color='#5d6e83');handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,ncol=3,loc='lower center',bbox_to_anchor=(.5,.015),frameon=False,fontsize=10);name='evolution-search-trajectories';save(fig,out,name);files[name]=out/(name+'.svg')
 return files

def inline(path):
 text=Path(path).read_text();start=text.index('<svg');return text[start:]
