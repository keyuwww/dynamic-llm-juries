"""Build E8 report from frozen E8 predictions. Run after shared_picker.py."""
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path
import random
import sqlite3

here = Path(__file__).resolve().parent
out = here/'results/shared_picker'
read = lambda name: json.loads((out/name).read_text())
m = read('manifest.json')
freeze = read('freeze.json')
e7 = json.loads((here/'results/v1/manifest.json').read_text())
groups = {k:n for n,parts in e7['split'].items() for keys in parts.values() for k in keys}
groups.update({r['key']:r['name'] for r in m['external']})
rows = {name:read(name+'.json') for name in ('rewardbench','judgebench')}
names = list(rows['judgebench'])
title = dict(original='Original',picked='Hand-picked',random101='Random 101',random202='Random 202',random303='Random 303')
def table(headers, body):
    return '<table><tr>'+''.join('<th>'+escape(s)+'</th>' for s in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(s))+'</td>' for s in row)+'</tr>' for row in body)+'</table>'

def score(data):
    return f"{sum(x['correct'] for x in data)}/{len(data)} ({100*sum(x['correct'] for x in data)/len(data):.1f}%)"

def flips(a,b):
    assert [x['key'] for x in a]==[x['key'] for x in b]
    d=[y['correct']-x['correct'] for x,y in zip(a,b)]
    return (d.count(1),d.count(-1))

def ci(a,b):
    by=defaultdict(list)
    for x,y in zip(a,b):
        by[x['key'].rsplit('/',1)[0]].append(y['correct']-x['correct'])
    assert all(len(pair)==2 for pair in by.values())
    v=[sum(pair)*50 for pair in by.values()]
    rng=random.Random(81)
    draws=sorted(sum(rng.choices(v,k=len(v)))/len(v) for _ in range(5000))
    return f'{sum(v)/len(v):+.1f} pp [{draws[125]:+.1f}, {draws[4874]:+.1f}]'

html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>E8 · Picking feedback for a shared judge</title><style>body{font:16px/1.55 system-ui;color:#243549;max-width:960px;margin:38px auto;padding:0 20px}h1,h2{line-height:1.2;color:#182f42}table{border-collapse:collapse;display:block;overflow:auto}th,td{padding:6px 12px;border-bottom:1px solid #d3dce0;text-align:left}th,summary{font-weight:650}summary{cursor:pointer}details{margin:10px 0}pre{white-space:pre-wrap}a{color:#17538d}.bar{display:inline-block;vertical-align:middle;height:14px}.chart{display:grid;grid-template-columns:110px minmax(100px,400px) 60px;align-items:center;gap:5px}</style><main><a href="index.html#E8">Experiment index</a><h1>E8 · Can representative mistakes improve a shared math judge?</h1>"""
ext=rows['judgebench']
def chosen(n):
    return n if n=='original' or freeze[n]['selected'] else 'original'
html+=f"<p><strong>On the separate JudgeBench test, the selected hand-picked condition scored {score(ext[chosen('picked')])}. The original scored {score(ext['original'])}.</strong></p>"
html+="""<h2>How we tested it</h2><ol><li>Audit original 9B judge disagreements on RewardBench training questions. Retain 17 cases with an identifiable error across seven named math subjects.</li><li>Pick one case from a most frequent failure type in each subject, breaking ties by qualitative judgment. Three seeded controls sample one case uniformly from the same verified pool per subject. All arms receive the same kind of brief explanation and answer label. Three subjects have only one eligible example. The three random packets share five, four and five of their seven examples with the hand-picked packet.</li><li>GPT-OSS 120B proposes one shared checklist per packet at temperature 1 with the same seed. Qwen3.5-9B applies the rubric at temperature 0. Keep the rewrite only when it beats the published prompt on 28 validation question pairs.</li><li>Evaluate the frozen choices on 135 previously studied RewardBench question pairs and 67 separate JudgeBench math pairs. Judge each answer individually and count malformed verdicts as wrong. Each question contributes one positive and one negative answer, so accuracy equals balanced accuracy.</li></ol>"""
html+='<h2>Performance after validation selection</h2>'
import csv
orig={x['item']:int(x['original']) for x in csv.DictReader((here.parent/'judge_evolution_published/results/train_fit_rewardbench_v2/category_breakdown/heldout_items.csv').open())}
devbase=[dict(correct=orig[k]) for k in m['dev']]
html+=table(['Feedback','Validation (rewrite)','Kept','RewardBench','JudgeBench'],[(title[n],score(freeze[n]['dev'] if n!='original' else devbase),'Original' if chosen(n)=='original' else 'Rewrite',score(rows['rewardbench'][chosen(n)]),score(ext[chosen(n)])) for n in names])
html+='<h2>Did hand-picking beat random selection?</h2>'
comparisons=[]
for bench,r in rows.items():
    picked=r[chosen('picked')]
    controls=[r[chosen(n)] for n in names if n.startswith('random')]
    control_mean=[dict(key=row['key'],correct=sum(v[i]['correct'] for v in controls)/len(controls)) for i,row in enumerate(picked)]
    comparisons.append([bench,score(picked),f"{100*sum(x['correct'] for x in control_mean)/len(picked):.1f}%",ci(control_mean,picked)])
html+=table(['Set','Hand-picked','Mean of 3 random selections','Hand-picked minus mean [95% interval]'],comparisons)
html+='<p>The interval measures question-sampling uncertainty conditional on these three packets. It does not measure variability across optimizer runs or training splits.</p>'
html+='<h2>What each rewrite did on JudgeBench</h2><div class="chart">'
for n in names:
    v=100*sum(x['correct'] for x in ext[n])/len(ext[n])
    color='#854486' if n=='picked' else '#506479' if n=='original' else '#cd741f'
    html+=f'<span>{title[n]}</span><span><i class="bar" style="width:{v}%;background:{color}"></i></span><b>{v:.1f}%</b>'
html+='</div><p>Bars start at zero. These scores apply each rewrite even if validation retained the original. Intervals below resample whole question pairs (5,000 draws).</p>'
html+=table(['Rewrite','Fixes','Regressions','Unparsed','Change from original [95% interval]'],[(title[n],*flips(ext['original'],ext[n]),sum(x.get('valid') is False for x in ext[n]),ci(ext['original'],ext[n])) for n in names[1:]])
html+='<details><summary>Where did the hand-picked rewrite help or hurt?</summary>'
details=[]
for bench,r in rows.items():
    for g in sorted({groups[x['key']] for x in r['picked']}):
        a,b=([x for x in r[n] if groups[x['key']]==g] for n in ('original','picked'))
        details.append([bench,g,score(a),score(b),*flips(a,b)])
html+=table(['Set','Subject','Original','Rewrite','Fixes','Regressions'],details)+'</details>'
html+='<details><summary>Which examples were selected?</summary>'+table(['Subject','Verified pool','Picked example','Feedback'],[(g,sum(groups[k]==g for k in m['verified']),k,m['verified'][k]['note']) for g,k in zip(m['clusters'],m['packets']['picked'])])+'</details>'
for n in names:
    html+=f'<details><summary>{title[n]} · exact rubric</summary><pre>{escape(m["original"] if n=="original" else freeze[n]["prompt"])}</pre></details>'
db=sqlite3.connect(out/'cache.sqlite')
calls,cost=db.execute('select count(*), sum(cost) from calls where charged=1').fetchone()
html+=f'<p><strong>Limits.</strong> One training split, one optimizer seed, three random packets, and an assistant-curated pool. The subject labels are manual categories. Test-question overlap checks use normalized text and component identifiers and do not rule out paraphrases or model pretraining exposure. JudgeBench measures transfer to different math problems. Neither test establishes a ceiling for an ideal picker.</p><p>{calls:,} new cached calls · estimated inference cost ${cost:.2f}. <a href="../experiments/subdomain_evolution/results/shared_picker/freeze.json">Validation and freeze decisions</a> · <a href="../experiments/subdomain_evolution/results/shared_picker/manifest.json">Selection and split manifest</a></p></main></html>'
(here.parents[1]/'reports/shared-picker.html').write_text(html)
