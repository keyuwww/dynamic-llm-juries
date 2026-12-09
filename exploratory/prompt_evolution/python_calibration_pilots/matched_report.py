"""Summarize paired, out-of-fold comparisons; bootstrap complete source groups."""
import csv
from html import escape
import json
from pathlib import Path
import sqlite3
import sys
import zlib

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=HERE/'results/matched_calibration_v1'
REPORT=ROOT/'reports'
read=lambda p:json.loads(p.read_text())
BENCHES={'bff':'BFF Finance','rewardbench_reasoning':'RewardBench math and Python'}
ARMS={'original':'Published prompt','evolution':'Guided evolution','calibrated':'AutoCalibrate'}
def table(headers,rows):
    def cells(row,tag):return ''.join(f'<{tag}>{escape(str(v))}</{tag}>' for v in row)
    return '<table><thead><tr>'+cells(headers,'th')+'</tr></thead><tbody>'+''.join('<tr>'+cells(r,'td')+'</tr>' for r in rows)+'</tbody></table>'

def fold_arrays(rows):
    order=sorted(rows['original'],key=lambda r:r['item'])
    groups=sorted({r['component'] for r in order}); strata=sorted({(r['category'],r['gold']) for r in order})
    counts=np.zeros((len(groups),len(strata),4))
    for arm_index,arm in enumerate(ARMS):
        vals=sorted(rows[arm],key=lambda r:r['item'])
        assert len(vals)==len(order)
        for x,y in zip(order,vals):
            assert (x['item'],x['gold'],x['component'])==(y['item'],y['gold'],y['component'])
            g=groups.index(x['component']); k=strata.index((x['category'],x['gold']))
            counts[g,k,arm_index]+=int(y['correct'])
            if not arm_index:counts[g,k,3]+=1
    return counts

def sensitivity(verdicts):
    source=HERE.parent/'judge_evolution_published'
    sys.path.insert(0,str(source))
    from final_verdict_parser import parse_final_verdict
    historic=source/'results/train_fit_rewardbench_v2/analysis_first_parser_repair_v1/predictions.csv'
    bucket={}
    def add(bench,method,fold,cat,gold,strict,repaired):
        k=(bench,method,int(fold),cat,int(gold))
        counts=bucket.setdefault(k,[0,0,0])
        counts[0]+=strict;counts[1]+=repaired;counts[2]+=1
    categories={r['item']:r['category'] for r in verdicts}
    with historic.open() as fp:
        for r in csv.DictReader(fp):
            if r['condition']=='guided_batch_4x3':
                add(r['bench'],'historical12',r['fold'],categories[r['item']],r['gold'],
                    r['old_correct']=='True',r['new_correct']=='True')
    with sqlite3.connect(str(OUT/'cache.sqlite')) as db:
        for r in verdicts:
            fixed=r['correct']
            if not r['valid']:
                data=db.execute('select payload from calls where hash=?',(r['hash'],)).fetchone()[0]
                text=json.loads(zlib.decompress(data))['response']['outputs'][0]['text']
                pred=parse_final_verdict(text)
                fixed=pred['valid'] and pred['pred']==r['gold']
            add(r['bench'],r['arm'],r['fold'],r['category'],r['gold'],r['correct'],fixed)
    rows=[]
    for b,title in BENCHES.items():
        for arm,label in {**ARMS,'historical12':'Historical guided 4×3 (12 proposals)'}.items():
            values=np.array([v for k,v in bucket.items() if k[:2]==(b,arm)])
            assert len(values)==(10 if b=='bff' else 20)
            rows.append([title,label,*[f'{np.mean(values[:,i]/values[:,2]):.2%}' for i in (0,1)]])
    return rows

def run():
    complete=read(OUT/'complete.json')
    rng=np.random.default_rng(32026)
    summaries={};foldrows=[];deltas=[];trials=10000
    fig,ax=plt.subplots(figsize=(8,3.5),layout='constrained')
    verdicts=[]
    for idx,(b,title) in enumerate(BENCHES.items()):
        boot=[];points=[];n=0
        for f in range(5):
            p=OUT/f'{b}__fold{f}__guided_batch_4x3'
            fr=read(p/'freeze.json')
            rows={k:read(p/(k+'.json')) for k in ARMS}
            arr=fold_arrays(rows);n+=len(rows['original'])
            total=arr.sum(0)
            scores=(total[:,:3]/total[:,3,None]).mean(0);points.append(scores)
            draws=rng.multinomial(len(arr),[1/len(arr)]*len(arr),size=trials)@arr.reshape(len(arr),-1)
            sampled=draws.reshape(trials,*arr.shape[1:])
            with np.errstate(invalid='ignore',divide='ignore'):
                boot.append((sampled[:,:,:3]/sampled[:,:,3,None]).mean(1))
            foldrows.append([title,f+1,fr['winners']['evolution']['id'],fr['winners']['calibrated']['id'],
                             *[f'{v:.2%}' for v in scores]])
            for arm,rs in rows.items():
                for r in rs:verdicts.append(dict(bench=b,fold=f,arm=arm,**r))
        means=np.mean(points,axis=0);rep=np.mean(boot,axis=0)
        summaries[b]={k:float(v) for k,v in zip(ARMS,means)}
        for j in [0,1]:
            dif=100*(rep[:,2]-rep[:,j]);low,high=np.nanpercentile(dif,[2.5,97.5])
            folds=(np.array(points)[:,2]-np.array(points)[:,j])*100
            deltas.append([title, list(ARMS.values())[j],f'{100*(means[2]-means[j]):+.2f}',f'{low:+.2f} to {high:+.2f}',f'{sum(folds>1e-9)}/5'])
        for j,(v,color) in enumerate(zip(means,['#596d7f','#b05113','#6b48aa'])):
            y=idx+(j-1)*.22
            ax.barh(y,100*v,height=.19,color=color,label=list(ARMS.values())[j] if idx==0 else None)
            ax.text(100*v+1,y,f'{100*v:.2f}%',va='center',fontsize=9)
    ax.set_yticks([0,1],['BFF Finance\n799 responses','RewardBench\n1,222 responses']);ax.invert_yaxis()
    ax.set_xlim(0,105);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel('Mean held-out balanced accuracy (%)')
    ax.spines[['top','right']].set_visible(False);ax.legend(loc='lower left',bbox_to_anchor=(0,1),ncol=3,frameon=False)
    fig.savefig(REPORT/'figures/matched-autocalibrate.svg');plt.close(fig)
    with (OUT/'paired_verdicts.csv').open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=verdicts[0].keys());w.writeheader();w.writerows(verdicts)
    with sqlite3.connect(str(OUT/'cache.sqlite')) as db:
        paid,total=db.execute('select sum(charged),count(*) from calls').fetchone()
    (OUT/'analysis.json').write_text(json.dumps(dict(scores=summaries,comparisons=deltas,folds=foldrows,cost=complete['cost'],new_calls=paid),indent=2))
    body='<h1>AutoCalibrate versus guided rubric evolution</h1><p>Five historical source-grouped folds per benchmark · 799 BFF Finance responses · 1,222 RewardBench math and Python responses.</p>'
    body+='<img src="figures/matched-autocalibrate.svg" alt="Balanced accuracy by method and benchmark">'
    body+=table(['Benchmark','Published prompt','Guided evolution','AutoCalibrate'],[[BENCHES[b],*[f'{v:.2%}' for v in vals.values()]] for b,vals in summaries.items()])
    attempts=[a for f in OUT.glob('*/freeze.json') for a in read(f)['attempts']]
    kept=sum(1 for f in OUT.glob('*/freeze.json') if read(f)['winners']['calibrated']['id']!='original')
    body+=f'<p>{sum(a["valid"] for a in attempts)} of {len(attempts)} calibration proposals passed the prompt-format and example-copy checks. Calibration selected a new rubric in {kept} of ten searches. In the remaining searches the published prompt won on the shared selection panel.</p>'
    body+='<h2>How much did calibration add?</h2>'+table(['Benchmark','Compared with','Difference (pp)','Paired 95% interval (pp)','Positive folds'],deltas)
    body+='<p>Each contrast subtracts the comparator from AutoCalibrate. Intervals resample source groups within each fold and preserve both methods’ predictions together. They condition on these fitted prompts. The five folds overlap in training, and these benchmark outcomes had been studied previously.</p>'
    indexed={(r['bench'],r['item'],r['arm']):r for r in verdicts}
    changes=[]
    for cat in ('finance','math','code'):
        pairs=[(indexed[r['bench'],r['item'],'evolution'],r) for r in verdicts if r['arm']=='calibrated' and r['category']==cat]
        changes.append([cat,len(pairs),sum(y['correct'] and not x['correct'] for x,y in pairs),
                        sum(x['correct'] and not y['correct'] for x,y in pairs),
                        sum(not y['valid'] for _,y in pairs)])
    body+='<h2>Which judgments changed?</h2>'+table(['Task','Answers','Evolution wrong → calibrated right','Evolution right → calibrated wrong','Invalid calibrated verdicts'],changes)
    body+='<h2>What each method saw</h2><ol><li>Start from the published no-reference grading prompt. Freeze five grouped splits and choose 64 class- and category-balanced training responses per benchmark and fold for selection. All implementations and turns of a source stay on the same side of the outer split.</li><li><b>Guided evolution.</b> Reuse the first four siblings from our historical 4×3 search. Each saw eight training examples with the parent’s judgments. Rerank these frozen candidates on the 64 shared selection responses. Their feedback source groups were excluded from this panel.</li><li><b>AutoCalibrate.</b> Draft twice from eight labeled examples per draft outside the selection panel. Score drafts on the panel, then refine the highest-scoring valid draft twice using up to four of its selection disagreements each. Both stages use the published message format; temperature 0.7 for GPT-OSS-120B matches guided evolution. The original paper used GPT-4, a broader parameter search and correlation with expert ratings.</li><li>Select separately in each arm by the same balanced accuracy, with lower average inference cost breaking ties. Both may retain the published prompt. Freeze all ten pairs of winners before scoring held-out responses.</li></ol>'
    body+='<p>Both methods use Qwen3.5-9B at temperature zero, one call per judgment, an 8,192-token limit, and the historical strict verdict parser. Invalid verdicts count as wrong. The primary metric equally weights gold classes, math and Python within RewardBench, and each of the five folds. Four proposals per arm is a matched small search budget; the historical full search used twelve. Feedback composition and refinement access to selection mistakes differ by design.</p>'
    body+='<h2>Comparison with our full historical search</h2><p>These columns use the same frozen outputs. The repaired parser additionally accepts an unambiguous final marker after earlier mentions. The historical 12-proposal search scored candidates on the full training fold; its budget differs from the four-proposal comparison above.</p>'+table(['Benchmark','Method','Strict parser','Repaired parser'],sensitivity(verdicts))
    body+='<details><summary>Fold scores and selected rubrics</summary>'+table(['Dataset','Fold','Evolution choice','Calibration choice','Original','Evolution','Calibration'],foldrows)+'</details>'
    body+=f'<p>{paid:,} new calls, {total-paid:,} imported cached calls, estimated new cost ${complete["cost"]:.2f}. <a href="../experiments/python_calibration_pilots/results/matched_calibration_v1/paired_verdicts.csv">Per-response judgments</a> · <a href="../experiments/python_calibration_pilots/results/matched_calibration_v1/analysis.json">Results JSON</a> · <a href="https://aclanthology.org/2024.lrec-main.237/">AutoCalibrate paper</a>.</p>'
    (REPORT/'matched-autocalibrate.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Matched AutoCalibrate experiment</title><style>body{max-width:900px;margin:3rem auto;padding:0 1rem;color:#233748;font:16px/1.55 system-ui}img{width:100%;height:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.45rem;border-bottom:1px solid #c9d4da}li{margin:.6rem 0}</style>'+body)
    print(json.dumps(dict(scores=summaries,comparisons=deltas,cost=complete['cost'])))
if __name__=='__main__':run()
