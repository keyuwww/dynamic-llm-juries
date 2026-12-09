"""Plot the completed matched verdict-last screen, without model calls."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).parent/'results/v2_verdict_last'
d=json.loads((OUT/'gate_analysis.json').read_text());m=json.loads((OUT/'manifest.json').read_text())
conds=m['conditions'];labels=['Task-only','Minimal','Generic\nreasoning','Published\nrubric','Paraphrase\n1','Paraphrase\n2','Original\nharness'];colors={'4b':'#d65a00','9b':'#4338ca'}
plt.rcParams.update({'font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(1,2,figsize=(16,6));fig.subplots_adjust(top=.78,bottom=.23,wspace=.25)
fig.suptitle('Matched verdict-last screen: does the published rubric beat bare instructions?',fontsize=16,fontweight='bold',y=.98)
fig.text(.07,.88,'Same 160 training responses · analysis first · final verdict marker · 8,192-token allowance · no evolution yet',fontsize=11,color='#475569')
x=np.arange(len(conds));w=.36
for ax,metric,title in zip(axs,['finance','rewardbench'],['Finance','Math / Python macro']):
 for model,offset in [('4b',-w/2),('9b',w/2)]:
  vals=[100*next(r[metric] for r in d['results'] if r['model']==model and r['condition']==c) for c in conds]
  bs=ax.bar(x+offset,vals,w,label=model.upper(),color=colors[model]);ax.bar_label(bs,labels=[f'{v:.1f}' for v in vals],fontsize=8,padding=3)
  bs[-1].set_hatch('//')
 ax.set_title(title,loc='left',fontweight='bold');ax.set_xticks(x,labels,fontsize=8);ax.set_ylim(0,110);ax.set_yticks([0,20,40,60,80,100]);ax.set_ylabel('Balanced accuracy (%)');ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True);ax.legend(frameon=False,ncol=2,loc='upper right',bbox_to_anchor=(1,1.14))
fig.text(.07,.07,'Exploratory screen, not held-out generalization. Invalid verdicts count as incorrect. Hatched bars retain original message layout.\nSmall differences may reflect sampling variability; progression uses the rule frozen before these calls, not a claim of significance.',fontsize=9,color='#475569')
a=ROOT/'reports/assets';a.mkdir(exist_ok=True)
for ext in ['svg','png']:fig.savefig(a/f'judge-initialization-verdict-last.{ext}',dpi=170,facecolor='white')
p=ROOT/'reports/judge-initialization-screen-verdict-last.html';text=p.read_text().replace('results/v1/cache.sqlite','results/v2_verdict_last/cache.sqlite');text=text.replace(' · training-only exploratory screen',' · verdict-last v2 · training-only exploratory screen')
import re
text=re.sub(r'<figure><img[^>]*judge-initialization-verdict-last.svg[^>]*></figure>','',text)
text=text.replace('<section id="gate-analysis">','<figure><img style="width:100%;height:auto" src="assets/judge-initialization-verdict-last.svg" alt="Matched verdict-last accuracy by initialization for 4B and 9B"></figure><section id="gate-analysis">',1)
text=text.replace('<th>full_json_rate</th>','<th>JSON (not applicable)</th>')
p.write_text(text)
print(a/'judge-initialization-verdict-last.png')
