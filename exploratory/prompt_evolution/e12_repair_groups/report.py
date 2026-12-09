"""Regenerate a paired, conversation-level E12–13 report from frozen scores."""
from collections import Counter,defaultdict
from html import escape
from itertools import combinations
from pathlib import Path
import json, sqlite3,zlib
import numpy as np
from scipy.stats import rankdata

HERE=Path(__file__).resolve().parent
D=HERE/'results'
REPORT=HERE.parents[1]/'reports'/'e12-repair-groups.html'
METHODS=('behavior','semantic','random')
NAMES=dict(behavior='Shared repair',semantic='Similar diagnosis',random='Random',original='Original',tc='Topical-Chat',pc='PersonaChat')
def load(p):return json.loads(p.read_text())
def fmt(x):return f'{x:.3f}'
def table(cols,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{escape(str(x))}</th>' for x in cols)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{escape(str(x))}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def rho(y,p):
    a=rankdata(y);b=rankdata(p);a-=a.mean();b-=b.mean();den=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/den) if den else 0
def pairs(y,p):
    return np.array([(p[i]-p[j])*(y[i]-y[j])>0 for i,j in combinations(range(4),2)])
def compare(a,b):
    rng=np.random.default_rng(1203);v=[np.array(x)-np.array(y) for x,y in zip(a,b)]
    draws=sum(x[rng.integers(len(x),size=(5000,len(x)))].sum(1) for x in v)/sum(map(len,v))
    return dict(delta=float(np.concatenate(v).mean()),ci=np.quantile(draws,[.025,.975]).tolist(),folds=[float(x.mean()) for x in v])
def effect(x):return f"{x['delta']:+.3f} [{x['ci'][0]:+.3f}, {x['ci'][1]:+.3f}]"
def summarize(vals):
    return {k:float(np.concatenate(v).mean()) for k,v in vals.items()}
def trajectories(m,root):
    result={};lessons=[];foldrows=[]
    for task,docs in m['data'].items():
        vals=defaultdict(list);counts=defaultdict(Counter);probe=defaultdict(Counter)
        for fold in range(3):
            slug=f'{task}-{fold}';sp=m['plans'][slug];f=load(root/slug/'freeze.json');t=load(root/slug/'test.json')
            paths={method:arm['path'] for method,arm in f['arms'].items()}
            assert set(paths)==set(METHODS)
            for method,path in paths.items():
                arm=f['arms'][method];whole=[[] for _ in path]
                assert arm['selected']==int(np.argmax(arm['dev_rho']))
                for d in sp['test']:
                    y=[x['gold'] for x in docs[d]['replies']]
                    pred=[t[r]['scores'][d] for r in path]
                    b,g1,g2=[pairs(y,x) for x in pred]
                    for ar,x in zip(whole,pred):ar.append(rho(y,x))
                    first=~b & g1
                    counts[method].update(first=int(first.sum()),kept=int((first & g2).sum()),new=int((~b & g2).sum()),broken=int((b & ~g2).sum()))
                vals[method].append(whole[arm['selected']])
                for i in (0,1,2):vals[f'{method}-{i}'].append(whole[i])
                for r,g in enumerate(arm['rounds']):
                    x,y=[f['incidents'][g[k]] for k in ('anchor','partner')]
                    probe[method].update(total=1,both=int(x['unseen_probe'] and y['unseen_probe']),equal=int(x['unseen_probe']==y['unseen_probe']))
                    lessons.append([task,fold+1,method,r+1,g['anchor'],g['partner'],g['note']])
                foldrows.append([task,fold+1,len(sp['train']),len(sp['dev']),len(sp['test']),method,arm['selected'],fmt(np.mean(whole[arm['selected']]))])
        vals['original']=vals['behavior-0']
        result[task]=dict(means=summarize(vals),effects={f'{a}-{b}':compare(vals[a],vals[b]) for a,b in [('behavior','semantic'),('behavior','random'),('behavior','original'),('semantic','original'),('random','original')]},counts=counts,probe=probe,values=vals)
    return result,lessons,foldrows
def scoped(m):
    out={};examples=[]
    for task,docs in m['data'].items():
        vals=defaultdict(list);counts=defaultdict(Counter);eligible=[]
        for fold in range(3):
            slug=f'{task}-{fold}';p=D/'scoped'/slug;f=load(p/'freeze.json');t=load(p/'test.json');ids=m['plans'][slug]['test']
            eligible.append(f['eligible'])
            def scores(r):
                return [rho([v['gold'] for v in docs[d]['replies']],t[r]['scores'][d]) for d in ids]
            vals['parent'].append(scores(f['parent']))
            for cell,c in f['cells'].items():
                vals[cell].append(scores(c['rubric']));vals[cell+'-deploy'].append(scores(c['deploy']))
                for d in ids:
                    y=[v['gold'] for v in docs[d]['replies']]
                    neutral,early,parent,new=[pairs(y,t[r]['scores'][d]) for r in ('',f['first'],f['parent'],c['rubric'])]
                    lost=early & ~parent;prior=~neutral & early & parent
                    counts[cell].update(lost=int(lost.sum()),restored=int((lost&new).sum()),prior=int(prior.sum()),kept=int((prior&new).sum()),new=int((~parent & new).sum()),broken=int((parent & ~new).sum()))
                examples.append([task,fold+1,cell,f['regressions'],f['examples'].get('regression',{}).get('d','—'),c['raw'] or 'Parent retained'])
        out[task]=dict(eligible=eligible,means=summarize(vals),counts=counts,effects={f'{a} vs {b}':compare(vals[a],vals[b]) for a,b in [
            ('regression_local','random_local'),('regression_full','random_full'),('regression_local','regression_full'),('regression_local','parent'),('regression_local-deploy','random_local-deploy')]})
        # Two-by-two interaction uses the same test conversations in all four cells.
        out[task]['interaction']=compare([np.array(x)-np.array(y) for x,y in zip(vals['regression_local'],vals['random_local'])],[np.array(x)-np.array(y) for x,y in zip(vals['regression_full'],vals['random_full'])])
    return out,examples
def plot(r):
    colors={'behavior':'#923b19','semantic':'#8052a1','random':'#16766b'}
    points=[r['means'][f'{k}-{i}'] for k in METHODS for i in (0,1,2)]
    lo=min(points)-.015;hi=max(points)+.015
    def y(v):return 130-(v-lo)*107/(hi-lo)
    s='<svg viewBox="0 0 380 165" role="img" aria-label="Mean test correlation at each generation">'
    for v in (lo,(lo+hi)/2,hi):
        s+=f'<text x="0" y="{y(v)+4:.1f}">{v:.2f}</text><path d="M45 {y(v):.1f}h300" stroke="#d9dfdf"/>'
    for k,c in colors.items():
        p=[(55+140*i,y(r['means'][f'{k}-{i}'])) for i in (0,1,2)]
        coords=' '.join(f'{a},{b:.1f}' for a,b in p)
        s+=f'<polyline points="{coords}" fill="none" stroke="{c}" stroke-width="3"/>'+''.join(f'<circle cx="{x}" cy="{v:.1f}" r="4" fill="{c}"/>' for x,v in p)
    return s+'<text x="37" y="155">Original</text><text x="168" y="155">Lesson 1</text><text x="307" y="155">Lesson 2</text></svg>'
def main():
    m=load(D/'manifest.json');base,lessons,folds=trajectories(m,D)
    root='../experiments/e12_repair_groups/'
    seeds=[base]
    for off in (100,200):
        if (D/f'seed-{off}'/'completion.json').exists():seeds.append(trajectories(m,D/f'seed-{off}')[0])
    extra=load(D/'diagnostic.json')
    e13,examples=scoped(m) if (D/'scoped/completion.json').exists() else ({},[])
    stat={}
    for k in base:
        v={a:[np.mean([s[k]['values'][a][f] for s in seeds],axis=0) for f in range(3)] for a in [*METHODS,'original']}
        stat[k]=dict(means=summarize(v),effects={z:compare(v['behavior'],v[z]) for z in ('semantic','random','original')})
    db=sqlite3.connect(D/'cache.sqlite');ledger=defaultdict(lambda:dict(calls=0,cost=0.))
    for spent,payload in db.execute('select cost,payload from calls where charged=1'):
        rec=json.loads(zlib.decompress(payload));phase=rec['meta']['phase'];ledger[phase]['calls']+=1;ledger[phase]['cost']+=spent
    assert not db.execute("select count(*) from requests where state!='complete'").fetchone()[0]
    cost=sum(v['cost'] for v in ledger.values());calls=sum(v['calls'] for v in ledger.values());assert cost<=5.94 and 13.956404+cost<20
    cleaned=lambda r:{k:{a:b for a,b in v.items() if a!='values'} for k,v in r.items()}
    (D/'analysis.json').write_text(json.dumps(dict(e12=cleaned(base),seed_results=[cleaned(s) for s in seeds],combined=stat,e13=e13,ledger=ledger,cost=cost,calls=calls),indent=2))
    h='''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>E12–13 · How should a judge learn from two mistakes?</title><style>body{margin:36px auto;max-width:1000px;padding:0 20px;font:16px/1.5 system-ui;color:#20343c}h1{font:600 clamp(30px,4.5vw,48px)/1.09 Georgia,serif;max-width:780px}h2{margin:1.6em 0 .3em;font-size:23px}a{color:#185971}.box{background:#e9efec;padding:13px 18px;border-left:4px solid #43736c}.row{display:flex;flex-wrap:wrap;gap:10px}.row section{flex:1;min-width:250px}.scroll{overflow:auto}table{border-collapse:collapse;font-size:14px}th,td{text-align:left;border-bottom:1px solid #d4dede;padding:6px 10px}th{background:#eff3f2}summary{cursor:pointer;font-weight:650;margin:12px 0}svg{width:100%;max-width:400px;font:12px system-ui}.small{font-size:14px}</style><main><a href="evolution-taxonomy.html">Evolution map</a><h1>How should a judge learn from two mistakes?</h1>'''
    h+=f'<p class="box"><b>E12 primary result.</b> Choosing a partner by shared repairs changed held-out agreement versus choosing by diagnosis similarity by {effect(base["tc"]["effects"]["behavior-semantic"])} on Topical-Chat and {effect(base["pc"]["effects"]["behavior-semantic"])} on PersonaChat. Values are changes in Spearman ρ with paired 95% conversation-bootstrap intervals.</p>'
    h+='<p>Every judge is Qwen3.5-9B. Each conversation has four replies rated by humans. We ask how well the judge orders those replies within the same conversation. A judge that gives all replies the same score receives zero correlation for that conversation.</p><h2>E12 · Which second example teaches a useful lesson?</h2><ol><li>Find the original judge’s largest missed human-rating gap in each training conversation. Try four fixed rubric edits to see which repair that ranking.</li><li>Show the same anchor error plus one partner. Pick the partner by shared successful edits, by embedding similarity of error diagnoses, or at random.</li><li>Append one short lesson per round. On separate development conversations choose the original rubric, one lesson or two. Freeze, then judge held-out replies.</li></ol>'
    h+=table(['After validation selection','Original','Shared repair','Similar diagnosis','Random'],[[NAMES[k]]+[fmt(r['means'][a]) for a in ['original',*METHODS]] for k,r in base.items()])
    h+='<h3>What changed before validation selection?</h3><p><b style="color:#923b19">Shared repair</b> · <b style="color:#8052a1">Similar diagnosis</b> · <b style="color:#16766b">Random</b></p><div class="row">'+''.join('<section><b>'+NAMES[k]+'</b>'+plot(r)+'</section>' for k,r in base.items())+'</div>'
    h+=table(['Task','Example picker','Round-1 fixes retained at round 2','New vs original','Originally correct lost'],[[NAMES[k],NAMES[a],f"{c['kept']} / {c['first']}",c['new'],c['broken']] for k,r in base.items() for a,c in r['counts'].items()])
    h+='<h2>E12.1 · Does a shared repair predict another one?</h2><p>Hide each of five fixed probe outcomes in turn. Predict it from three training neighbors. Lower Brier score means better probability estimates. Knowing only how many other probes fixed an error controls for how easy it was to fix.</p>'
    h+=table(['Corpus','Eligible errors','Shared repair','Repair count only','Diagnosis similarity','Training prevalence'],[[NAMES[k],f"{v['eligible']} / {v['all_contexts']}"]+[fmt(x) for x in v['brier']] for k,v in extra.items()])
    h+='<h2>E12.2 · Does the result depend on the generated wording?</h2><p>Same examples and splits, different optimizer seeds. All seeds for a conversation stay together in the interval.</p>'
    h+=table(['Corpus']+[f'Seed {i+1}: shared − semantic' for i in range(len(seeds))]+['Across seeds [95% interval]','Shared − original [95% interval]'],[[NAMES[k]]+[fmt(s[k]['effects']['behavior-semantic']['delta']) for s in seeds]+[effect(stat[k]['effects']['semantic']),effect(stat[k]['effects']['original'])] for k in base])
    wording=[]
    for label,runroot in [('1',D),('2',D/'seed-100'),('3',D/'seed-200')]:
        if not (runroot/'completion.json').exists():continue
        arm=load(runroot/'tc-0/freeze.json')['arms']['behavior']
        first=arm['rounds'][0]
        wording.append([label,first['anchor'],first['partner'],first['note'],arm['selected']])
    h+='<details><summary>Same two errors, different learned wording</summary><p>First round of the first Topical-Chat fold. The optimizer gets the same two cases at every seed. The last column is the number of lessons eventually selected on validation.</p>'+table(['Seed','Anchor','Partner','Exact first lesson','Lessons deployed'],wording)+'</details>'
    if e13:
        h+='<h2>E13 · Can a counterexample narrow an overbroad rule?</h2><p>Start with the same two learned rules. Find an unused training pair that the first rubric ranked correctly and the second broke. Show this regression or a random comparison. Either edit only the latest rule or rewrite both rules. The primary comparison uses the raw edits. “Selected” allows development performance to keep the parent.</p>'
        h+=table(['Corpus','Eligible folds','Parent','Counterexample · local','Random · local','Counterexample · full','Random · full'],[[NAMES[k],f"{sum(v['eligible'])}/3"]+[fmt(v['means'][a]) for a in ['parent','regression_local','random_local','regression_full','random_full']] for k,v in e13.items()])
        h+=table(['Comparison','Topical-Chat Δρ [95% interval]','PersonaChat Δρ [95% interval]'],[[key]+[effect(e13[k]['effects'][key]) for k in base] for key in e13['tc']['effects']])
        witness_file=D/'scoped/witnesses.json'
        if witness_file.exists():
            wit=load(witness_file)
            h+='<details><summary>Did revising the rule fix its own training counterexample?</summary>'+table(['Corpus','Editing condition','Training regressions repaired'],[[NAMES[task],cell,str(sum(x['restored'] is True for x in wit if x['slug'].startswith(task) and x['cell']==cell))+' / '+str(sum(1 for x in wit if x['slug'].startswith(task) and x['cell']==cell))] for task in base for cell in ('regression_local','random_local','regression_full','random_full')])+'</details>'
        h+='<details><summary>Which rankings did the E13 edits gain and lose?</summary>'+table(['Corpus','Child','Restored losses from round 2','Kept earlier acquired fixes','All newly correct / broken vs parent'],[[NAMES[k],a,f"{c['restored']} / {c['lost']}",f"{c['kept']} / {c['prior']}",f"{c['new']} / {c['broken']}"] for k,r in e13.items() for a,c in r['counts'].items()])+'</details>'
    h+='<details><summary>Source splits and first-seed choices</summary>'+table(['Corpus','Fold','Training','Validation','Test','Picker','Chosen generation','Test ρ'],folds)+'</details><details><summary>All first-seed teaching examples and lessons</summary>'+table(['Corpus','Fold','Picker','Round','Anchor','Partner','Verbatim optimizer output'],lessons)+'</details>'
    if examples:h+='<details><summary>Counterexamples and edited rules</summary>'+table(['Corpus','Fold','Child','Candidate training regressions','Chosen witness','Optimizer output'],examples)+'</details>'
    first=load(D/'tc-0/freeze.json')
    target=first['arms']['behavior']['rounds'][0]
    witness_ids=[target['anchor'],target['partner']]
    snippets=[m['data']['tc'][doc]['replies'][first['incidents'][doc]['i']]['text'] for doc in witness_ids]
    for (blob,) in db.execute("select payload from requests"):
        rec=json.loads(zlib.decompress(blob))
        if rec['meta']['phase']!='lesson' or rec['config']['seed']!=1300:continue
        msg=rec['config']['messages'][0]['content']
        if all(snippet in msg for snippet in snippets):
            h+='<details><summary>One exact optimizer prompt · Topical-Chat, first fold and round</summary><pre style="white-space:pre-wrap">'+escape(msg)+'</pre><p><b>Returned lesson</b> '+escape(target['note'])+'</p></details>'
            break
    else:raise RuntimeError('Teaching example not found in the raw request cache')
    h+=f'<p><strong>Budget</strong> · {calls:,} newly charged requests · estimated ${cost:.2f} this continuation and ${13.956404+cost:.2f} combined with E10–11. Each test conversation contributes once per corpus. The three fits overlap in training data. These bootstrap intervals condition on the fitted prompts.</p>'
    h+='<p><a href="'+root+'PROTOCOL.md">E12 protocol</a> · <a href="'+root+'E13_PROTOCOL.md">E13 protocol</a> · <a href="'+root+'DIAGNOSTIC.md">Diagnostic</a> · <a href="'+root+'SEEDS.md">Seeds</a> · <a href="'+root+'results/analysis.json">Full results and cost ledger</a> · <a href="https://shikib.com/usr">USR data</a> · <a href="https://aclanthology.org/2020.acl-main.64/">Original paper</a></p></main></html>'
    REPORT.write_text(h)
if __name__=='__main__':main()
