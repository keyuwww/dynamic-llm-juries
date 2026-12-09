"""Build the linked E10 report; no inference or network access."""
import json
import sqlite3
import zlib
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
import numpy as np
from scipy.stats import rankdata

from run import HERE,OUT,ASPECT,ARMS,load,save

NAMES={'neutral':'Neutral','geval':'Fixed G-Eval-style steps','auto':'AutoCalibrate-style','guided':'Guided rewrite','unpaired':'Independent drafts','contrast':'Contrast drafts'}
BENCH={'newsroom':'NewsRoom relevance','summeval':'SummEval coherence','qags':'QAGS-CNN/DM factuality'}
def rho(a,b):
    a=rankdata(a,axis=-1);b=rankdata(b,axis=-1)
    a-=a.mean(axis=-1,keepdims=True);b-=b.mean(axis=-1,keepdims=True)
    den=np.sqrt((a*a).sum(axis=-1)*(b*b).sum(axis=-1))
    return np.divide((a*b).sum(axis=-1),den,out=np.zeros_like(den),where=den>0)
def table(head,rows):
    return '<div class="scroll"><table><tr>'+''.join('<th>'+escape(str(x))+'</th>' for x in head)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</table></div>'
def interval(draws):return list(np.quantile(draws,[.025,.975]))
def fmt(v):return f'{v:+.3f}'
def diffcell(d):return f"{fmt(d['delta'])} [{fmt(d['ci'][0])}, {fmt(d['ci'][1])}]"
def main():
    manifest=load(OUT/'manifest.json')
    results={};fold_table=[];coverage=[];prompt_details='';stage_table=[]
    for n,label in BENCH.items():
        values=defaultdict(list);boots=defaultdict(list);weights=[];gate=Counter();ungated=defaultdict(list)
        positive=Counter();rng=np.random.default_rng(816)
        for f in range(3):
            slug=f'{n}-{f}';p=OUT/slug;t=load(p/'test.json');fr=load(p/'freeze.json');ids=manifest['plans'][slug]['test'];w=len(ids)
            weights.append(w);rows=sum((manifest['data'][n][i] for i in ids),[])
            ix=rng.integers(w,size=(5000,w))
            gold=np.array([x['gold'] for x in rows]).reshape(w,-1)
            def calc(pred):
                scores=np.array(pred).reshape(w,-1)
                if n=='qags':
                    a,b=gold[:,0],scores[:,0];return float(rho(a,b)),rho(a[ix],b[ix])
                rr=rho(gold,scores);return float(rr.mean()),rr[ix].mean(axis=1)
            fold_metrics={}
            for arm in NAMES:
                active=fr['selected'].get(arm,arm)
                gate[arm]+=active==arm
                val,boot=calc(t[active]['pred']);fold_metrics[arm]=val
                values[arm].append(val);boots[arm].append(boot)
                ungated[arm].append(calc(t[arm]['pred'])[0])
                coverage.append([label,f+1,NAMES[arm],active,len(t[active]['invalid']),len(rows),
                    '—' if n=='qags' else int(np.sum(np.ptp(np.array(t[active]['pred']).reshape(w,-1),axis=1)==0))])
                if arm in ARMS:
                    records=load(p/(arm+'.json'));assert len(records)==12
                    idx=fr['best'][arm];stage_table.append([label,f+1,NAMES[arm],idx+1,records[idx]['parent'] is not None,round(records[idx]['score'],3),active])
                    if arm=='contrast':
                        prompt_details+=f'<details><summary>{label} · fold {f+1} · best contrast draft</summary><pre>{escape(records[idx]["rubric"])}</pre></details>'
            fold_table.append([label,f+1,w]+[f'{fold_metrics[a]:.3f}' for a in NAMES])
            for a in ('auto','guided','unpaired','neutral','geval'):
                positive[a]+=fold_metrics['contrast']>fold_metrics[a]
        avg={a:float(np.average(v,weights=weights)) for a,v in values.items()}
        boot={a:np.average(v,weights=weights,axis=0) for a,v in boots.items()}
        deltas={a:dict(delta=avg['contrast']-avg[a],ci=interval(boot['contrast']-boot[a]),positive_folds=positive[a]) for a in avg if a!='contrast'}
        results[n]=dict(articles=sum(weights),mean=avg,deltas=deltas,kept=dict(gate),ungated={a:float(np.average(v,weights=weights)) for a,v in ungated.items()})
    completed=load(OUT/'completion.json')
    db=sqlite3.connect(OUT/'cache.sqlite')
    cost=defaultdict(float);truncated=Counter()
    for amount,payload in db.execute('select cost,payload from calls where charged=1'):
        rec=json.loads(zlib.decompress(payload));phase=rec['meta']['phase']
        if phase.split('-')[0] not in BENCH:continue
        cost[phase.split('-')[0]]+=amount
        if rec['response']['outputs'][0]['n_out']>=768:truncated[phase.split('-')[-1]]+=1
    assert abs(sum(cost.values())-completed['cost'])<1e-5
    result=dict(benchmarks=results,folds=fold_table,run=completed,estimated_cost_by_benchmark=dict(cost),generation_at_cap=dict(truncated))
    save(OUT/'analysis.json',result)
    p=results['newsroom']['deltas']['auto']
    finding=('The paired interval cleared zero.' if p['ci'][0]>0 else 'The paired interval was entirely below zero.' if p['ci'][1]<0 else 'The paired interval included zero.')
    style='''body{font:16px/1.5 system-ui;color:#20363e;max-width:1060px;margin:35px auto;padding:0 18px}h1{font:600 36px/1.08 Georgia,serif}h2{margin:1.6em 0 .4em}a{color:#18596b}.lead{padding:15px 20px;background:#e9f2ee;border-left:5px solid #347461}table{border-collapse:collapse;font-size:14px}td,th{border-bottom:1px solid #cedade;padding:6px 10px;text-align:left}th{background:#eef2f3}.scroll{overflow:auto}summary{cursor:pointer;font-weight:650;margin:9px 0}pre{white-space:pre-wrap}svg{width:100%;max-width:840px;height:auto}'''
    h=f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>E10 · Contrast-based rubric search</title><style>{style}</style><main><a href="evolution-taxonomy.html">Evolution map</a><h1>Do paired examples teach a better judging rubric?</h1>'
    h+=f'<p class="lead"><b>Primary test · NewsRoom relevance.</b> Contrast drafts scored {results["newsroom"]["mean"]["contrast"]:.3f} versus {results["newsroom"]["mean"]["auto"]:.3f} for budget-matched AutoCalibrate. Difference {diffcell(p)}. {finding}</p>'
    h+='<p>E5.3 selected first-round drafts in both searches. Here we held search cost in proposals constant and tested whether directly contrasting human-rated examples improves the selected rubric. Qwen3.5-9B generated the criteria and judged the summaries.</p>'
    h+=table(['Held-out rank agreement','Articles']+list(NAMES.values()),[[BENCH[n],r['articles']]+[f"{r['mean'][a]:.3f}" for a in NAMES] for n,r in results.items()])
    h+='<h2>Gain over AutoCalibrate</h2><p>Spearman difference and paired 95% article-bootstrap interval. Positive values favor contrast drafts.</p>'
    limit=max(.02,max(abs(v) for r in results.values() for v in r['deltas']['auto']['ci'])*1.12)
    x=lambda v:490+v/limit*265
    h+='<svg viewBox="0 0 820 145" role="img" aria-label="Differences in held-out rank correlation and paired uncertainty intervals"><path d="M490 10v108" stroke="#627b80" stroke-dasharray="4 4"/>'
    for i,(n,r) in enumerate(results.items()):
        y=25+36*i;v=r['deltas']['auto'];lo,hi=v['ci']
        h+=f'<text x="0" y="{y+5}" font-size="15">{BENCH[n]}</text><path d="M{x(lo):.1f} {y}H{x(hi):.1f}" stroke="#176b71" stroke-width="3"/><circle cx="{x(v["delta"]):.1f}" cy="{y}" r="6" fill="#176b71"/>'
    h+=f'<text x="220" y="137">−{limit:.2f}</text><text x="485" y="137">0</text><text x="730" y="137">+{limit:.2f}</text></svg>'
    h+=table(['Contrast drafts minus…','AutoCalibrate','Guided','Unpaired drafts','Neutral'],[[BENCH[n]]+[diffcell(r['deltas'][a]) for a in ('auto','guided','unpaired','neutral')] for n,r in results.items()])
    h+='<h2>Controlled comparison</h2><ul><li>Three source-grouped outer folds per benchmark. Each article appears in exactly one test fold. Feedback and selection use separate articles. All policies freeze before held-out grading.</li><li>Contrast and unpaired breadth search use the same labeled examples per proposal. The contrast prompt explicitly pairs them. NewsRoom and SummEval pairs share an article; QAGS pairs span articles. The comparison therefore includes both presentation and instruction wording.</li><li>Four search arms each propose 12 rubrics. AutoCalibrate-style drafts eight and refines four, guided search proposes four each round for three rounds, and breadth methods draft twelve independently. Validation can retain the neutral prompt. Fixed G-Eval-style steps use one deterministic judgment.</li><li>For NewsRoom and SummEval we average within-article Spearman over four summaries. Constant vectors score zero. QAGS correlates summary-level ratings with the fraction of majority-consistent sentences. Five thousand article-bootstrap draws preserve pairing and fold membership. Only the NewsRoom contrast–AutoCalibrate comparison is primary.</li></ul>'
    h+='<details><summary>Per-fold outcomes</summary>'+table(['Benchmark','Fold','Articles']+list(NAMES.values()),fold_table)+'</details>'
    h+='<details><summary>What if a learned rubric is always required?</summary>'+table(['Raw winners']+list(NAMES.values()),[[BENCH[n]]+[f"{r['ungated'][a]:.3f}" for a in NAMES] for n,r in results.items()])+'</details>'
    h+='<details><summary>Selection decisions</summary>'+table(['Benchmark','Fold','Procedure','Winner (1–12)','Refinement?','Dev ρ','Deployed'],stage_table)+'</details>'
    h+='<details><summary>Parsing and constant-score checks</summary>'+table(['Benchmark','Fold','Arm','Deployed','Unparsed','Responses','Constant articles'],coverage)+f'<p>Unparsed scores receive 3, as prespecified. Generated outputs reaching the 768-token limit by request stage: {escape(str(dict(truncated)))}.</p></details>'
    h+=prompt_details
    h+=f'<p><b>Cost:</b> {completed["calls"]:,} cached requests recorded, estimated new spend ${completed["cost"]:.2f}. One initialization seed per outer fit. Smaller search budget and a different judge than the published GPT-4 experiments. SummEval and QAGS were previously examined in the project.</p>'
    base='../experiments/e10_rubric_search/'
    h+=f'<p><a href="{base}PROTOCOL.md">Frozen plan</a> · <a href="{base}DECISIONS.md">Decision log</a> · <a href="{base}results/analysis.json">Results</a> · <a href="{base}results/manifest.json">Split manifest</a> · <a href="{base}run.py">Runner</a> · <a href="https://arxiv.org/html/2309.13308">AutoCalibrate</a> · <a href="https://aclanthology.org/2023.emnlp-main.153/">G-Eval</a></p></main></html>'
    (HERE.parents[1]/'reports/e10-rubric-search.html').write_text(h)
if __name__=='__main__':main()
