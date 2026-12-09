"""New v2 HTML, plus paired v2-v1 comparisons on identical evaluation appearances."""
import json,re
from pathlib import Path
import pandas as pd
import build_report as report
import run
from prompt_diagram import render_prompt_diagram
from concise_matched_report import render_concise
ROOT=run.ROOT;OUT=run.HERE/'results/matched_original_prompt_v2';HTML=ROOT/'reports/llm-mediated-router-matched-prompts-v2.html'

def main():
 status=json.loads((OUT/'run_status.json').read_text());assert status['complete']
 run.PATHS.update({b:f'experiments/cross_benchmark/results/{b}/judgments.jsonl' for b in ['judgebench','mtbhuman']})
 report.TITLE.update({'judgebench':'JudgeBench','mtbhuman':'MT-Bench human'});report.OUT=OUT;report.REPORT=HTML;report.MATCHED_MODE=True;report.main()
 old=pd.read_csv(run.HERE/'results/validation_combined_v1/detailed_results.csv');new=pd.read_csv(OUT/'detailed_results.csv');keys=['bench','seed','n_examples','item_key'];joined=new.merge(old,on=keys,suffixes=('_new','_old'),validate='one_to_one');assert len(joined)==len(new)==len(old)
 rows=[];scores=[]
 for (b,n),q in joined.groupby(['bench','n_examples']):
  correct=(q.pred_new==q.gold_new).astype(int);previous=(q.pred_old==q.gold_old).astype(int);delta=correct-previous;lo,hi=report.ci(pd.DataFrame({'group':q.group_new}),delta)
  r=dict(bench=b,n_examples=int(n),n=len(q),groups=int(q.group_new.nunique()),old_accuracy=float(previous.mean()),new_accuracy=float(correct.mean()),delta=float(delta.mean()),delta_ci=[lo,hi],rescues=int(((correct==1)&(previous==0)).sum()),spoils=int(((correct==0)&(previous==1)).sum()));scores.append(r)
  rows.append([report.TITLE[b],n,len(q),report.PCT(r['old_accuracy']),report.PCT(r['new_accuracy']),report.pill(r['delta']),f'[{100*lo:+.1f}, {100*hi:+.1f}]',f'{r["rescues"]} / {r["spoils"]}'])
 run.dump(OUT/'v2_vs_v1.json',scores)
 intro='''<div class="card banner"><b>Main result: matching the original judging prompt does not establish a reliable gain.</b> Some conditions exceed the development-selected single judge in point accuracy, but every paired 95% interval includes zero. Changes versus version 1 are mixed; AlpacaFarm zero-shot falls 5.3 percentage points. This rerun is exploratory, with no correction for multiple comparisons.</div><div class="card banner"><b>Completed version 2: original judging prompts included.</b> Every zero-example and few-example router receives the original benchmark judging prompt verbatim, for current items and demonstrations. The router additionally reads eight cached judgments and selects three judges; the original VERDICT-line requirement is explicitly superseded by the router JSON contract. BFF and MT-Bench use complete per-assistant conversations. All splits, item IDs, demonstration IDs and example counts match version 1.</div><p><b>Interpretation:</b> this is an exploratory rerun after examining version 1. It is not an independent confirmation or an isolated test of instruction wording: BFF also restores full original conversation context. Matching task instructions does not match all single-judge settings or remove the additional router task. Invalid structured outputs use the unchanged development-selected judge fallback.</p>'''
 comparison='<h2>What changed versus the original router?</h2><p>Paired on identical appearances. 95% source-group bootstrap intervals; 5,000 resamples, no multiple-comparison adjustment. Rescue/spoil refers to the previous router’s final verdict.</p>'+report.table(['Benchmark','Examples','Appearances','Original router','Original-prompt router','Change','95% interval (pp)','Rescue / spoil'],rows)
 templates=json.loads((OUT/'original_judging_templates.json').read_text())
 prompt_boxes='<details><summary>Exact original judging templates used in every condition</summary>'+''.join('<details><summary>'+report.TITLE[b]+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+report.esc(t)+'</pre></details>' for b,t in templates.items())+'</details>'
 html=HTML.read_text().replace('<h1>Can an LLM choose better judges?</h1>','<h1>Can an LLM choose better judges?</h1><p><b>Version 2 · original judging prompts · fresh router calls</b></p>'+intro+prompt_boxes+comparison)
 html=html.replace('known new spend, incl. pilot','new router spend')
 html=html.replace('<h2>Main results</h2>',render_prompt_diagram()+'<h2>Main results</h2>')
 html=html.replace('LLM-mediated judge routing — validation','LLM-mediated judge routing — original-prompt rerun')
 html=html.replace('ten development feasibility calls $0.0000','separate feasibility calls $0.0000 (none charged to this rerun)')
 html=re.sub(r'One initial returned feasibility response was lost.*?Total known spend plus allowance: <b>.*?</b>\.', 'All new successful responses are cached. New-call token spending is reported above; historical development costs are excluded.',html)
 html=html.replace('results/validation_combined_v1/pairwise_benchmark_coverage.json','results/matched_original_prompt_v2/pairwise_benchmark_coverage.json')
 html=html.replace('Original BFF/AlpacaFarm protocol and outputs are unchanged.','The original sampling and examples are retained; this version uses fresh router outputs and the original judging templates.')
 html=html.replace('results/validation_v1</code> (original), <code>pairwise_extension_v1</code> (new runs), and <code>validation_combined_v1</code> (merged analysis)','results/matched_original_prompt_v2</code> (this rerun); original outputs remain in <code>validation_combined_v1</code>')
 html=html.replace('<footer>','<p><a href="llm-mediated-router-validation.html">Original four-benchmark report</a> · <a href="../experiments/llm_mediated_router/results/matched_original_prompt_v2/v2_vs_v1.json">Paired comparison data</a></p><footer>')
 metrics=json.loads((OUT/'report_metrics.json').read_text());metrics['unrecorded_failure_allowance']=0;metrics['comparison_v1']=scores;run.dump(OUT/'report_metrics.json',metrics)
 css=re.search(r'<style>(.*?)</style>',html,re.S).group(1)
 HTML.write_text(render_concise(metrics,css,report))
 print('NEW_REPORT',HTML)
if __name__=='__main__':main()
