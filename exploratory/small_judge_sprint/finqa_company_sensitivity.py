"""Sensitivity to issuer clustering in the inspected FinQA-derived probe."""
import json
from pathlib import Path
import numpy as np,pandas as pd
H=Path(__file__).resolve().parent;O=H/'finqa_transfer'
d=pd.read_json(O/'all_and_derived_predictions.jsonl',lines=True);d['company']=d.group.str.split('/').str[0]
comparisons=[('finance_student_calculation512','base4b_calculation512'),('base4b_calculation512','gpt120_native_2048'),('finance_student_calculation512','gpt120_native_2048'),('gpt20_native_2048','gpt120_native_2048'),('gpt20_native_bounded_bridge_POSTHOC','gpt120_native_2048')]
out=[]
for a,b in comparisons:
    left=d[d.model==a];right=d[d.model==b]
    z=left.merge(right[['item_key','correct']],on='item_key',suffixes=('','_b'),validate='one_to_one');assert len(z)==32
    z['delta']=z.correct.astype(float)-z.correct_b.astype(float)
    g=z.groupby('company').delta.agg(['sum','count']);assert len(g)==15
    rng=np.random.default_rng(206713);ix=rng.integers(0,len(g),(20000,len(g)))
    draw=g['sum'].to_numpy()[ix].sum(1)/g['count'].to_numpy()[ix].sum(1)
    out.append(dict(a=a,b=b,presentation_delta=float(z.delta.mean()),company_cluster95=list(map(float,np.quantile(draw,[.025,.975]))),company_macro_delta=float(z.groupby('company').delta.mean().mean()),company_clusters=15,report_year_groups=z.group.nunique(),presentations=32))
r=dict(status='Post-primary exploratory sensitivity only; original16-report bootstrap and all scores remain unchanged',new_api_calls=0,new_api_cost=0,comparisons=out,
       interpretation='The16 report-year groups include15 issuer prefixes, so keeping both GS years together checks sensitivity to cross-year dependence. The tiny probe still cannot establish broad parity.',
       limitations=['Original sampling selected report groups, not a representative random sample of companies','Issuer prefixes do not resolve corporate aliases or pretraining exposure','Cluster bootstrap is descriptive with only15 clusters; post-hoc repaired perfection is not an independently confirmed risk guarantee','Identical all-correct observed vectors give a degenerate paired bootstrap[0,0]; this cannot reveal unobserved failure types or establish population equivalence'])
(O/'company_sensitivity.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
