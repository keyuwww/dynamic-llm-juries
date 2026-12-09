"""Report the offline student-rollout correction corpus and relevant prior art."""
import json, html, sys, os
from pathlib import Path
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
from report_development import CSS
R=H.parents[1]/'reports/small-judge-sprint'
m=json.loads((H/'correction_corpus/metrics.json').read_text())
rows=[json.loads(s) for s in (H/'correction_corpus/verified_corrections.jsonl').open()]
refs={r['id']:r for r in json.loads((H/'literature/verified_methods.json').read_text())}
def cite(k):
    r=refs[k]
    return '<a href="'+r['url']+'">'+html.escape(r['title'])+'</a> ('+html.escape(r['venue'])+')'
body='''<div class="card"><b>Teach corrections of actual student errors, with component-level verification.</b> A cheap next learning signal is already present in our saved rollouts. We built a replayable correction corpus without another model call. It is ready for a controlled future adaptation test; no model was trained on it during this sprint.</div>
<div class="card warn"><b>Dataset-building proof of concept, not a new accuracy gain.</b> These are 192 saved outputs on 64 presentations from only eight price scenarios and one financial concept. All were previously inspected. A development split does not make them a new untouched test.</div>
<h2>Why filter-by-final-success is insufficient</h2>'''
o=m['overall']
body+=f'''<p>Among <b>{o['terminal_successes']} correct final A/B choices</b>, <b>{o['terminal_successes_with_wrong_program']}</b> have an incorrect executed program result and <b>{o['terminal_successes_with_any_component_error']}</b> have at least one incorrect checked component. Only {o['all_components_correct']} outputs get allocation, numerical program outcome, stated number and final choice all right. Conversely, {o['program_correct_but_final_wrong']} outputs calculate the right numerical result but select the wrong final answer.</p>
<p>This is a deliberately narrow synthetic contrast, not a prevalence estimate for financial rationales. Numeric outcome equality also does not prove the formula is semantically correct for every counterfactual input.</p>'''
os.environ.setdefault('MPLCONFIGDIR','/tmp/small-judge-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
fig,ax=plt.subplots(figsize=(10,5.2),layout='constrained')
z=m['by_condition']; y=np.arange(len(z))
bad=np.array([r['terminal_successes_with_any_component_error'] for r in z]); good=np.array([r['terminal_successes'] for r in z])-bad
labels=[r['model'].replace('_',' ')+' / '+('fresh' if r['subsplit']=='fresh_wording' else 'original') for r in z]
ax.barh(y,good,color='#16856b',label='All four checked components correct')
ax.barh(y,bad,left=good,color='#d5a348',label='Final answer right; at least one component wrong')
ax.set(yticks=y,yticklabels=labels,xlabel='Outputs retained by a final-answer-only success filter',xlim=(0,32),title='A successful final answer can be a poor teaching trace')
ax.invert_yaxis();ax.grid(axis='x',alpha=.15);ax.legend(loc='upper center',bbox_to_anchor=(.5,-.15),ncol=1)
for ext in ['svg','png']:fig.savefig(R/'assets'/('correction_corpus.'+ext),dpi=170)
plt.close(fig)
body+='''<img style="width:100%" src="assets/correction_corpus.svg" alt="Correct final decisions can coexist with wrong allocation, program outcomes or stated numbers">
<h2>What the corpus contains</h2><ol>
<li><b>Original student state:</b> question, both responses, actual saved JSON, source call hash, model and scenario identifiers.</li>
<li><b>Deployment-observable feedback:</b> the bounded executor's computed value, internal agreement checks and any uniquely matching candidate. The feedback includes no correct allocation or evaluation label.</li>
<li><b>Verified training target:</b> the synthetic task's explicit allocation plus an independent Fraction-based return calculation. Preserve an original expression only after unique source-price binding and a rational-function identity check against the intended formula; all divisors must be certified nonzero for positive prices. Otherwise use the checked canonical program. Repair allocation, stated number and final choice separately.</li>
<li><b>Component labels:</b> distinguish allocation, program outcome, stated number and final choice. These are supervision targets, not inputs that a deployed system gets for free.</li>
<li><b>Grouped development manifest:</b> six price scenarios for future fitting and two for diagnostic validation. Both orders, both allocation regimes, wordings and all three model traces stay together. All eight scenarios are now inspected regression material.</li></ol>
<div class="card"><b>Training can change the predictor; formatting repair cannot supply missing semantics.</b> Simply binding the final fields to execution repairs a composition error when the program is right. It also confidently preserves the wrong allocation if the program is wrong. A scope/formula component therefore needs its own supervised outcome and unsupported-task path.</div>
<h2>Published learning methods to compare</h2>'''
body+='<p><b>'+cite('gkd')+'</b><br>GKD addresses the mismatch between teacher-forced training sequences and student-generated sequences. It evaluates teacher token distributions on student rollouts and permits several divergences. Its teacher distribution is not available merely because we saved a teacher’s final rationale. Our offline correction corpus borrows the student-state idea; it is not an implementation of GKD or an online update/resampling loop. Publication was verified in official proceedings and DeepMind’s publication page; the authors’ January 2024 v3 was inspected after the proceedings download timed out.</p>'
body+='<p><b>'+cite('minillm')+'</b><br>MiniLLM studies reverse-KL distillation with a policy-gradient optimization scheme and stabilizing techniques. This is a different objective from correcting JSON with supervised targets. A faithful comparison needs teacher-distribution access and a compatible token representation, or an explicit cross-tokenizer method. Do not silently replace it with majority-vote labels. Official proceedings confirm publication; the authors’ April 2024 v4 was read, rather than the later revised preprint.</p>'
body+='<p><b>'+cite('step-by-step')+'</b><br>This method uses separate task-prefixed label-prediction and rationale-prediction objectives. The label can be generated without emitting the rationale at deployment. It motivates an inexpensive auxiliary typed-program task alongside a short judgment head. It differs from our rationale-before-verdict target and from teacher-forcing a correct rationale while supervising only its last decision token. Rationale quality still matters; reported gains on its NLP benchmarks do not establish finance transfer.</p>'
body+='''<h2>Do not preserve a program from one lucky value</h2><p>The conservative symbolic pass certifies<b>73 of192</b> original programs. Another<b>47</b> have a correct numerical outcome but do not receive that certificate: repeated source prices make literal binding ambiguous, or the expression fails the source-only/identity contract. Lack of certification is not itself a model error. Such targets use the verified canonical expression. The full corpus and metric hashes are regenerated after this curation change.</p><h2>The next matched test</h2><ul>
<li>Compare same-example label SFT, verified canonical-process SFT, auxiliary program/label tasks, and student-state correction SFT.</li>
<li>Match unique source groups, processed-token budget, update count and random seeds. Include an equal-budget random-data control and replay for unrelated tasks.</li>
<li>Run the untrained short formula-selector and fixed tool pipeline as controls; training should solve a measured remaining weakness.</li>
<li>Separate first-attempt judgment from repair success, correction-induced spoils, component quality, supported coverage and total model/tool cost.</li>
<li>Use fresh numbers and descriptions for an inner mechanism test, then fresh source questions and concepts for transfer. This corpus is not the outer test.</li>
<li>Consider true on-policy distillation only after validating access, tokenization, teacher quality and cost. A tool-verified correction round is the cheaper first experiment.</li></ul>'''
ex=next(r for r in rows if r['model']=='process_trained' and r['subsplit']=='fresh_wording' and r['component_labels']['program_numeric_outcome_correct'] and not r['component_labels']['final_choice_correct'])
body+='<details><summary>Example: student state, observable feedback and corrected target</summary><pre>'+html.escape(json.dumps({k:ex[k] for k in ['item_key','original','observable_feedback','component_labels','target']},indent=2))+'</pre></details>'
body+='''<p><a href="evidence/correction_corpus.json">Portable corpus metrics</a> · Full 192-record corpus: <code>experiments/small_judge_sprint/correction_corpus/verified_corrections.jsonl</code>. Nine local adversarial curation fixtures pass, including a wrong formula with a coincidentally correct result, copied constants and an unsafe removable division pole. These are code checks, not additional LLM evaluations. <a href="evidence/correction_certification_audit.json">Certification fixtures</a>. No paid inference, weight updates or student improvement is claimed by corpus construction.</p><p><a href="24-matched-process-control.html">Underlying matched experiment</a> · <a href="31-failure-curriculum.html">Other verified curricula</a> · <a href="29-next-study.html">Next-study design</a> · <a href="index.html">Research home</a></p>'''
(R/'35-student-corrections.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Learn from checked student errors</title><style>'+CSS+'</style></head><body><main><p class="tag">Student-state correction · offline corpus proof of concept</p><h1>Teach the error the student actually makes.</h1>'+body+'</main></body></html>')
print('Student-correction corpus report written')
