"""Parsing-only reanalysis of unchanged, frozen analysis-first outputs. No API."""
import csv
import functools
import hashlib
import html
import json
import sqlite3
import zlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import single_answer_search as s
import run_rewardbench_fit as r
import prepare_rewardbench_fit as prep
import report_rewardbench_fit as oldreport
from final_verdict_parser import parse_final_verdict

BASE=prep.OUT;OUT=BASE/'analysis_first_parser_repair_v1';DEST=s.ROOT/'reports/analysis-first-parsing-repair.html'


def main():
    OUT.mkdir(exist_ok=True)
    frozen=json.loads((BASE/'global_freeze.json').read_text());states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    assert frozen['searches']=={k:s.digest(v) for k,v in states.items()}
    db=sqlite3.connect(str(BASE/'cache.sqlite'))
    @functools.lru_cache(maxsize=1024)
    def raw(h):
        rec=json.loads(zlib.decompress(db.execute('SELECT payload FROM calls WHERE hash=?',(h,)).fetchone()[0]))
        assert rec['hash']==h
        return rec['response']['outputs'][0]['text']
    exported=[];changed=[]
    def rescore(rows,bench,fold,condition):
        output=[]
        for old in rows:
            parsed=parse_final_verdict(raw(old['hash']));row=dict(old,**parsed);row['correct']=row['valid'] and row['pred']==row['gold'];output.append(row)
            if old['valid']:
                assert row['valid'] and row['pred']==old['pred'],'Minimal repair changed a previously valid prediction'
            exported.append(dict(bench=bench,fold=fold,condition=condition,item=row['item'],source_hash=row['hash'],gold=row['gold'],
                                 old_valid=old['valid'],new_valid=row['valid'],old_pred=old['pred'],new_pred=row['pred'],
                                 old_correct=old['correct'],new_correct=row['correct'],reason=row['parse_reason']))
            if (old['valid'],old['pred'])!=(row['valid'],row['pred']):changed.append(exported[-1])
        return output
    legacy_data={};fixed_data={};legacy_base={};fixed_base={}
    for bench in prep.BENCHES:
        legacy_base[bench]={};fixed_base[bench]={}
        for fold in range(5):
            legacy_base[bench][fold]={};fixed_base[bench][fold]={}
            for model in (r.JUDGE,r.OPT):
                path=r.eval_path(f'{bench}__fold{fold}__baseline',{'id':'original'},'test',model)
                rows=json.loads(path.read_text());legacy_base[bench][fold][model]=rows
                fixed_base[bench][fold][model]=rescore(rows,bench,fold,'baseline/'+model)
            for arm in prep.ARMS:
                run=f'{bench}__fold{fold}__{arm}';state=states[run]
                rows=json.loads(r.eval_path(run,state['frozen'],'test',r.JUDGE).read_text())
                legacy_data[run]={'test':rows};fixed_data[run]={'test':rescore(rows,bench,fold,arm)}
    effects={name:oldreport.paired_results(states,data,baselines) for name,data,baselines in
             [('legacy',legacy_data,legacy_base),('final_only',fixed_data,fixed_base)]}
    scores={}
    for bench in prep.BENCHES:
        for condition in ['baseline/'+r.JUDGE,'baseline/'+r.OPT]+list(prep.ARMS):
            key=bench+'/'+condition;scores[key]={}
            for name,data,baselines in [('legacy',legacy_data,legacy_base),('final_only',fixed_data,fixed_base)]:
                rr=[baselines[bench][f][condition.split('/')[1]] if condition.startswith('baseline/') else data[f'{bench}__fold{f}__{condition}']['test'] for f in range(5)]
                scores[key][name]=dict(mean_score=float(np.mean([r.metric(rows,bench) for rows in rr])),invalid=sum(not x['valid'] for rows in rr for x in rows),n=sum(len(rows) for rows in rr))
    examples=json.loads((BASE/'qualitative_v1'/'changed_examples.json').read_text())
    spoils=[x for x in examples if x['arm']=='guided_batch_4x3' and x['kind']=='spoil' and not x['evolved_valid']]
    look={x['item']:x for f in range(5) for x in fixed_data[f'rewardbench_reasoning__fold{f}__guided_batch_4x3']['test']}
    recovery=dict(total=19,now_valid=sum(look[x['key']]['valid'] for x in spoils),now_correct=sum(look[x['key']]['correct'] for x in spoils),
                  valid_but_wrong=sum(look[x['key']]['valid'] and not look[x['key']]['correct'] for x in spoils),still_invalid=sum(not look[x['key']]['valid'] for x in spoils))
    result=dict(parser_only=True,new_model_calls=0,source_freeze_unchanged=frozen==json.loads((BASE/'global_freeze.json').read_text()),
                source_freeze=frozen,parser_sha256=hashlib.sha256((s.HERE/'final_verdict_parser.py').read_bytes()).hexdigest(),
                scores=scores,effects=effects,guided_4x3_format_spoils=recovery,changed_observations=len(changed),
                all_legacy_valid_predictions_preserved=True,
                note='Frozen winners were selected under the legacy parser. No prompt, output, sampling setting, label or winner changes.')
    result=json.loads(json.dumps(result,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)))
    s.dump(OUT/'summary.json',result);s.dump(OUT/'changed_predictions.json',changed)
    with (OUT/'predictions.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(exported[0]));w.writeheader();w.writerows(exported)
    fig,axs=plt.subplots(1,2,figsize=(11,4))
    for ax,bench,title in zip(axs,prep.BENCHES,['BFF Finance','RewardBench math/code macro']):
        for i,arm in enumerate(prep.ARMS):
            color='#c45a00' if arm.startswith('guided_') else '#0284c7'
            a=result['effects']['legacy'][bench+'/'+arm]['mean_delta_pp'];b=result['effects']['final_only'][bench+'/'+arm]['mean_delta_pp']
            ax.bar(i-.16,a,width=.30,color=color,alpha=.35,hatch='///' if arm.endswith('batch_4x3') else '')
            ax.bar(i+.16,b,width=.30,color=color,hatch='///' if arm.endswith('batch_4x3') else '')
        ax.axhline(0,color='#64748b',lw=1);ax.axhline(2,color='#94a3b8',ls=':');ax.set_title(title);ax.set_ylabel('Evolved − original, mean paired gain (pp)')
        ax.set_xticks(range(4),['Guided\n4×3','Guided\nseq-12','Unguided\n4×3','Unguided\nseq-12']);ax.grid(axis='y',alpha=.15)
    fig.suptitle('Same analysis-first outputs: old parser versus final-verdict parser',fontweight='bold')
    fig.text(.5,.01,'Within each method: pale left bar = old parser; solid right bar = final-verdict parser. No new model calls.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.05,1,.95));fig.savefig(OUT/'parser-only-comparison.png',dpi=170);fig.savefig(OUT/'parser-only-comparison.svg');plt.close(fig)
    svg=(OUT/'parser-only-comparison.svg').read_text();svg='<svg'+svg.split('<svg',1)[1]
    css='body{font:16px/1.6 system-ui;color:#1e293b;background:#f3f6fb;margin:0}main{max-width:1120px;margin:24px auto;background:white;padding:30px;border-radius:16px}h1{line-height:1.2}h2{margin-top:28px}.banner{background:#eff6ff;padding:16px;border-left:5px solid #0284c7}td,th{padding:9px;border-bottom:1px solid #e2e8f0;text-align:left}table{width:100%;border-collapse:collapse;font-size:14px}th{background:#eff6ff}svg{width:100%;height:auto}small{color:#64748b}'
    p=[f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Analysis-first parsing repair</title><style>{css}</style><main><small>AC297r IDEAS · Qwen3.5-9B · parsing-only diagnostic</small><h1>Keep analysis first. Repair only the final-verdict parser.</h1><p class="banner"><b>COMPLETE · zero new model calls.</b> All prompts, generated outputs, model settings, gold labels and selected winners are unchanged. Only the extraction rule differs. Historical results remain preserved.</p>']
    p.append('<h2>What changed?</h2><ul><li><b>Old parser:</b> required exactly one bracketed verdict marker anywhere in the whole response. Mentioning alternatives or revising an earlier thought could invalidate a clear final verdict.</li><li><b>Minimal repaired parser:</b> preserve every previously valid single-marker prediction. When multiple markers occur, accept a unique clear terminal verdict on the final non-empty line. Earlier mentions belong to the analysis. Missing markers or ambiguous, unfinished multiple-marker responses remain invalid. Markdown wrapping does not change the label.</li><li><b>No verdict-first or one-word generation:</b> these are the original analysis-first outputs, with their original 8,192-token allowance.</li><li><b>Compatibility verified:</b> across all rescored rows, no previously valid decision changes. Only formerly rejected multiple-marker outputs can acquire a prediction. An earlier internal draft imposed extra final-line restrictions; that draft is archived and is not the minimal repair reported here.</li></ul>'+svg)
    p.append('<h2>Paired held-out evolution gains under each parser</h2><table><tr><th>Benchmark / condition</th><th>Old gain</th><th>Repaired gain</th><th>Repaired 95% interval</th><th>Positive folds</th></tr>')
    for key,x in result['effects']['final_only'].items():
        ci=x['ci95_pp'];old=result['effects']['legacy'][key]
        p.append(f'<tr><td>{html.escape(key)}</td><td>{old["mean_delta_pp"]:+.2f} pp</td><td>{x["mean_delta_pp"]:+.2f} pp</td><td>{ci[0]:+.2f} to {ci[1]:+.2f}</td><td>{x["positive_folds"]}/5</td></tr>')
    p.append('</table><h2>Absolute scores and invalid outputs</h2><table><tr><th>Benchmark / condition</th><th>Old score</th><th>Repaired score</th><th>Invalid: old → repaired</th></tr>')
    for key,x in scores.items():p.append(f'<tr><td>{html.escape(key)}</td><td>{100*x["legacy"]["mean_score"]:.2f}%</td><td>{100*x["final_only"]["mean_score"]:.2f}%</td><td>{x["legacy"]["invalid"]} → {x["final_only"]["invalid"]}</td></tr>')
    p.append(f'</table><h2>The 19 guided 4×3 format spoils</h2><p><b>{recovery["now_valid"]}/19</b> now have a valid final verdict; <b>{recovery["now_correct"]}/19</b> are correctly judged. Another {recovery["valid_but_wrong"]} are valid but wrong, and {recovery["still_invalid"]} still lack a clear final verdict. A parser cannot recover a judgment the model never finished producing.</p>')
    conditional=BASE/'conditional_accuracy_v1'
    if (conditional/'exclude_12.json').exists():
        variants=[('full','All responses'),('exclude_12','Exclude the same 12 unfinished spoils'),
                  ('exclude_source_groups','Exclude their entire source-question groups'),
                  ('common_valid_all_methods','Common valid subset across all compared methods')]
        p.append('<h2 id="excluding">Conditional accuracy after excluding failures</h2><p>The identical item mask is applied to the original 9B prompt, every evolved method and the 120B reference. Do not compare models on separate answered subsets. Scores below are mean fold balanced accuracy, with equal math/Python weighting.</p><table><tr><th>Subset</th><th>Responses retained</th><th>Original 9B</th><th>Guided 4×3 9B</th><th>Gain</th><th>95% conditional interval</th><th>Positive folds</th></tr>')
        for filename,label in variants:
            x=json.loads((conditional/(filename+'.json')).read_text());a=x['absolute']['rewardbench_reasoning/baseline/qwen3.5-9b'];b=x['absolute']['rewardbench_reasoning/guided_batch_4x3'];e=x['effects']['rewardbench_reasoning/guided_batch_4x3'];ci=e['ci95_pp']
            p.append(f'<tr><td>{label}</td><td>{a["n"]}/1,222 ({100*a["n"]/1222:.1f}%)</td><td>{100*a["mean_score"]:.2f}%</td><td>{100*b["mean_score"]:.2f}%</td><td>{e["mean_delta_pp"]:+.2f} pp</td><td>{ci[0]:+.2f} to {ci[1]:+.2f}</td><td>{e["positive_folds"]}/5</td></tr>')
        p.append('</table><p><b>Interpretation:</b> the 12-item exclusion is selected specifically from cases where the original judge was correct and the evolved judge failed to finish. Removing them favors the evolved method by construction, even though both methods are then scored on identical items. The broader common-valid subset also conditions on observed model behavior. These are useful conditional diagnostics, not new full-benchmark results or confirmation of the predeclared +2-point objective. A real reliability fix must return correct judgments on the excluded cases; deletion does not show that it would.</p><p>Excluding the full source components removes 22 responses from 11 problem groups. BFF evolution gains remain zero under every exclusion because the selected prompt is the original. These exclusions affect only the reported held-out sensitivity analysis; training, prompt search and winner selection are unchanged.</p>')
        p.append('<table><tr><th>RewardBench condition</th><th>Gain excluding the 12</th><th>Gain on common valid subset</th></tr>')
        a=json.loads((conditional/'exclude_12.json').read_text());b=json.loads((conditional/'common_valid_all_methods.json').read_text())
        for arm in prep.ARMS:
            key='rewardbench_reasoning/'+arm
            p.append(f'<tr><td>{html.escape(arm)}</td><td>{a["effects"][key]["mean_delta_pp"]:+.2f} pp</td><td>{b["effects"][key]["mean_delta_pp"]:+.2f} pp</td></tr>')
        p.append('</table>')
        hypothesis=conditional/'hypothesis_tests.json'
        if hypothesis.exists():
            tests=json.loads(hypothesis.read_text())
            p.append('<h2>Paired hypothesis tests</h2><p>Null: no paired improvement over the original judge. Two-sided sign-flip permutation tests swap method predictions for entire source components, keeping paired responses together. The statistic is the mean fold change in class/category-balanced accuracy. There are 200,000 Monte Carlo draws with a +1 correction. These tests condition on fitted prompts and the specified subset; overlapping training folds and development/search uncertainty are not captured.</p><table><tr><th>Guided 4×3 subset</th><th>Gain</th><th>Two-sided p</th><th>Holm-adjusted p: 16 RewardBench comparisons</th></tr>')
            names={'full':'Full benchmark','exclude_12':'Exclude the 12 unfinished spoils','exclude_source_groups':'Exclude their source groups','common_valid_all_methods':'Common valid subset'}
            for x in tests['results']:
                if x['bench']=='rewardbench_reasoning' and x['arm']=='guided_batch_4x3':
                    p.append(f'<tr><td>{names[x["subset"]]}</td><td>{x["mean_gain_pp"]:+.2f} pp</td><td>{x["p_two_sided"]:.4f}</td><td>{x["holm_16_rb_comparisons"]:.4f}</td></tr>')
            p.append('</table><p><b>Full-set conclusion:</b> none of the original full-benchmark method comparisons is significant at 0.05; BFF gains are zero. The filtered comparisons have nominally small p-values, but the 12-case and source-group masks were selected using the original/evolved outcomes. Holding those masks fixed does not account for adaptive selection, and Holm correction does not repair that bias. Their adjusted values near 0.04/0.05 therefore are not confirmatory evidence. The approximately 0.05 Monte Carlo estimate is also borderline at this simulation precision.</p><p>The common-valid subset has nominal p≈0.012, but p≈0.17 after accounting for four methods × four explored subsets. It tests conditional accuracy on jointly answered items, not full-benchmark performance. None of these analyses establishes that the population improvement is at least two percentage points.</p>')
    p.append('<h2>What this does and does not establish</h2><p>This isolates the measurement change by reusing identical raw outputs. Both original and evolved prompts receive the same parser. It does not rerun evolution or choose different winners. A search using the repaired parser could follow different parents; that is a separate experiment. Intervals use the original conditional source-group resampling and the existing test data remain exploratory.</p><p>The previous verdict-first intervention changed response order and token budget, so it was not a clean parsing-only test. Its results are retained separately. The requested comparison here is the parsing-only one.</p><p><a href="train-fit-rewardbench.html">Original experiment</a> · <a href="evolution-qualitative-analysis.html">Qualitative audit</a> · <a href="verdict-format-repair.html">Earlier output-order diagnostic</a></p></main></html>')
    DEST.write_text(''.join(p))
    print(json.dumps(dict(effects=result['effects']['final_only'],recovery=recovery,changed=len(changed)),indent=2))


if __name__=='__main__':main()
