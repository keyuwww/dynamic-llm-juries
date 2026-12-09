"""Reader-facing v2 summary; detailed analyses remain in saved artifacts."""
from html import escape
from prompt_diagram import render_prompt_diagram

def render_concise(metrics,css,report):
    conditions=metrics['conditions']
    order={'bffpair':0,'alpacafarm':1,'judgebench':2,'mtbhuman':3}
    rows=[]
    for c in sorted(conditions,key=lambda x:(order[x['bench']],x['n_examples'])):
        lo,hi=c['delta_ci']
        rows.append([report.TITLE[c['bench']],c['n_examples'],c['n'],report.PCT(c['base']),report.PCT(c['panel']),f'<b>{report.PCT(c["pred"])}</b>',report.pill(c['delta']),f'[{100*lo:+.1f}, {100*hi:+.1f}]'])
    prefix='../experiments/llm_mediated_router/results/matched_original_prompt_v2/'
    parts=[f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Can an LLM choose better judges? — version 2</title><style>{css}</style><main>',
    '<div class="eyebrow">AC297r ideas · completed version 2</div><h1>Can an LLM choose better judges?</h1>',
    '<p><b>Experiment:</b> GPT-OSS-120B reads eight models’ cached judgments, selects three judges, and makes a final A/B choice. Across four pairwise benchmarks, we vary the number of labeled historical examples and compare accuracy with a single judge selected on development data. Every condition includes the original benchmark judging instructions.</p>',
    '<div class="card banner"><b>Main result: no condition establishes a reliable improvement over the development-selected single judge.</b><p>Some accuracy estimates are higher, but every paired 95% interval for that comparison includes zero. Adding historical examples has mixed effects across benchmarks.</p><p class="muted">GPT-OSS-120B receives the original judging prompt and eight cached judgments, selects three judges, and makes its own A/B decision. This is an exploratory rerun; BFF also restores full conversation context.</p></div>',
    render_prompt_diagram(),
    '<h2>Main results</h2><p><b>Final verdict</b> = router’s own answer; <b>panel majority</b> = vote of its selected three judges. The development-selected single judge is the primary baseline. The hindsight-best single judge is an optimistic reference chosen using evaluation labels.</p>',
    report.accuracy_plot(conditions),
    report.table(['Benchmark','Examples','Appearances','Dev-selected single','Panel majority','Final verdict','Δ vs dev-single','95% interval (pp)'],rows),
    '<p class="muted">Accuracy is agreement with benchmark labels. Appearances include A/B swaps and repeats across overlapping splits; they are not independent questions. Intervals cluster by source-question group and are uncorrected for multiple comparisons.</p>',
    '<h2>References and reproducibility</h2>',
    f'<p><b>{metrics["unique_requests"]:,} unique calls · {metrics["completed_appearances"]:,} evaluation appearances · ${metrics["validation_cost"]:.2f} new token cost.</b> All successful responses are cached.</p>',
    '<details><summary>Protocol, limitations and saved data</summary><ul>',
    '<li>Three grouped 70/30 development/test splits (seeds 0, 1, 2); evaluate a random quarter of test groups. Related comparisons and both A/B orders stay together. Select the single-judge baseline on all development presentations.</li>',
    '<li>Nested demonstrations: BFF 0/3/7; AlpacaFarm 0/5/11; JudgeBench and MT-Bench human 0/2/4. Current reference labels are hidden. Original VERDICT-line formatting is superseded by the router JSON contract.</li>',
    '<li>GPT-OSS-120B, 128K context, temperature 0, seed 0, maximum 4,096 generated tokens including reasoning. Paired 95% source-group bootstrap intervals use 5,000 resamples.</li>',
    f'<li>{metrics["invalid"]} evaluation appearances have invalid structured output and use the unchanged development-selected judge fallback. Historical unparsed cached verdicts were mapped to B; parsed-only sensitivity is available in the metrics. Small group counts, prior benchmark exposure and overlapping splits limit generalization.</li>',
    '<li>Matching task instructions does not isolate the effect of judge context: there is no fresh, otherwise matched direct-judging 120B control. Version-1 comparisons also include restored BFF conversation context.</li>',
    '<li>Saved artifacts: '+ ' · '.join(f'<a href="{prefix}{path}">{label}</a>' for path,label in [('manifest.json','splits and settings'),('requests.json','exact prompts'),('responses.jsonl','raw responses'),('report_metrics.json','all metrics'),('detailed_results.csv','item scores'),('v2_vs_v1.json','paired version-1 comparison'),('completion_audit.json','completion audit')])+'</li>',
    '<li>Rebuild offline: <code>python experiments/llm_mediated_router/build_matched_report.py</code>. '+ '<a href="../experiments/llm_mediated_router/README.md">Experiment documentation</a> · <a href="llm-mediated-router-validation.html">Original results</a>.</li>',
    '</ul></details>',
    '<details><summary>Benchmark sources and methodological references</summary><ul>',
    '<li>Benchmarks: <a href="https://huggingface.co/datasets/kensho/VERDICTSPairwise">BFF pairwise</a> · <a href="https://github.com/tatsu-lab/alpaca_farm">AlpacaFarm</a> · <a href="https://github.com/ScalingIntelligence/JudgeBench">JudgeBench</a> · <a href="https://huggingface.co/datasets/lmsys/mt_bench_human_judgments">MT-Bench human judgments</a>. This experiment uses local cached subsets.</li>',
    '<li>Related ideas: <a href="https://openreview.net/pdf?id=XII0Wp1XA9">DyLAN</a> (dynamic selection) · <a href="https://aclanthology.org/2023.acl-long.792/">LLM-Blender</a> (ranking and fusion). This experiment does not reproduce either algorithm.</li>',
    '<li><a href="https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/">Provider pricing</a>: recorded input/output prices $0.33/$0.84 per million tokens; costs are estimates from saved token counts, not reconciled invoices.</li>',
    '</ul></details></main></html>']
    return '\n'.join(parts)
