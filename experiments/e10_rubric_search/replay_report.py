"""Analyze within-parent rehearsal forks after they have all finished."""
from collections import defaultdict
from datetime import datetime,timezone
from html import escape
from itertools import combinations
import sqlite3
import numpy as np
from report import BENCH,rho,table
from run import OUT,HERE,load,save
from engine import unpack
from memory_report import report as build_memory

def main():
    build_memory()
    root=OUT/'memory/replay'
    state=load(root/'completion.json');m=load(OUT/'manifest.json');by=defaultdict(lambda:defaultdict(list));rows=[];invalid=0
    for filename in sorted(root.glob('*-*.json')):
        x=load(filename);slug=x['slug'];n=slug.split('-')[0];rs=sum((m['data'][n][k] for k in m['plans'][slug]['test']),[])
        gold=np.array([r['gold'] for r in rs]).reshape(-1,4);ref=load(OUT/'memory'/slug/'test.json')
        seq=[ref['']['pred'],ref[x['parent']]['pred'],x['arms']['old']['pred'],x['arms']['current']['pred']]
        vals=[np.array(v).reshape(-1,4) for v in seq];pairs=list(combinations(range(4),2))
        baseline,parent,old,current=[np.column_stack([(v[:,i]-v[:,j])*(gold[:,i]-gold[:,j])>0 for i,j in pairs]) for v in vals]
        eligible=np.column_stack([gold[:,i]!=gold[:,j] for i,j in pairs]);cohort=~baseline&parent&eligible
        stats=np.column_stack([cohort.sum(1),(old&cohort).sum(1),(current&cohort).sum(1),
                               rho(gold,vals[1]),rho(gold,vals[2]),rho(gold,vals[3]),
                               (old&~parent&eligible).sum(1),(current&~parent&eligible).sum(1)])
        by[n][slug].append(stats)
        invalid+=sum(not x['arms'][a]['valid'] for a in ('old','current'))
        rows.append([BENCH[n],slug[-1],x['round'],x['arms']['old']['example_doc'],x['arms']['current']['example_doc'],x['arms']['old']['example_chars'],x['arms']['current']['example_chars'],int(stats[:,0].sum()),int(stats[:,1].sum()),int(stats[:,2].sum())])
    result={}
    for n,folds in by.items():
        rng=np.random.default_rng(816);boot=np.zeros((5000,9));point=np.zeros(9)
        for fs in folds.values():
            v=np.stack(fs).sum(0);v=np.column_stack([v,np.full(len(v),len(fs))])
            ix=rng.integers(len(v),size=(5000,len(v)));boot+=v[ix].sum(1);point+=v.sum(0)
        def ratio(a,i,j):return a[...,i]/np.where(a[...,j]>0,a[...,j],np.nan)
        bd=ratio(boot,1,0)-ratio(boot,2,0)
        result[n]=dict(forks=sum(map(len,folds.values())),cohort=int(point[0]),old_kept=int(point[1]),current_kept=int(point[2]),
            retention_delta=float(ratio(point,1,0)-ratio(point,2,0)),retention_ci=np.nanquantile(bd,[.025,.975]).tolist(),
            parent_rho=float(ratio(point,3,8)),old_rho=float(ratio(point,4,8)),current_rho=float(ratio(point,5,8)),
            rho_delta_ci=np.quantile(ratio(boot,4,8)-ratio(boot,5,8),[.025,.975]).tolist(),old_new=int(point[6]),current_new=int(point[7]))
    save(root/'analysis.json',dict(benchmarks=result,rows=rows,invalid_rewrites=invalid,total=state))
    h='<h2>Which worked example should the rewriter see?</h2><p>Fork the same preceding rubric. Both children see the same new lesson and one worked example. One child revisits an earlier example; the other sees a current example. Count how many of the parent’s earlier fixes survive. These are local forks, not recursively deployed policies. Multiple forks can include the same pair.</p>'
    data=[]
    for n,r in result.items():
        ci=r['retention_ci'];data.append([BENCH[n],r['forks'],r['cohort'],r['old_kept'],r['current_kept'],f"{100*r['retention_delta']:+.1f} pp [{100*ci[0]:+.1f}, {100*ci[1]:+.1f}]",f"{r['parent_rho']:.3f} / {r['old_rho']:.3f} / {r['current_rho']:.3f}"])
    h+=table(['Benchmark','Matched forks','Parent fixes','Old kept','Current kept','Old − current retention','Parent / old / current ρ'],data)
    h+=f'<details><summary>Paired replay evidence and size checks</summary><p>{invalid} over-length or empty rewrites fell back to their common parent.</p>'+table(['Task','Fold (0–2)','Round','Old article','Current article','Old chars','Current chars','Parent fixes','Old kept','Current kept'],rows)+'</details>'
    db=sqlite3.connect(OUT/'cache.sqlite');ledger=defaultdict(lambda:dict(calls=0,input_tokens=0,output_tokens=0,cost=0.))
    for cost,blob in db.execute('select cost,payload from calls where charged=1'):
        rec=unpack(blob);g=ledger[rec['meta']['phase']];g['calls']+=1;g['cost']+=cost;g['input_tokens']+=rec['response']['n_in'];g['output_tokens']+=rec['response']['n_out']
    assert abs(sum(g['cost'] for g in ledger.values())-state['spent'])<1e-5 and state['spent']<20
    assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0
    save(OUT/'ledger.json',ledger)
    page=HERE.parents[1]/'reports/e11-lesson-retention.html';s=page.read_text();s=s.replace('<h2>Did early fixes survive?',h+'<h2>Did early fixes survive?')
    start=s.index('<p><b>Combined E10 + E11 ledger');stop=s.index('<a href="e10-rubric-search.html">',start)
    mins=(state['finished']-datetime(2026,11,16,6,30,tzinfo=timezone.utc).timestamp())/60
    s=s[:start]+f'<p><b>Combined E10 + E11 ledger, including replay</b> · ${state["spent"]:.2f} of $20 · {state["calls"]:,} new calls · {mins:.0f} minutes through scoring. <a href="../experiments/e10_rubric_search/REPLAY_PROTOCOL.md">Replay protocol</a> · '+s[stop:]
    page.write_text(s)
if __name__=='__main__':main()
