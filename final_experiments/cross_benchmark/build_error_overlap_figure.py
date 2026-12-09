import sys
sys.path.insert(0,'experiments/cross_benchmark')
import build_paper_confidence_figures as f
import matplotlib.pyplot as plt
import numpy as np
f.style()
fig,ax=plt.subplots(figsize=(3.15,2.25))
x=np.arange(3)
for mean,lo,hi,color,label in [([3.143,3.517,4.031],[2.844,3.209,3.576],[3.443,3.809,4.424],'#2864ad','Wrong in both orders'),([5.445,5.596,5.542],[5.221,5.373,5.208],[5.649,5.803,5.821],'#d97720','Wrong in at least one order')]:
 ax.errorbar(x,mean,yerr=[np.array(mean)-lo,np.array(hi)-mean],fmt='o-',color=color,label=label,capsize=3,lw=1,ms=3)
ax.set(xticks=x,xticklabels=['Low','Middle','High'],ylim=(0,7),yticks=[0,2,4,6],xlabel='Focal judge stated confidence',ylabel='Other judges wrong (out of 7)')
ax.legend(frameon=False,fontsize=6,loc='lower left');ax.grid(axis='y',alpha=.2)
fig.tight_layout();f.save(fig,'error_overlap')
