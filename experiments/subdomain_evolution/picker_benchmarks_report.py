"""Report frozen E8.1/E8.2 results and paired article-bootstrap uncertainty."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import numpy as np
from scipy.stats import rankdata

HERE=Path(__file__).resolve().parent
def table(head,rows):
    return '<table><tr>'+''.join(f'<th>{escape(s)}</th>' for s in head)+'</tr>'+''.join('<tr>'+''.join(f'<td>{escape(str(s))}</td>' for s in row)+'</tr>' for row in rows)+'</table>'
def rho(a,b):
    a=rankdata(a,axis=-1);b=rankdata(b,axis=-1)
    a-=a.mean(axis=-1,keepdims=True);b-=b.mean(axis=-1,keepdims=True)
    return (a*b).sum(axis=-1)/np.sqrt((a*a).sum(axis=-1)*(b*b).sum(axis=-1))
report="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E8 · Transfer to summary evaluation</title><style>body{font:16px/1.55 system-ui;max-width:940px;margin:40px auto;padding:0 18px;color:#223444}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:7px 11px;text-align:left;border-bottom:1px solid #ddd}th{background:#eef3f6}h2{margin-top:2em}a{color:#15587a}summary{cursor:pointer;font-weight:650}pre{white-space:pre-wrap}.bars{display:grid;grid-template-columns:75px minmax(100px,330px) 60px;align-items:center}.bars i{display:block;height:11px}</style><main><a href="index.html#E8">Experiment index</a><h1>Can representative mistakes improve a shared summary judge?</h1><p>AutoCalibrate reported higher Spearman correlations after calibration on CNN/DailyMail factuality (.649 → .744), XSum factuality (.637 → .662) and SummEval coherence (.535 → .570). We tested the E8 example picker on these datasets with a smaller judge, a single rewrite per packet, and a separate validation decision. <a href="https://arxiv.org/html/2309.13308">AutoCalibrate, Tables 2 and 4</a></p>"""
main=[];extra='';bars='';notes=[];totalcost=0;calls=0
for stem in ('qags_picker','summeval_picker'):
    path=HERE/'results'/stem
    def read(name):return json.loads((path/name).read_text())
    m=read('manifest.json');f=read('freeze.json');t=read('test.json');res=read('results.json')
    calls+=res['calls'];totalcost+=res['cost']
    q=stem=='qags_picker'
    for d,label in ([('cnndm','QAGS-CNN/DailyMail'),('xsum','QAGS-XSum')] if q else [('', 'SummEval coherence')]):
        docs=defaultdict(list)
        for x in m:
            if x['part']=='test' and (not q or x['domain']==d):docs[x['doc']].append(x)
        def array(func):
            groups=[[func(x) for x in xs] for xs in docs.values()]
            return np.array([[np.mean(g)] for g in groups] if q else groups)
        gold=array(lambda x:x['gold'])
        ix=np.random.default_rng(816).integers(len(docs),size=(2000,len(docs)))
        def scores(v):
            a=array(lambda x:v[x['key']])
            return float(rho(a.ravel(),gold.ravel())),rho(a[ix].reshape(len(ix),-1),gold[ix].reshape(len(ix),-1))
        scores_by={n:scores(v) for n,v in t.items()};kept=f['kept']
        base=scores_by['original'];pick=scores_by[kept['picked']]
        controls=[scores_by[kept[n]] for n in f['packets'] if q or n!='picked']
        rand=np.mean([a for a,_ in controls]);randboot=np.mean([a for _,a in controls],axis=0)
        def diff(a,b):
            low,high=np.nanquantile(a[1]-b[1],[.025,.975]);return f'{a[0]-b[0]:+.3f} [{low:+.3f}, {high:+.3f}]'
        main.append([label,len(docs),f'{base[0]:.3f}',f'{pick[0]:.3f}',f'{rand:.3f}',diff(pick,base),diff(pick,(rand,randboot))])
        print(main[-1])
        bars+=f'<h3>{label}</h3><div class="bars">'
        for n,v,c in [('Original',base[0],'#506479'),('Picked',pick[0],'#854486'),('Random',rand,'#cd741f')]:
            bars+=f'<span>{n}</span><span><i style="width:{100*v:.1f}%;background:{c}"></i></span><b>{v:.3f}</b>'
        bars+='</div>'
        details=[]
        for n in t:
            def stat(part,metric):
                v=res[part][n];return v[d][metric] if q else v
            details.append([n,round(stat('dev','rho'),3),kept[n],round(stat('test','rho'),3),f"{stat('test','ba')*100:.1f}%" if q else '—'])
        extra+=f'<details><summary>{label} · all rewrites, including those rejected on validation</summary>'+table(['Arm','Dev ρ','Selected','Rewrite test ρ','Rewrite balanced accuracy'],details)+'</details>'
    extra+='<details><summary>'+('QAGS' if q else 'SummEval')+' · exact rubrics and coaching examples</summary>'
    for n,p in f['prompts'].items():extra+=f'<h4>{escape(n)}</h4><pre>{escape(p)}</pre>'
    aud=read('audit.json')
    extra+=table(['Packet','Training examples'],[(n,', '.join(ks)) for n,ks in f['packets'].items()])
    extra+=table(['Training example','Coach annotation'],[(k,v['note']) for k,v in aud.items()])+'</details>'
report+='<p><strong>Validation retained the original rubric for both hand-picked packets.</strong> Applying those rewrites anyway lowered held-out correlation on CNN/DailyMail (.780 → .714), XSum (.532 → .492), and SummEval (.612 → .474). The selected procedure matched the original by reusing it.</p>'
report+='<h2>Held-out results</h2><p>Spearman ρ measures how closely the ordering of judge scores follows human scores. Higher is better. Brackets show paired 95% intervals from 2,000 article-level bootstrap draws, conditional on these splits and prompts.</p>'+table(['Benchmark','Test articles','Original','Picked','Random mean','Picked − original','Picked − random'],main)+bars
report+='''<h2>What was compared?</h2><ul><li><b>E8.1 · QAGS.</b> Score each sentence against its article. Average its summary’s binary predictions and compare with the fraction of sentences a majority of three annotators accepted. Per domain there were 48 training and 40 validation articles. We inspected unanimous training disagreements and retained two clear false accepts per domain. Pick one per domain to coach a shared factuality rubric. With only four possible packets we evaluated every combination; their mean is the exact uniform random-packet expectation for this pool. Validation selection uses mean correlation across the two domains. <a href="https://github.com/W4ngatang/qags">QAGS annotations</a></li><li><b>E8.2 · SummEval.</b> Score coherence from 1 to 5. Pool scores from four summarizers and compare with expert means. Exclude documents from the previous pilot and group all four outputs per article. Use 16 articles for training, 12 for validation and 38 for testing. Review discrepancies of at least one point and retain three interpretable cases per system. Pick one per system and compare with three seeded uniform draws. Qualitative notes are our interpretations of the discrepancies. <a href="https://github.com/nlpyang/geval">SummEval scoring data</a></li><li><b>Common procedure.</b> GPT-OSS 120B proposes one rubric per packet at temperature 1 with a fixed seed. Qwen3.5-9B scores at temperature 0. A rewrite must strictly beat the simple baseline on validation correlation to advance. Test predictions were saved for every rewrite. One split and one optimizer seed limit conclusions about reproducibility.</li></ul>'''+extra
report+=f'<p>{calls:,} new model calls · estimated inference cost ${totalcost:.2f}. <a href="../experiments/subdomain_evolution/results/qags_picker/results.json">QAGS results</a> · <a href="../experiments/subdomain_evolution/results/summeval_picker/results.json">SummEval results</a></p></main></html>'
(HERE.parents[1]/'reports/picker-summary-benchmarks.html').write_text(report)
