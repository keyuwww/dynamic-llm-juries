"""Generate a source-backed Markdown genealogy; performs no model calls."""
from pathlib import Path
import json,textwrap
from decimal import Decimal,ROUND_HALF_UP
from ancestry_cards import render_cards
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/judge_evolution_prompt_ancestry.md'
RUNS={'old':ROOT/'experiments/judge_evolution/results/baseline_v3','new':ROOT/'experiments/judge_evolution_published/results/v4'}
BENCHES={'bffpair':'BFF pairwise','alpacafarm':'AlpacaFarm'}
SUMMARIES={
('old','bffpair'):{'standard':'Directly compare A/B for correctness and instruction following.','manual_rubric':'Checklist: requirements, facts, assumptions, dates, units and calculations.','manual_skill':'Derive the decisive requirement; independently check it and the opposing argument.','manual_workflow':'Question-only reference solution/checklist, then compare A/B using that fallible evidence.','g1_single':'Extract requirements, recompute central numbers, classify decisive versus minor errors.','g2_single':'Expand factual/quantitative/completeness criteria, with finance formulas and error priorities.','g1_workflow':'Question-only formula/assumption/arithmetic checklist; then recompute and compare answers.','g2_workflow':'Read A/B, extract and recompute quantitative claims; judge from a structured error/correction list.'},
('old','alpacafarm'):{'standard':'Directly compare A/B for correctness and instruction following.','manual_rubric':'Checklist: requirements, facts, assumptions, dates, units and calculations.','manual_skill':'Derive the decisive requirement; independently check it and the opposing argument.','manual_workflow':'Question-only reference solution/checklist, then compare A/B using that fallible evidence.','g1_single':'Prioritize factual correctness, completeness and constraints; use style as a tie-breaker.','g2_single':'Explicit correctness > completeness > constraints > style hierarchy; concise-answer tie-break.','g1_workflow':'Read A/B, extract requirements and claims, flag errors; then adjudicate against that evidence.','g2_workflow':'Structured meets/partly/fails checklist; weighted scoring: correctness 2, completeness 1, constraints 1, style 0.5.'},
('new','bffpair'):{'original':'Original paper K.7/K.8: correctness-only comparison, explanation and [[A]]/[[B]] verdict.','g1_single':'Short correctness-only rubric; identify errors/omissions; choose A if equally correct.','g2_single':'Shorter correctness-only comparison; remove the explicit choose-A tie rule.','g1_workflow':'Read A/B, produce up to five correctness-analysis bullets; judge using fallible analysis.','g2_workflow':'Shorten the same analysis-to-judgment workflow; retain choose-A ties and first-turn evidence wording.'},
('new','alpacafarm'):{'original':'Original AlpacaFarm guidelines and demonstrations; target batch adapted from five comparisons to one.','g1_single':'Remove long demonstrations; judge helpfulness, factual accuracy and naturalness; output only the choice.','g2_single':'Same final system prompt as G1; replace only the short prefatory user guidelines.','g1_workflow':'Read A/B and analyze strengths/weaknesses; a second call outputs only the preference choice.','g2_workflow':'Evidence and final system prompts identical to G1; change only the short user guidelines.'}}
def load(p):return json.loads(p.read_text())
def rows(p):return [json.loads(l) for l in p.open()]
def relative(p):return '../'+str(p.relative_to(ROOT))
def score(rs):
 if not rs:return 'not evaluated'
 n=len(rs);k=sum(r['correct'] for r in rs);percent=(Decimal(k)*100/Decimal(n)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP);return f'{k}/{n} ({percent}%)'
def cost(rs):
 return f'${1000*sum(r["cost"] for r in rs)/len(rs):.3f}' if rs else 'not evaluated'
def select(rs,b,c,phase,model='qwen3.5-9b'):
 return [r for r in rs if r['bench']==b and r['candidate']==c and r['phase']==phase and r['model']==model]
def decision(run,b,c,frozen,diagnostic):
 cid=c['id'];selected=[family for family,v in frozen['winners'].items() if v['id']==cid]
 if run=='old':
  if selected:return 'SELECTED '+('/'.join(selected))+' winner; frozen for test.'
  if cid=='standard':return 'BASELINE CONTROL; excluded from selection; tested separately.'
  if cid=='manual_workflow':return 'Not selected; tested separately as the handwritten workflow control.'
  if cid in {v['id'] for v in frozen['shortlist']}:return 'Validated, but not selected.'
  return 'Not shortlisted for validation; no final test.'
 if selected:return ('RETAINED original for BOTH policy families; baseline tested.' if cid=='original' else 'SELECTED '+('/'.join(selected))+' winner; frozen for test.')
 if diagnostic and cid in {v['id'] for v in diagnostic['winners'].values()}:return 'Not policy winner; SELECTED best learned family alternative for diagnostic test.'
 if cid=='original':return 'BASELINE CONTROL; eligible but beaten on validation; tested.'
 return 'Validated, but not selected; no final test.'
def main():
 text=['# Prompt evolution: ancestry, accuracy and selection decisions','',
'Updated: 2026-11-09. Generated from saved candidates, parent links, frozen selections and per-item evaluations. **No new model calls.**','',
'## Selection policy update','',
'**For the next experiment, all parent and final selection will use validation accuracy across generations.** Search examples and errors guide learning; every candidate is validated immediately. [Updated protocol and runner](judge_evolution_validation_selection.md). This change is implemented and checked offline, but has not produced new experiment results. The charts below preserve the historical selection decisions; their search-based parent rule has not been retroactively changed.','',
'## How to read the trees','',
'- **One node = one candidate procedure**, not a different judge model. Names such as `g1_single` are local to their run and benchmark; matching names across runs do not imply matching prompts.',
'- **Search and validation scores use Qwen3.5-9B only.** Each set has 32 A/B presentations. Final scores for 4B, 9B and 120B appear below each tree.',
'- Accuracy is agreement with the human label; invalid/missing choices count wrong. Both answer orders are included, so presentations are not independent questions.',
'- Costs alongside node scores are per 1,000 presentations at the recorded token prices, including both calls for workflows. They explain accuracy ties; cost is a tie-breaker, not a weighted fitness term.',
'- A branch means **the recorded parent**, not merely the preceding generation. The second generation can branch from an original seed.',
'- `SINGLE` uses one call. `QUESTION-FIRST` generates evidence without seeing the current candidate answers. `PAIR-FIRST` sees both answers when generating evidence, followed by a final judging call.',
'- **“Decision” describes selection/testing status**, not an individual item’s A/B prediction. Individual verdicts remain in the linked evaluation files.',
'- **Old:** four seeds + two children per generation = eight candidates per benchmark. Only a four-candidate shortlist receives validation; the standard baseline is excluded from selection.',
'- **New:** one published-prompt seed + two children per generation = five candidates per benchmark. All five receive validation; the original remains eligible in both policy families.',
'- These are custom bounded searches, **not executions of GEPA, Promptbreeder or the full AutoCalibrate algorithm**. All final results are exploratory; the split has already been examined.','',
'## Overview','',
'| Run | Generation 0 | Generation 1 adds | Generation 2 adds | Final selection |',
'| --- | --- | --- | --- | --- |',
'| Old custom-seed evolution | 3 single-call seeds + 1 two-call seed | 1 single + 1 workflow | 1 single + 1 workflow | Search shortlist: 2 non-standard singles + 2 workflows; select one per family on validation |',
'| New paper-prompt evolution | 1 original paper prompt | 1 single + 1 workflow | 1 single + 1 workflow | Validate all 5; original eligible in both families |','',
'Parent selection in both runs uses **search accuracy first, then lower observed mean cost**, within each family. For the new run’s first workflow generation, the original single-call prompt is the bootstrap parent because no workflow exists yet. All previous candidates remain in the population: each round chooses parents rather than deleting every loser. Final selection uses validation accuracy, then cost; stable candidate order breaks exact ties. Accuracy is correct A/B decisions divided by presentations, with missing or invalid verdicts counted wrong. Neither confidence, rationale quality nor the optimizer’s opinion is the fitness metric.','']
 records={}
 for run,path in RUNS.items():
  ev=rows(path/'evaluations.jsonl');records[run]=ev
  for b,title in BENCHES.items():
   cs=load(path/f'candidates_{b}.json');by={c['id']:c for c in cs};frozen=load(path/f'frozen_{b}.json');diagnostic=load(path/'diagnostic_frozen_alpacafarm.json') if run=='new' and b=='alpacafarm' else None
   assert len(cs)==(8 if run=='old' else 5)
   card=render_cards(run,b,cs,ev,frozen,diagnostic,ROOT)
   image_path='assets/judge_prompt_ancestry/'+card.name
   text += [f'## {"Old custom-seed evolution" if run=="old" else "New paper-prompt evolution"} — {title}','',f'![{run} {title}: prompt ancestry by generation, with selected and diagnostic candidates highlighted.]({image_path}.png)','',f'[Open the full-size vector chart]({image_path}.svg). Each card shows a short prompt-style summary plus **S = search, V = validation, T = test accuracy on 9B**. Every prompt has a search score; “—” means that stage was not run. Green outlines mark policy winners; amber dashed outlines mark diagnostic alternatives. Test scores are descriptive, not used for selection.','',

    f'Sources: [candidates]({relative(path/f"candidates_{b}.json")}) · [frozen selection]({relative(path/f"frozen_{b}.json")}) · [evaluations]({relative(path/"evaluations.jsonl")}).','', '```text']
   children={cid:[] for cid in by};roots=[]
   for c in cs:
    if c['parent'] is None:roots.append(c['id'])
    else:assert c['parent'] in by;children[c['parent']].append(c['id'])
   visited=[]
   def draw(cid,prefix,last):
    c=by[cid];visited.append(cid);lead=prefix+('└── ' if last else '├── ');cont=prefix+('    ' if last else '│   ')
    kind={'single':'SINGLE','question_first':'QUESTION-FIRST (2 calls)','pair_first':'PAIR-FIRST (2 calls)'}[c['flow']]
    sr=select(ev,b,cid,'search');vr=select(ev,b,cid,'validation');assert len(sr)==32 and (not vr or len(vr)==32)
    text.append(lead+f'{cid} [G{c["generation"]}; {kind}]')
    for content in ['Prompt: '+SUMMARIES[(run,b)][cid],f'Search: {score(sr)}; validation: {score(vr)}.',f'Mean cost /1k items: search {cost(sr)}; validation {cost(vr)}.','Decision: '+decision(run,b,c,frozen,diagnostic)]:
     for line in textwrap.wrap(content,width=105-len(cont)):text.append(cont+line)
    tr=select(ev,b,cid,'test') or select(ev,b,cid,'diagnostic_test')
    if tr:text.append(cont+f'9B final: {score(tr)}'+(' [diagnostic, not policy winner]' if tr[0]['phase']=='diagnostic_test' else ''))
    if children[cid]:text.append(cont+'│')
    for i,k in enumerate(children[cid]):draw(k,cont,i==len(children[cid])-1)
   for i,cid in enumerate(roots):draw(cid,'',i==len(roots)-1)
   assert set(visited)==set(by) and len(visited)==len(by)
   text += ['```','', '**Final executions on the same test items:**','', '| Candidate | Status | Qwen 4B | Qwen 9B | GPT-OSS 120B |','| --- | --- | --- | --- | --- |']
   tested=[]
   for c in cs:
    cid=c['id'];phase='test' if select(ev,b,cid,'test') else 'diagnostic_test'
    if not select(ev,b,cid,phase):continue
    tested.append(cid);label='Diagnostic learned alternative' if phase=='diagnostic_test' else 'Baseline control' if cid in ['standard','original'] else 'Handwritten workflow control' if run=='old' and cid=='manual_workflow' else 'Selected '+c['family']
    values=[score(select(ev,b,cid,phase,model)) for model in ['qwen3.5-4b','qwen3.5-9b','gpt-oss-120b']]
    text.append('| `'+cid+'` | '+label+' | '+' | '.join(values)+' |')
   text.append('')
   if run=='old':text += ['**Note:** the winning single-call candidate was `manual_rubric`, an unchanged generation-0 handwritten seed—not an evolved child. The selected workflow was an evolved child.','']
   if run=='new' and b=='alpacafarm':text += ['**Policy versus diagnostic decision:** validation retained `original` for both families (25/32, 78.13%). Every learned candidate scored 24/32 (75.00%). The cheaper generation-1 alternatives were separately frozen for diagnostic testing. [Diagnostic selection record]('+relative(path/'diagnostic_frozen_alpacafarm.json')+').','']
 text += ['## C3: the old evolved workflows transferred into the current setup','',
'**This is an import, not generation 3 and not another evolution run.** The exact old evidence/final system prompts, JSON contract and parser were retained. The current full item contexts and 4,096/8,192 evidence/final token allowances were used. The method was added after viewing prior results, so this comparison is explicitly post-hoc.','',
'```text','Old BFF g2_workflow       ── freeze/import ──> C3 legacy_evolved on BFF','Old AlpacaFarm g1_workflow ── freeze/import ──> C3 legacy_evolved on AlpacaFarm','                                             No new children or selection','```','',
'| Benchmark | Historical selected workflow, 9B | Transferred C3, 4B | Transferred C3, 9B | Transferred C3, 120B |','| --- | --- | --- | --- | --- |']
 transfer=ROOT/'experiments/judge_evolution_published/results/legacy_transfer_v1';te=rows(transfer/'evaluations.jsonl')
 for b,title in BENCHES.items():
  cid=load(RUNS['old']/f'frozen_{b}.json')['winners']['workflow']['id'];oldscore=score(select(records['old'],b,cid,'test'));values=[score(select(te,b,'legacy_evolved','legacy_transfer_test',model)) for model in ['qwen3.5-4b','qwen3.5-9b','gpt-oss-120b']];text.append('| '+title+' | '+oldscore+' | '+' | '.join(values)+' |')
 text += ['','[Transfer manifest]('+relative(transfer/'manifest.json')+') · [transfer evaluations]('+relative(transfer/'evaluations.jsonl')+') · [paired C3−C2 changes]('+relative(transfer/'paired_comparison.json')+').','',
'## Exact stored candidate instructions','',
'Each expandable item below contains the **verbatim stored candidate instruction fields**, including both workflow stages. These are not reconstructed full API requests: the runner also supplies the current question/answers, generated evidence and fixed wrappers. For actual executed request messages and output contracts, see the [HTML prompt audit](../reports/judge-evolution-baseline.html#prompts).','',
'Old candidates use a common JSON contract. New candidates use BFF `[[A]]`/`[[B]]` or AlpacaFarm `Output (a)`/`Output (b)`. Transferred C3 preserves the old JSON contract. BFF `system` and `system_turn2` are alternative final prompts for conversation turns 1 and 2, **not two workflow stages**.','']
 for run,path in RUNS.items():
  for b,title in BENCHES.items():
   text += [f'### {"Old" if run=="old" else "New"} — {title}','']
   for c in load(path/f'candidates_{b}.json'):
    fields={k:c[k] for k in ['id','generation','parent','flow','first','final','system','system_turn2','guidelines'] if k in c};text += ['<details>',f'<summary>{run} / {b} / {c["id"]} — exact stored instructions</summary>','','```json',json.dumps(fields,ensure_ascii=False,indent=2),'```','','</details>','']
 text += ['## Reproducibility and interpretation','',
'- Generated by [build_ancestry.py](../experiments/judge_evolution_published/build_ancestry.py). All node accuracies are recomputed from the saved per-item evaluations; no manually copied percentages or new calls.',
'- Across both runs and both benchmarks, the document covers **26 candidate nodes**: 16 old + 10 new. The two C3 transfers reuse old nodes and do not increase the ancestry count.',
'- BFF test: 48 presentations from 12 source groups. AlpacaFarm test: 80 presentations from 40 source groups. Search and validation have 32 presentations each, respectively 8 BFF or 16 AlpacaFarm groups.',
'- Old versus new historical scores are not a controlled prompt-only comparison: prompt content, context formatting, output contracts and generation allowances changed. The C3 transfer narrows those runtime differences but retains the legacy output contract/wrappers.',
'- A higher search or validation score is not evidence of test improvement. Selection never uses the test scores shown in the trees; C3 itself was chosen as a post-hoc follow-up.',
'- The new BFF workflow retains a first-turn evidence instruction even on second-turn items and a choose-A tie rule. The old BFF workflow includes assumed discount rates. They are preserved procedure characteristics, not corrections made after examining test results.','']
 OUT.write_text('\n'.join(text));print(f'Wrote {OUT} ({OUT.stat().st_size:,} bytes; 26 ancestry nodes)')
if __name__=='__main__':main()
