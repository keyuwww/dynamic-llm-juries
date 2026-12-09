# When Reasoning Helps an LLM Judge

Reasoning makes an LLM judge more accurate mainly on questions it can check. On six new benchmarks it added 12.7 points (9.9 to 15.7) of accuracy over a tuned gut verdict on checkable questions, and none measurable on holistic ones. On the 14 benchmarks we built the method on, it fixed 61% of the gut's wrong checkable verdicts against 34% of its wrong holistic ones (exploratory). Sending holistic questions to the gut kept accuracy within about a point but skipped only 9% to 28% of reasoning. The main limits are that Claude labelled the questions knowing the hypothesis, and that label memory on holistic questions is untested. This folder holds the findings page, the tables it reads, the first study's reads and notebook, and the prompts.

| Path | What it is |
|---|---|
| [page/](page) | The findings page. `findings.py` is the marimo notebook and `index.html` its export. It reads `results/` and `runs/skip_reasoning/` and makes no model calls. GitHub shows HTML as text, so download `index.html` and open it in a browser while online, as it loads marimo's viewer from the web |
| [results/](results) | Every table the page and the notebook use, as CSVs (see Columns), and the notebook's two charts in `figures/` |
| [results.md](results.md) | The first study's findings, from the reads of Nov 7 and 9, 2026: bits added, broken and fixed verdicts, and skipping reasoning on fresh RewardBench 2 answers |
| [notebook/when_reasoning_helps.ipynb](notebook/when_reasoning_helps.ipynb) | The first study's analysis, with its outputs saved. It recomputes `by_subset.csv`, `overturns_by_judge.csv` and `skip_reasoning_by_cell.csv` from `runs/`, checks them against `results/` and redraws the charts. It makes no model calls |
| [prompts/](prompts) | The four grading instructions, the judge message, and how the gut and reasoned reads end, word for word |
| [runs/](runs) | `reads.csv`, every read of the first study, one row per judge and answer. `gut_check/` holds Gut Check's per-answer reads, copied from `share/gut_check`, and `skip_reasoning/` the S1 run's accuracy per judge and subset |
| [lib/](lib) | `reasoning.py` computes the first study's numbers and holds the audited S1 values (`FACTS`). `charts.py` draws the PNG charts, and `nbkit.py` the page |
| [data/](data) | `items.csv`, the first study's 2,305 answers with their subset, question and label. [data/README.md](data/README.md) gives the six sources and their licenses |

The page covers 34,399 judge calls by seven judges, each a gut verdict and a reasoned verdict. gpt-oss-20b, gpt-oss-120b, Qwen3.6-35B and gpt-5.4-mini are the main judges, Nemotron-3-Super adds 893 calls on the 14, and GPT-6.1 Terra and Claude Sonnet 5.5 read answers posted after training. 26,197 calls are on the 14 benchmarks we built on, 1,770 on six new ones (FELM, RM-Bench, SciArena, VerifyBench, MM-Eval and SummEdits) and 6,432 on SmallMath and Stack Exchange answers first posted after every judge was trained. Claude labelled each question checkable or holistic, blind to gold and verdicts, and a second Claude run agrees at κ 0.76 to 0.88. The calls ran Nov 7 to 30, 2026. Their raw outputs and the frozen analyses stay in the research folder (`interp_oct17/overturn/`), and the page's tables were copied from those audited runs. Each table with a `source` column names its file.

The first study is smaller: three or four open judges read 2,305 answers from five benchmarks (BFF-Bench finance, MT-Bench, RewardBench 2, JudgeBench and BBEH) on Nov 7 and 9, 2026. The plan for Nov 9 named three judges before any call, so Nemotron's 598 reads of those subsets are a check that its tables leave out (`in_tables` = False), and they use the other 7,942 reads.

## Columns

Accuracy gains on the page are in points. In the difficulty and expert answer tables, accuracies and gains are fractions. Every interval is a 95% bootstrap over questions.

- `results/split_by_group.csv` has one row per set, judge and question type. `set` is `built` for the 14 and `new` for the six, `judge` is `all` or one judge, and `klass` is checkable or holistic. `gain` is the accuracy the reasoned verdict adds over the gut, with its interval from `lo` to `hi`. `n_calls` and `n_bench` count calls and benchmarks, `gut` says whether the gut was tuned, and `status` is pre-registered or post hoc.
- `results/split_after_training.csv` and `split_frontier.csv` have the same columns for answers posted after training and for the frontier judges, plus `n_items` and the split, `s_gain` from `s_lo` to `s_hi`: the checkable gain minus the holistic gain.
- `results/new_flips.csv` has the verdicts reasoning `broken` and `fixed`, by set and question type, as a `count` and a `pct` of `n_calls`. The `break_rate` and `fix_rate` rows divide by `base`, the right or wrong gut verdicts. `slice` is `all` or `without SciArena`.
- `results/routing.csv` and `routing_jev.csv` have one row per rule that sends some questions to the tuned gut. `gain` is its accuracy minus always reasoning, from `lo` to `hi`, and `skipped` is the share of reasoning tokens it skips. `tested_on` is `built` or `new`.
- `results/gutcheck_inventory.csv` counts `calls` per set, benchmark and judge, with `calls_holistic` from Claude's labels.
- `results/difficulty_*.csv` hold the difficulty test on six of the 14: accuracy of the tuned gut and the reasoned verdict by question type and Claude-rated difficulty, and the routing contrasts at equal savings. `results/reference_acc.csv` and `reference_gain.csv` hold the expert answer test on FinanceBench and PPE.
- `results/robust_notes.csv` and `memory_math.csv` hold the post-training and reworded math checks the page quotes, each row with its source.
- `runs/reads.csv` has one row per read of the first study. `gut_confidence` is g, the log odds of CORRECT against INCORRECT in the gut read's one token, or of A against B on JudgeBench. `gut_verdict` is 1 when g is above 0. `reasoned_verdict` is 1 for CORRECT or A, and 0 for INCORRECT, B or no verdict. `label_correct` is the benchmark's label, and `question_id` groups answers to one question, the unit the intervals resample.
- `results/by_subset.csv` has one row per first-study subset. `bits` is the bits per answer the reasoned verdict adds beyond the gut's confidence, from `bits_lo` to `bits_hi`. `broken` and `fixed` are shares of answers, `tuned_gut_acc` is the gut with a cut-off tuned on labels, and `gain_beyond_tuned` is what reasoning adds beyond it, from `gain_lo` to `gain_hi`.
- `results/overturns_by_judge.csv` has one row per Gut Check juror and answer set, and `results/skip_reasoning_by_cell.csv` one row per S1 judge and RewardBench 2 subset, scored on fresh test answers.

[results.md](results.md#how-do-we-measure-what-reasoning-adds) defines bits added and the tuned gut with a worked example.

## Rerun

```
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace notebook/when_reasoning_helps.ipynb
marimo export html page/findings.py -o page/index.html --no-include-code -f
```

Neither step makes a model call or needs a key. The notebook recomputes the first study's three tables from `runs/`, asserts that they match `results/` to 1e-9 and redraws the two charts, in under a minute. The export runs the page in about a minute, and the page stops if a claim it prints no longer matches its table. The page's other tables are not rebuilt here. Scripts in the research folder (`interp_oct17/overturn/wrhpage/tools/` and `plan2/work/`) copied them from the audited runs and check them against their sources.

<!-- done -->
