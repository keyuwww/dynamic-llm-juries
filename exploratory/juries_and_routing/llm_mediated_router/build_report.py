"""Rebuild the self-contained validation report from frozen local artifacts; no model calls."""
import collections, itertools, json, re, sys
from pathlib import Path
from html import escape as esc
import numpy as np
import pandas as pd
from run import HERE, ROOT, dump, parse, load_data, JUDGES
from benchmark_coverage import render_coverage
OUT=HERE/'results/validation_v1'
REPORT=ROOT/'reports/llm-mediated-router-validation.html'
TITLE={'bffpair':'BFF pairwise','alpacafarm':'AlpacaFarm'}
PCT=lambda x:f'{100*x:.1f}%'
PP=lambda x:f'{100*x:+.1f}'
def ci(d,values):
 g=pd.DataFrame({'g':d.group,'v':values}).groupby('g').v.agg(['sum','count']);rng=np.random.default_rng(19);ix=rng.integers(0,len(g),(5000,len(g)));bs=g['sum'].values[ix].sum(1)/g['count'].values[ix].sum(1)
 return np.percentile(bs,[2.5,97.5]).tolist()
def table(head,rows,cls=''):
 return f'<div class="scroll"><table class="{cls}"><thead><tr>'+''.join(f'<th>{h}</th>' for h in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in r)+'</tr>' for r in rows)+'</tbody></table></div>'
def pill(x):return f'<b class="{"green" if x>0 else "red" if x<0 else "muted"}">{PP(x)} pp</b>'
def main():
 manifest=json.loads((OUT/'manifest.json').read_text());cfg=manifest['config'];mapping=cfg['mapping'];raw={r['request_hash']:r for r in map(json.loads,(OUT/'responses.jsonl').open())};cases=manifest['cases'];rows=[];select=[];pairs=[];case_by={}
 cache_status={(b,x['key']):{j:bool(r['source_parsed']) for j,r in x['judges'].items()} for b in TITLE for x in load_data(b)}
 for c in cases:
  if c['request_hash'] not in raw:continue
  r=raw[c['request_hash']];p=parse(r['response']['outputs'][0]['text'],c);v=c['verdicts'];g=c['gold'];obj=p.get('parsed',{});ident=(c['bench'],c['seed'],c['n_examples'],c['item_key']);case_by[ident]=(c,r,p)
  combos=list(itertools.combinations(v,3));randomacc=np.mean([int(sum(v[j] for j in z)>=2)==g for z in combos]);ids=[x['judge_id'] for x in obj.get('top_three_judges',[])];quotes=[x.get('quote','') for x in obj.get('top_three_judges',[])];norm=lambda s:' '.join(s.split())
  row={k:c[k] for k in ['bench','seed','n_examples','item_key','group','pair_id','order','gold']};row.update(pred=p['pred'],top1=p['top1'],panel=p['panel'],base=v[c['best_judge']],oss120=v[next(j for j,m in mapping.items() if m=='gpt-oss-120b')],majority=int(sum(v.values())>4),fixed_panel=int(sum(v[j] for j in c['fixed_panel'])>=2),random3=randomacc,oracle=any(z==g for z in v.values()),unanimous=len(set(v.values()))==1,valid=p['valid'],clean=r['response']['outputs'][0]['clean'],quote_exact=sum(p['quote_valid']),quote_normalized=sum(bool(q) and norm(q) in norm(c['rationales'][j]) for q,j in zip(quotes,ids)),n_in=r['response']['n_in'],n_out=r['response']['n_out'],cost=r['cost'],judge_cost=c['judge_cost'],latency=r['response']['latency'],selected='|'.join(sorted(ids)),skills='|'.join(obj.get('required_skills',[])))
  row['all_cached_parsed']=all(cache_status[(c['bench'],c['item_key'])].values())
  row['baseline_cached_parsed']=cache_status[(c['bench'],c['item_key'])][mapping[c['best_judge']]]
  for j in v:row[mapping[j]]=v[j]
  rows.append(row)
  for rank,j in enumerate(ids,1):
   select.append(dict(bench=c['bench'],seed=c['seed'],n_examples=c['n_examples'],group=c['group'],judge=mapping[j],rank=rank,correct=v[j]==g,skills=row['skills']))
  for ja,jb in itertools.combinations(v,2):
   if ids:
    n_a=sum(v[j] for j in ids);matched=[z for z in combos if sum(v[j] for j in z)==n_a];expected=np.mean([ja in z and jb in z for z in matched])
    pairs.append(dict(bench=c['bench'],judge_a=mapping[ja],judge_b=mapping[jb],selected=ja in ids and jb in ids,matched_random=expected))
 d=pd.DataFrame(rows);d.to_csv(OUT/'detailed_results.csv',index=False);sd=pd.DataFrame(select);sd.to_csv(OUT/'judge_selections.csv',index=False);pd.DataFrame(pairs).to_csv(OUT/'co_selection.csv',index=False)
 conditions=[];splits=[];orders=[];profiles=[];stability=[]
 for (b,n),q in d.groupby(['bench','n_examples']):
  acc={k:float((q[k]==q.gold).mean()) for k in ['pred','top1','panel','base','oss120','majority','fixed_panel']};delta=(q.pred==q.gold).astype(int)-(q.base==q.gold).astype(int)
  un=q[q.unanimous];dis=q[q.pred!=q.panel];base0=d[(d.bench==b)&(d.n_examples==0)];joined=q.merge(base0[['seed','item_key','pred']],on=['seed','item_key'],suffixes=('','_zero'));demodelta=(joined.pred==joined.gold).astype(int)-(joined.pred_zero==joined.gold).astype(int)
  condition=dict(bench=b,n_examples=int(n),n=len(q),unique_items=q.item_key.nunique(),groups=q.group.nunique(),**acc,random3=float(q.random3.mean()),oracle=float(q.oracle.mean()),delta=float(delta.mean()),delta_ci=ci(q,delta),macro_group_delta=float(pd.DataFrame({'g':q.group,'v':delta}).groupby('g').v.mean().mean()),demo_delta=float(demodelta.mean()),demo_delta_ci=ci(joined,demodelta),rescues=int(((q.pred==q.gold)&(q.base!=q.gold)).sum()),spoils=int(((q.pred!=q.gold)&(q.base==q.gold)).sum()),panel_overrides=len(dis),panel_rescues=int(((q.pred==q.gold)&(q.panel!=q.gold)).sum()),panel_spoils=int(((q.pred!=q.gold)&(q.panel==q.gold)).sum()),unanimous_n=len(un),unanimous_rescues=int(((un.pred==un.gold)&(un.base!=un.gold)).sum()),unanimous_spoils=int(((un.pred!=un.gold)&(un.base==un.gold)).sum()),valid=float(q.valid.mean()),quote_exact=float(q.quote_exact.sum()/max(1,3*q.valid.sum())),quote_normalized=float(q.quote_normalized.sum()/max(1,3*q.valid.sum())),mean_cost=float(q.cost.mean()),mean_deploy_cost=float((q.cost+q.judge_cost).mean()))
  conditions.append(condition)
  complete=q[q.all_cached_parsed];condition['all_cached_parsed_n']=len(complete);condition['all_cached_parsed_delta']=float(((complete.pred==complete.gold).astype(int)-(complete.base==complete.gold).astype(int)).mean()) if len(complete) else None
  condition['baseline_original_invalid_wrong']=float(((q.base==q.gold)&q.baseline_cached_parsed).mean())
  best_sample=max(mapping.values(),key=lambda model:float((q[model]==q.gold).mean()));condition['hindsight_best_judge']=best_sample;condition['hindsight_best_accuracy']=float((q[best_sample]==q.gold).mean())
  for seed,z in q.groupby('seed'):splits.append(dict(bench=b,n_examples=int(n),seed=int(seed),n=len(z),pred=float((z.pred==z.gold).mean()),base=float((z.base==z.gold).mean()),top1=float((z.top1==z.gold).mean()),panel=float((z.panel==z.gold).mean())))
  o=q.pivot(index=['seed','pair_id'],columns='order',values=['pred','top1','panel','base']).dropna();oo=dict(bench=b,n_examples=int(n),pairs=len(o))
  for k in ['pred','top1','panel','base']:oo[k]=float((o[(k,0)]!=o[(k,1)]).mean()) if len(o) else None
  orders.append(oo)
  for skill in sorted(set(s for ss in q.skills for s in ss.split('|') if s)):
   z=q[q.skills.map(lambda ss:skill in ss.split('|'))]
   for jj,model in mapping.items():
    selected=sd[(sd.bench==b)&(sd.n_examples==n)&(sd.judge==model)&sd.skills.map(lambda ss:skill in ss.split('|'))]
    profiles.append(dict(bench=b,n_examples=int(n),skill=skill,judge=model,n=len(z),selection_rate=len(selected)/len(z),correct=float((z[model]==z.gold).mean()),selected_correct=float(selected.correct.mean()) if len(selected) else None))
  if n:
   sets=joined.apply(lambda r:len(set(r.selected.split('|'))&set(base0[(base0.seed==r.seed)&(base0.item_key==r.item_key)].iloc[0].selected.split('|')))/3,axis=1)
   stability.append(dict(bench=b,n_examples=int(n),mean_overlap_with_zero=float(sets.mean())))
 pd.DataFrame(splits).to_csv(OUT/'split_metrics.csv',index=False);pd.DataFrame(profiles).to_csv(OUT/'skill_profiles.csv',index=False)
 pilot=HERE/'results/feasibility_v1';pilotraw=[] if globals().get('MATCHED_MODE',False) else list(map(json.loads,(pilot/'responses.jsonl').open()));pilotcost=sum(r['cost'] for r in pilotraw);cost=sum(r['cost'] for r in raw.values());status=json.loads((OUT/'run_status.json').read_text());preflight=json.loads((OUT/'preflight.json').read_text())
 metrics=dict(complete=len(raw)==len({c['request_hash'] for c in cases}),planned_appearances=len(cases),completed_appearances=len(d),unique_requests=len(raw),conditions=conditions,split_metrics=splits,order_consistency=orders,stability=stability,validation_cost=cost,feasibility_cost=pilotcost,unrecorded_failure_allowance=.01,total_known_cost=cost+pilotcost,price_basis=cfg,invalid=int((~d.valid).sum()),truncated=int((~d.clean).sum()),unique_groups={b:int(q.group.nunique()) for b,q in d.groupby('bench')})
 dump(OUT/'report_metrics.json',metrics)
 # Concise overview with expandable supporting analyses.
 parts=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LLM-mediated judge routing — validation</title><style>
 :root{--ink:#172536;--blue:#2258b7;--green:#087d61;--red:#b43d47;--muted:#607085;--line:#dce4ed}*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:var(--ink);font:15px/1.6 system-ui,sans-serif}main{max-width:1120px;margin:auto;padding:40px 24px 64px}h1{font-size:34px;line-height:1.2;margin:12px 0}h2{font-size:22px;margin:32px 0 12px}h3{font-size:17px}p{margin:9px 0}a{color:var(--blue)}u{text-decoration-color:#86a9f0;text-underline-offset:4px}b{font-weight:700}.eyebrow{font-size:12px;font-weight:800;letter-spacing:.14em;color:var(--blue);text-transform:uppercase}.card,details{background:white;border:1px solid var(--line);border-radius:14px;padding:20px;margin:15px 0}.banner{border-left:5px solid var(--blue);background:#eaf1ff}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.stats .card{margin:8px 0}.num{font-size:26px;font-weight:750}.muted,small{color:var(--muted)}.green{color:var(--green)}.red{color:var(--red)}.blue{color:var(--blue)}ul{padding-left:22px}li{margin:6px 0}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:#50627a;background:#f5f8fc}th,td{padding:10px;border-bottom:1px solid var(--line);white-space:nowrap}td:first-child{font-weight:650}.flow{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.node{padding:12px;border:1px solid var(--line);border-radius:8px;background:#eef2f7}.new{background:#e4edff;border-color:#7d9ddd}summary{font-weight:700;cursor:pointer}blockquote{margin:12px 0;padding-left:14px;border-left:3px solid #90acd3;font-size:14px}.tag{display:inline-block;background:#eef3fb;border-radius:5px;padding:2px 7px;font-size:12px;margin:2px}svg{width:100%;height:auto}code{overflow-wrap:anywhere;font-size:12px}footer{font-size:12px;color:var(--muted);margin-top:26px}@media(max-width:700px){main{padding:22px 14px}.stats{grid-template-columns:1fr 1fr}h1{font-size:28px}}@media print{body{background:white}main{padding:0}details{break-inside:avoid}.card{break-inside:avoid}}
 </style><main><div class="eyebrow">AC297r ideas · validation experiment · 9 November 2026</div><h1>Can an LLM choose better judges?</h1><p class="muted">GPT-OSS-120B reads eight cached judgments, ranks three judges, and makes its own final A/B decision.</p>''']
 if (HERE/'results/matched_original_prompt_v2/manifest.json').exists() and not globals().get('MATCHED_MODE',False):
  parts.append('<div class="card banner"><b>Prompt-matched revision prepared, not yet run.</b> The results below use the original routing prompt. Version 2 now embeds the exact original benchmark judging prompt in both zero-example and few-example conditions, for every current item and demonstration. BFF and MT-Bench use full original conversations. Only the original VERDICT-line output instruction is superseded by the router JSON contract. Existing results have not been relabeled as prompt-matched results.</div>')
  templates=json.loads((HERE/'results/matched_original_prompt_v2/original_judging_templates.json').read_text())
  parts.append('<details><summary>Prepared version 2: original judging prompts used by all router conditions</summary><p>These are the verbatim source templates; placeholders are filled with original item content. Reference answers are not supplied. The same frozen splits, demonstration IDs and example counts are retained. No paid calls have been made for this revision.</p>')
  for b,t in templates.items():parts.append('<details><summary>'+esc({'bffpair':'BFF pairwise','alpacafarm':'AlpacaFarm','judgebench':'JudgeBench','mtbhuman':'MT-Bench human'}[b])+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(t)+'</pre></details>')
  parts.append('</details>')
 parts.append(f'<div class="stats"><div class="card"><div class="num">{len(d):,}</div>evaluation appearances</div><div class="card"><div class="num">{len(raw):,}</div>unique validation calls</div><div class="card"><div class="num">${cost+pilotcost:.2f}</div>known new spend, incl. pilot</div><div class="card"><div class="num">{100*d.valid.mean():.1f}%</div>valid structured outputs</div></div>')
 parts.append('<div class="card banner"><b>Comparison with the strongest cached single judge on each sampled benchmark.</b><ul>'+''.join(f'<li><b>{TITLE[b]}:</b> final accuracy <span class="blue"><b>{100*min(c["pred"] for c in conditions if c["bench"]==b):.1f}–{100*max(c["pred"] for c in conditions if c["bench"]==b):.1f}%</b></span>, versus <b>{100*next(c["hindsight_best_accuracy"] for c in conditions if c["bench"]==b):.1f}%</b> for {esc(next(c["hindsight_best_judge"] for c in conditions if c["bench"]==b))}.</li>' for b in TITLE)+'<li>Example-count effects and split sensitivity are reported separately below; do not assume that more demonstrations improve routing.</li></ul><p><u>Exploratory validation, not confirmation.</u> Repeated presentations and overlapping splits are clustered by source group; the effective evidence is much smaller than the call count.</p></div>')
 parts.append('''<h2>Method in one minute</h2><ul><li><b>Original two pairwise benchmarks:</b> BFF finance correctness and AlpacaFarm human preference. Candidate responses and all eight existing judge rationales are reused locally.</li><li><b>Three grouped 70/30 splits</b> (seeds 0, 1, 2). Sample 25% of test groups, rounding up; retain both A/B orders and related question variants. Every condition sees the same sampled items.</li><li><b>Nested historical demonstrations:</b> BFF <span class="blue"><b>0 / 3 / 7</b></span>; AlpacaFarm <span class="blue"><b>0 / 5 / 11</b></span>. Each contains the question, A/B responses, eight judgments, human label, and correct-judge IDs. Current labels stay hidden.</li><li><b>New inference:</b> GPT-OSS-120B, 128K variant via Tinker, temperature 0, seed 0, one generation, up to 4,096 output tokens including reasoning. Fixed anonymous judge IDs; reproducibly shuffled display order.</li><li><b>Separate selection from adjudication:</b> score the chosen top-1 verdict, top-three majority, and router’s own final verdict. The final verdict may override its panel or even a unanimous pool.</li></ul><div class="flow"><span class="node">Local A/B item + eight cached rationales</span><span>→</span><span class="node new"><b>NEW</b> router call + historical examples</span><span>→</span><span class="node new">Ranked top 3 + final A/B + reasons</span><span>→</span><span class="node">Local scoring against hidden labels</span></div>''')
 if 'judgebench' in TITLE:
  parts.append('<div class="card banner"><b>Completed extension: JudgeBench and MT-Bench human.</b> Same router and three grouped 70/30 splits; sample 25% of test groups. Each benchmark uses 0 / 2 / 4 nested development examples. MT-Bench includes both complete conversations and compares final assistant turns. Original BFF/AlpacaFarm protocol and outputs are unchanged. These are exploratory runs on pre-existing benchmark caches, not globally untouched confirmation.</div>')
 parts.append(render_coverage(ROOT,JUDGES,OUT/'pairwise_benchmark_coverage.json',TITLE))
 parts.append('<h2>Main results</h2><p>Accuracy = agreement with benchmark labels. <b>Primary comparator: the single judge selected on development data.</b> Δ uses paired predictions; brackets show a 95% source-group bootstrap interval (5,000 resamples).</p>')
 rr=[]
 for c in conditions:
  lo,hi=c['delta_ci'];rr.append([TITLE[c['bench']],c['n_examples'],f"{c['n']} / {c['groups']}",PCT(c['base']),PCT(c['top1']),PCT(c['panel']),f"<b class='blue'>{PCT(c['pred'])}</b>",f"{pill(c['delta'])}<br><small>[{100*lo:+.1f}, {100*hi:+.1f}]</small>",f"{c['rescues']} / {c['spoils']}"])
 parts.append(table(['Benchmark','Examples','Items / groups','Dev-selected single','Chosen top-1','Panel 3','Final','Δ vs dev-single','Rescue / spoil'],rr))
 parts.append(accuracy_plot(conditions))
 parts.append('<p class="muted">Items count repeated appearances across splits; groups count unique source clusters. Intervals are descriptive, conditional on these frozen splits and demonstrations, and are not corrected for multiple conditions.</p>')
 parts.append('<p><b>Implementation caveat:</b> historical records without a parsed verdict were defaulted to B in the frozen prompts and baselines. The baseline details include an all-eight-parsed sensitivity analysis; confirmation should use explicit missing-verdict handling.</p>')
 parts.append('<h2>What changed after selecting a panel?</h2>')
 rr=[]
 for c in conditions:
  rr.append([TITLE[c['bench']],c['n_examples'],pill(c['pred']-c['panel']),f"{c['panel_rescues']} / {c['panel_spoils']}",f"{c['unanimous_rescues']} / {c['unanimous_spoils']}",f"{c['unanimous_n']}",f"{pill(c['demo_delta'])}<br><small>[{100*c['demo_delta_ci'][0]:+.1f}, {100*c['demo_delta_ci'][1]:+.1f}]</small>"])
 parts.append(table(['Benchmark','Examples','Final − panel','Panel rescues / spoils','Unanimous rescues / spoils','Unanimous items','Final − zero-shot'],rr))
 parts.append('<p><b>Reading this table:</b> panel gains reflect judge selection; final-minus-panel gains reflect adjudication. Unanimous repairs exceed the ceiling of a selector constrained to choose an existing verdict. They do not establish that routing alone caused the gain.</p>')
 parts.append('<details><summary>Other baselines and split sensitivity</summary>')
 parts.append(table(['Benchmark','Examples','Strongest single on sample (hindsight)','Accuracy','Final − sample-best'],[[TITLE[c['bench']],c['n_examples'],esc(c['hindsight_best_judge']),PCT(c['hindsight_best_accuracy']),pill(c['pred']-c['hindsight_best_accuracy'])] for c in conditions]))
 parts.append('<p class="muted">The sample-best judge is selected with test-label hindsight, so it is a descriptive stronger target rather than a deployable selection policy. The development-selected comparator remains primary.</p>')
 rr=[]
 for c in conditions:rr.append([TITLE[c['bench']],c['n_examples'],PCT(c['oss120']),PCT(c['majority']),PCT(c['fixed_panel']),PCT(c['random3']),PCT(c['oracle']),pill(c['macro_group_delta'])])
 parts.append(table(['Benchmark','Examples','Cached GPT-OSS-120B','Majority 8','Dev-best fixed 3','Random 3 (expected)','Any-correct oracle','Macro-group Δ'],rr))
 parts.append('<p class="muted">Majority ties choose B. Random-3 averages all 56 possible panels per item. The any-correct oracle can pick the correct cached verdict with hindsight; it is a bound on verdict selection, not on fresh adjudication. Macro-group Δ gives each source group equal weight; the primary score weights presentations.</p>')
 parts.append('<p><b>Cached parsing limitation:</b> cache presence was required, but some historical records have no parsed verdict. The frozen request builder mapped these to B. This operational default affects prompts and replay baselines; it is not evidence of judge preference. No paid calls were rerun. The sensitivity below excludes every item with any unparsed cached judge.</p>')
 parts.append(table(['Benchmark','Examples','All-8-parsed items','Final − single, parsed-only','Single accuracy, original invalid=wrong'],[[TITLE[c['bench']],c['n_examples'],c['all_cached_parsed_n'],pill(c['all_cached_parsed_delta']),PCT(c['baseline_original_invalid_wrong'])] for c in conditions]))
 parts.append(table(['Benchmark','Examples','Seed','Items','Best single','Final','Δ'],[[TITLE[x['bench']],x['n_examples'],x['seed'],x['n'],PCT(x['base']),PCT(x['pred']),pill(x['pred']-x['base'])] for x in splits]))
 parts.append('<p>Development-selected baseline models: '+esc('; '.join(f"{TITLE[s['bench']]} seed {s['seed']}: {s['best']}" for s in manifest['splits']))+'. Fixed panels are selected from all 56 combinations using development accuracy.</p></details>')
 parts.append('<details><summary>Interpretability: which judges were selected?</summary><p>Ranks reflect <b>perceived usefulness</b>, not verified expertise. Frequencies pool the three conditions and overlapping splits.</p>')
 for b in TITLE:
  ss=sd[sd.bench==b];q=d[d.bench==b];nvalid=int(q.valid.sum());rr=[]
  for model in mapping.values():
   z=ss[ss.judge==model];ranks=[float((z['rank']==r).sum()/max(1,nvalid)) for r in [1,2,3]];rr.append([esc(model)]+[f'<span style="background:rgba(37,99,235,{.05+.7*v:.2f});padding:4px 8px">{PCT(v)}</span>' for v in ranks]+[PCT(len(z)/max(1,nvalid)),PCT(float((q[model]==q.gold).mean())),PCT(float(z.correct.mean())) if len(z) else '—'])
  parts.append(f'<h3>{TITLE[b]}</h3>'+table(['Judge','Rank 1','Rank 2','Rank 3','Any rank','All-item correctness','When selected'],rr))
 parts.append('<p>Mean fraction of panel members retained versus zero-shot: '+esc('; '.join(f"{TITLE[s['bench']]} {s['n_examples']}-shot: {PCT(s['mean_overlap_with_zero'])}" for s in stability))+'. Skill-conditioned correctness and matched-verdict co-selection are saved in the detailed CSVs for future profile/evolutionary methods.</p></details>')
 parts.append('<details><summary>Response-order checks, output quality, and cost</summary>')
 parts.append(table(['Benchmark','Examples','Paired presentations','Final consistency','Top-1 consistency','Panel consistency','Single consistency'],[[TITLE[x['bench']],x['n_examples'],x['pairs'],PCT(x['pred']),PCT(x['top1']),PCT(x['panel']),PCT(x['base'])] for x in orders]))
 parts.append(f'<ul><li><b>Invalid outputs:</b> {metrics["invalid"]} of {len(d)} appearances; use the predeclared dev-best judge fallback. <b>Unclean/truncated:</b> {metrics["truncated"]}. Order consistency means the same underlying answer is selected after swapping A/B.</li><li><b>Evidence fidelity:</b> {PCT(d.quote_exact.sum()/max(1,3*d.valid.sum()))} of cited quotes match exactly; {PCT(d.quote_normalized.sum()/max(1,3*d.valid.sum()))} after whitespace normalization. Nonmatches can be paraphrases or unsupported citations and need inspection.</li><li><b>Known spending:</b> validation ${cost:.4f}; ten development feasibility calls ${pilotcost:.4f}. One initial returned feasibility response was lost to a local SDK serialization error; its unknown charge is conservatively allowed up to $0.01. Total known spend plus allowance: <b>${cost+pilotcost+.01:.2f}</b>.</li><li><b>Token usage:</b> {sum(r["response"]["n_in"] for r in raw.values()):,} input and {sum(r["response"]["n_out"] for r in raw.values()):,} output tokens, including reasoning. Input $0.33/M, output $0.84/M; no cache discount assumed. Maximum input {preflight["max_input"]:,} tokens.</li><li><b>Latency:</b> median {d.latency.median():.1f}s, 95th percentile {d.latency.quantile(.95):.1f}s per evaluation appearance; concurrency 16. Every successful unique response is cached.</li></ul>')
 parts.append(table(['Benchmark','Examples','Router $ / 1,000 items','All 8 judges + router $ / 1,000'],[[TITLE[c['bench']],c['n_examples'],f"${1000*c['mean_cost']:.2f}",f"${1000*c['mean_deploy_cost']:.2f}"] for c in conditions]))
 parts.append('<p class="muted">Deployment cost includes the historical cached judging cost as recorded, plus the router. It is a replay estimate; this experiment pays only new router calls. This after-judgment design cannot save first-stage judging cost because it reads all eight judges.</p></details>')
 parts.append('<details><summary>Illustrative rescues and spoils</summary><p>Deterministically selected first examples at the largest demonstration count, one rescue and one spoil per benchmark where available. These are illustrations, not a representative audit; rationales are reported reasons, not causal explanations.</p>')
 for b in TITLE:
  q=d[(d.bench==b)&(d.n_examples==max(cfg['counts'][b]))]
  for name,mask in [('Rescue',(q.pred==q.gold)&(q.base!=q.gold)),('Spoil',(q.pred!=q.gold)&(q.base==q.gold))]:
   if not mask.any():continue
   row=q[mask].iloc[0];c,r,p=case_by[(b,row.seed,row.n_examples,row.item_key)];obj=p.get('parsed',{});req=json.loads((OUT/'requests.json').read_text())[c['request_hash']]['messages'][-1]['content'];current=req.split('CURRENT ITEM (no human label supplied)\n')[-1];question=current.split('RESPONSE A\n')[0].removeprefix('QUESTION\n')
   parts.append(f'<div class="card"><b class="{"green" if name=="Rescue" else "red"}">{TITLE[b]} · {name}</b><p><code>{esc(row.item_key)}</code> · seed {row.seed} · {row.n_examples} examples</p><p><b>Question:</b> {esc(question[:1400])}</p><p>Human: <b>{"A" if row.gold else "B"}</b> · Single: {"A" if row.base else "B"} · Panel: {"A" if row.panel else "B"} · Final: <b>{"A" if row.pred else "B"}</b></p>')
   for member in obj.get('top_three_judges',[]):parts.append(f'<p><b>#{member["rank"]} {esc(mapping[member["judge_id"]])}</b>: {esc(member.get("selection_rationale",""))}</p><blockquote>{esc(member.get("quote",""))}</blockquote>')
   parts.append('<p><b>Final rationale:</b> '+esc(obj.get('final_rationale','Invalid output; baseline fallback.'))+'</p><p><b>Limitations stated:</b> '+esc(obj.get('evidence_limitations',''))+'</p></div>')
 parts.append('</details><h2>What this supports—and what remains open</h2><ul>'+takeaways(conditions)+'<li><b>Next confirmatory test:</b> freeze one condition and evaluate on globally untouched groups. Exclude every source group used in this validation or prompt tuning; overlapping split appearances are not independent replications.</li><li><b>Mechanism tests:</b> compare no-rationale, identity permutation, and direct adjudication with matched prompts. Without these controls, improvements cannot be assigned specifically to capability learning, judge selection, or extra reasoning/context.</li></ul>')
 parts.append('''<details><summary>Reproducibility and references</summary><ul><li><b>Local artifacts:</b> frozen manifest and requests, raw response token sequences, parsed JSON, costs and latency, item-level scores, split metrics, skill profiles, and co-selection CSVs under <code>experiments/llm_mediated_router/results/validation_v1</code> (original), <code>pairwise_extension_v1</code> (new runs), and <code>validation_combined_v1</code> (merged analysis). Pilot artifacts are separate in <code>feasibility_v1</code>. No test-label feedback was used to change the frozen prompt.</li><li><b>Judge pool:</b> GPT-OSS-120B/20B, DeepSeek-V3.1, Qwen3.6-35B-A3B, Qwen3.5-9B/4B, Nemotron-3-Super/Nano. Anonymous mapping and source cache hashes are in the manifest.</li><li><a href="https://app.notion.com/p/4130d7b14b738164bebdd0605c5cdd7a">Experiment plan in AC297r ideas</a></li><li><a href="https://openreview.net/pdf?id=XII0Wp1XA9">DyLAN (COLM 2024)</a>: dynamic collaboration and selection inspiration. This experiment has no agent debate, iterative pruning, or model training.</li><li><a href="https://aclanthology.org/2023.acl-long.792/">LLM-Blender (ACL 2023)</a>: ranking and fusion of model outputs; related, not the same judge-routing protocol.</li><li><a href="https://proceedings.iclr.cc/paper_files/paper/2025/hash/5434be94e82c54327bb9dcaf7fca52b6-Abstract-Conference.html">Mixture-of-Agents (ICLR 2025)</a>: aggregation from multiple model responses.</li><li><a href="https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/">Tinker pricing</a>: spending estimates use the recorded price basis.</li><li><a href="https://huggingface.co/datasets/kensho/VERDICTSPairwise">VERDICTSPairwise</a> and <a href="https://github.com/tatsu-lab/alpaca_farm">AlpacaFarm</a>: benchmark provenance; this run evaluates existing local cache subsets.</li></ul></details><footer>Generated entirely from saved experiment artifacts. All conditions are reported; no claim of established methodological novelty or superiority beyond these sampled benchmarks.</footer></main></html>''')
 REPORT.parent.mkdir(exist_ok=True);REPORT.write_text('\n'.join(parts));print(json.dumps({'report':str(REPORT),'complete':metrics['complete'],'conditions':len(conditions),'known_cost':cost+pilotcost},indent=2))

def headline(cs):
 phrases=[]
 for b in TITLE:
  xs=[c for c in cs if c['bench']==b];ds=[c['delta'] for c in xs];strong=any(c['delta_ci'][0]>0 for c in xs)
  if all(v>0 for v in ds):s=f'final verdicts improve by <b>{100*min(ds):.1f}–{100*max(ds):.1f} pp</b> over the development-selected single judge'
  elif all(v<=0 for v in ds):s=f'final verdicts do not beat the development-selected single judge ({100*min(ds):+.1f} to {100*max(ds):+.1f} pp)'
  else:s=f'final-verdict differences are mixed ({100*min(ds):+.1f} to {100*max(ds):+.1f} pp)'
  phrases.append(f'<b>{TITLE[b]}:</b> {s}'+(' (at least one clustered interval excludes zero).' if strong else '; no condition’s clustered interval establishes a positive gain.'))
 return ' '.join(phrases)
def takeaways(cs):
 parts=[]
 for b in TITLE:
  xs=[c for c in cs if c['bench']==b];maxc=max(xs,key=lambda c:c['n_examples']);d=maxc['demo_delta'];lo,hi=maxc['demo_delta_ci'];s='supports an improvement in this validation' if lo>0 else 'does not establish an improvement' if hi>=0 else 'shows a decrease in this validation'
  parts.append(f'<li><b>{TITLE[b]} demonstrations:</b> {maxc["n_examples"]} versus zero changes final accuracy by {pill(d)}; interval [{100*lo:+.1f}, {100*hi:+.1f}] pp {s}.</li>')
 panels=[c['panel']-c['base'] for c in cs];finals=[c['pred']-c['panel'] for c in cs]
 parts.append(f'<li><b>Selection versus adjudication:</b> selected-panel differences versus single range from {100*min(panels):+.1f} to {100*max(panels):+.1f} pp; final adjudication changes panel accuracy by {100*min(finals):+.1f} to {100*max(finals):+.1f} pp. Keep these mechanisms separate in future work.</li>')
 return ''.join(parts)
def accuracy_plot(cs):
 out=['<div class="card"><svg viewBox="0 0 1000 650" role="img" aria-label="Accuracy by demonstration count for final verdict, selected panel, development-selected judge, and strongest single judge on the sample">'];colors={'pred':'#2258b7','panel':'#0b8b71','base':'#8994a6','hindsight_best_accuracy':'#b87a18'}
 for ix,b in enumerate(TITLE):
  out.append(f'<g transform="translate(0,{(ix//2)*300})">')
  x0=65+(ix%2)*495;xs=sorted([c for c in cs if c['bench']==b],key=lambda c:c['n_examples']);low=max(0,min(c[k] for c in xs for k in colors)-.05);high=min(1,max(c[k] for c in xs for k in colors)+.05);low=np.floor(low*10)/10;high=np.ceil(high*10)/10
  out.append(f'<text x="{x0}" y="24" fill="#172536" font-size="17" font-weight="700">{TITLE[b]}</text>')
  yy=lambda v:255-(v-low)/(high-low)*200
  for tick in np.linspace(low,high,5):out.append(f'<line x1="{x0}" x2="{x0+375}" y1="{yy(tick)}" y2="{yy(tick)}" stroke="#e4e9f0"/><text x="{x0-8}" y="{yy(tick)+4}" text-anchor="end" fill="#607085" font-size="11">{100*tick:.0f}%</text>')
  for k,col in colors.items():
   points=' '.join(f'{x0+30+i*155},{yy(c[k])}' for i,c in enumerate(xs));out.append(f'<polyline points="{points}" fill="none" stroke="{col}" stroke-width="3" '+('stroke-dasharray="7 5"' if k in ['base','hindsight_best_accuracy'] else '')+'/>')
   for i,c in enumerate(xs):out.append(f'<circle cx="{x0+30+i*155}" cy="{yy(c[k])}" r="4" fill="{col}"/>')
  for i,c in enumerate(xs):out.append(f'<text x="{x0+30+i*155}" y="280" text-anchor="middle" font-size="12">{c["n_examples"]} examples</text>')
  out.append('</g>')
 out.append('<text x="65" y="622" fill="#2258b7" font-size="12">● Final verdict</text><text x="215" y="622" fill="#0b8b71" font-size="12">● Panel majority</text><text x="390" y="622" fill="#8994a6" font-size="12">– – Dev-selected single</text><text x="615" y="622" fill="#b87a18" font-size="12">– – Strongest single on sample</text></svg></div>');return ''.join(out)
if __name__=='__main__':main()
