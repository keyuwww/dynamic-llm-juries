"""Attach the expensive reference check and joint accounting to the final report."""
from datetime import datetime,timezone
from pathlib import Path
import sqlite3,zlib,json
from collections import defaultdict

import numpy as np
from run import OUT,HERE,load,save
from report import rho,table,main as primary_report

def main():
    primary_report()
    state=load(OUT/'full_budget/completion.json')
    m=load(OUT/'manifest.json')
    records=[];paired=[];refcounts=[];detail=[]
    rng=np.random.default_rng(816)
    for f in state['folds']:
        d=OUT/'full_budget'/str(f);pred=load(d/'test.json');fr=load(d/'freeze.json')
        a=load(OUT/f'newsroom-{f}/test.json')
        rs=sum((m['data']['newsroom'][k] for k in m['plans'][f'newsroom-{f}']['test']),[])
        gold=np.array([x['gold'] for x in rs]).reshape(-1,4)
        small=load(OUT/f'newsroom-{f}/freeze.json')['selected']
        names=['neutral','auto12','contrast12','auto84','contrast84']
        vectors=[a['neutral']['pred'],a[small['auto']]['pred'],a[small['contrast']]['pred'],pred['auto']['pred'],pred['contrast']['pred']]
        per_doc=[rho(gold,np.array(v).reshape(-1,4)) for v in vectors]
        dlt=per_doc[-1]-per_doc[-2];paired.append(dlt[rng.integers(len(gold),size=(5000,len(gold)))].mean(1))
        scores=[float(v.mean()) for v in per_doc];refcounts.append(len(gold))
        records.append([f+1,len(gold)]+[f'{v:.3f}' for v in scores])
        detail.append(dict(fold=f,means=dict(zip(names,scores)),selected=fr))
    extra='<h2>NewsRoom · Does the conclusion change at the published proposal count?</h2>'
    summary=None
    if detail:
        av=np.average([[v for v in d['means'].values()] for d in detail],axis=0,weights=refcounts)
        delta=float(av[-1]-av[-2]);lo,hi=np.quantile(np.average(paired,axis=0,weights=refcounts),[.025,.975])
        summary=dict(n=sum(refcounts),means=dict(zip(names,av)),delta=delta,paired_ci=[float(lo),float(hi)])
        extra+=f'<p>The locked secondary comparison ran on {len(detail)} of three prespecified folds ({sum(refcounts)} held-out articles). At 84 proposals, contrast minus AutoCalibrate was <b>{delta:+.3f}</b> [{lo:+.3f}, {hi:+.3f}]. These are the same articles used in the primary study. The comparator uses the paper’s 60 drafts plus 24 refinements.</p>'
        records.append(['Overall',sum(refcounts)]+[f'{v:.3f}' for v in av])
        extra+=table(['Fold','Articles','Neutral','Auto 12','Contrast 12','Auto 84','Contrast 84'],records)
    else:extra+='<p>The residual budget did not cover a full extended fold.</p>'
    db=sqlite3.connect(OUT/'cache.sqlite');totals=db.execute('select count(*),sum(cost) from calls where charged=1').fetchone()
    assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0
    assert totals[1]<20 and abs(totals[1]-state['all_studies_spent'])<1e-5
    primary=load(OUT/'completion.json')
    elapsed=(state['finished']-datetime(2026,11,16,6,30,tzinfo=timezone.utc).timestamp())/60
    # Report exact billed-token estimates by stage; imported exact calls have zero new cost.
    ledger=defaultdict(lambda:dict(calls=0,input_tokens=0,output_tokens=0,cost=0.))
    for cost,payload in db.execute('select cost,payload from calls where charged=1'):
        r=json.loads(zlib.decompress(payload));phase=r['meta']['phase'];g=ledger[phase];g['calls']+=1;g['cost']+=cost
        g['input_tokens']+=r['response']['n_in'];g['output_tokens']+=r['response']['n_out']
    save(OUT/'ledger.json',ledger)
    save(OUT/'full_budget/analysis.json',dict(aggregate=summary,folds=detail,cost=totals[1]-primary['cost'],elapsed_minutes=elapsed))
    extra+=f'<p><b>Combined spend</b> · ${totals[1]:.2f} of $20 · {totals[0]:,} new calls · {elapsed:.0f} minutes through final scoring. <a href="../experiments/e10_rubric_search/FULL_BUDGET.md">Locked extension rationale</a> · <a href="../experiments/e10_rubric_search/results/ledger.json">Token and cost ledger</a></p>'
    p=HERE.parents[1]/'reports/e10-rubric-search.html';s=p.read_text();p.write_text(s.replace('<h2>Controlled comparison',extra+'<h2>Controlled comparison'))
if __name__=='__main__':main()
