"""Report paired post-hoc response-format interventions from saved outputs."""
import html
import json
from pathlib import Path
import statistics
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import single_answer_search as s
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r
import report_rewardbench_fit as report

BASE=prep.OUT
OUT=BASE/'format_repair_analysis_v1'
DEST=s.ROOT/'reports/verdict-format-repair.html'
esc=html.escape


def main():
    OUT.mkdir(exist_ok=True);states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    formats={'rationale_tags':{}}
    costs={};plans={};status={}
    for fold in range(5):
        run=f'rewardbench_reasoning__fold{fold}__guided_batch_4x3';state=states[run]
        formats['rationale_tags'][fold]={
            'original':json.loads(r.eval_path(f'rewardbench_reasoning__fold{fold}__baseline',{'id':'original'},'test',r.JUDGE).read_text()),
            'evolved':json.loads(r.eval_path(run,state['frozen'],'test',r.JUDGE).read_text())}
    for name,folder,suffix in [('one_word','verdict_only_repair_v1','one_word'),('verdict_first','verdict_first_repair_v1','verdict_first')]:
        p=BASE/folder;st=report.read(p/'status.json') or {};status[name]=st
        if (p/'plan.json').exists():plans[name]=report.read(p/'plan.json')
        if not st.get('complete'):continue
        formats[name]={fold:{kind:json.loads((p/'evaluations'/f'fold{fold}__{kind}__{suffix}.json').read_text())
                            for kind in ('original','evolved')} for fold in range(5)}
        costs[name]=st['cost']
    summary={};effects={}
    for name,data in formats.items():
        summary[name]={}
        for kind in ('original','evolved'):
            allrows=sum([data[f][kind] for f in range(5)],[])
            assert len(allrows)==1222 and len({x['item'] for x in allrows})==1222
            assert all({x['item'] for x in data[f][kind]}=={x['item'] for x in formats['rationale_tags'][f][kind]} for f in range(5))
            summary[name][kind]=dict(
                macro=statistics.mean(r.metric(data[f][kind],'rewardbench_reasoning') for f in range(5)),
                math=statistics.mean(s.score([x for x in data[f][kind] if x['category']=='math'])[0] for f in range(5)),
                code=statistics.mean(s.score([x for x in data[f][kind] if x['category']=='code'])[0] for f in range(5)),
                invalid=sum(not x['valid'] for x in allrows),n=len(allrows))
        baselines={b:{f:{r.JUDGE:None} for f in range(5)} for b in prep.BENCHES};data_for_report={}
        for f in range(5):
            baselines['rewardbench_reasoning'][f][r.JUDGE]=data[f]['original']
            data_for_report[f'rewardbench_reasoning__fold{f}__guided_batch_4x3']={'test':data[f]['evolved']}
        effects[name]=report.paired_results(states,data_for_report,baselines)['rewardbench_reasoning/guided_batch_4x3']
    changes=json.loads((BASE/'qualitative_v1'/'changed_examples.json').read_text())
    spoils=[x for x in changes if x['arm']=='guided_batch_4x3' and x['kind']=='spoil' and not x['evolved_valid']]
    assert len(spoils)==19
    recoveries={}
    for name,data in formats.items():
        evolved={x['item']:x for f in range(5) for x in data[f]['evolved']}
        old={x['item']:x for f in range(5) for x in formats['rationale_tags'][f]['evolved']}
        selected=[evolved[x['key']] for x in spoils]
        recoveries[name]=dict(format_valid=sum(x['valid'] for x in selected),correct=sum(x['correct'] for x in selected),
                              valid_but_wrong=sum(x['valid'] and not x['correct'] for x in selected),still_invalid=sum(not x['valid'] for x in selected),
                              all_evolved_rescued=sum(x['correct'] and not old[k]['correct'] for k,x in evolved.items()),
                              all_evolved_spoiled=sum(not x['correct'] and old[k]['correct'] for k,x in evolved.items()))
    result=dict(formats=summary,evolution_effect_same_format=effects,format_spoil_recovery=recoveries,
                additional_cost=costs,status=status,scope='RewardBench, frozen guided 4x3 only; post-hoc paired diagnostic')
    result=json.loads(json.dumps(result,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)))
    s.dump(OUT/'summary.json',result)
    labels={'rationale_tags':'Analysis then tags','one_word':'One word only','verdict_first':'Verdict then reason'}
    available=list(formats);fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,cat,title in zip(axes,('macro','math','code'),('Math/code macro','Math','Python')):
        for kind,color,name in [('original','#64748b','Original criteria'),('evolved','#c45a00','Frozen evolved criteria')]:
            ax.plot(range(len(available)),[100*summary[x][kind][cat] for x in available],marker='o',color=color,
                    ls='--' if kind=='evolved' else '-',lw=2,label=name)
        ax.set_title(title);ax.set_xticks(range(len(available)),[labels[x].replace(' then ','\nthen ') for x in available],fontsize=8)
        ax.set_ylabel('Mean fold balanced accuracy (%)');ax.grid(alpha=.15)
    axes[0].legend(fontsize=8);fig.suptitle('Same criteria, different output contract',fontweight='bold');fig.tight_layout()
    fig.savefig(OUT/'format-comparison.png',dpi=170);fig.savefig(OUT/'format-comparison.svg');plt.close(fig)
    svg=(OUT/'format-comparison.svg').read_text();svg='<svg'+svg.split('<svg',1)[1]
    css='body{font:16px/1.6 system-ui;color:#1e293b;background:#f3f6fb;margin:0}main{max-width:1140px;margin:24px auto;background:white;padding:30px;border-radius:16px}h1{line-height:1.2}h2{margin-top:28px}.banner{background:#eff6ff;padding:15px;border-left:5px solid #0284c7}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:9px;border-bottom:1px solid #e2e8f0;text-align:left}th{background:#eff6ff}pre{white-space:pre-wrap;background:#f8fafc;padding:14px}summary{font-weight:bold;cursor:pointer}svg{width:100%;height:auto}small{color:#64748b}'
    complete='verdict_first' in summary
    p=[f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Verdict format repair</title><style>{css}</style><main><small>AC297r IDEAS · Qwen3.5-9B · retrospective diagnostic</small><h1>Can a fixed response format recover the lost gains?</h1><p class="banner"><b>{"COMPLETE" if complete else "RUNNING"}.</b> Five held-out folds; all 1,222 RewardBench math/Python responses. Original and frozen guided 4×3 criteria receive the same format intervention. No evolution rerun, no prompt reselection and no label changes.</p>']
    independent=report.read(BASE/'verdict_first_repair_v1'/'independent_audit.json')
    control=report.read(BASE/'format_matched_control_v1'/'summary.json')
    if independent:
        p.append('<p class="banner"><b>Audit clarification:</b> independent checks of all 2,444 verdict-first judgments reproduce the scores and verify request hashes, exact messages, model settings, gold labels, fold membership and first-line parsing. No scoring or label-mapping bug was found. However, the intervention appended conflicting instructions and changed the token cap from 8,192 to 384. The observed loss cannot be attributed to output order alone.</p>')
        if not control:p.append('<p><b>Matched control running:</b> 96 source-paired responses, fresh unchanged original/evolved prompts and verdict-first prompts, all with the original 8,192-token cap. This checks endpoint stability and the token-cap confound.</p>')
        else:
            p.append('<h2>Fresh matched-cap control audit</h2><p>24 hashed source-pair components per math/Python category, 96 responses total; selection did not use observed outcomes. All four cells use 8,192 tokens, temperature 0 and seed 0. Unchanged controls match the historical request hashes exactly. This is a small diagnostic sample, not a new confirmatory benchmark.</p><table><tr><th>Criteria / response</th><th>Fresh macro accuracy</th><th>Invalid</th><th>Relevant prediction agreement</th></tr>')
            for key,x in control.items():
                agreement=x.get('agreement_with_384',x['agreement_with_historical'])
                reference='with 384-token verdict-first' if 'agreement_with_384' in x else 'with historical unchanged output'
                p.append(f'<tr><td>{key}</td><td>{100*x["score"]:.2f}%</td><td>{x["invalid"]}/{x["n"]}</td><td>{100*agreement:.1f}% {reference}</td></tr>')
            p.append('</table>')
    if complete:
        x=summary['verdict_first'];recovered=recoveries['verdict_first']
        p.append(f'<p class="banner"><b>Result: verdict-first fixes output validity, but hurts judgment accuracy.</b> '
                 f'Evolved prompts have {x["evolved"]["invalid"]} invalid outputs, and {recovered["correct"]}/19 original format spoils become correct; '
                 f'{recovered["valid_but_wrong"]}/19 become valid but wrong. Evolved macro accuracy falls from '
                 f'{100*summary["rationale_tags"]["evolved"]["macro"]:.2f}% to {100*x["evolved"]["macro"]:.2f}%. '
                 f'Against the original criteria under the <i>same</i> verdict-first contract, evolution changes accuracy by '
                 f'{effects["verdict_first"]["mean_delta_pp"]:+.2f} pp. Moving the decision before analysis is therefore not a successful rescue of the evolution effect.</p>')
    p.append('<h2>Paired output-format comparison</h2>'+svg+'<table><tr><th>Output contract</th><th>Criteria</th><th>Macro</th><th>Math</th><th>Python</th><th>Invalid / 1,222</th></tr>')
    for name in available:
        for kind in ('original','evolved'):
            x=summary[name][kind];p.append(f'<tr><td>{labels[name]}</td><td>{kind}</td><td>{100*x["macro"]:.2f}%</td><td>{100*x["math"]:.2f}%</td><td>{100*x["code"]:.2f}%</td><td>{x["invalid"]}</td></tr>')
    p.append('</table><h2>Does evolution help under the same output contract?</h2><p>Compare evolved and original criteria <b>within the same format</b>. Comparing a repaired evolved prompt against an unrepaired original would mix formatting gains with evolution gains.</p><table><tr><th>Output contract</th><th>Evolved minus original</th><th>95% source-group interval</th><th>Positive folds</th></tr>')
    for name in available:
        x=effects[name];ci=x['ci95_pp'];p.append(f'<tr><td>{labels[name]}</td><td>{x["mean_delta_pp"]:+.2f} pp</td><td>{ci[0]:+.2f} to {ci[1]:+.2f}</td><td>{x["positive_folds"]}/5</td></tr>')
    p.append('</table><h2>What happened to the 19 original format spoils?</h2><table><tr><th>Output contract</th><th>Now format-valid</th><th>Now correct</th><th>Valid but wrong</th><th>Still invalid</th></tr>')
    for name in available:
        x=recoveries[name];p.append(f'<tr><td>{labels[name]}</td><td>{x["format_valid"]}/19</td><td>{x["correct"]}/19</td><td>{x["valid_but_wrong"]}/19</td><td>{x["still_invalid"]}/19</td></tr>')
    p.append('</table><p>A repaired format is not automatically a rescued judgment: a valid prediction can still disagree with the gold label. Also inspect new errors outside these 19 selected cases.</p><table><tr><th>Intervention versus original evolved output</th><th>All judgments rescued</th><th>Previously correct judgments spoiled</th></tr>')
    for name in available[1:]:
        x=recoveries[name];p.append(f'<tr><td>{labels[name]}</td><td>{x["all_evolved_rescued"]}</td><td>{x["all_evolved_spoiled"]}</td></tr>')
    p.append('</table><h2>Exact intervention and limits</h2><ul><li>Original output: analysis followed by bracketed verdict; 8,192-token cap. The existing strict parser rejects multiple markers anywhere.</li><li>One word: exactly Correct or Incorrect; 8-token cap, case-insensitive whole-response parsing.</li><li>Verdict first: first line exactly Correct or Incorrect, then an explanation of at most 100 words; 384-token cap. Only the first line is scored, so a truncated explanation does not erase an already emitted verdict.</li><li>All use the same non-thinking 9B renderer, temperature 0 and seed 0. Instructions are appended identically to original and evolved criteria. No judging criteria are intentionally changed.</li><li>Removing visible analysis or moving the verdict first changes the response-generation procedure, not just the parser. Accuracy may change independently of formatting; an explanation after the verdict may be a justification rather than a reliable reasoning trace.</li><li>This is a post-hoc diagnosis using already inspected test data and one frozen search condition. Intervals are conditional on the fitted prompts and reuse the original source-group resampling. No new confirmatory claim is established.</li></ul>')
    p.append('<p><b>Why the one-word-only condition fails:</b> the appended instruction conflicts with format/analysis instructions retained in the frozen prompts. Of 725 invalid evolved outputs, 615 start analysis or other text and 110 contain bracketed tags. The eight-token cap cuts these outputs before a valid one-word response. Its low score is largely an instruction-compliance failure and must not be interpreted as a clean measure of semantic accuracy without reasoning.</p>')
    p.append('<h2>What this supports next</h2><p>Do not adopt verdict-first as an accuracy improvement. A cleaner next reliability test would retain assessment before the decision, put the response contract outside mutable criteria, and parse only a clearly designated final verdict rather than every marker mentioned in analysis. Use the same contract on baseline and evolved prompts, and measure new errors across all items. That alternative has not been established by this diagnostic. The current results do not isolate whether response order, brevity or interactions with the retained instructions caused the loss.</p>')
    for name,plan in plans.items():p.append(f'<details><summary>{labels[name]} · exact appended instructions</summary><pre>{esc(plan["format_appendix"])}</pre></details>')
    p.append(f'<p><small>Additional completed-call cost: ${sum(costs.values()):.3f}. Raw requests, outputs, token IDs and parsing results remain saved in separate caches. The superseded concise-rationale pilot is excluded from comparisons and remains archived.</small></p><p><a href="evolution-qualitative-analysis.html">Qualitative error audit</a> · <a href="train-fit-rewardbench.html">Original experiment</a></p></main></html>')
    DEST.write_text(''.join(p));print(json.dumps(result,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)),flush=True)


if __name__=='__main__':main()
