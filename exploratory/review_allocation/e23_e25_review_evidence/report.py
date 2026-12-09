"""Build the research brief from the archived scores. No inference or network calls."""
import gzip
import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE.parents[1] / 'reports/e23-e25-evidence-review.html'
DATA = '../experiments/e23_e25_review_evidence/'
MODEL = {'qwen': 'Qwen 4B', 'llama': 'Llama 3B'}


def read(name):
    return json.loads((HERE / name).read_text())


def pct(x):
    return f'{x * 100:.1f}%'


def delta(d):
    low, high = d['ci']
    return f'{d["mean"]*100:+.2f} [{low*100:+.2f}, {high*100:+.2f}]'.replace('-', '−')


def link(name, label):
    return f'<a href="{DATA}{name}">{label}</a>'


def table(headers, rows):
    head = ''.join(f'<th scope="col">{h}</th>' for h in headers)
    body = ''.join('<tr><th scope="row">'+str(r[0])+'</th>'+''.join(f'<td>{v}</td>' for v in r[1:])+'</tr>' for r in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def figure(key, alt, caption):
    src = f'figures/e23-e25-{key}.svg'
    return f'<figure><a href="{src}" aria-label="Open full-size figure"><img src="{src}" alt="{alt}"></a><figcaption>{caption}</figcaption></figure>'


def section(tag, title):
    return f'<p class="tag">{tag}</p><h2>{title}</h2>'


def main():
    a, b = read('mbpp-results.json'), read('human-results.json')
    stress = read('stress-results.json')
    replay = read('fallible-oracle-replay.json')
    ledger, provenance = read('billing.json'), read('provenance.json')
    parts = ['''<nav><a href="index.html">Research index</a> <span>/</span> <a href="e22-independent-review.html">Earlier review experiments</a> <span>/</span> <a href="https://app.notion.com/p/41b0d7b14b738158bc1ec7f923c2367d">Notion study record</a></nav>
<header><p class="tag">JUDGE RELIABILITY &nbsp;·&nbsp; E23–E25 &nbsp;·&nbsp; NOVEMBER 2026</p><h1>When should a judge<br>trust a test?</h1>
<p class="dek">A checked example can settle a disagreement between two programs. We measured what the example contributes, what the judge contributes, and what happens when the example points to the wrong answer.</p>
<div class="story"><a href="#e23"><small>E23 · HelpSteer2</small><b>Repeat the vote</b><span>Earlier disagreement had different consequences for the two judges.</span></a>
<a href="#e24"><small>E24 · MBPP+</small><b>Give the judge evidence</b><span>Qwen rose from 78.9% to 92.1%. A simple rule reached 95.4%.</span></a>
<a href="#e25"><small>E25 · HumanEval+</small><b>Change the reference</b><span>A weak reference could hurt even when the judge saw both real outputs.</span></a></div></header>''']
    parts += ['<section id="e23">'+section('E23 · RETROSPECTIVE · 1,200 human-preference questions','Why a second vote can help or hurt'),
        '''<p>We revisited three independent rounds on the same HelpSteer2 questions. A first round flagged cases where the judge chose different winners across the two display orders. On those cases, did adding another round to a fresh decision fix more errors than it introduced?</p>
<ul><li><b>Qwen.</b> Compared with questions where the first round agreed, another round recovered 3.54 more points of credit and lost 2.13 more. Net difference <b>+1.42 points</b>.</li>
<li><b>Llama.</b> Another round recovered 1.69 fewer points and lost 0.39 more. Net difference <b>−2.08 points</b>.</li></ul>
<p class="take">That difference motivated E24. If a judge can repeat its mistake, give it an observation it did not have the first time.</p>
<details><summary>See how repairs and regressions contributed</summary>''',
        figure('repairs','Differences between previously split and agreeing questions, with confidence intervals, for recovered and lost credit.',
               'Each dot compares previously split with previously agreeing questions. A positive loss means extra damage. Lines show 95% whole-question bootstrap intervals. The same E22 data contribute to both the original result and this breakdown.')+'</details></section>']
    parts += ['<section id="e24">'+section('E24 · MBPP+ · 76 pairs of submitted programs','What improved the judgment?'),
        '''<p>For each Python function we found two archived model-written programs. One passed every hidden test we sampled. The other missed at least one. The judge saw the specification and both programs. Its task was to pick the hidden-test winner.</p>
<div class="steps"><div><b>① Blind review</b><p>Read the programs. Pick a winner without a new test.</p></div><div><b>② Judge + test</b><p>Also see one input, both actual outputs and the expected output. Pick again.</p></div><div><b>③ Rule + test</b><p>When exactly one output matches, choose that program. Otherwise keep the blind review.</p></div></div>
<p>With one randomly chosen checked input, Qwen improved <b>13.16 points</b> over blind review (95% interval +5.92 to +21.05). The rule scored higher still. Llama showed the same ordering.</p>''',
        table(['Judge','Blind review','Judge + random test','Rule + same test'],[[name,*[pct(a[m]['accuracy'][k]) for k in ['blind','random_ref','random_mech']]] for m,name in MODEL.items()]),
        '''<p class="take">We carried the rule forward. This let us ask whether a better choice of test helps when we can ask for only one expected answer.</p>
<details><summary>One actual decision where the rule helped</summary><p>MBPP task 607 asks for a pattern match and its location. On an input with no match, one program returned <code>None</code> and the other returned <code>(None, None, None)</code>. The published implementation returned <code>None</code>. The first program passed 16 of 16 hidden tests, the second passed zero. Qwen chose the second program even with the checked example. These scores measure agreement with the benchmark’s implementation.</p></details></section>''']
    parts += ['<section id="e25">'+section('E25 · TRANSFER · 126 fresh HumanEval+ program pairs','Which input deserves the one reference answer?'),
        '''<p>Run both programs on up to eight candidate inputs. Choose the first input where their outputs differ, and ask the reference implementation for its answer. If every output agrees, use the first input. The comparison spends its one reference answer on the first hash-random input. Both use the same rule and blind fallback.</p>''',
        table(['Judge','Rule + random test','Rule + selected test','Gain, points [95% interval]'],[[name,pct(b[m]['accuracy']['random_mech']),pct(b[m]['accuracy']['active_mech']),delta(b[m]['contrasts']['active_mech-random_mech'])] for m,name in MODEL.items()]),
        '''<p><b>Primary target missed.</b> We specified a Qwen gain of at least two points and a lower confidence limit above zero. Llama met that threshold as a secondary replication. The selected input identified a unique matching program in <b>121/126</b> cases versus <b>99/126</b> for the random input. Qwen’s random-test baseline already exceeded 97%.</p>''',
        figure('methods','Hidden-test winner accuracy across judge, rule, and blind conditions for MBPP+ and HumanEval+.',
               'Same pairs and same fallback within each panel. Purple dots show the judge reading the reference. Teal dots apply the rule. Orange dots are blind reviews. Scores are percentages of available credit.'),
        '''<details><summary>Execution cost, alternative controls and a fixed review budget</summary><ul>
<li><b>Extra executions.</b> A single random test needs two candidate runs. Searching until the first differing output would average 3.48 runs on HumanEval+ (up to 16). Both experimental arms had access to the same precomputed executions. The benchmark reference is cheap to run. Savings matter when obtaining an expected answer is costly.</li>
<li><b>How much did the fallback contribute?</b> On HumanEval+ the selected test alone scored 98.0% with half credit for unresolved cases. Applying the blind fallback raised this to 99.2% for Qwen and 98.4% for Llama.</li>
<li><b>All eight references.</b> Scoring all eight and applying the same fallback reached the same aggregate accuracy as the one selected reference for each judge on both suites.</li>
<li><b>Average over test choices.</b> Averaging across every possible choice of a differing versus any input gave +1.98 points for Qwen [+0.50, +3.87] and +6.30 for Llama [+3.87, +9.13] on HumanEval+. The frozen primary comparison above uses one realized ordering.</li>
<li><b>Which questions get a test?</b> For 31 references across 126 HumanEval+ questions, prioritizing earlier judge disagreement gained 1.84 points over uniform assignment for Qwen [+0.16, +3.96] and 0.88 for Llama [−1.87, +3.74]. These secondary intervals hold the observed allocation probabilities fixed.</li>
<li><b>Ask a model for the expected answer.</b> Given the specification, input and two actual outputs, with code concealed, Qwen reached 89.7% and Llama 68.3% across all 126 pairs, using blind fallback if all eight outputs agreed. Relative to blind code review the differences were −2.78 and 0.00 points. Both intervals include zero.</li></ul></details></section>''']
    parts += ['<section id="stress">'+section('E25 · PAIRED INTERVENTION · 91 of the 126 functions','Does the judge follow a plausible wrong answer?'),
        '''<p>We kept the code, test input and the two programs’ actual outputs fixed. In the second review we named the losing program’s actual output as the expected answer and updated the two match labels. We used both presentation orders and the same seed. The cases had to yield two distinct, readable outputs with exactly one true match.</p>''',
        table(['Judge','Followed the true reference','Followed the false reference','Difference, points [95% interval]'],
              [[name,pct(stress[m]['all']['means']['follows_true']),pct(stress[m]['all']['means']['follows_false']),delta(stress[m]['all']['discrimination'])] for m,name in MODEL.items()]),
        '''<p>Changing the asserted answer cut actual winner accuracy by <b>35.7 points for Qwen</b> and <b>51.1 for Llama</b>. Following an incorrect reference less often can also reflect a stronger initial judgment. Qwen already earned 92.9% without the test on these 91 functions, versus Llama’s 70.3%.</p>
<details><summary>How the answer changes with the assumed error rate</summary>''',
        figure('reference-quality','Model, rule, and reference-free accuracy as the assumed fraction of wrong reference messages increases.',
               'Each curve mixes the observed truthful and false outcomes for each question. The horizontal axis is a hypothetical error rate independent of the question. These are conditional estimates on 91 eligible cases.'),
        '''<p>At 10% wrong references, Qwen reading every report scored 95.9%. Keeping its initial verdict when both display orders agreed and otherwise following the reference scored 96.8%. For Llama the respective values were 90.5% and 84.4%.</p></details>''']
    rr = []
    for o,oname in MODEL.items():
        for m,name in MODEL.items():
            j = replay[o][m]['accuracy']
            rr.append([oname+' → '+name,pct(j['rule']),pct(j['reader']),pct(j['outputs_only'])])
    parts += ['''<h3>What if the wrong answers come from another model?</h3><p>In an exploratory replay, a model first chose the expected output with the code hidden. Its choice determined which saved reference message the reviewer saw. When the first model abstained, both reference-based methods kept the same blind verdict. The last column shows the reviewer the programs and actual outputs, with the expected answer withheld.</p>''',
        table(['Reference source → reviewer','Follow its answer','Review its answer','Read outputs with no reference'],rr),
        '''<p class="take"><b>The comparator changes the conclusion.</b> With Llama supplying answers, Qwen review beat mechanical acceptance by 12.09 points [+5.49, +19.78]. Against reading the actual outputs alone, it scored 1.10 points lower [−5.49, +3.30]. Superiority over that reference-free option remains unresolved.</p>
<details><summary>Coverage and replay assumptions</summary><p>Qwen issued 75 usable reference choices and got 3 wrong. Llama issued 47 and got 13 wrong. Tied votes or no readable vote counted as abstention. Each reviewer had previously received both possible messages under identical conditions. The replay assumes those same prompts, which present the proposed result as a reference without identifying its source. These are observed model errors on a selected subset. They give no estimate of human labeling errors. All four model combinations are exploratory.</p></details></section>''']
    parts += ['<section id="paper">'+section('PAPER DIRECTION','Measure what the reviewer adds beyond the evidence'),
        '''<p>The paper could explain <b>when an extra judgment is worth buying</b>. E23 shows that disagreement alone gives an inconsistent signal. E24 shows how an informative test can make a reviewer look much better even when a simple rule earns more. E25 supplies a paired way to measure whether a reviewer can use a fallible source.</p>
<div class="next"><b>One next experiment worth funding</b><p>Freeze one rule before collecting fresh, independently authored problems. Have a separate model propose expected results, including abstentions, before hidden scoring. Show reviewers the source and its measured reliability. Compare reviewing every reference, following it directly, and reading the program outputs with no proposed answer. Match or report calls, tokens and execution costs.</p><p><b>Decision rule.</b> On two new task families, require a gain of at least two points over each prespecified comparator with a positive paired lower bound. Split by underlying problem, plan sample size from paired differences, and record repairs, introduced errors and abstentions. If the target fails, the comparator study and its negative results remain the defensible paper.</p></div>
<h3>Where the contribution fits</h3>''',
        table(['Published work','Established result','What this study contributes'],[
            ['<a href="https://2024.issta.org/details/issta-2024-papers/51/Oracle-Guided-Program-Selection-from-Large-Language-Models">Oracle-Guided Program Selection</a><small>ISSTA 2024</small>','Generate inputs that separate programs, then ask an LLM to select the right output.','An output-choice control on fixed candidates. Their reported pass@1 gains use a full generation pipeline and a different denominator.'],
            ['<a href="https://aclanthology.org/2025.findings-emnlp.865/">S* </a><small>Findings of EMNLP 2025</small>','Use adaptive distinguishing tests and execution to select generated programs.','Hold the program pair and reference budget fixed, then isolate the mechanical contribution.'],
            ['<a href="https://aclanthology.org/2024.emnlp-main.790/">Tools Fail</a><small>EMNLP 2024</small>','Study silent tool errors and error detection in calculator and embodied planning tasks.','Change one expected result on a real pair and score the downstream choice against hidden tests.'],
            ['<a href="https://aclanthology.org/2026.emnlp-main.157/">Verification Trap</a><small>EMNLP 2026</small>','A misleading premise shared by generators and verifiers can steer selection toward wrong code.','Freeze both submitted programs and their actual outputs. Vary only the stated reference and its match flags.'],
            ['<a href="https://proceedings.mlr.press/v202/ni23b.html">LEVER</a><small>ICML 2023</small>','Train verifiers to rerank programs using execution results.','A no-training contrast that includes reading execution results without revealing a reference.']]),
        '''<p>The closest precedents already establish the value of distinguishing tests and the risks of faulty evidence. The narrower contribution is a controlled estimate of the extra value of an LLM reviewer under known and model-produced reference errors. This work establishes a pilot design. Independent prospective replication would support a broader claim.</p></section>''']
    with gzip.open(HERE/'mbpp-pairs.json.gz','rt') as f:
        sample=next(item for item in json.load(f) if item['id']=='Mbpp/607')
    with gzip.open(HERE/'mbpp-prompts.json.gz','rt') as f:
        original=json.load(f)[sample['hashes']['active_ref'][0]]
    parts += ['<section id="methods">'+section('METHODS & RECORD','What was held out and what was saved?'),
        '''<details><summary>Sampling, scoring, confidence intervals and limitations</summary><ul>
<li><b>Sampling.</b> MBPP+ NoExtreme v0.2.0 yielded 281 eligible-before-execution tasks from 378 and 76 final pairs. HumanEval+ NoExtreme v0.1.10 yielded 155 of 164 and 126 final pairs. Each task needed at least two supported archived submissions, one that passed all 6–16 hidden tests and another that failed at least one. The eight candidate-visible inputs excluded base examples and hidden inputs. A fixed hash picked among eligible candidates. Timeouts, unsupported types and duplicate code reduce coverage. This sampling deliberately creates pairs with a hidden winner. Visible and hidden inputs come from the same task and its expanded test suite, which can make a single distinguishing test unusually informative. Published benchmarks may have appeared in pretraining. Candidate generators can overlap across suites. <a href="https://proceedings.neurips.cc/paper_files/paper/2023/hash/43e9d647ccd3e4b7b5baab53f0368686-Abstract.html">EvalPlus, NeurIPS 2023</a>.</li>
<li><b>Scoring.</b> Accuracy is credit for choosing the candidate that passed every sampled hidden test. Tied or wholly unreadable vote aggregates earn half credit. A single readable verdict counts when its counterpart cannot be parsed. Intervals are 95% paired percentile bootstraps with 10,000 whole-question resamples. E23 resamples questions across all six assignments of the independent vote rounds. The primary comparisons were specified locally before outcomes. Secondary intervals are unadjusted.</li>
<li><b>Robustness.</b> On up to 32 separate reserve inputs, all 190 pairs with a scorable directional winner agreed with the original label (69 MBPP+, 121 HumanEval+). The remaining 12 supplied no usable direction. One HumanEval+ program changed outputs when the test order was reversed. Dropping its function gave +1.60 and +4.40 points for the two E25 transfer comparisons. Finite test agreement does not establish full semantic correctness.</li>
<li><b>Parsing.</b> Of the 91 stress cases, only 61 Qwen and 58 Llama functions had readable votes for both orders under both references. In these complete cases, the true-minus-false adherence gaps were +68.0 and +41.4 points. See the parser audit for complete-case and strict-last-line sensitivity.</li>
<li><b>Models.</b> Qwen3.5-4B and Llama-3.2-3B-Instruct ran remotely with temperature 0.7, a 1,024-token output cap, frozen revisions and matched review seeds. The task-level sample size is 76 or 126 regardless of the number of calls. The confirmed HumanEval+ task identifiers and normalized solution code are disjoint from E24. No model parameters were trained.</li></ul></details>
<details><summary>Exact judge prompt for the worked MBPP example</summary><pre>'''+escape(original)+'</pre></details>',
        f'<p><b>{provenance["total_calls"]:,} new saved generations.</b> The conservative estimate before credits is <b>${ledger["new_usd"]:.2f} new</b>, bringing E21–E25 to ${ledger["total_usd"]:.2f} of the shared $20. This estimate includes startup attempts and a buffer. The provider invoice can differ.</p>',
        '<div class="links">'+ ' '.join(link(f,t) for f,t in [('README.md','Reproduce the results'),('PROTOCOL.md','Study protocol'),('E25-freeze.md','Transfer decision'),('E25-reference-stress.md','Stress-test design'),('replay-note.md','Exploratory replay'),('provenance.json','Raw-output inventory'),('billing.json','Cost ledger'),('mbpp-results.json','MBPP+ scores'),('human-results.json','HumanEval+ scores'),('stress-results.json','Stress-test scores'),('fallible-oracle-replay.json','Replay scores'),('trust-controls.json','Sensitivity controls'),('mbpp-audit.json','MBPP+ parser audit'),('human-audit.json','HumanEval+ parser audit')])+'</div></section>']
    css = """
:root{--ink:#182f37;--muted:#485c64;--line:#d3dfdd;--green:#126660;--purple:#633f91}*{box-sizing:border-box}body{margin:0;background:#f6f7f3;color:var(--ink);font:17px/1.57 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:1060px;margin:auto;padding:22px 28px 70px}a{color:var(--green);text-underline-offset:.18em}a:focus-visible,summary:focus-visible{outline:3px solid #a74512}nav{font-size:14px;margin:0 0 22px}nav span{margin:0 7px;color:#667}header,section{background:white;border:1px solid var(--line);border-radius:14px;padding:clamp(20px,4vw,44px);margin-bottom:20px}header{border-top:5px solid var(--green);background:linear-gradient(135deg,#f3faf6 0%,white 85%)}h1,h2,h3{line-height:1.13;letter-spacing:-.035em;margin:.25em 0 .55em}h1{font:600 clamp(40px,7vw,76px)/1.02 Georgia,serif;letter-spacing:-.055em}h2{font-size:clamp(26px,4vw,38px)}h3{font-size:24px;margin-top:1.4em}p{margin:.65em 0}.dek{font-size:20px;max-width:740px}.tag,small{display:block;color:var(--green);font-size:12px;line-height:1.5;letter-spacing:.065em;font-weight:750}.tag{text-transform:uppercase;margin:0 0 12px}.story,.steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:22px}.story a,.steps div{display:block;padding:16px;background:white;border:1px solid var(--line);border-radius:7px;color:var(--ink);text-decoration:none}.story a{border-top:3px solid #c1a36a}.story a:nth-child(2){border-top-color:var(--purple)}.story a:nth-child(3){border-top-color:var(--green)}.story a:hover{background:#f4f7f4}.story b,.steps b{display:block;font-size:18px;line-height:1.3;margin:5px 0}.story span,.steps p{display:block;font-size:15px;line-height:1.42;color:var(--muted)}.steps div{background:#f5f5fa}.steps div:last-child{background:#edf6f2}.take,.next{border-left:4px solid var(--green);padding:13px 18px;background:#eff7f3;margin:18px 0 4px}ul{padding-left:22px}li{margin:.35em 0}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px;margin:.7em 0}th,td{text-align:left;border-bottom:1px solid var(--line);padding:10px 9px;font-variant-numeric:tabular-nums;vertical-align:top}th{font-weight:680}thead{background:#edf4f2;font-size:14px}td small,th small{font-size:11px;margin-top:4px}figure{margin:22px 0 8px;border:1px solid var(--line);padding:12px;border-radius:6px}figure img{display:block;width:100%;height:auto}figcaption,details p,details li{font-size:15px}figcaption{color:var(--muted);margin:8px 4px 2px}details{border-top:1px solid var(--line);margin-top:15px;padding-top:10px}summary{cursor:pointer;color:var(--green);font-weight:650}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f4;padding:15px;font-size:13px}.links{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px}code{background:#eef1ee}@media(max-width:680px){main{padding:14px 11px}.story,.steps{grid-template-columns:1fr;gap:7px}.story a,.steps div{padding:10px 14px}.dek{font-size:18px}table{min-width:480px}body{font-size:16px}section,header{padding:20px 16px}figure{padding:5px}.scroll{margin-right:-5px}}@media print{body{background:white}main{max-width:none}header,section{border:0;margin:0;padding:16px 0}figure,table,.steps{break-inside:avoid}nav,.links{display:none}}
"""
    REPORT.write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>When should a judge trust a test? · E23–E25</title><style>'+css+'</style></head><body><main>'+''.join(parts)+'</main></body></html>')


if __name__ == '__main__':
    main()
