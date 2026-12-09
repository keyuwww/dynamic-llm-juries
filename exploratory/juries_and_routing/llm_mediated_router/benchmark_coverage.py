"""Offline inventory of the pairwise benchmarks already judged in this repository."""
import json
from html import escape
from pathlib import Path
import pandas as pd

BENCHMARKS=[('bffpair','BFF pairwise','Finance correctness','experiments/tinker_pool/bffpair_results_max4096/judgments.jsonl'),('alpacafarm','AlpacaFarm','Human response preference','experiments/cross_benchmark/results/alpacafarm/judgments.jsonl'),('judgebench','JudgeBench (GPT-4o split)','Correctness-focused answer comparisons','experiments/cross_benchmark/results/judgebench/judgments.jsonl'),('mtbhuman','MT-Bench human','Human preference over conversations; preserve full dialogue','experiments/cross_benchmark/results/mtbhuman/judgments.jsonl'),('dpo5k','llm-judge-dpo-5k','Compare critiques for accuracy and calibration; small local subset','experiments/cross_benchmark/results/dpo5k/judgments.jsonl')]

def render_coverage(root,judges,out,evaluated=None):
 evaluated=set(evaluated or ['bffpair','alpacafarm'])
 rows=[];inventory=[]
 for bench,title,task,path in BENCHMARKS:
  frame=pd.read_pickle(root/f'experiments/cross_benchmark/data/{bench}_items.pkl');frame=frame[frame.gold.notna()];cache={}
  for line in (root/path).open():
   r=json.loads(line)
   if r.get('condition')=='none' and r['judge'] in judges:cache.setdefault(r['item_id'],{})[r['judge']]=r
  covered=frame[frame['key'].map(lambda k:len(cache.get(k,{}))==len(judges))]
  accuracies={j:sum(bool(cache[k][j].get('n_parsed',0)) and int((cache[k][j].get('vote_share') or 0)>.5)==int(g) for k,g in zip(covered['key'],covered.gold))/len(covered) for j in judges} if len(covered) else {}
  best=max(accuracies,key=accuracies.get) if accuracies else None
  complete=sum(all(cache[k][j].get('n_parsed',0)>0 for j in judges) for k in covered['key'])
  record=dict(benchmark=bench,title=title,labeled_presentations=len(frame),cached_all_eight=len(covered),source_groups=int(covered.group.nunique()),all_eight_parsed=complete,cached_accuracies_invalid_wrong=accuracies,descriptive_best_judge=best,router_evaluated=bench in evaluated,source=path)
  inventory.append(record)
  rows.append('<tr>'+''.join(f'<td>{v}</td>' for v in [escape(title),escape(task),f'{len(covered):,} / {len(frame):,}',str(record['source_groups']),str(complete),f'{escape(best)}: {100*accuracies[best]:.1f}%' if best else '—','Completed sampled validation' if record['router_evaluated'] else '<b class="blue">Cached judges available; router not run</b>'])+'</tr>')
 out.write_text(json.dumps(inventory,indent=2))
 return '''<h2>Pairwise benchmark coverage across our experiments</h2><p>Our repository also contains <b>JudgeBench, MT-Bench human and llm-judge-dpo-5k</b>. The table includes these alongside BFF and AlpacaFarm. <u>The router-status column distinguishes completed sampled routing evaluations from cache-only coverage.</u></p><div class="scroll"><table><thead><tr><th>Benchmark</th><th>Task / adaptation needed</th><th>All-8 cache / labeled presentations</th><th>Source groups</th><th>All-8 verdicts parsed</th><th>Best cached single, full local subset</th><th>Router status</th></tr></thead><tbody>'''+''.join(rows)+'''</tbody></table></div><ul><li><b>Different denominators:</b> these cached baselines use each full local cache-covered subset, not the sampled routing evaluation items above. They are descriptive maxima chosen with label hindsight, not development-selected baselines or directly comparable router results. Missing verdicts count incorrect here.</li><li><b>Preserve the task:</b> MT-Bench needs full conversation context; DPO-5k compares critiques, not ordinary assistant answers. Its local subset has only 15 distinct pairs, so it is a smoke test rather than strong generalization evidence.</li><li><b>Extension protocol:</b> retain question/conversation groups and A/B swaps together; select judges and demonstrations on development groups only; keep the same three router outputs (top-1, top-three majority, final verdict). Choose feasible example counts on development data. Router results are reported only where the sampled validation has actually completed.</li><li><b>Other cached datasets:</b> RewardBench 2, safety, BBEH Mini and the single-answer MT-Bench configuration were used as single-answer evaluations in this repository; they are not included as additional pairwise routing benchmarks.</li></ul><p class="muted">Source: <a href="../experiments/cross_benchmark/README.md">repository benchmark inventory</a>. <a href="../experiments/llm_mediated_router/results/validation_combined_v1/pairwise_benchmark_coverage.json">Exact coverage and cached judge scores</a>.</p>'''
