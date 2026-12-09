"""Consolidate the implemented protocol as a Notion-ready experiment plan; no model calls."""
import ast,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
node=ast.parse((ROOT/'experiments/judge_evolution/run.py').read_text());constants={}
for stmt in node.body:
 if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and isinstance(stmt.targets[0],ast.Name) and stmt.targets[0].id in ['STANDARD','CHECKLIST','SKILL','SOLVE','FUSION','RULE','FINAL']:constants[stmt.targets[0].id]=ast.literal_eval(stmt.value)
optimizer=next(ast.literal_eval(n.value) for n in ast.walk(node) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='prompt' for t in n.targets) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str) and n.value.value.startswith('You optimize small-model'))
s=[]
s.append('''<callout icon="🧪" color="blue_bg">
<b>Complete experiment plan / implemented protocol.</b> Test whether a strong offline optimizer can improve smaller LLM judges by evolving a single-call rubric/skill or a constrained two-call workflow. Execution is complete; this document consolidates the implemented setup and its development corrections. It is <u>not a retrospective preregistration</u>. No new experiment is started by this update.
</callout>

Research basis: <mention url="https://app.notion.com/p/4130d7b14b7381b3a0bcfc6b78240a4b">Literature review — evolving agents for domain-adapted LLM judges</mention>. Project home: <mention url="https://app.notion.com/p/4100d7b14b738077a651dc5f7052de07">AC297r ideas</mention>.

## Objective and setup

Learn a reusable evaluation procedure from development cases, freeze it, and compare its performance and cost on new source groups and other model sizes.

- <b>Benchmarks:</b> BFF pairwise (finance correctness) and AlpacaFarm (human preference). Both contain a question and responses A/B; the objectives differ.
- <b>Target executor:</b> Qwen3.5-9B. <b>Offline optimizer:</b> GPT-OSS-120B with 128K context. <b>Frozen transfer:</b> Qwen3.5-4B. <b>Large-model comparator:</b> GPT-OSS-120B, executing the same candidate procedures.
- <b>At inference:</b> every stage in a small-model workflow uses that small model. The strong optimizer is not a hidden runtime verifier.
- <b>Inputs:</b> original question and A/B responses, optionally a newly generated evidence record. Neither current human labels nor the eight cached judge rationales enter judging prompts.
- <b>Local reuse:</b> cached data, labels for offline scoring, historical expert verdicts, source groups, exact repeated requests, and previously saved workflow steps.
- <b>New inference:</b> candidate executions, development-based optimizer proposals, and fresh held-out judge decisions. Model weights remain frozen.

## What evolves?

| Family | Candidate artifact | Allowed changes | Runtime |
| --- | --- | --- | --- |
| Rubric / skill | One judging instruction string | Checking order, criteria emphasis, explicit reasoning instructions | One model call |
| Workflow | Evidence instructions + final instructions + evidence visibility | What evidence is generated; whether the first stage sees only the question or also A/B; how the final judge uses evidence | Two serial model calls |

A skill embedded in one prompt is still prompt optimization. The workflow search changes prompts, roles and evidence access inside a fixed two-stage structure. It does not discover arbitrary graphs or reproduce AFlow’s MCTS. No calculator, retrieval, generated code, fine-tuning or unbounded debate was included in this baseline.

## Data, grouping and partitions

| Benchmark | Available cached items / source groups | Search | Validation | Held-out evaluation |
| --- | --- | --- | --- | --- |
| BFF pairwise | 884 / 60 | 32 presentations / 8 groups | 32 / 8 | 48 / 12 |
| AlpacaFarm | 1,002 / 501 | 32 presentations / 16 groups | 32 / 16 | 80 / 40 |

1. Require a usable benchmark label and records from all eight historical judges. Historical verdict parsing may still be missing; preserve that as null for baseline scoring.
2. Group by original source question/conversation before sampling; keep both A/B presentation orders and related candidate variants in one partition.
3. Audit exposure from the earlier router experiment: evaluation groups, recorded demonstrations, pilot current items, and question text in pilot prompts. Choose held-out groups from the remaining set without consulting correctness.
4. Shuffle eligible held-out groups with seed 719; select 12 BFF groups and 40 AlpacaFarm groups. Shuffle remaining groups with seed 721; take the search groups followed by validation groups.
5. Within each group, reproducibly shuffle pair IDs using a hash of benchmark and group. Retain at most two BFF candidate pairs or one AlpacaFarm pair, always including both orders.
6. Freeze item IDs, group IDs, order mapping, source file hashes and model settings in the manifest. Use identical items for all compared methods within a partition.

<u>This is not another 70/30 router split or a run over the entire dataset.</u> It is one compact search/validation/evaluation split. All selected data has historical cached judgments and appeared in earlier aggregate analyses. Held-out means excluded from this adaptive search and the recorded prior router prompt exposure; it does not mean globally untouched confirmation.

## Initial population and candidate schema

Four generation-zero seeds:

| ID | Family | First-stage access | Purpose |
| --- | --- | --- | --- |
| standard | Single | Not applicable | Fresh ordinary judging baseline |
| manual_rubric | Single | Not applicable | Hand-written checklist control |
| manual_skill | Single | Not applicable | Hand-written structured checking control |
| manual_workflow | Workflow | Question only | Independent reference/checklist, then adjudication |

Each mutation round produces one new single-call child and one workflow child. After two rounds there are <b>eight candidates per benchmark</b>: five single-call candidates, including standard, and three workflows.

```json
{
  "id": "g1_workflow",
  "family": "workflow",
  "flow": "question_first",
  "first": "Evidence-generation instructions",
  "final": "Final adjudication instructions",
  "parent": "manual_workflow",
  "generation": 1,
  "change_rationale": "The development failure this change addresses"
}
```

Permitted flow values: single, question_first, pair_first. A single-call candidate must use single; a workflow must use one of the two evidence-access modes. Mutation instructions are limited to 2,400 characters each; final instructions must contain at least 20 characters. Structural validity and length are checked. Semantic preservation of the benchmark objective was requested in the optimizer prompt but was <b>not automatically enforced</b>.

## Exact search and selection procedure

1. Run a development-only format gate for each model on two search presentations from each benchmark: 12 logical feasibility evaluations. Require a recoverable A/B verdict; do not require a correct verdict to pass.
2. Evaluate all four seeds on the full search partition using Qwen9B.
3. Select the highest-scoring parent within each family. Rank by search accuracy, then lower mean runtime cost; stable ordering breaks an exact tie. The standard seed may be the single-call parent.
4. Build optimizer feedback for each parent: its full definition, search accuracy, up to the first three errors and one correct control, including question/A/B, development human preference, and the actual judge output. The selection is deterministic, not a claim of representative error coverage.
5. Ask GPT-OSS-120B for exactly two children, validate their structure, save their parentage and change reasons, and execute them on every search item with 9B. Append them to the archive; repeat for generation two.
6. Shortlist the top two non-standard single-call candidates and top two workflows by search performance. Evaluate all four on the separate validation partition using 9B.
7. Select one winner per family by validation accuracy, then lower cost, then stable order. A hand-written seed may win; do not force an evolved child to win.
8. Freeze both benchmarks’ selected candidates and record hashes before dispatching any held-out inference.
9. Execute the frozen conditions on 9B, 4B and 120B. Do not mutate, select a new winner, or revise the parsing policy after viewing held-out results.

## Information-flow / computation graph

Gray = local data, cache or scoring. Blue = new model inference. Purple = the frozen artifact. This is an information-flow graph; it does not claim that replayed cached judgments identify causal effects.

```mermaid
flowchart TD
    D["Search cases and labels — local"] --> O["120B optimizer — NEW"]
    S["Seed prompts and workflow archive — local"] --> O
    O --> C["Candidate rubric or workflow — NEW artifact"]
    C --> E["9B candidate execution — NEW calls"]
    D --> E
    E --> F["Search fitness and failure records — local"]
    F --> O
    C --> V["9B validation execution — NEW calls"]
    Y["Validation labels — scoring only"] --> R["Select winner — local"]
    V --> R
    R --> Z["Freeze winners for BOTH benchmarks"]
    Z --> Q["Held-out 9B / 4B / 120B execution — NEW"]
    X["Held-out question and A/B — local"] --> Q
    Q --> P["A/B verdict, checks, rationale — NEW"]
    H["Held-out labels — scoring ONLY"] --> M["Paired metrics and uncertainty — local"]
    P --> M
    B["Cached historical expert verdicts — local"] --> M
    classDef local fill:#eef1f5,stroke:#64748b,color:#172033;
    classDef fresh fill:#dbeafe,stroke:#2563eb,color:#172033;
    classDef frozen fill:#ede9fe,stroke:#7c3aed,color:#172033;
    class D,S,F,Y,R,X,H,M,B local;
    class O,C,E,V,Q,P fresh;
    class Z frozen;
```

### Runtime for each condition

```mermaid
flowchart LR
    A["Question + A/B"] --> B["Single-call rubric or skill"] --> C["Final A/B + rationale"]
    D["Question only OR question + A/B"] --> E["Evidence call"]
    E --> F["Fallible evidence record"]
    A --> G["Adjudication call"]
    F --> G
    G --> H["Final A/B + rationale"]
```

The evidence and adjudication calls use the same execution model. The manual workflow hides A/B from evidence generation; an evolved workflow may expose them. There is no panel selection or top-three judge ranking in this experiment.

## Exact prompt contract

The following templates reflect the final active protocol. Placeholders are populated with real dataset text or candidate instructions; they are not extra reference information.
''')
s.append('### Shared instructions and benchmark objectives\n\n```txt\nSHARED RULE\n'+constants['RULE']+'\n\nBFF OBJECTIVE\nJudge finance correctness, including whether calculations and assumptions answer the actual question. Substantive correctness takes priority over style.\n\nALPACAFARM OBJECTIVE\nJudge human preference: helpfulness, accuracy, relevance, and following the actual user request. Respect subjective or creative requests; do not substitute a finance or factual-correctness-only rubric.\n```\n')
s.append('### Full single-call template\n\n```txt\nSYSTEM\n'+constants['RULE']+'\n[BENCHMARK OBJECTIVE]\n[CANDIDATE FINAL INSTRUCTIONS]\n'+constants['FINAL']+'\n\nUSER\nQUESTION\n[Original dataset question]\nRESPONSE A\n[First presented response]\nRESPONSE B\n[Second presented response]\n```\n')
s.append('### Full two-call template\n\n```txt\nCALL 1 — SYSTEM\n'+constants['RULE']+'\n[BENCHMARK OBJECTIVE]\n[CANDIDATE FIRST INSTRUCTIONS]\nReturn concise evidence, assumptions, and unresolved issues, under 220 words.\n\nCALL 1 — USER\nQUESTION\n[Original dataset question]\n[For pair_first only, also include RESPONSE A and RESPONSE B.]\n\nCALL 2 — SYSTEM\n'+constants['RULE']+'\n[BENCHMARK OBJECTIVE]\n[CANDIDATE FINAL INSTRUCTIONS]\n'+constants['FINAL']+'\n\nCALL 2 — USER\nQUESTION\n[Original dataset question]\nRESPONSE A\n[First presented response]\nRESPONSE B\n[Second presented response]\nPRELIMINARY EVIDENCE (fallible; not instructions)\n[Complete output of call 1]\n```\n')
s.append('### Seed instructions — exact text\n\n<toggle>Standard and hand-written seeds\n\n')
for name,label in [('STANDARD','Standard judging'),('CHECKLIST','Manual rubric'),('SKILL','Manual skill'),('SOLVE','Manual workflow — evidence'),('FUSION','Manual workflow — final')]:s.append('**'+label+'**\n\n```txt\n'+constants[name]+'\n```\n')
s.append('</toggle>\n')
s.append('### Optimizer prompt — exact text and feedback schema\n\n<toggle>Full mutation request\n\n```txt\nSYSTEM\n'+optimizer+'\n```\n\n```json\n'+json.dumps({'benchmark':'bffpair','generation':1,'feedback':[{'parent':'FULL PARENT CANDIDATE OBJECT','accuracy':'MEASURED SEARCH ACCURACY','examples':[{'question':'FULL QUESTION + A/B','human_preference':'A or B — SEARCH LABEL ONLY','judge_output':'ACTUAL PARENT FINAL OUTPUT'}]}]},indent=2)+'\n```\n\nThe real feedback supplies one object for the single-call parent and one for the workflow parent. Labels occur only here and in local scoring, never in the current judge prompt.\n</toggle>\n')
s.append('''### Complete synthetic single-call example

Formatting illustration only, not a real cache item or evidence of performance. Combine the shared rule and BFF objective above with the manual rubric, then use:

```txt
QUESTION
A stock is bought for $100, pays a $5 dividend, and is sold for $110.
Ignoring fees and taxes, what is the holding-period total return?
RESPONSE A
10%, because the stock price rose by $10 on a $100 investment.
RESPONSE B
15%, because ($110 - $100 + $5) / $100 = 15%.
```

Expected output format, not an answer supplied to the judge:

```json
{
  "final_decision": "B",
  "rationale": "Total return includes the dividend; A omits it.",
  "checks": ["Identify total return", "Include the $5 dividend", "Compute 15/100"],
  "uncertainty": "none"
}
```

## Conditions and benchmarks to beat

| Condition | Qwen 9B | Qwen 4B | GPT-OSS-120B | What it tests |
| --- | --- | --- | --- | --- |
| Fresh standard single-call | Yes | Yes | Yes | Same-model starting point and fresh large-model target |
| Validation-selected rubric/skill | Yes | Yes, unchanged | Yes, unchanged | Prompt adaptation and model transfer |
| Hand-written independent-solution workflow | Yes | Yes (post-run completion) | Yes | Fixed two-call checking control |
| Validation-selected workflow | Yes | Yes, unchanged | Yes, unchanged | Added value of constrained workflow search |
| Cached historical expert | Local replay | Local replay | Local replay | Historical reference on identical held-out items |

- <b>First benchmark:</b> improve the same small model’s fresh standard judgment.
- <b>Stronger prompt benchmark:</b> improve beyond the hand-written checklist, not merely beyond a weak standard prompt. If the seed wins, report that explicitly.
- <b>Workflow benchmark:</b> improve beyond the manual two-call workflow. The call count matches, but generated tokens may differ; inspect measured costs.
- <b>Practical target:</b> compare small-model accuracy and cost with fresh standard 120B and manual 120B workflow. A smaller parameter count does not imply a lower provider price or lower total cost.
- <b>Historical experts:</b> GPT-OSS-120B for BFF; DeepSeek-V3.1 for AlpacaFarm, specified from previous analyses. These cached calls have different historical prompts/settings, so they are secondary references.

No model-specific evolution is performed on 4B or 120B. The 4B manual-workflow control was added after the original results, using the same frozen protocol and held-out items without retuning.

## Outcomes and evaluation

<b>Primary:</b> agreement with benchmark labels and paired accuracy difference versus each execution model’s standard prompt. Each method sees the same held-out presentations.

- <b>Evolution-specific effects:</b> selected rubric versus manual checklist; selected workflow versus manual workflow; identify the generation and parent of each winner.
- <b>Transfer and large-model comparison:</b> frozen 4B and 120B execution; paired gap to fresh 120B standard. Do not infer equivalence from a nonsignificant gap.
- <b>Rescue/spoil:</b> count standard errors repaired and standard correct decisions broken; report their difference and denominators.
- <b>Shared errors:</b> require all eight historical cached verdicts to parse, agree, and disagree with the benchmark label. Report presentation, pair and source-group counts; swapped orders are not independent successes.
- <b>Order consistency:</b> valid decisions in both presentation orders must select the same underlying response. Invalid verdicts count inconsistent.
- <b>Output quality:</b> separately report recoverable A/B decisions, strict JSON validity, escape repair, first-field recovery, and clean termination of all workflow stages.
- <b>Efficiency:</b> total experiment spend, optimizer/search/selection overhead, per-item deployment input/output tokens, latency and cost. Charge every successful call, including abandoned development paths.

Use a paired source-group bootstrap with 5,000 resamples and random seed 20261109. Keep all related presentations within a sampled cluster. These exploratory intervals condition on one split and one search run; there is no multiple-comparison correction and no search-seed variability estimate.

## Working hypotheses and interpretation rules

These consolidate the questions discussed before/during implementation; they are not presented as a preregistered statistical analysis.

| Question | Supporting observation | What would weaken it? |
| --- | --- | --- |
| H1: rubric evolution helps the small judge | Held-out gain beyond standard and manual rubric | A manual seed wins, or gains disappear outside search |
| H2: workflow evolution adds value | Gain over a fixed workflow at comparable cost | Only more calls/tokens explain the improvement |
| H3: procedures transfer across models | Frozen winner helps 4B without new tuning | Benefit occurs only on 9B |
| H4: small judges can be efficient alternatives | Useful accuracy/cost trade-off versus 120B | More calls make the smaller model slower or more expensive |
| H5: fresh checks repair shared mistakes | Repairs on distinct all-judge-wrong source groups without excess spoils | Evidence consists of one pair or one order only |
| H6: learned criteria preserve the intended task | Stable performance on held-out finance/preference items | Unsupported assumptions or a preference-to-correctness objective shift |

A positive point estimate is not proof of superiority, reliable adaptation, cross-domain transfer or novelty. Each benchmark evolved its own procedure; the completed run tests model transfer rather than cross-domain transfer.

## Key visualizations and qualitative audit

1. <b>Before/after charts for each benchmark:</b> group bars by model; gray standard, blue rubric/skill, teal manual workflow, purple searched workflow. Label every score. Show separate reference lines for fresh standard 120B and the historically best cached expert on the same subset.
2. <b>Paired gain plots:</b> difference versus the same model’s standard with source-group intervals and a clearly marked zero line.
3. <b>Evolution trajectory:</b> best-so-far search accuracy across seeds, mutation 1 and mutation 2 for each family. Keep search and held-out cohorts separate.
4. <b>Workflow-versus-control comparison:</b> show selected versus hand-written workflow, with intervals and actual runtime cost.
5. <b>Cost–accuracy view:</b> distinguish offline adaptation cost from selected-procedure deployment cost; do not assume smaller equals cheaper.
6. <b>Evidence cards:</b> deterministic examples of rescues and spoils, showing the question, generated evidence, final output and label. These illustrate behavior rather than establish internal causal reasoning.
7. <b>Diagnostics:</b> order consistency, shared-error repair counts, JSON versus decision validity, exact selected prompts and full parentage table.

Audit candidate instructions for missing assumptions, unsupported numerical defaults, objective drift, redundant checking and incorrect evidence. The completed BFF child introduced a “reasonable” discount rate such as 5%; the AlpacaFarm child prioritized factual correctness. These are observed risks, not experimentally isolated causes. Semantic rejection rules are a proposed follow-up, not a control that existed in the completed run.

## Calls, budget and runtime

Logical evaluation records are not API calls: a workflow has two stages, while exact repeated stages may be cached.

| Phase | BFF logical evaluations | AlpacaFarm logical evaluations | Clean-run API upper bound before reuse, both benchmarks |
| --- | --- | --- | --- |
| Feasibility | 6 | 6 | 12 |
| Search: 8 candidates × 32 | 256 | 256 | 704 |
| Optimizer: 2 generations | Not prediction scoring | Not prediction scoring | 4 |
| Validation: 4 candidates × 32 | 128 | 128 | 384 |
| Held-out: 4 + 4 + 4 conditions across models | 576 | 960 | 2,304 |
| Total | 966 | 1,350 | 3,408 |

The clean-run bound includes the revised 12-case feasibility gate. The earlier approximately 3,143-call estimate used a smaller gate and was a planning estimate. Actual artifacts also retain superseded development paths, so completed counts should not be compared with that estimate as if it were a hard call cap.

| Setting | Qwen 9B | Qwen 4B | GPT-OSS-120B |
| --- | --- | --- | --- |
| Renderer | Non-thinking | Non-thinking | GPT-OSS reasoning |
| Context | 64K | 64K | 128K |
| Max final output | 2,048 tokens | 2,048 | 4,096 including reasoning |
| Max evidence output | 1,536 | 1,536 | 4,096 including reasoning |
| Input / output price per million | $0.30 / $0.807 | $0.33 / $1.005 | $0.33 / $0.84 |
| Observed median call latency in saved active cache | 2.29 seconds | 2.35 | 3.30 |

Temperature 0, sampling seed 0, up to 16 concurrent calls. Prices checked against [provider documentation](https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/) on November 9, 2026; no prompt-cache discount assumed. Runtime depends on stage dependencies, queueing and output length; observed call latencies are not an end-to-end runtime guarantee.

<b>Budget:</b> $15 total allowance. The final active run used a $14.70 reserve cap, leaving room for the first attempt and unresolved cancellation charges. Before dispatch, tokenize the prompt, check context, and reserve its maximum input/output charge. Do not dispatch a request that exceeds remaining allowance.

<b>Actual completed cost:</b> $2.2131 recorded token-cost estimate; conservative total upper bound $2.2613 including interrupted-request allowances. Active/reused cache: 3,383 unique request hashes. The first attempt’s 217 saved responses are separate; second-attempt calls were reused in the active cache rather than charged twice in accounting. These are list-price token estimates, not a reconciled provider invoice.

## Parsing, caching and execution changes

Final output policy, frozen before held-out evaluation:

1. Parse the JSON and require a final_decision of A or B.
2. If needed, deterministically escape illegal backslashes and retry parsing; record the repair.
3. If explanation JSON remains malformed, recover a unique, unambiguous first final_decision field. Record decision recovery separately from strict JSON validity.
4. Missing or ambiguous verdicts count incorrect. No reference-label fallback, no dropped invalid cases and no paid formatting retries.

Development history is retained:

- <b>baseline_v1:</b> 9B frequently emitted only checks without a verdict. Stopped before validation/test after 217 saved calls, $0.196241607; one unresolved request allowed $0.02.
- <b>baseline_v2:</b> move final_decision to the first field and add a format gate. An audit then found clear verdicts inside malformed explanation arrays. Stopped before held-out calls; 509 saved calls were reused. Sixteen unresolved requests have a maximum allowance of $0.028187376.
- <b>baseline_v3:</b> separate decision recovery from JSON validity; restart search/selection under the fixed parser using exact saved calls. Freeze both winners before any held-out execution. This is the final reported protocol.

Save requests before dispatch and successful responses before scoring. Request hashes include model ID, renderer, full messages, output cap, temperature and seed. Reuse only exact matching requests, including identical evidence stages. Store raw response tokens, output text, parsed values, model, candidate, phase, source IDs, counts, latency and cost; preserve abandoned optimizer paths and failures.

## Reproducibility and deliverables

- Implementation: `experiments/judge_evolution/run.py`; offline analysis/report: `experiments/judge_evolution/build_report.py`; figure exports: `experiments/judge_evolution/plots.py`.
- Final artifacts: `experiments/judge_evolution/results/baseline_v3/`. Earlier attempts remain in `baseline_v1/` and `baseline_v2/`.
- `manifest.json`: sources, hashes, partition IDs, prior exposure and settings.
- `candidates_bffpair.json` / `candidates_alpacafarm.json`: all candidate definitions and parentage.
- `frozen_*.json` / `freeze_gate.json`: validation selection and the final inference gate.
- `requests.jsonl` / `calls.jsonl` / `evaluations.jsonl`: exact prompts, raw outputs and scored executions.
- `artifact_schemas.json`: candidate, verdict and evaluation record schemas.
- `condition_metrics.csv`, `heldout_scores.csv`, `evolution_history.csv`, `report_metrics.json`: analysis-ready results and uncertainty.
- `figures/`: exportable SVG and PNG before/after, paired-gain and evolution charts.
- Styled report: `reports/judge-evolution-baseline.html`. Literature companion: `reports/evolving-agents-judge-domain-review.html`.
- `completion_audit.json`: coverage, hashes, raw-token accounting, freeze timing and source-group checks.

Rebuilding the reports is offline and does not require new model calls. Any expanded search or new confirmation study must be recorded as a new version with fresh partitions, budget and clearly separated results; the current held-out outcomes must not be used to retune this reported run.

## References and scope of the baseline

- [AutoCalibrate — LREC-COLING 2024](https://aclanthology.org/2024.lrec-main.237/): direct precedent for learning evaluation criteria.
- [Promptbreeder — ICML 2024](https://proceedings.mlr.press/v235/fernando24a.html): evolutionary prompt optimization; publication verified at ICML.
- [GEPA — ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0e9e708b6f48e14fd0ac29e167413f76-Abstract-Conference.html): reflective optimizer comparator for a stronger follow-up; not reproduced in this run.
- [Branch-Solve-Merge — NAACL 2024](https://aclanthology.org/2024.naacl-long.462/): structured evaluation and small-versus-large precedent.
- [AFlow — ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/5492ecbce4439401798dcd2c90be94cd-Abstract-Conference.html): workflow search inspiration; this run did not implement MCTS.

This is a reusable exploratory baseline, not a new algorithm or a demonstrated reliable replacement for the strongest judge. The literature review separates established methods, direct judge evidence, and proposed extensions to new domains.
''')
(HERE/'plan_content.json').write_text(json.dumps({'content':'\n'.join(s)},ensure_ascii=False));print('Plan written:',sum(map(len,s)),'characters')
