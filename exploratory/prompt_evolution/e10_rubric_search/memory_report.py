"""E11 main effects, ablations, rank retention, locality and freeze audit."""
from collections import defaultdict, Counter
from datetime import datetime,timezone
from html import escape
from itertools import combinations
from pathlib import Path
import sqlite3,zlib,json
import numpy as np
from report import BENCH,table,rho,main as primary_report
from run import load,save,OUT,HERE

D=OUT/'memory'
LABEL={'neutral':'Original','auto':'AutoCalibrate-style (E10)','shuffle_rewrite':'Shuffled · rewrite','semantic_rewrite':'Cluster · rewrite','shuffle_append':'Shuffled · append','semantic_append':'Cluster · append','score_only':'Validation only','protected':'Protected lessons'}
COMPS=[('protected','score_only'),('semantic_append','semantic_rewrite'),('semantic_append','shuffle_append'),('semantic_rewrite','shuffle_rewrite'),('protected','neutral'),('protected','auto')]
def pooled_ci(vectors,seed=816):
    rng=np.random.default_rng(seed);total=sum(len(v) for v in vectors)
    boot=sum(v[rng.integers(len(v),size=(5000,len(v)))].sum(axis=1) for v in vectors)/total
    return dict(delta=float(sum(v.sum() for v in vectors)/total),ci=np.quantile(boot,[.025,.975]).tolist(),folds=[float(v.mean()) for v in vectors])
def fmt(v):return f'{v:+.3f}'
def diff(d):return f"{fmt(d['delta'])} [{fmt(d['ci'][0])}, {fmt(d['ci'][1])}]"
def report():
    primary_report();state=load(D/'completion.json');end=load(D/'final_ledger.json') if (D/'final_ledger.json').exists() else dict(calls=state['calls'],spent=state['all_spent'],finished=state['finished'])
    if (D/'replay/completion.json').exists():end=load(D/'replay/completion.json')
    m=load(OUT/'manifest.json');by=defaultdict(lambda:defaultdict(list));ret=defaultdict(Counter);local=defaultdict(Counter);guard=defaultdict(Counter);structure=defaultdict(Counter);folds=[];lesson_rows=[];examples='';graphs=defaultdict(lambda:defaultdict(lambda:defaultdict(list)));invalid=defaultdict(Counter);parser=[]
    for slug in state['admitted']:
        n=slug.split('-')[0];p=D/slug;f=load(p/'freeze.json');dis=load(p/'discovery.json');t=load(p/'test.json');fold=int(slug[-1])+1
        docs=f['test_ids'];rows=sum((m['data'][n][k] for k in docs),[]);gold=np.array([x['gold'] for x in rows]).reshape(-1,4)
        base=load(OUT/slug/'test.json');autorecipe=load(OUT/slug/'freeze.json')['selected']['auto'];auto=base[autorecipe]['pred']
        def rank(pred):return rho(gold,np.array(pred).reshape(-1,4))
        by[n]['neutral'].append(rank(t['']['pred']));by[n]['auto'].append(rank(auto))
        assert np.array_equal(base['neutral']['pred'],t['']['pred'])
        ij=list(combinations(range(4),2))
        def pairs(vals):
            a=np.array(vals).reshape(-1,4)
            return np.asarray([(a[:,i]-a[:,j])*(gold[:,i]-gold[:,j])>0 for i,j in ij]).T
        eligible=np.asarray([gold[:,i]!=gold[:,j] for i,j in ij]).T
        for arm,path in f['paths'].items():
            key=(n,arm);by[n][arm].append(rank(t[path[-1]]['pred']))
            traj=[pairs(t[r]['pred']) for r in path];start=traj[0];endvals=traj[-1]
            ever=np.any(traj[1:],axis=0)&~start&eligible if len(traj)>1 else np.zeros_like(start)
            first=traj[1]&~start&eligible if len(traj)>1 else np.zeros_like(start)
            # A round-1 fix can be called forgotten only when a later exposure occurred.
            ret[key].update(dict(ever=int(ever.sum()),everlost=int((ever&~endvals).sum()),broken=int((start&~endvals).sum()),initialright=int(start.sum()),finalfix=int((~start&endvals).sum())))
            if len(traj)>2:ret[key].update(dict(first=int(first.sum()),firstlost=int((first&~endvals).sum())))
            for j,r in enumerate(path):
                graphs[n][arm][j].extend(rank(t[r]['pred']).tolist())
                if j>=2:
                    prior=[s.lstrip('- ').strip() for s in path[j-1].splitlines() if s.strip()]
                    structure[key].update(dict(lines=len(prior),survived=sum(s in r for s in prior)))
            invalid[key].update(dict(outputs=len(rows),invalid=len(t[path[-1]]['invalid'])))
        for r in f['rounds']:
            g=r['guards']['protected']
            guard[n].update(dict(rounds=1,with_witness=bool(g['protected_before']),vetoed=len(g['allowed'])<3,changed_choice=g['choice']!=g['unconstrained']))
            s=r['semantic'];rg=r['shuffle'];inc=dis['incidents']
            ids=lambda group:', '.join(inc[j]['doc'] for j in group['shown'])
            lesson_rows.append([BENCH[n],fold,r['round'],s['size'],ids(s),inc[s['witness']]['doc'],r['notes'][0] or 'SKIP',r['notes'][1] or 'SKIP',g['unconstrained']+' → '+g['choice']])
            rendered=''
            for grp,desc in [(s,'Semantic'),(rg,'Shuffled control')]:
                for j in grp['shown']:
                    x=inc[j];doc=m['data'][n][x['doc']];rendered+=f"<h4>{desc} · {escape(x['doc'])}</h4>"
                    for idx in (x['i'],x['j']):
                        rendered+=f"<p>Human {doc[idx]['gold']:.2f}, judge {x['baseline'][idx]:.1f} · {escape(doc[idx]['summary'])}</p>"
                    rendered+=f"<p><i>Model diagnosis:</i> {escape(x['diagnosis'])}</p>"
            examples+=f"<details><summary>{BENCH[n]} · fold {fold}, round {r['round']}</summary>{rendered}</details>"
        if (p/'locality.json').exists():
            for x in load(p/'locality.json'):
                j=x.get('exposure_round')
                if j is None:continue
                for arm,path in x['correct'].items():
                    k=local[(n,arm)]
                    k.update(dict(exposed=1,new=bool(path[j] and not path[j-1]),kept=bool(path[j] and not path[j-1] and path[-1])))
        folds.append([BENCH[n],fold,len(dis['incidents']),len(f['rounds']),len(docs),round(dis['cluster']['silhouette'],3) if dis['cluster']['silhouette'] is not None else None]+[round(by[n][a][-1].mean(),3) for a in ('neutral','auto','score_only','protected')])
    summary={n:{a:float(np.concatenate(v).mean()) for a,v in arms.items()} for n,arms in by.items()}
    effects={n:{a+' minus '+b:pooled_ci([x-y for x,y in zip(arms[a],arms[b])]) for a,b in COMPS} for n,arms in by.items()}
    def flat(xs):return {'/'.join(k):dict(v) for k,v in xs.items()}
    out=dict(means=summary,effects=effects,retention=flat(ret),locality=flat(local),text_retention=flat(structure),invalid=flat(invalid),guard={k:dict(v) for k,v in guard.items()},folds=folds,total=end)
    save(D/'analysis.json',out)
    style='''body{font:16px/1.55 system-ui;max-width:1060px;margin:35px auto;padding:0 18px;color:#21363d}h1{font:600 36px/1.12 Georgia,serif}h2{margin:1.7em 0 .4em}a{color:#15576d}.box{background:#e8f2ee;border-left:5px solid #39796c;padding:12px 16px}.scroll{overflow:auto}th,td{padding:5px 9px;text-align:left;border-bottom:1px solid #cbd6d7}th{background:#eff3f2}table{border-collapse:collapse;font-size:14px}summary{font-weight:650;cursor:pointer;margin:10px 0}svg{width:100%;max-width:650px;height:auto}.small{font-size:13px}'''
    h=f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E11 · What does a judge retain?</title><style>{style}</style><main><a href="evolution-taxonomy.html">Evolution map</a><h1>What does a judge retain across rubric updates?</h1>'
    p=effects.get('newsroom',{}).get('protected minus score_only')
    if p:
        interpretation='The interval included zero.' if p['ci'][0]<=0<=p['ci'][1] else 'The interval favored protection.' if p['ci'][0]>0 else 'The interval favored validation-only selection.'
        h+=f'<p class="box"><b>Primary NewsRoom comparison.</b> Protecting earlier witness rankings changed held-out agreement by {diff(p)} versus validation-only selection. {interpretation} The guard changed the selected update in {guard["newsroom"]["changed_choice"]} of {guard["newsroom"]["rounds"]} rounds.</p>'
    # This fold illustrates a failure identified after examining test outcomes.
    demo = D / 'newsroom-1'
    if (demo / 'test.json').exists():
        path = load(demo / 'freeze.json')['paths']['semantic_rewrite']
        test = load(demo / 'test.json')
        demo_rows = []
        for generation, rubric in enumerate(path):
            scores = test[rubric]['pred']
            demo_rows.append([generation, rubric or 'Original relevance instructions', f"{scores.count(1)} / {len(scores)}", len(set(scores))])
        h += '<h2>How one rewrite lost the task</h2><p>In NewsRoom fold 2, an instruction about resolving a conflict became a requirement to describe psychological motivations. By the final round every summary received the lowest score, so the judge could no longer rank any article’s four summaries. The ordinary validation policy already caught the round-2 collapse. On validation the parent scored 0.482 and the rewrite scored 0.056, so the policy kept the parent. This example was chosen after examining results.</p>'
        h += table(['Round','Exact learned text added to the judge','Scores of 1','Distinct scores used'],demo_rows)
    h+='<h2>Three design choices</h2><ol><li><b>Find a recurring error.</b> For each discovery article, identify the largest human-rating gap that the original judge tied or reversed. Embed a short model-generated diagnosis, group the diagnoses, and choose two representative incidents from different articles. A shuffled control preserves group sizes.</li><li><b>Add one lesson at a time.</b> Both update modes receive exactly the same new lesson. Append preserves earlier text; rewrite may condense or remove it. Later rounds do not show the raw earlier examples again.</li><li><b>Protect earlier behavior.</b> A validation-only policy chooses among keeping, appending or rewriting. A matched policy vetoes candidates that lose a previously fixed, never-shown training witness. Final and intermediate rubrics are frozen before grading test articles.</li></ol>'
    h+=table(['Held-out mean within-article Spearman']+[BENCH[n] for n in by],[[lab]+[f'{summary[n][a]:.3f}' for n in by] for a,lab in LABEL.items()])
    h+=table(['Paired comparison · difference [95% interval]']+[BENCH[n] for n in by],[[LABEL[a]+' minus '+LABEL[b]]+[diff(effects[n][a+' minus '+b]) for n in by] for a,b in COMPS])
    colors={'semantic_append':'#166a70','semantic_rewrite':'#be5b22','score_only':'#4b5267','protected':'#843e8b'}
    h+='<h2>Held-out performance across updates</h2><p>Points pool available articles at each round. Folds with fewer eligible clusters end early. Curves can coincide.</p>'
    for n,arms in graphs.items():
        h+=f'<h3>{BENCH[n]}</h3>'
        rng=[np.mean(vals) for a in colors for vals in arms[a].values()]
        lo=min(rng)-.02;hi=max(rng)+.02
        def y(v):return 120-(v-lo)*100/(hi-lo)
        h+='<svg viewBox="0 0 520 155" role="img" aria-label="Held-out correlation over exposure rounds">'
        for a,color in colors.items():
            coords=[(54+125*i,y(np.mean(v))) for i,v in sorted(arms[a].items())]
            xy=' '.join(f'{x},{v:.1f}' for x,v in coords)
            h+=f'<polyline points="{xy}" fill="none" stroke="{color}" stroke-width="3"/>'
            h+=''.join(f'<circle cx="{x}" cy="{v:.1f}" r="3" fill="{color}"/>' for x,v in coords)
        h+=f'<text x="0" y="25">{hi:.2f}</text><text x="0" y="123">{lo:.2f}</text>'
        h+=''.join(f'<text x="{35+125*i}" y="148">{v}</text>' for i,v in enumerate(['Start','Round 1','Round 2','Round 3']))+'</svg><p>'+ ' · '.join(f'<b style="color:{c}">{LABEL[a]}</b>' for a,c in colors.items())+'</p>'
    h+='<h2>Did early fixes survive?</h2><p>Pairs are two summaries of the same unseen article with different human scores. A correct ordering must be strict. “Lost” counts a pair fixed in round 1 that is tied or reversed by the final rubric. Initial fixes need another round to be eligible.</p>'
    h+=table(['Benchmark','Update','Round-1 fixes','Lost by end','Ever fixed / lost by end','Originally correct → broken','Prior lines carried exactly'],[[BENCH[n],LABEL[a],v['first'],v['firstlost'],f"{v['ever']} / {v['everlost']}",f"{v['broken']} / {v['initialright']}",f"{structure[n,a]['survived']} / {structure[n,a]['lines']}"] for (n,a),v in ret.items()])
    h+='<details><summary>Did the taught type of error improve?</summary><p>Each test article contributes at most one original mistake. Retrospective diagnoses use human ratings to match the incident to the nearest frozen training centroid. Counts describe an estimated family, not an independently validated cause.</p>'+table(['Benchmark','Policy','Assigned to exposed family','Newly fixed on exposure','Still fixed at end'],[[BENCH[n],LABEL[a],v['exposed'],v['new'],v['kept']] for (n,a),v in local.items() if a in colors])+'</details>'
    h+='<details><summary>Splits, eligible groups and cluster separation</summary>'+table(['Benchmark','Fold','Discovery errors','Rounds','Test articles','Silhouette','Original','Auto','Score only','Protected'],folds)+'</details>'
    h+='<details><summary>All lessons and what the guard changed</summary>'+table(['Benchmark','Fold','Round','Cluster size','Shown articles','Unshown witness','Semantic lesson','Shuffled lesson','Score choice → protected choice'],lesson_rows)+'</details>'
    h+='<details><summary>Actual coaching examples by round</summary>'+examples+'</details>'
    h += '<h2>Next experiment · choose examples by what an edit fixes</h2><p><b>Question.</b> Do errors that respond to the same small rubric change teach a more reusable lesson than errors with similar descriptions?</p><ul><li>On training articles, score the original rubric and a fixed set of short edits. Give each ranking error a profile of which edits fix it, leave it unchanged, or reverse it. Use separate articles to estimate whether that pattern repeats.</li><li>Compare three ways of choosing the next two teaching examples: shared response to an edit, similar diagnosis embeddings, and shuffled groups. Hold the parent rubric, example count, judge, update format and proposal budget fixed.</li><li>For each proposed lesson, keep a small panel of unseen development pairs: an old correction, a new error and an originally correct ranking at risk. Count new fixes, forgotten fixes and newly broken rankings. Save the ordinary validation-only choice as the control.</li><li>Freeze all choices before opening fresh test articles. The primary endpoint is held-out agreement with human rankings; report retention separately. Reusing these pilot articles would only support exploratory analysis.</li></ul>'
    h+='<p><b>Novelty scope.</b> <a href="../experiments/e10_rubric_search/NOVELTY.md">Closest prior work and contribution</a>. Error-guided search and incremental memory both have precedents. The tested combination is an incident-level curriculum with behavior-based retention checks and held-out forgetting measurements. A single witness per group can be noisy, and semantic diagnoses are hypotheses. <a href="https://aclanthology.org/2023.emnlp-main.494/">ProTeGi</a> · <a href="https://openreview.net/pdf?id=eC4ygDs02R">ACE</a></p>'
    h+='<p>The primary interval resamples whole articles within fold, with fitted policies fixed. Other comparisons are exploratory. The E10 AutoCalibrate comparator uses the same judge, template and test articles but a different discovery pool and optimizer budget. Previously examined SummEval articles and differing prompt lengths limit generalization.</p>'
    db=sqlite3.connect(OUT/'cache.sqlite')
    totals=db.execute('select count(*),sum(cost) from calls where charged=1').fetchone()
    assert abs(totals[1]-end['spent'])<1e-5 and totals[1]<20
    assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0
    ledger=defaultdict(lambda:dict(calls=0,input_tokens=0,output_tokens=0,cost=0))
    for cost,blob in db.execute('select cost,payload from calls where charged=1'):
        rec=json.loads(zlib.decompress(blob));v=ledger[rec['meta']['phase']];v['calls']+=1;v['cost']+=cost
        v['input_tokens']+=rec['response']['n_in'];v['output_tokens']+=rec['response']['n_out']
    save(OUT/'ledger.json',ledger)
    minutes=(end['finished']-datetime(2026,11,16,6,30,tzinfo=timezone.utc).timestamp())/60
    h+=f'<p><b>Combined E10 + E11 ledger</b> · ${end["spent"]:.2f} of $20 · {totals[0]:,} new calls · {minutes:.0f} minutes to final scoring. <a href="e10-rubric-search.html">E10 calibration controls</a> · <a href="../experiments/e10_rubric_search/E11_PROTOCOL.md">Frozen E11 protocol</a> · <a href="../experiments/e10_rubric_search/DECISIONS.md">Decision log</a> · <a href="../experiments/e10_rubric_search/results/memory/analysis.json">Full results</a> · <a href="../experiments/e10_rubric_search/results/ledger.json">Call ledger</a></p></main></html>'
    (HERE.parents[1]/'reports/e11-lesson-retention.html').write_text(h)
if __name__=='__main__':report()
