"""Live/final offline report; no API calls."""
import fcntl,html,json,os,sqlite3,time,traceback,sys
from pathlib import Path
import run as r

def plot_final(entries):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 import numpy as np
 fig,axs=plt.subplots(2,2,figsize=(12,8));fig.subplots_adjust(top=.85,bottom=.12,hspace=.45,wspace=.25)
 plt.rcParams['svg.fonttype']='none'
 for i,model in enumerate(['4b','9b']):
  for j,bench in enumerate(['bff','rewardbench_reasoning']):
   ax=axs[i,j];data=[x for x in entries if x['model']==model and x['bench']==bench];color='#d65a00' if model=='4b' else '#4338ca'
   before=[];after=[];low=[];high=[]
   for start in r.STARTS:
    rows=[x for x in data if x['initial']==start];assert len(rows)==3
    vals=[100*x['test'] for x in rows];before.append(100*rows[0]['initial_test']);after.append(np.mean(vals));low.append(max(0.,float(np.mean(vals)-min(vals))));high.append(max(0.,float(max(vals)-np.mean(vals))))
   xs=np.arange(4);a=ax.bar(xs-.18,before,.36,color='#cbd5e1',label='Initial');b=ax.bar(xs+.18,after,.36,color=color,label='Searched',yerr=[low,high],capsize=3)
   ax.bar_label(a,fmt='%.1f',fontsize=8,padding=2);ax.bar_label(b,fmt='%.1f',fontsize=8,padding=4)
   ax.axhline(100*data[0]['reference_test'],color='#17243a',ls='--',label='Original harness')
   ax.set_xticks(xs,['Task-only','Minimal','Generic','Published']);ax.set_ylim(0,110);ax.set_title(model.upper()+' · '+('Finance' if bench=='bff' else 'Math / Python'));ax.set_ylabel('Balanced accuracy (%)')
 fig.suptitle('Initialization evolution · exploratory evaluation',fontsize=16,fontweight='bold')
 from matplotlib.patches import Patch
 from matplotlib.lines import Line2D
 fig.legend(handles=[Patch(color='#cbd5e1',label='Initial'),Patch(color='#d65a00',label='4B searched'),Patch(color='#4338ca',label='9B searched'),Line2D([0],[0],color='#17243a',ls='--',label='Original harness')],loc='upper center',bbox_to_anchor=(.5,.94),ncol=4,frameon=False,fontsize=10)
 fig.text(.08,.025,'Colored bars: mean across 3 search seeds; whiskers: seed range, not confidence intervals. One historical grouped split.',fontsize=9,color='#475569')
 assets=r.ROOT/'reports/assets';assets.mkdir(exist_ok=True)
 for ext in ['svg','png']:fig.savefig(assets/f'judge-initialization-evolution-final.{ext}',dpi=180,facecolor='white')
 plt.close(fig)

def build():
 out=r.OUT
 if not (out/'manifest.json').exists():return
 m=r.read(out/'manifest.json');status=r.read(out/'status.json') if (out/'status.json').exists() else dict(stage='preflight')
 states=[r.read(p) for p in (out/'searches').glob('*.json')];db=sqlite3.connect(f'file:{out/"cache.sqlite"}?mode=ro',uri=True) if (out/'cache.sqlite').exists() else None
 paid=borrowed=0;cost=0.
 if db:
  paid,cost=db.execute('select count(*),coalesce(sum(cost),0) from calls where charged=1').fetchone();borrowed=db.execute('select count(*) from calls where charged=0').fetchone()[0]
 entries=[]
 for st in states:
  base=out/'evaluations'/st['run'];root=base/'root_train.json';row=dict(run=st['run'],model=st['model'],bench=st['bench'],initial=st['initial'],seed=st['seed'],attempts=len(st['attempts']),frozen=bool(st.get('frozen')))
  if root.exists():row['root_train']=r.metric(r.read(root),st['bench'])
  if st.get('frozen'):
   row['winner_train']=st['training_score'];p=base/f'{st["frozen"]["id"]}_test.json'
   if p.exists():
    rs=r.read(p);row.update(test=r.metric(rs,st['bench']),test_pre_fallback=r.metric(rs,st['bench'],True),fallbacks=sum(x['fallback_used'] for x in rs),invalids=sum(not x['valid'] for x in rs),n_test=len(rs))
  initial_test=out/'evaluations'/f'{st["model"]}__{st["bench"]}__starts'/f'{st["initial"]}_test.json'
  if initial_test.exists():row['initial_test']=r.metric(r.read(initial_test),st['bench'])
  reference=out/'evaluations'/f'{st["model"]}__{st["bench"]}__reference'/'original_reference_test.json'
  if reference.exists():row['reference_test']=r.metric(r.read(reference),st['bench'])
  entries.append(row)
 summary=dict(stage=status['stage'],complete=status.get('complete',False),paid_calls=paid,borrowed_exact_calls=borrowed,cost=cost,cap=m['budget'],attempts=sum(x['attempts'] for x in entries),planned_attempts=576,frozen=sum(x['frozen'] for x in entries),planned_searches=48,updated=time.time(),runs=entries)
 if summary['complete']:
  r.verify(m);freeze=r.read(out/'global_freeze.json');assert len(states)==48 and {st['run']:r.s.digest(st) for st in states}==freeze['searches']
  for st in states:
   base=out/'evaluations'/st['run'];results={c['id']:r.read(base/f'{c["id"]}_train.json') for c in st['candidates']}
   assert r.select(st['candidates'],results,st['bench'])['id']==st['frozen']['id']
   for a in st['attempts']:assert set(a['feedback_keys'])<={x['key'] for x in m['items'] if x['bench']==st['bench']}
   testfile=base/f'{st["frozen"]["id"]}_test.json';assert testfile.stat().st_mtime>=freeze['timestamp']
   assert {z['item'] for z in r.read(testfile)}=={x['key'] for x in m['test_items'] if x['bench']==st['bench']}
  assert db.execute('select count(*) from requests where state!="complete"').fetchone()[0]==0 and cost<=m['budget']
  r.dump(out/'final_verification.json',dict(passed=True,searches=48,attempts=576,train_only_selection=True,test_after_global_freeze=True,paid_calls=paid,cost=cost,cap=m['budget']))
 r.dump(out/'analysis_summary.json',summary)
 esc=html.escape
 def fmt(v):return '—' if v is None else f'{100*v:.2f}%'
 body=f'<h1>Does initialization change judge evolution?</h1><p class="banner"><b>{esc(status["stage"].upper())}</b> · {summary["attempts"]}/576 proposals · {summary["frozen"]}/48 frozen searches · {paid:,} new calls · {borrowed:,} exact cache hits · ${cost:.2f} / $150 cap</p>'
 body+='<p><b>4B and 9B × finance and math/Python × four starts × three search seeds.</b> Four siblings from one parent for three rounds. All selection uses 100 training responses per benchmark; all 48 winners freeze before evaluation-partition calls. This is a one-split exploratory pilot, not fresh confirmation.</p><p>Judge: temperature 0, cap 8,192; optimizer GPT-OSS-120B: temperature 1.0, cap 8,192. Verdict-last primary output. One 128-token continuation only when the primary hits its cap without a valid verdict. Selection uses post-fallback accuracy; raw pre-fallback outcomes, usage and costs remain saved.</p>'
 if status.get('error'):body+='<p class="banner">Stopped: '+esc(status.get('detail',''))+'</p>'
 if summary['complete']:
  plot_final(entries)
  body+='<h2>Initial versus searched evaluation accuracy</h2><img style="width:100%;height:auto" src="assets/judge-initialization-evolution-final.svg" alt="Starting and evolved accuracies for both judges and benchmarks"><p>Colored bars average three search seeds; whiskers show their range, not confidence intervals. Gray bars are unchanged initial prompts. Dashed line is the exact original-paper harness, with the same fallback policy.</p>'
 if summary['complete']:
  aggregates=[]
  for model in ['4b','9b']:
   for bench in ['bff','rewardbench_reasoning']:
    for initial in r.STARTS:
     group=[x for x in entries if x['model']==model and x['bench']==bench and x['initial']==initial]
     final=sum(x['test'] for x in group)/3;initial_score=group[0]['initial_test']
     aggregates.append(dict(model=model,benchmark=bench,initialization=initial,initial_test=initial_score,searched_test_mean=final,delta_pp=100*(final-initial_score),seed_test_scores=[x['test'] for x in group]))
  r.dump(out/'aggregate_results.json',aggregates)
  body+='<h2>Main descriptive findings</h2><ul><li>No initialization achieved a mean gain of at least two points on both benchmarks for either judge.</li><li>4B generic-reasoning finance improved from 71.50% to 76.78% on average, but remained below the unchanged task-only start at 79.27%. A larger gain from a weak start does not imply the best final judge.</li><li>Most other contrasts are flat or negative. These are one-split exploratory comparisons; three search seeds do not establish reliability across datasets or splits.</li></ul><table><tr><th>Judge</th><th>Benchmark</th><th>Start</th><th>Initial test</th><th>Searched mean</th><th>Change (pp)</th></tr>'
  for a in aggregates:body+='<tr>'+''.join('<td>'+str(v)+'</td>' for v in [a['model'],a['benchmark'],a['initialization'],fmt(a['initial_test']),fmt(a['searched_test_mean']),f"{a['delta_pp']:+.2f}"])+'</tr>'
  body+='</table>'
 body+='<h2>Search progress and outcomes</h2><table><tr><th>Judge</th><th>Benchmark</th><th>Start</th><th>Seed</th><th>Proposals</th><th>Initial train</th><th>Winner train</th><th>Initial test</th><th>Test pre-fallback</th><th>Test final</th><th>Fallbacks</th></tr>'
 for row in sorted(entries,key=lambda x:x['run']):
  body+='<tr>'+''.join('<td>'+str(v)+'</td>' for v in [row['model'],row['bench'],row['initial'],row['seed'],row['attempts'],fmt(row.get('root_train')),fmt(row.get('winner_train')),fmt(row.get('initial_test')),fmt(row.get('test_pre_fallback')),fmt(row.get('test')),row.get('fallbacks','—')])+'</tr>'
 body+='</table><h2>Data and exact protocol</h2><p>Finance: 100 balanced training responses, 161 evaluation responses. RewardBench: 50 math + 50 Python training responses, 180 math + 66 Python evaluation responses. Training contains the 80-response screen subsets; all related source components remain in their existing fold-0 partition. Repeated search seeds share data and are not independent test samples.</p>'
 body+='<details><summary>Exact optimizer instruction</summary><pre>'+esc(m['mutate'])+'</pre></details><details><summary>Exact starts and fixed judge contract</summary><pre>'+esc(json.dumps(dict(contract=m['contract'],rubrics=m['rubrics'],fallback=m['fallback']),indent=2,ensure_ascii=False))+'</pre></details>'
 body+='<p>Historical verdict-first and verdict-last screens remain unchanged. The prior gate failure is preserved; the user subsequently authorized this stage explicitly. Cached calls are reused only when the full request hash matches; no cached learned rubric is used as an initialization. Raw requests/responses/token IDs, manifest, code snapshots, seeds and search ancestry are saved under experiments/judge_initialization_evolution/results/v1.</p>'
 body+='<p><a href="judge-initialization-pilot-plan.html">Plan</a> · <a href="judge-initialization-screen-verdict-last.html">Verdict-last screen</a></p>'
 text='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Initialization evolution pilot</title><style>body{background:#f3f5fa;color:#17243a;font:15px/1.6 system-ui;margin:0}main{max-width:1250px;margin:30px auto;background:white;padding:32px;border-radius:16px}h1{font-size:32px}.banner{padding:18px;background:#eff6ff;border-left:5px solid #4338ca}table{width:100%;border-collapse:collapse;font-size:12px}td,th{padding:8px;border-bottom:1px solid #ddd;text-align:left}th{background:#f1f5f9}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f9;padding:18px}summary{cursor:pointer;font-weight:700;padding:10px}</style></head><body><main>'+body+'</main></body></html>'
 p=r.ROOT/'reports/judge-initialization-evolution.html';tmp=p.with_suffix('.tmp');tmp.write_text(text);tmp.replace(p)
 if db:db.close()
 print(json.dumps({k:summary[k] for k in ['stage','attempts','frozen','paid_calls','cost']}),flush=True)
 return summary
if __name__=='__main__':
 r.OUT.mkdir(parents=True,exist_ok=True)
 with (r.OUT/'report.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  while True:
   try:
    result=build()
    if result and (result['complete'] or result['stage']=='stopped'):break
   except Exception:traceback.print_exc()
   if '--watch' not in sys.argv:break
   time.sleep(60)
