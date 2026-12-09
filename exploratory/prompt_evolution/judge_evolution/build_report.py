"""Offline analysis and self-contained HTML schema/method/results report."""
import json,collections,itertools,re,hashlib
from pathlib import Path
from html import escape as esc
import pandas as pd
import numpy as np
from plots import make_charts, inline
from prompt_appendix import render_prompt_appendix
from evolution_flows import render_evolution_flows
from lineage import render_lineages
from method_style import COLORS as METHOD_COLORS
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=HERE/'results/baseline_v3';REPORT=ROOT/'reports/judge-evolution-custom-prompt-visualizations.html'
TITLES={'bffpair':'BFF pairwise','alpacafarm':'AlpacaFarm'}
def read(p):return json.loads(p.read_text())
def jl(p):return [json.loads(l) for l in p.open()] if p.exists() else []
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def pct(x):return '—' if x is None else f'{100*x:.1f}%'
def pp(x):return f'{100*x:+.1f} pp'
def colored(x):return f'<b class="{"green" if x>0 else "red" if x<0 else "muted"}">{pp(x)}</b>'
def table(h,rs):return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{x}</th>' for x in h)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in r)+'</tr>' for r in rs)+'</tbody></table></div>'
def bootstrap(groups,values):
 z=pd.DataFrame({'group':list(groups),'value':list(values)}).groupby('group').value.agg(['sum','count']);rng=np.random.default_rng(20261109);idx=rng.integers(0,len(z),(5000,len(z)));samples=z['sum'].values[idx].sum(1)/z['count'].values[idx].sum(1);return [float(x) for x in np.percentile(samples,[2.5,97.5])]
def render_exact_results(bench,summaries):
 rows=[]
 for c in [x for x in summaries if x['bench']==bench]:
  lo,hi=c['delta_ci']
  rows.append([esc(c['model']),c['condition'],f'<b>{100*c["accuracy"]:.2f}%</b>',c['n'],f'{colored(c["delta"])}<br><small>[{100*lo:+.1f}, {100*hi:+.1f}]</small>',f'{c["rescues"]} / {c["spoils"]}',f'${1000*c["mean_cost"]:.2f}',pct(c['valid_decision'])])
 return f'<details><summary>{TITLES[bench]} — expand exact scores and costs</summary><p>Same held-out test items as the bars above. All conditions are included here, including the manual-workflow control omitted from the plot. Accuracy = agreement with reference labels. Δ and 95% source-group bootstrap intervals compare with the same model’s standard prompt.</p>'+table(['Model','Procedure','Accuracy','Test presentations','Δ vs standard [95% CI]','Rescue / spoil','$ / 1,000 items','Valid verdict'],rows)+'</details>'

def render_selected_prompts(frozen):
 out=['<h2>Final selected prompts</h2><p>The single-call condition has <b>one judging prompt</b>. Each workflow has <b>two prompts for two separate model calls</b>: call 1 generates evidence; call 2 receives that evidence and chooses A/B. Both selected workflows let call 1 see the question and both answers. The same evaluated model executes both calls.</p><p class="muted">These are the exact selected editable instruction blocks. Fixed benchmark objectives, safety instructions, output contracts and item text are added during execution; complete request examples remain in the appendix.</p>']
 for b in TITLES:
  out.append(f'<details><summary>{TITLES[b]} — final selected prompts</summary>')
  for fam in ['single','workflow']:
   c=frozen[b]['winners'][fam]
   label='Single-call prompt' if fam=='single' else 'Two-call workflow'
   note='Original hand-written rubric retained; no evolved child selected.' if c['generation']==0 else f'Mutation round {c["generation"]}; parent: {c["parent"]}.'
   out.append(f'<details><summary>{label} — {esc(c["id"])}</summary><p><b>{esc(note)}</b></p>')
   if fam=='workflow':
    out.append('<p><b>Call 1 — produce evidence</b><br>Input: question + responses A/B. Output: evidence summary, passed to call 2.</p><pre>'+esc(c['first'])+'</pre>')
    out.append('<p><b>Call 2 — make the final judgment</b><br>Input: question + responses A/B + call 1 evidence. Output: JSON verdict and rationale.</p>')
   else:
    out.append('<p><b>One call</b> reads question + A/B and returns the JSON verdict and rationale.</p>')
   out.append('<pre>'+esc(c['final'])+'</pre>')
   if c.get('change_rationale'):out.append('<p><b>Optimizer’s stated reason:</b> '+esc(c['change_rationale'])+'</p>')
   out.append('</details>')
  if b=='bffpair':out.append('<p class="muted"><b>Instruction caveat:</b> the evolved evidence prompt introduces an assumed discount rate such as 5%; this is an unsupported assumption, preserved as actually tested.</p>')
  else:out.append('<p class="muted"><b>Instruction caveat:</b> the evolved final prompt prioritizes factual correctness, which may conflict with subjective or creative preferences.</p>')
  out.append('</details>')
 return ''.join(out)

def main():
 m=read(OUT/'manifest.json');status=read(OUT/'run_status.json');raw={r['hash']:r for r in jl(OUT/'calls.jsonl')};ev=jl(OUT/'evaluations.jsonl');df=pd.DataFrame([{k:v for k,v in r.items() if k!='obj'} for r in ev]);df.to_csv(OUT/'all_evaluations.csv',index=False);frozen={b:read(OUT/f'frozen_{b}.json') for b in TITLES};candidate={b:{x['id']:x for x in read(OUT/f'candidates_{b}.json')} for b in TITLES};test=df[df.phase=='test'];items={(b,x['key']):x for b in TITLES for x in m['parts'][b+'/test']};summaries=[];scores=[];paired=[];required=set()
 for b in TITLES:
  win=frozen[b]['winners'];allitems=m['parts'][b+'/test'];expert='gpt-oss-120b' if b=='bffpair' else 'deepseek-v3.1';cached=np.mean([x['cached_predictions'][expert]==x['gold'] for x in allitems]);large=test[(test.bench==b)&(test.model=='gpt-oss-120b')&(test.candidate=='standard')].set_index('item_key');assert len(large)==len(allitems)
  for model in m['models']:
   conditions=[('standard','Standard'),(win['single']['id'],'Searched rubric/skill')]
   conditions.append(('manual_workflow','Manual workflow'))
   conditions.append((win['workflow']['id'],'Searched workflow'))
   base=test[(test.bench==b)&(test.model==model)&(test.candidate=='standard')].set_index('item_key');assert len(base)==len(allitems)
   for cid,label in conditions:
    q=test[(test.bench==b)&(test.model==model)&(test.candidate==cid)].copy().set_index('item_key');assert len(q)==len(allitems);q=q.loc[base.index];required.update((b,model,cid,k) for k in q.index);g=q.group;delta=q.correct.astype(int)-base.correct.astype(int);lg=q.correct.astype(int)-large.loc[q.index].correct.astype(int);unanim=[];unwrong=[]
    for k in q.index:
     x=items[(b,k)];v=list(x['cached_predictions'].values());unanim.append(all(z is not None for z in v) and len(set(v))==1);unwrong.append(unanim[-1] and v[0]!=x['gold'])
    correct=q.correct.astype(bool).values;single=base.correct.astype(bool).values;unwrong=np.array(unwrong);unanim=np.array(unanim);parsed=q.valid.astype(bool).values
    pairs=[]
    for _,p in q.reset_index().groupby('pair_id'):
     assert len(p)==2;p=p.sort_values('order');pairs.append(bool(p.valid.all() and p.pred.iloc[0]!=p.pred.iloc[1]))
    row=dict(bench=b,model=model,condition=label,candidate=cid,n=len(q),groups=int(g.nunique()),accuracy=float(q.correct.mean()),standard_accuracy=float(base.correct.mean()),delta=float(delta.mean()),delta_ci=bootstrap(g,delta),large_accuracy=float(large.correct.mean()),gap_to_large=float(lg.mean()),gap_ci=bootstrap(g,lg),rescues=int((correct&~single).sum()),spoils=int((~correct&single).sum()),shared_error_n=int(unwrong.sum()),shared_error_groups=len(set(q.loc[unwrong,'group'])),shared_error_pairs=len(set(q.loc[unwrong,'pair_id'])),shared_error_repairs=int((correct&unwrong).sum()),unanimous_correct_n=int((unanim&~unwrong).sum()),unanimous_correct_spoils=int((~correct&unanim&~unwrong).sum()),valid_decision=float(q.valid.mean()),strict_json=float(q.json_valid.mean()),recovered=int(q.decision_recovered.sum()),escaped_repaired=int(q.repaired.sum()),clean=float(q.clean.mean()),order_consistency=float(np.mean(pairs)),mean_cost=float(q.cost.mean()),mean_input=float(q.input_tokens.mean()),mean_output=float(q.output_tokens.mean()),cached_expert=expert,cached_expert_accuracy=float(cached))
    manual=test[(test.bench==b)&(test.model==model)&(test.candidate=='manual_workflow')].set_index('item_key')
    if len(manual)==len(q):
     diff=q.correct.astype(int)-manual.loc[q.index].correct.astype(int);row['delta_manual_workflow']=float(diff.mean());row['delta_manual_ci']=bootstrap(g,diff)
    summaries.append(row)
    for k,r in q.iterrows():scores.append(dict(bench=b,model=model,condition=label,candidate=cid,item_key=k,group=r.group,gold=int(r.gold),pred=None if pd.isna(r.pred) else int(r.pred),correct=bool(r.correct),standard_correct=bool(base.loc[k].correct),large_correct=bool(large.loc[k].correct),cost=float(r.cost)))
 # Expected completeness, not merely API completion.
 observed={(r['bench'],r['model'],r['candidate'],r['item_key']) for r in ev if r['phase']=='test'};assert required<=observed
 prelim=read(OUT/'preliminary_cost.json');known=sum(r['cost'] for r in raw.values())+prelim['known_cost'];allowance=prelim['unknown_charge_allowance']+prelim.get('second_attempt_unresolved_allowance',0);assert known+allowance<15
 search=[]
 for (b,phase,cid),q in df[df.phase.isin(['search','validation'])].groupby(['bench','phase','candidate']):
  c=candidate[b][cid];search.append(dict(bench=b,phase=phase,candidate=cid,family=c['family'],generation=c['generation'],parent=c['parent'],flow=c['flow'],accuracy=float(q.correct.mean()),n=len(q),valid=float(q.valid.mean()),mean_cost=float(q.cost.mean())))
 pd.DataFrame(summaries).to_csv(OUT/'condition_metrics.csv',index=False);pd.DataFrame(search).to_csv(OUT/'evolution_history.csv',index=False);pd.DataFrame(scores).to_csv(OUT/'heldout_scores.csv',index=False)
 phases=collections.defaultdict(float)
 for r in raw.values():phases[r['meta']['phase']]+=r['cost']
 metrics=dict(complete=True,known_total_cost=known,unknown_charge_upper_bound=allowance,total_upper_bound=known+allowance,active_unique_calls=len(raw),preliminary_calls=prelim['saved_calls'],active_cost=sum(r['cost'] for r in raw.values()),preliminary_cost=prelim['known_cost'],phase_cost=dict(phases),conditions=summaries,evolution_history=search,winners=frozen,planned_unique_evaluations=len(required),observed_unique_test_evaluations=len(observed),report=str(REPORT))
 dump(OUT/'report_metrics.json',metrics)
 charts=make_charts(metrics,OUT/'figures')
 # Reuse the established report styling; output is entirely self-contained.
 old=(ROOT/'reports/llm-mediated-router-validation.html').read_text();css=re.search(r'<style>(.*?)</style>',old,re.S).group(1);css+='\nsvg text{font-family:system-ui,sans-serif!important}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7fb;padding:14px;border-radius:8px;font-size:12px}.stats{grid-template-columns:repeat(4,minmax(0,1fr))}.card{min-width:0}.node{max-width:100%}.procedure{border-left:4px solid #2258b7;padding-left:14px;margin:14px 0}@media(max-width:700px){.stats{grid-template-columns:repeat(2,minmax(0,1fr))}}'
 parts=[f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Judge evolution baseline — methodology and results</title><style>{css}</style><main><div class="eyebrow">AC297r ideas · exploratory baseline · 9 November 2026</div><h1>Evolving small-model judges</h1><p class="muted">Prompt/skill search and constrained two-call workflow evolution, with frozen transfer to a smaller model and comparison against GPT-OSS-120B.</p>']
 parts.append(f'<div class="stats"><div class="card"><div class="num">{len(raw):,}</div>saved active/cache-reused calls</div><div class="card"><div class="num">${known:.2f}</div>known spend, incl. setup</div><div class="card"><div class="num">3</div>execution models</div><div class="card"><div class="num">2</div>mutation rounds per benchmark</div></div>')
 parts.append('<h2>Before and after: each method versus the original judge</h2><p><b>Gray</b> = before adaptation; <span style="color:#238bbd"><b>blue</b></span> = searched rubric/skill; <span style="color:#8554cb"><b>purple</b></span> = searched workflow. The dashed line marks the fresh 120B standard, evaluated on the exact same held-out test items as every bar. Manual-workflow results remain in the detailed tables.</p>')
 for bench in TITLES:
  parts.append('<div class="card">'+inline(charts[bench+'-before-after'])+'</div>')
  parts.append(render_exact_results(bench,summaries))
 parts.append('<details><summary>How certain are the gains? Paired changes with uncertainty</summary>')
 for bench in TITLES:parts.append('<div class="card">'+inline(charts[bench+'-paired-gains'])+'</div>')
 parts.append('</details>')
 parts.append('<div class="card banner"><b>Main findings</b><ul>')
 for b in TITLES:
  q=[c for c in summaries if c['bench']==b and c['model']=='qwen3.5-9b'];base=next(c for c in q if c['condition']=='Standard');single=next(c for c in q if c['condition']=='Searched rubric/skill');flow=next(c for c in q if c['condition']=='Searched workflow')
  parts.append(f'<li><b>{TITLES[b]} · 9B:</b> standard {pct(base["accuracy"])} → searched rubric <b class="blue">{pct(single["accuracy"])}</b> ({pp(single["delta"])}) / workflow <b class="blue">{pct(flow["accuracy"])}</b> ({pp(flow["delta"])}). Fresh 120B standard: <b>{pct(base["large_accuracy"])}</b>.</li>')
 transfer=next(c for c in summaries if c['bench']=='bffpair' and c['model']=='qwen3.5-4b' and c['condition']=='Searched workflow')
 parts.append(f'<li><b>4B transfer on BFF:</b> {pct(transfer["standard_accuracy"])} → <b>{pct(transfer["accuracy"])}</b>. This is above the fresh 120B standard point estimate ({pct(transfer["large_accuracy"])}), but the paired gap interval spans zero. It costs ${1000*transfer["mean_cost"]:.2f}/1,000 items, versus ${1000*next(c["mean_cost"] for c in summaries if c["bench"]=="bffpair" and c["model"]=="gpt-oss-120b" and c["condition"]=="Standard"):.2f} for 120B standard; the manual 120B workflow reaches 87.5%.</li>')
 parts.append('<li><b>Rubric evolution retained the hand-written checklist on both benchmarks.</b> The workflow children were selected, but their advantage over the manual workflow is uncertain on BFF and negative on AlpacaFarm.</li><li><b>Read as a baseline:</b> winners are selected on validation, then frozen. Reported gains are exploratory; passing a point estimate does not establish equivalence or superiority.</li></ul></div>')
 parts.append(render_evolution_flows(OUT/'figures',candidate,search,frozen))
 parts.append(render_lineages(candidate,search,frozen,OUT/'figures'))
 parts.append(render_selected_prompts(frozen))
 parts.append('<ul><li><b>Prompt/skill evolution:</b> change the checklist, reasoning instructions and priorities inside one call. Calling it a “skill” does not make it a distinct algorithm.</li><li><b>Workflow evolution:</b> change evidence-stage instructions, adjudication instructions, and whether the first stage can see A/B. Two serial calls are fixed; this is a constrained workflow search, not arbitrary graph evolution or full AFlow.</li><li><b>Models:</b> optimize on Qwen3.5-9B; transfer unchanged to Qwen3.5-4B and GPT-OSS-120B. Qwen uses non-thinking rendering; GPT-OSS reasons. No fine-tuning, retrieval, calculator or generated executable code.</li><li><b>Selection:</b> search accuracy, then lower mean inference cost; shortlist two per family. Validation selects one per family by the same rule. Both benchmarks freeze before any held-out scoring.</li></ul>')
 parts.append(table(['Benchmark','Search items / groups','Validation items / groups','Held-out items / groups'],[[TITLES[b]]+[f"{len(m['parts'][b+'/'+p])} / {len({x['group'] for x in m['parts'][b+'/'+p]})}" for p in ['search','validation','test']] for b in TITLES]))
 parts.append('<p><u>All partitions are disjoint by source group.</u> Both A/B orders are retained; BFF uses at most two candidate pairs per group, AlpacaFarm one. Held-out groups exclude prior router evaluation and demonstration/pilot exposure. They still have historical cached judgments and appeared in prior aggregate analyses: this is <b>exploratory held-out evaluation for this search</b>, not globally untouched confirmation.</p>')
 parts.append('<h2>Held-out results</h2><p>Accuracy = benchmark-label agreement. Δ compares each condition with the <b>same model’s fresh standard prompt</b>; intervals are paired 95% source-group bootstraps (5,000 resamples), conditional on this split and search run; no multiple-comparison correction.</p>')
 parts.append('<details><summary>Cost–accuracy scatterplot</summary>')
 parts.append(costplot(summaries))
 parts.append('</details>')
 parts.append('<p class="muted">Manual workflow controls the number of calls for searched workflows. It does not exactly match generated token counts; inspect actual cost. The 4B manual-workflow control was added afterward on the identical held-out items, without retuning. Model families differ, so small-versus-120B comparisons do not isolate parameter count.</p>')
 parts.append('<details><summary>Does workflow search beat the hand-written workflow?</summary>')
 parts.append(table(['Benchmark','Model','Searched − manual workflow','95% group interval','Selected candidate'],[[TITLES[c['bench']],esc(c['model']),colored(c['delta_manual_workflow']),f"[{100*c['delta_manual_ci'][0]:+.1f}, {100*c['delta_manual_ci'][1]:+.1f}] pp",esc(c['candidate'])] for c in summaries if c['condition']=='Searched workflow' and 'delta_manual_workflow' in c]))
 parts.append('<p>If the selected workflow is the manual_workflow seed, both conditions share exactly the same calls and predictions. In that case the search retained the seed rather than discovering a better workflow.</p></details>')
 parts.append(render_prompt_appendix(OUT, candidate, ev))
 parts.append('<details><summary>Evolution history: every candidate and validation shortlist</summary>')
 parts.append('<div class="card">'+inline(charts['evolution-search-trajectories'])+'</div>')
 parts.append('<p><b>Procedure audit:</b> the BFF child introduces an assumed “reasonable” discount rate such as 5%; unsupported numerical assumptions should be prohibited in a stronger baseline. The AlpacaFarm child makes factual correctness the highest priority, which can conflict with open-ended preference tasks. These are observable instruction changes and plausible failure risks, not experimentally isolated causes of the measured outcomes. Candidate validation enforced structure and length, but did not automatically verify semantic preservation of the task objective.</p>')
 parts.append(table(['Benchmark','Candidate','Generation','Parent','Flow','Search accuracy','Validation accuracy'],[[TITLES[b],esc(cid),c['generation'],esc(str(c['parent'])),c['flow'],pct(next((z['accuracy'] for z in search if z['bench']==b and z['candidate']==cid and z['phase']=='search'),None)),pct(next((z['accuracy'] for z in search if z['bench']==b and z['candidate']==cid and z['phase']=='validation'),None))] for b,cs in candidate.items() for cid,c in cs.items()]))
 parts.append('<p>Each generation proposes one single-call child and one two-call child. The optimizer sees up to three search errors and one correct control per parent, plus search scores. Candidates can adapt to a small search set; one split and two generations do not estimate search-seed variability.</p></details>')
 parts.append('<details><summary>Shared errors, response order, and cached expert comparisons</summary>')
 parts.append(table(['Benchmark','Model','Procedure','All-8-wrong items / groups','Shared errors repaired','Unanimous-correct spoils','Order consistency'],[[TITLES[c['bench']],esc(c['model']),c['condition'],f"{c['shared_error_n']} / {c['shared_error_groups']}",c['shared_error_repairs'],f"{c['unanimous_correct_spoils']} / {c['unanimous_correct_n']}",pct(c['order_consistency'])] for c in summaries]))
 parts.append('<p>Shared errors require all eight historical cached verdicts to parse, agree, and disagree with the label. BFF has only one such pair, shown in both orders, so its two repair opportunities are not independent examples. Missing cache verdicts remain missing. Order consistency requires valid decisions in both orders and the same underlying response choice; invalid verdicts count inconsistent.</p>')
 parts.append(table(['Benchmark','Historical expert','Cached accuracy on same held-out items','Fresh 120B standard'],[[TITLES[b],next(c['cached_expert'] for c in summaries if c['bench']==b),pct(next(c['cached_expert_accuracy'] for c in summaries if c['bench']==b)),pct(next(c['large_accuracy'] for c in summaries if c['bench']==b))] for b in TITLES]))
 parts.append('<p><b>Why fresh differs from cached:</b> BFF fresh 120B is 38/48 (79.2%) versus cached 35/48 (72.9%): three repaired presentations, no spoils. One repaired presentation had an unparseable cached verdict; two changed decisions. Historical BFF prompts presented two full conversations, while fresh prompts present a question/history block derived from the first conversation plus both final responses. Prompt, output format and context representation differ, so this comparison cannot isolate a cause or measure evolution. AlpacaFarm compares fresh 120B (57/80, 71.25%) with cached DeepSeek-V3.1 (56/80, 70%): 12 rescues and 11 spoils, a net one presentation. It is also a different-model comparison.</p></details>')
 parts.append('<details><summary>Output schema, parsing, and development corrections</summary>')
 parts.append(table(['Artifact','Main fields','Purpose'],[['Candidate genome','family, flow, first, final, parent, generation','Versioned rubric and execution structure'],['Model verdict','final_decision, rationale, checks, uncertainty','Decision and supporting evidence'],['Evaluation record','candidate, model, group, gold, pred, call_hashes, cost','Local scoring and provenance'],['Raw request/response','messages, renderer, tokens, latency, price','Resumable inference and full output preservation']]))
 parts.append('<pre>'+esc(json.dumps({'final_decision':'A','rationale':'Decisive evidence','checks':['Concrete check'],'uncertainty':'Remaining issue or none'},indent=2))+'</pre>')
 parts.append('<ul><li><b>Decision validity and JSON validity are separate.</b> Parse the JSON first, repair illegal backslash escapes deterministically if needed, then recover a unique, unambiguous first final_decision field if explanation JSON is malformed. Missing/ambiguous verdicts count incorrect. No reference label is used for recovery.</li><li><b>Setup correction 1:</b> the initial 9B output often omitted A/B when checks came first. A development-only attempt was stopped and the verdict moved to the first field.</li><li><b>Setup correction 2:</b> explanation arrays were sometimes malformed even with a clear verdict. Decision recovery was fixed before held-out evaluation; search/selection restarted using cached raw calls. Superseded outputs and unsuccessful optimizer paths remain saved and charged in total cost.</li></ul>')
 parts.append(table(['Benchmark','Model','Procedure','Valid verdict','Strict JSON','Field recovery','Escape repair','All stages clean'],[[TITLES[c['bench']],esc(c['model']),c['condition'],pct(c['valid_decision']),pct(c['strict_json']),c['recovered'],c['escaped_repaired'],pct(c['clean'])] for c in summaries]))
 parts.append('</details><details><summary>Spending and reproducibility</summary>')
 parts.append(f'<ul><li><b>Known total:</b> ${known:.4f}, including ${prelim["known_cost"]:.4f} for the initial development attempt. Active cache contains {len(raw):,} saved calls, including reused calls from the second attempt.</li><li><b>Unresolved cancellation charges:</b> at most ${allowance:.4f}; conservative total upper bound <b>${known+allowance:.2f}</b>, below $15. This is token-based list-price accounting, not a reconciled provider invoice.</li><li><b>Optimizer calls:</b> {sum(r["meta"]["phase"]=="optimizer" for r in raw.values())}, ${sum(r["cost"] for r in raw.values() if r["meta"]["phase"]=="optimizer"):.4f}. Search, selection, obsolete paths and final evaluation are included in total experiment cost. Deployment costs in the tables include only the selected procedure’s runtime calls.</li><li><b>Settings:</b> temperature 0, seed 0; Qwen final/evidence caps 2,048/1,536 tokens, GPT-OSS 4,096 including reasoning. No cache discounts assumed. Provider input/output prices per million: 9B $0.30/$0.807; 4B $0.33/$1.005; 120B $0.33/$0.84.</li><li><b>Local artifacts:</b> <code>experiments/judge_evolution/results/baseline_v3/</code> includes frozen partitions, raw requests and token sequences, every evaluation, candidate histories, freeze gate, selected instructions, schemas, item metrics and uncertainty. Earlier attempts are preserved in baseline_v1/v2.</li></ul></details>')
 parts.append('<details><summary>Illustrative workflow rescues and spoils</summary><p>First available rescue and spoil in saved item order for the searched 9B workflow. These examples illustrate reported evidence; they are not a representative qualitative audit or proof of the model’s internal reasoning.</p>')
 for b in TITLES:
  flowid=frozen[b]['winners']['workflow']['id'];q=[r for r in ev if r['phase']=='test' and r['bench']==b and r['model']=='qwen3.5-9b' and r['candidate']==flowid];baseline={r['item_key']:r for r in ev if r['phase']=='test' and r['bench']==b and r['model']=='qwen3.5-9b' and r['candidate']=='standard'}
  for label,condition in [('Rescue',lambda r:r['correct'] and not baseline[r['item_key']]['correct']),('Spoil',lambda r:not r['correct'] and baseline[r['item_key']]['correct'])]:
   case=next((r for r in q if condition(r)),None)
   if case is None:continue
   item=items[(b,case['item_key'])];evidence=raw[case['call_hashes'][0]]['response']['outputs'][0]['text'];final=raw[case['call_hashes'][-1]]['response']['outputs'][0]['text'];decision=lambda v:'A' if v==1 else 'B' if v==0 else 'invalid'
   parts.append(f'<div class="card"><b class="{"green" if label=="Rescue" else "red"}">{TITLES[b]} · {label}</b><p><code>{esc(case["item_key"])}</code></p><p>{esc(item["question"][:1100])}</p><p>Human label: <b>{decision(case["gold"])}</b>; standard: {decision(baseline[case["item_key"]]["pred"])}; workflow: <b>{decision(case["pred"])}</b>.</p><p><b>Evidence stage</b></p><blockquote>{esc(evidence[:1300])}</blockquote><p><b>Final output</b></p><pre>{esc(final[:1600])}</pre></div>')
 parts.append('</details>')
 if (OUT/'c2_4b_completion/completion.json').exists():
  completion=read(OUT/'c2_4b_completion/completion.json')
  parts.append('<h2>Completed 4B manual-workflow control</h2><ul>')
  for b in TITLES:
   manual=next(c for c in summaries if c['bench']==b and c['model']=='qwen3.5-4b' and c['condition']=='Manual workflow');evolved=next(c for c in summaries if c['bench']==b and c['model']=='qwen3.5-4b' and c['condition']=='Searched workflow');ci=evolved['delta_manual_ci']
   parts.append(f'<li><b>{TITLES[b]}:</b> manual {pct(manual["accuracy"])} → evolved {pct(evolved["accuracy"])}; difference {colored(evolved["delta_manual_workflow"])}, 95% group interval [{pp(ci[0])}, {pp(ci[1])}].</li>')
  parts.append(f'<li>Added afterward on the identical held-out items, without retuning: {completion["new_evaluation_records"]} predictions, {completion["new_unique_calls"]} unique calls and ${completion["new_cost"]:.4f} additional token cost. This completes an omitted control; it is exploratory, not independent confirmation. All prior predictions and frozen procedures are preserved.</li></ul>')
 parts.append('<h2>Interpretation and next steps</h2><ul><li><b>Use this as an operational baseline.</b> A searched one-call skill is prompt optimization; the workflow search changes only a restricted two-step program.</li><li><b>Evidence for evolution requires improvement over the manual seeds and fixed workflow,</b> not just over the standard prompt. Evidence for efficient small judges also requires inspecting the large-model accuracy and actual costs.</li><li><b>Transfer scope:</b> each benchmark evolved its own procedure; this tests model transfer, not cross-domain transfer.</li><li><b>Before stronger claims:</b> repeat search seeds, expand the number of source groups, compare with established optimizers, and evaluate on new confirmation data. Correcting shared errors or transferring to 4B would be useful evidence, not proof of novelty or a causal account of model reasoning.</li></ul>')
 parts.append('''<details><summary>Verified references and project record</summary><ul><li>Exportable figures: <a href="../experiments/judge_evolution/results/baseline_v3/figures/bffpair-before-after.svg">BFF before/after SVG</a>, <a href="../experiments/judge_evolution/results/baseline_v3/figures/alpacafarm-before-after.svg">AlpacaFarm before/after SVG</a>, <a href="../experiments/judge_evolution/results/baseline_v3/figures/evolution-search-trajectories.svg">evolution trajectory SVG</a>. PNG copies are saved alongside these.</li><li>Saved artifacts: <a href="../experiments/judge_evolution/results/baseline_v3/report_metrics.json">metrics JSON</a>, <a href="../experiments/judge_evolution/results/baseline_v3/condition_metrics.csv">condition metrics CSV</a>, <a href="../experiments/judge_evolution/results/baseline_v3/artifact_schemas.json">artifact schemas</a>, <a href="../experiments/judge_evolution/results/baseline_v3/heldout_scores.csv">item predictions</a>.</li><li><a href="https://app.notion.com/p/4130d7b14b738198afdff2547bd0b0c3">Experiment record under AC297r ideas</a>.</li><li><a href="https://aclanthology.org/2024.lrec-main.237/">AutoCalibrate — LREC-COLING 2024</a>: automatic evaluator criteria calibration.</li><li><a href="https://proceedings.mlr.press/v235/fernando24a.html">Promptbreeder — ICML 2024</a>: evolutionary prompt optimization.</li><li><a href="https://aclanthology.org/2024.naacl-long.462/">Branch-Solve-Merge — NAACL 2024</a>: decomposed evaluation; important fixed-workflow prior art.</li><li><a href="https://proceedings.iclr.cc/paper_files/paper/2025/hash/5492ecbce4439401798dcd2c90be94cd-Abstract-Conference.html">AFlow — ICLR 2025</a>: automated workflow search. This bounded baseline does not reproduce its MCTS algorithm.</li><li><a href="https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/">Tinker pricing</a>, checked November 9 2026.</li></ul></details><footer>Generated offline from saved artifacts. All held-out conditions are reported; malformed outputs, abandoned development paths, and their costs remain visible.</footer></main></html>''')
 REPORT.write_text('\n'.join(parts));dump(OUT/'completion_audit.json',dict(complete=True,required_test_predictions=len(required),observed_test_predictions=len(observed),source_hashes_unchanged=all(hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in m['source_hashes'].items()),report_sha256=hashlib.sha256(REPORT.read_bytes()).hexdigest(),total_cost_upper_bound=known+allowance))
 print(json.dumps({'report':str(REPORT),'known_total':known,'upper_bound':known+allowance,'saved_calls':len(raw)},indent=2))

def costplot(rows):
 colors=METHOD_COLORS;out=['<div class="card"><svg viewBox="0 0 1000 355" role="img" aria-label="Held-out accuracy versus inference cost for each model and procedure">']
 for i,b in enumerate(TITLES):
  q=[c for c in rows if c['bench']==b];x0=65+495*i;xmax=max(c['mean_cost']*1000 for c in q)*1.2;ymin=max(0,np.floor((min(c['accuracy'] for c in q)-.05)*10)/10);ymax=min(1,np.ceil((max(c['accuracy'] for c in q)+.05)*10)/10);yy=lambda y:255-(y-ymin)/(ymax-ymin)*195;xx=lambda x:x0+x/xmax*365
  out.append(f'<text x="{x0}" y="25" font-size="17" font-weight="700">{TITLES[b]}</text>')
  for y in np.linspace(ymin,ymax,5):out.append(f'<line x1="{x0}" x2="{x0+365}" y1="{yy(y)}" y2="{yy(y)}" stroke="#e4e9f0"/><text x="{x0-7}" y="{yy(y)+4}" text-anchor="end" font-size="11">{100*y:.0f}%</text>')
  for x in np.linspace(0,xmax,4):out.append(f'<text x="{xx(x)}" y="276" text-anchor="middle" font-size="11">${x:.1f}</text>')
  for c in q:
   col=colors[c['condition']];x=xx(c['mean_cost']*1000);y=yy(c['accuracy']);title=f'<title>{esc(c["model"]+" · "+c["condition"])}: {pct(c["accuracy"])}; ${c["mean_cost"]*1000:.2f}/1,000</title>'
   if c['model']=='qwen3.5-9b':shape=f'<circle cx="{x}" cy="{y}" r="6" fill="{col}">{title}</circle>'
   elif c['model']=='qwen3.5-4b':shape=f'<rect x="{x-6}" y="{y-6}" width="12" height="12" fill="{col}">{title}</rect>'
   else:shape=f'<polygon points="{x},{y-7} {x-7},{y+6} {x+7},{y+6}" fill="{col}">{title}</polygon>'
   out.append(shape)
  out.append(f'<text x="{x0+180}" y="300" text-anchor="middle" font-size="12">Runtime cost per 1,000 items</text>')
 for i,(method,col) in enumerate(colors.items()):out.append(f'<text x="{45+i*245}" y="326" fill="{col}" font-size="12">● {esc(method)}</text>')
 out.append('<text x="65" y="349" fill="#607085" font-size="12">Model shapes: circle = Qwen 9B · square = Qwen 4B · triangle = GPT-OSS 120B</text></svg></div>');return ''.join(out)
if __name__=='__main__':main()
