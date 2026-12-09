"""Build the paired small-pilot report from frozen local results."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import random
import sqlite3
import plots

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE/'results'
def read(path):
    return json.loads(path.read_text())

def balanced(rows):
    return sum(sum(r['correct'] for r in rows if r['gold']==g)/sum(r['gold']==g for r in rows) for g in (0,1))/2

def compare(base,other):
    def key(r):return r.get('item',r.get('key'))
    assert [(key(r),r['gold']) for r in base]==[(key(r),r['gold']) for r in other]
    fixed=sum(b['correct'] and not a['correct'] for a,b in zip(base,other))
    lost=sum(a['correct'] and not b['correct'] for a,b in zip(base,other))
    return f'{balanced(base):.1%}',f'{balanced(other):.1%}',f'{(balanced(other)-balanced(base))*100:+.1f}',fixed,lost

def paired_interval(a,b):
    # Each function has one buggy and two correct programs, so function-level
    # balanced-accuracy deltas average to the exact pooled delta.
    gs=defaultdict(lambda: [[],[]])
    for x,y in zip(a,b):
        gs[x['component']][0].append(x)
        gs[x['component']][1].append(y)
    diffs=[balanced(y)-balanced(x) for x,y in gs.values()]
    rng=random.Random(15112026)
    gains=sorted(sum(rng.choices(diffs,k=len(diffs)))/len(diffs)*100 for _ in range(10000))
    return gains[249], gains[9749]

def table(headers,rows):
    return '<table><thead><tr>'+''.join(f'<th>{escape(str(h))}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{escape(str(v))}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'

def details(label,text):
    return f'<details><summary>{escape(label)}</summary><pre>{escape(text)}</pre></details>'

def figure(src, title, caption):
    return (f'<figure><h3>{escape(title)}</h3><img src="{src}" alt="{escape(title)}">'
            f'<figcaption>{escape(caption)}</figcaption></figure>')

def build():
    body=['<h1>Can an edited rubric improve a 9B judge?</h1><p>Two exploratory comparisons. Balanced accuracy gives correct and buggy/incorrect submissions equal weight. A missing verdict counts as wrong. Each paired comparison grades the same submissions.</p>']
    if (OUT/'python_all_edits'/'summary.json').exists():
        body.append('<p><a href="#all-edits">View the held-out results for all 12 Python rubric edits</a></p>')
    auto=OUT/'auto'
    body.append('<h2>AutoCalibrate on our benchmarks</h2><p>GPT-OSS-120B drafted four rubrics per benchmark from four or eight labeled examples, two draws per size. Qwen3.5-9B selected the best draft on 16 source-distinct responses. The optimizer then refined it using up to one or four misjudged selection examples when available. Highest selection balanced accuracy wins, with the earlier draft winning ties. Generation temperature was 1 and judgment temperature was 0. The empty comparator uses the same judging wrapper as calibration. The published comparator uses the original paper wrapper.</p>')
    rows=[]; extra=[]; groups=[]
    for bench,title in [('bff','BFF Finance'),('rewardbench_reasoning','RewardBench math/Python')]:
        p=auto/bench
        data=read(p/'heldout.json')
        groups.append((f"{title}\n{len(data['empty']['rows'])} answers", [balanced(data[k]['rows']) for k in ('empty','published','calibrated')]))
        for base in ('empty','published'):
            rows.append((title,base,len(data[base]['rows']),*compare(data[base]['rows'],data['calibrated']['rows'])))
        winner=read(p/'frozen.json')
        extra.append(details(title+' selected '+winner['stage'],winner['rubric']))
    src=plots.accuracy(groups,[('Empty rubric',plots.EMPTY),('Published',plots.PUBLISHED),('AutoCalibrate',plots.CALIBRATED)],'autocalibrate-pilot-accuracy')
    body.append(figure(src,'AutoCalibrate tied the published prompt on both benchmarks','Each benchmark gained one correct judgment over the empty rubric.'))
    body.append(table(['Benchmark','Comparator','Answers','Baseline','Calibrated','Δ pp','Fixed','Lost'],rows))
    body+=extra
    body.append('<p>On BFF the winning draft outscored both refinements on selection. On RewardBench all four drafts achieved 16/16 at selection, leaving no disagreements for refinement. The held-out comparisons are descriptive given the small sample sizes.</p>')
    body.append('<p>This transfers the draft–filter–refine procedure to binary correctness labels. The original used GPT-4-32K, task-specific parameter grids and correlation with expert ratings. We reduced the search budget, used two models and reused a previously studied test partition with source separation inside this pilot. An exact replication of the published effect would require its original tasks and metric. <a href="https://aclanthology.org/2024.lrec-main.237/">AutoCalibrate paper and configurations</a>.</p>')
    py=OUT/'python_clean'
    body.append('<h2>Evolution from a verified branch-tracing error</h2><p>Could one past mistake help us write better instructions for the 9B Python judge? We kept the judge itself fixed and changed only its written instructions, which we call its <b>rubric</b>.</p><ol><li><b>Start with a mistake we can verify.</b> The judge said that <code>choose_num(14, 14)</code> would return −1 because the two inputs are equal. But the code first checks whether the upper number is even. Since 14 is even, the function returns 14 and stops. It never reaches the equality check.</li><li><b>Ask a larger model to rewrite the instructions.</b> We gave the 120B model the published rubric and the corrected example. It proposed four versions. After we scored them, it used the best eligible rubric so far as the starting point for the next round. We did this for three rounds, producing 12 proposed edits from the same example.</li><li><b>Choose a rubric by watching the 9B judge use it.</b> With each eligible rubric, the judge graded the same 20 programs: one correct and one buggy solution for each of 10 practice problems. We compared its verdicts with the known answers and kept the highest-scoring rubric. The original could still win, and a tie went to the shorter rubric.</li><li><b>Try the winner on new problems.</b> We froze the winning rubric and compared it with the original. The same 9B judge graded the same 120 programs under each rubric. These covered 40 new problems, each with two different correct solutions and one buggy solution. For each problem, the allowed input was a sequence of up to four integers from −2 to 2. That gives just 781 possible inputs, so we could run every program on every allowed input and check its behavior against the expected answer.</li></ol>')
    orig=read(py/'original.json'); new=read(py/'evolved.json')
    rows=[]
    groups=[]; gains=[]
    for name,keep in [('All',lambda r:True),('Branch-sensitive',lambda r:r['branch']),('Other',lambda r:not r['branch'])]:
        a=[r for r in orig if keep(r)]; b=[r for r in new if keep(r)]
        low,high=paired_interval(a,b)
        n=len({r['component'] for r in a})
        label=f'{name}\n{n} functions'
        groups.append((label,[balanced(a),balanced(b)]))
        gains.append((name,(balanced(b)-balanced(a))*100,(low,high)))
        rows.append((name,n,*compare(a,b),f'{low:+.1f} to {high:+.1f}'))
    src=plots.accuracy(groups,[('Published',plots.PUBLISHED),('Evolved Python rubric',plots.EVOLVED)],'python-pilot-accuracy')
    body.append(figure(src,'The evolved Python rubric improved held-out accuracy','Each function contributed two correct implementations and one buggy implementation.'))
    body.append(figure(plots.gains(gains),'Branch-sensitive functions showed the largest gain','Dots show paired changes. Whiskers show 95% bootstrap intervals from resampling whole functions.'))
    body.append(table(['Test functions','Count','Original','Selected','Δ pp','Fixed','Lost','95% bootstrap Δ pp'],rows))
    more=[]
    for label,data in [('Original',orig),('Selected',new)]:
        more.append((label,*[f"{sum(r['correct'] for r in data if r['gold']==g)}/{sum(r['gold']==g for r in data)}" for g in (1,0)],sum(not r['valid'] for r in data)))
    body.append(table(['Rubric','Accepted correct','Rejected buggy','Invalid'],more))
    archive=read(py/'candidates.json'); winner=read(py/'frozen.json')
    body.append(figure(plots.evolution_branches(archive,winner),'Development accuracy of every evolution branch','Each edit was scored on the same 20 programs from 10 functions. The right column averages the four sibling scores. Edit 3 became the round-2 parent. Edit 5 became the round-3 parent and remained the final winner under the shorter-rubric tie-break and original proposal order. The initial comparison tested the published rubric and the final winner.'))
    retrospective=OUT/'python_all_edits'/'summary.json'
    if retrospective.exists():
        scores=read(retrospective)['scores']
        body.append('<h3 id="all-edits">Held-out performance across evolution rounds</h3>')
        body.append(figure(plots.all_edit_trajectory(scores),'All 12 edits on the same 120 held-out programs','The left panel pairs each rubric’s development and test scores. The right panel averages the four proposals in each round. Edit 6 repeats edit 3 verbatim, and edit 9 repeats edit 5. Each proposal counts once in its round mean. Development selection was frozen before this retrospective comparison.'))
        round_rows=[]
        for r, selected in enumerate([0,3,5,5]):
            batch=[v for v in scores if v['round']==r]
            avg=lambda field: sum(v[field] for v in batch)/len(batch)
            round_rows.append((r,f"{avg('development'):.2%}",f"{avg('test'):.2%}",'Original' if not r else f'Edit {selected}',f"{scores[selected]['test']:.2%}"))
        body.append(table(['Round','Mean development','Mean held out','Development-selected incumbent','Incumbent held out'],round_rows))
        body.append(table(['Edit','Development','Held out','Branch-sensitive','Other','Invalid'],[
            ('Original' if not r['edit'] else r['edit'],*[f"{r[k]:.2%}" for k in ('development','test','branch','other')],r['invalid']) for r in scores]))
        comparison_dir=retrospective.parent
        early=read(comparison_dir/'edit_03.json'); late=read(comparison_dir/'edit_05.json')
        _,_,delta,fixed,lost=compare(early,late)
        low,high=paired_interval(early,late)
        body.append(f'<p>Relative to stopping after round 1 (edit 3), the final winner (edit 5) corrected {fixed} verdicts and lost {lost}. Change in balanced accuracy: {delta} pp (95% paired bootstrap interval {low:+.1f} to {high:+.1f} pp, resampling functions). One split and one search trajectory.</p>')
    body.append(f"<p>Selection balanced accuracy went from {archive[0]['score']:.1%} to {winner['score']:.1%}. {len(archive)-1} of 12 proposed edits passed the fixture-copy filter and were scored. The selected rubric was {'the original' if winner['criteria']==archive[0]['criteria'] else 'an evolved candidate'}. The advancement rule requires ≥2 pp overall, improved correct-program acceptance and preserved or improved bug detection. This one synthetic suite measures transfer across specifications in a common bounded ledger domain. New splits and natural programs would be needed to claim reliable Python-wide improvement.</p>")
    body.append('<p><b>The Python pilot met its screening rule.</b> The selected checklist mentions edge cases, boundaries and empty inputs. It contains no explicit branch-tracing instruction. A matched search with the same initial rubric, candidate budget and development panel, omitting the verified incident, would test how much the incident contributed beyond generic checklist search.</p>')
    body.append(details('Selected Python instructions',winner['criteria']))
    body.append('<h2>Protocol correction and cost</h2><p>An initial Python run screened for copied function names and numeric literals. Inspection of a development candidate revealed copied interval-specific instructions and a prewritten verdict. Before inspecting held-out scores, we tightened the output contract to require a short JSON checklist and filter seed-specific terms. The primary Python table uses only this corrected run. The first run remains available as a diagnostic and its costs are included below.</p>')
    for mode in ('auto','python','python_clean','python_all_edits'):
        if not (OUT/mode/'summary.json').exists():
            continue
        with sqlite3.connect(str(OUT/mode/'cache.sqlite')) as db:
            n,total,cost=db.execute('select sum(charged),count(*),sum(charged*cost) from calls').fetchone()
        body.append(f'<p>{mode}: {n} new calls, {total-n} exact cache hits imported, estimated charge ${cost:.3f}. <a href="../experiments/python_calibration_pilots/results/{mode}/summary.json">Saved result</a>.</p>')
    html='<meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Two small judge calibration experiments</title><style>body{max-width:950px;margin:48px auto;padding:0 18px;color:#203348;font:16px/1.55 system-ui}h2{color:#753b21;margin-top:32px}table{border-collapse:collapse;width:100%;margin:16px 0}td,th{border-bottom:1px solid #ccd4db;padding:6px;text-align:left}th{background:#e7eff7}pre{white-space:pre-wrap}summary{cursor:pointer}a{color:#1f5587}figure{margin:22px 0;padding:16px;border:1px solid #d6dfe6;border-radius:8px}figure h3{margin:0 0 8px}figure img{display:block;width:100%;max-width:850px;height:auto}figcaption{font-size:.93em;color:#485b70}</style>'
    (ROOT/'reports/python-and-autocalibrate-pilots.html').write_text(html+''.join(body))
if __name__=='__main__':
    build()
