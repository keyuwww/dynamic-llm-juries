from pathlib import Path
import json,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
root=Path('/Users/jjl/Desktop/classes/AP279R_Capstone/dynamic-llm-juries');out=root/'experiments/judge_initialization_screen/results/v1';d=json.loads((out/'comparative_analysis.json').read_text());rows=d['accuracy']
colors={'4b':'#d65a00','9b':'#4338ca'};conds=['A_empty','B_minimal','C_generic','D_published','P1_paraphrase','P2_paraphrase'];labels=['Task-only','Minimal','Generic\nreasoning','Published\nrubric','Paraphrase 1','Paraphrase 2']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,axs=plt.subplots(2,2,figsize=(13.5,8.5),gridspec_kw={'height_ratios':[1.15,1]});fig.subplots_adjust(top=.85,bottom=.13,hspace=.52,wspace=.25)
fig.suptitle('4B responds more to prompt changes—but does not consistently benefit from richer instructions',fontsize=16,fontweight='bold',x=.06,ha='left',y=.98)
fig.text(.06,.925,'Sensitivity screen · 160 training responses × 7 conditions × 2 models = 2,240 calls · total cost $0.85',fontsize=11,color='#475569')
x=np.arange(6);width=.35
for ax,metric,title in [(axs[0,0],'finance','A   Finance accuracy'),(axs[0,1],'rewardbench','B   Math / Python accuracy')]:
 for offset,model in [(-width/2,'4b'),(width/2,'9b')]:
  vals=[100*next(r[metric] for r in rows if r['model']==model and r['condition']==c) for c in conds]
  bars=ax.bar(x+offset,vals,width,color=colors[model],label=model.upper(),zorder=3)
  ax.bar_label(bars,labels=[f'{v:.1f}' for v in vals],fontsize=8,padding=3)
 ax.set_xticks(x,labels,fontsize=8);ax.set_ylim(0,85);ax.set_ylabel('Balanced accuracy (%)');ax.set_title(title,loc='left',fontweight='bold');ax.grid(axis='y',alpha=.15,zorder=0);ax.legend(frameon=False,ncol=2,loc='upper right',fontsize=9)
ax=axs[1,0];x=np.arange(2)
for offset,model in [(-width/2,'4b'),(width/2,'9b')]:
 vals=[100*next(r['rate'] for r in d['sensitivity'] if r['model']==model and r['comparison']==c) for c in ['all_six','paraphrases']]
 bars=ax.bar(x+offset,vals,width,color=colors[model],zorder=3);ax.bar_label(bars,fmt='%.2f%%',padding=4,fontsize=10)
ax.set_xticks(x,['Across all six prompts','Published + two paraphrases']);ax.set_ylim(0,6);ax.set_ylabel('Verdict disagreement (%)');ax.set_title('C   Prompt sensitivity',loc='left',fontweight='bold');ax.grid(axis='y',alpha=.15)
ax=axs[1,1];x=np.arange(2)
for offset,model in [(-width/2,'4b'),(width/2,'9b')]:
 vals=[100*d['diagnostics'][model+'/'+k]/960 for k in ['primary_valid','primary_full_json']]
 bars=ax.bar(x+offset,vals,width,color=colors[model],zorder=3);ax.bar_label(bars,fmt='%.1f%%',padding=4,fontsize=10)
ax.set_xticks(x,['Usable verdict','Complete valid JSON']);ax.set_ylim(0,110);ax.set_yticks([0,25,50,75,100]);ax.set_ylabel('Outputs (%)');ax.set_title('D   Output reliability',loc='left',fontweight='bold');ax.grid(axis='y',alpha=.15)
fig.text(.06,.055,'Exploratory, training-only results; no evolution yet. Invalid outputs count as incorrect in A–B. C excludes pairs with invalid verdicts.\nMath/Python is an equal category average. Parsing failures affect apparent accuracy, especially for 9B math. No inferential error bars are implied.',fontsize=9,color='#475569',linespacing=1.6)
assets=root/'reports/assets';assets.mkdir(exist_ok=True)
for ext in ['png','svg']:
 fig.savefig(assets/f'judge-initialization-screen-comparison.{ext}',dpi=180,facecolor='white')
plt.close(fig)
p=root/'reports/judge-initialization-screen.html';text=p.read_text();marker='<section id="screen-comparison-plot">'
if marker not in text:
 section=marker+'<h2>Visual comparison</h2><img style="width:100%;height:auto" src="assets/judge-initialization-screen-comparison.svg" alt="Four-panel comparison of 4B and 9B accuracy, prompt sensitivity and JSON validity"><p><a href="assets/judge-initialization-screen-comparison.png">Download PNG</a> · <a href="assets/judge-initialization-screen-comparison.svg">Download SVG</a></p></section>'
 text=text.replace('<h1>Judge initialization: sensitivity screen</h1>','<h1>Judge initialization: sensitivity screen</h1>'+section);p.write_text(text)
print(assets/'judge-initialization-screen-comparison.png')
