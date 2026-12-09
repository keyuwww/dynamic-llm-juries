"""Standalone scientific figures for development reports; no new inference."""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/small-judge-mpl')
from pathlib import Path
import json,numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
H=Path(__file__).parent;A=H.parents[1]/'reports/small-judge-sprint/assets';A.mkdir(exist_ok=True)
M=pd.DataFrame(json.loads((H/'loss_analysis/metrics.json').read_text()));labels={'base4b':'Base 4B','labels_matched_ep1':'Matched labels · epoch 1','labels_matched_ep2':'Matched labels · epoch 2','teacher_rationale_ep1':'Teacher rationale · epoch 1','teacher_rationale_ep2':'Teacher rationale · epoch 2','labels_expanded_ep1':'Expanded labels · epoch 1','labels_expanded_ep2':'Expanded labels · epoch 2','labels_finance_ep1':'Finance-only labels','labels_preference_ep1':'Preference-only labels','choice_only_expanded_ep1':'Decision token only','binary_hard_preference_ep1':'Hard preference targets','binary_soft_preference_ep1':'Soft human-vote targets','labels_matched_seed43_ep1':'Matched labels · seed 43','binary_paired_hard_preference_ep1':'Paired hard targets','binary_consistency_preference_ep1':'Paired + consistency'}
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#203247','text.color':'#203247','svg.fonttype':'none','savefig.facecolor':'white'})
fig,axes=plt.subplots(1,2,figsize=(12,8.5),sharey=True);models=list(labels)
for ax,b,title in zip(axes,['bffpair','alpacafarm'],['Finance · 12 question families','Preferences · 56 instructions']):
 q=M[M.bench==b].set_index('model')
 for i,name in enumerate(models):
  key='topk_'+name
  if key not in q.index:continue
  r=q.loc[key];lo,hi=r.delta_base95;color='#087e62' if 'choice_only' in name else '#c06c2b' if 'soft' in name else '#285d9f';ax.errorbar(r.delta_base*100,i,xerr=np.array([[100*(r.delta_base-lo)],[100*(hi-r.delta_base)]]),fmt='o',color=color,capsize=3,markersize=5)
 ax.axvline(0,color='#8092a7',lw=1);ax.set_title(title);ax.set_xlabel('Agreement change vs base 4B (percentage points)');ax.grid(axis='x',alpha=.18)
axes[0].set_yticks(range(len(models)),[labels[k] for k in models]);axes[0].invert_yaxis();fig.suptitle('Development: decision-focused training is promising; confirm on new questions',fontsize=14);fig.tight_layout(rect=[0,0,1,.95]);fig.savefig(A/'loss_accuracy_forest.svg',bbox_inches='tight');fig.savefig(A/'loss_accuracy_forest.png',dpi=160,bbox_inches='tight');plt.close(fig)
V=pd.read_json(H/'loss_analysis/vote_score_details.jsonl',lines=True);fig,ax=plt.subplots(figsize=(6,5.5))
for key,color,label in [('topk_base4b','#8292a5','Base'),('topk_binary_hard_preference_ep1','#285d9f','Hard majority targets'),('topk_binary_soft_preference_ep1','#087e62','Soft vote targets')]:
 z=V[V.model==key].copy();z['bin']=np.minimum((z.probability_A*10).astype(int),9);g=z.groupby('bin').agg(p=('probability_A','mean'),q=('vote_fraction_A','mean'),n=('item_key','size'));ax.plot(g.p,g.q,'o-',label=label,color=color);ax.scatter(g.p,g.q,s=g.n*4,color=color,alpha=.4)
ax.plot([0,1],[0,1],'--',color='#8896a7',lw=1);ax.set(xlim=(0,1),ylim=(0,1),xlabel='Predicted probability that A is preferred',ylabel='Observed fraction of human votes for A',title='Preference forecasting is distinct from majority-label accuracy');ax.xaxis.set_major_formatter(PercentFormatter(1));ax.yaxis.set_major_formatter(PercentFormatter(1));ax.legend(fontsize=9);ax.grid(alpha=.15);fig.tight_layout();fig.savefig(A/'vote_reliability.svg');fig.savefig(A/'vote_reliability.png',dpi=160);plt.close(fig)
E=H/'ensembles_v2/candidate_metrics.json'
if E.exists():
 C=pd.read_json(E);F=pd.read_json(H/'ensembles_v2/crossfit_metrics.json');fig,axes=plt.subplots(1,2,figsize=(11,4.5))
 for ax,b,title in zip(axes,['bffpair','alpacafarm'],['Finance','Preferences']):
  q=C[C.bench==b];ax.scatter(q.cost_per1000,q.accuracy*100,s=9,color='#c6d1df',label='All fixed candidates')
  for kind,col,marker,label in [('single','#087e62','o','Single adapter'),('bidirectional','#285d9f','s','Bidirectional')]:
   z=q[q.kind==kind];ax.scatter(z.cost_per1000,z.accuracy*100,s=23,color=col,marker=marker,label=label)
  for name,col in [('gpt-oss-120b','#b77c16'),('gpt-oss-20b','#bd5429')]:
   z=q[q.name==name];ax.scatter(z.cost_per1000,z.accuracy*100,s=95,color=col,marker='*',label=name)
  f=F[(F.bench==b)&(F.family=='any')];ax.plot(f.cost*1000,f.accuracy*100,'D-',color='#713db5',ms=4,label='Cross-fitted selection');ax.set_title(title);ax.set_xlabel('Runtime $ per 1,000 comparisons');ax.set_ylabel('Agreement (%)');ax.grid(alpha=.15)
 handles,labs=axes[1].get_legend_handles_labels();fig.legend(handles,labs,loc='lower center',ncol=3,fontsize=8);fig.tight_layout(rect=[0,.15,1,1]);fig.savefig(A/'ensemble_cost_accuracy.svg');fig.savefig(A/'ensemble_cost_accuracy.png',dpi=160);plt.close(fig)
print('Scientific SVG and PNG figures saved')
