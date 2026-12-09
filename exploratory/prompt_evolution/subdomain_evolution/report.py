from pathlib import Path
import csv
import json
import html
import sqlite3
from statistics import mean

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=HERE/'results'
REPORT=ROOT/'reports/subdomain-evolution.html'

def read(p):return json.loads(p.read_text())
def table(headers,rows):
    return '<div class="scroll"><table><tr>'+''.join('<th>'+html.escape(h)+'</th>' for h in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in r)+'</tr>' for r in rows)+'</table></div>'

def paired_ci(names, source, deploy):
    # Resample intact source components within subdomains; repeat identical pairs together.
    rng=np.random.default_rng(7100)
    numer=np.zeros(10000);denom=np.zeros(10000)
    for name in names:
        arms=[]
        for a in ('targeted','random'):
            slug=name.replace(' ','_').replace('&','and')+'_'+a
            rows=read(BASE/'best_edited'/(slug+'_test.json'))
            arms.append({r['key']:(r['component'],r['original'] if deploy and source[name,a]['winner']==0 else r['correct']) for r in rows})
        assert set(arms[0])==set(arms[1])
        groups={}
        for k,(g,v) in arms[0].items():
            assert g==arms[1][k][0]
            rec=groups.setdefault(g,[0,0]);rec[0]+=v-arms[1][k][1];rec[1]+=1
        vals=np.array(list(groups.values()))
        sampled=vals[rng.integers(len(vals),size=(10000,len(vals)))].sum(axis=1)
        numer+=sampled[:,0];denom+=sampled[:,1]
    return np.percentile(100*numer/denom,[2.5,97.5])

def main():
    edited=read(BASE/'best_edited/summary.json')['rows']
    gated=[v for v in read(BASE/'v1/summary.json')['rows'] if v['subdomain']!='operator misuse']+read(BASE/'operator_followup/summary.json')['rows']
    scores={(r['name'],r['arm']):r for r in edited}
    selected={(r['subdomain'],r['arm']):r for r in gated}
    names=sorted({r['name'] for r in edited},key=lambda n:(n[0].islower(),n))
    assert len(gated)==len(edited)==26
    cells=[];csvrows=[]
    for n in names:
        t=scores[n,'targeted'];r=scores[n,'random'];gt=selected[n,'targeted'];gr=selected[n,'random']
        assert t['test_base']==r['test_base']==gt['test_base']==gr['test_base']
        for arm,e,g in [('targeted',t,gt),('random',r,gr)]:
            if g['winner']:assert e['test']==g['test']
            csvrows.append(dict(subdomain=n,domain='Python' if n[0].islower() else 'Math',arm=arm,**{k:v for k,v in e.items() if k not in ('arm','name')},gate_test=g['test'],gate_transfer=g['transfer']))
        cells.append((n,t['mistakes'],t['test_n']//2,*[f'{x:.1%}' for x in [t['test_base'],t['test'],r['test']]],f"{100*(t['test']-r['test']):+.1f}",f"{100*(t['transfer']-r['transfer']):+.1f}"))
    with (BASE/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(csvrows[0]));w.writeheader();w.writerows(csvrows)
    fig,ax=plt.subplots(figsize=(8,6),layout='constrained')
    for offset,arm,color in [(-.14,'targeted','#ad4716'),(.14,'random','#416fa3')]:
        ax.scatter([100*(scores[n,arm]['test']-scores[n,arm]['test_base']) for n in names],
                   [i+offset for i in range(len(names))],label=arm.capitalize()+' mistakes',color=color)
    ax.axvline(0,color='#50545b',lw=1);ax.grid(axis='x',alpha=.25)
    ax.set_yticks(range(len(names)),names);ax.invert_yaxis();ax.axhline(6.5,color='#cccccc',lw=1)
    ax.set_xlabel('Held-out balanced accuracy change from published rubric (pp)')
    ax.legend(loc='lower left',bbox_to_anchor=(0,1),ncol=2)
    fig.savefig(ROOT/'reports/figures/e7-subdomain-edits.svg');plt.close(fig)
    title='E7 · Does evolving a rubric on one subdomain help?'
    parts=[f'<h1>{title}</h1>', '<p>We compared two ways to choose the mistakes shown to a rubric optimizer. Both began with the same published prompt. One used mistakes from a single target subdomain. The other sampled mistakes across the same broad domain (math or Python), matching example count and prioritizing the same correct/incorrect answer labels. Both could draw from the target category.</p>']
    total=sum(selected[n,'targeted']['test_n'] for n in names)
    def count(arm,field):
        return sum(round(selected[n,arm][field]*selected[n,arm]['test_n']) for n in names)
    parts.append(f"<p><b>Primary result.</b> Out of {total} answers, the original rubric judged {count('targeted','test_base')} correctly, targeted feedback judged {count('targeted','test')} correctly, and random feedback judged {count('random','test')} correctly. Development selection retained the original in {sum(not selected[n,'targeted']['winner'] for n in names)} of 13 targeted arms and {sum(not selected[n,'random']['winner'] for n in names)} of 13 random arms.</p>")
    parts.append('<h2>Results on unseen examples from this split</h2><p>The primary selection rule allowed the original rubric to win. The second comparison requires each arm to use its best development-scored edit, showing what the proposed edits actually did. Values below weight all held-out answers equally within each broad domain; each question has one correct and one incorrect answer. Intervals resample source components within subdomains and describe this split.</p>')
    agg=[]
    for domain in ['Math','Python','Both']:
        ns=[n for n in names if domain=='Both' or (domain=='Python')==n[0].islower()]
        for label,src in [('Original eligible',selected),('Edited candidates only',scores)]:
            total=sum(src[n,'targeted']['test_n'] for n in ns)
            def weight(a,k):return sum(src[n,a]['test_n']*src[n,a][k] for n in ns)/total
            a,b=weight('targeted','test'),weight('random','test')
            lo,hi=paired_ci(ns,selected,label=='Original eligible')
            agg.append([domain,label,total//2,*[f'{x:.2%}' for x in [weight('targeted','test_base'),a,b]],f'{100*(a-b):+.2f}',f'{lo:+.2f} to {hi:+.2f}'])
    parts.append(table(['Domain','Selection','Questions','Original','Targeted','Random','Targeted − random (pp)','Paired 95% interval (pp)'],agg))
    parts.append('<h2>Best edited rubrics by subdomain</h2><img src="figures/e7-subdomain-edits.svg" alt="Change from baseline by subdomain for targeted and random feedback"><p>The last column compares the two edits on a small transfer panel of one held-out problem from each other subdomain in the same broad domain. These panels overlap across experiments.</p>')
    parts.append(table(['Subdomain','Feedback mistakes/arm','Test questions','Original','Targeted','Random','Targeted − random (pp)','Transfer difference (pp)'],cells))
    parts.append('<h2>What happened during selection?</h2>')
    parts.append(table(['Subdomain','Targeted winner','Random winner'],[(n,*['Original' if not selected[n,a]['winner'] else 'Edit '+str(selected[n,a]['winner']) for a in ('targeted','random')]) for n in names]))
    parts.append('<h2>Method and limitations</h2><ol><li>One deterministic source-grouped split of the existing RewardBench math/Python data. We held out about 30% of source components per subdomain and reserved up to eight development components. Linked programs and near duplicates stayed together. Previous E3 analyses had already studied this benchmark.</li><li>For each arm, GPT-OSS-120B at temperature 1 proposed four checklist edits in one round. Feedback included up to four labeled training errors, one per source component, with the last 3,500 characters of the original judgment. Qwen3.5-9B graded at temperature 0 with the existing analysis-first 8,192-token setup and repaired verdict parser. Equal development scores retained the original, then the earliest edit.</li><li>Both arms used the same development questions and the same test answers within a subdomain. All selection used development scores. The edited-only comparison used the same ranking after excluding the original.</li><li>Operator misuse had zero original training errors. Its original two arms were therefore unguided. The feedback-bearing follow-up exchanged its training and development groups and kept the original test groups. The main tables use this follow-up. Its selection-set size differs from the primary run.</li><li>All 13 categories are descriptive slices. Several have very few training errors or test questions. Python categories describe the buggy member of a benchmark pair and would need an independent assignment method for deployment. A stronger result requires fresh questions and repeated splits.</li></ol>')
    zero=[r for r in read(BASE/'v1/summary.json')['rows'] if r['subdomain']=='operator misuse']
    parts.append('<p>Operator misuse, original zero-feedback control: '+', '.join(f"{r['arm']} arm {r['test']:.1%}" for r in zero)+'. Identical requests can share cached outputs.</p>')
    parts.append('<h2>Saved results</h2><p><a href="../experiments/subdomain_evolution/results/comparison.csv">All comparison rows (CSV)</a> · <a href="../experiments/subdomain_evolution/results/v1/manifest.json">Splits and feedback IDs</a> · <a href="../experiments/subdomain_evolution/results/best_edited/freeze.json">Selected edit texts</a> · <a href="../experiments/subdomain_evolution/results/operator_followup/manifest.json">Operator follow-up design</a></p>')
    cost=sum(read(BASE/d/'summary.json')['cost'] for d in ('v1','operator_followup','best_edited'))
    parts.append(f'<p>Estimated incremental token cost: ${cost:.2f}. Exact requests and raw responses are saved in each run’s SQLite cache.</p>')
    REPORT.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+title+'</title><style>body{max-width:1050px;margin:35px auto;padding:0 16px;font:16px/1.55 system-ui;color:#203448}img{max-width:100%}table{border-collapse:collapse}td,th{padding:.4em;border-bottom:1px solid #ddd;text-align:right}td:first-child,th:first-child{text-align:left}a{color:#165980}.scroll{overflow-x:auto}h2{margin-top:2em}</style>'+''.join(parts)+'</html>')
    print(table([''],agg),cost)
if __name__=='__main__':main()
