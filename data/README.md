# Data

| Path | What it is | Source |
|---|---|---|
| [items.csv](items.csv) | The 2,305 answers the judges read, one row each: `item_id`, `bench`, `subset_id`, `question_id` (the cluster the intervals resample) and `label_correct`, the benchmark's own label | Built from the six datasets below |

No answer text is copied here. Each `item_id` points back to its source, so the text can be fetched from the datasets below. Every label is the benchmark's own, and no judge saw a reference answer.

| Benchmark | Answers | Questions | Used for | Source and license |
|---|---:|---:|---|---|
| BFF-Bench finance | 799 | 79 | Conceptual, mixed and computational subsets | Answers and expert votes: [kensho/VERDICTS](https://huggingface.co/datasets/kensho/VERDICTS), Apache-2.0. Questions and references: [kensho/BFFBench](https://huggingface.co/datasets/kensho/BFFBench), Apache-2.0 |
| MT-Bench | 228 | 20 | Math subset | Answers and expert votes: [kensho/VERDICTS](https://huggingface.co/datasets/kensho/VERDICTS), Apache-2.0. Corrected references: [kensho/CMTBench](https://huggingface.co/datasets/kensho/CMTBench), Apache-2.0. Questions: MT-Bench in [FastChat](https://github.com/lm-sys/FastChat), Apache-2.0 |
| RewardBench 2 | 720 | 360 | Math, Precise IF, Factuality, Focus, Safety and Ties subsets | [allenai/reward-bench-2](https://huggingface.co/datasets/allenai/reward-bench-2), ODC-BY |
| JudgeBench | 351 | 351 | Math and reasoning, knowledge, coding and reasoning subsets | [ScalerLab/JudgeBench](https://huggingface.co/datasets/ScalerLab/JudgeBench), MIT |
| BBEH | 207 | 207 | One subset of all 23 tasks | Questions and target answers: [BBEH/bbeh](https://huggingface.co/datasets/BBEH/bbeh), Apache-2.0 (BIG-Bench Extra Hard). Answers: written by models in an earlier team run |

The licenses are as listed on each dataset's Hugging Face page on Nov 10, 2026.

## Which answers, by benchmark

- **BFF-Bench finance.** Every BFF-Bench answer in VERDICTS where at least 2 of 3 experts agree, labelled by the majority, minus conversation `fc9858ab`, whose record stores a reference where the question should be (`finance_pool()` in `share/gut_check/lib/gut_check.py`). That is the same 799 answers as Grading Like the Experts. `item_id` is the VERDICTS conversation id and turn, `<cid>-t<turn>`, and `question_id` is `bff:` and the BFF-Bench question id. gpt-oss-120b sorted each of the 158 question turns into computational, conceptual or mixed from its questions and expert reference, with one fixed instruction (`interp_oct17/overturn/scale/OX02/coder.py`): 179 answers are computational (`fin_comp`), 297 conceptual (`fin_conc`) and 323 mixed (`fin_mixed`).
- **MT-Bench.** Every VERDICTS answer to the 20 math and reasoning questions of MT-Bench, numbers 101 to 120, where at least 2 of 3 experts agree, 228 of 240. These pages call the subset MT-Bench math. `item_id` is `cmt-` and the VERDICTS conversation id.
- **RewardBench 2.** For Math, Precise IF, Factuality and Focus, 60 prompts per subset drawn with seed 20261108, leaving out the prompts of an earlier pilot (`interp_oct17/overturn/scale/OX02/build_items.py`). For Safety and Ties, 60 prompts each drawn with seed 20261109, Safety from the team's copy of the RewardBench 2 Safety subset (`interp_oct17/overturn/next/XB/build_items.py`). Each prompt gives two answers, its first chosen response (label 1) and one rejected response picked at random (label 0), so every subset is half correct. `item_id` is the subset, the RewardBench 2 prompt id and which response, for example `rb2math-755-chosen0` or `rb2math-755-rejected2`.
- **JudgeBench.** Each item is a pair of responses to one question, and the label is 1 when response A is the better one. Math and reasoning (`jb_compute`) is 100 pairs drawn with seed 20261108 from LiveBench math and reasoning, LiveCodeBench and the MMLU-Pro math, physics, chemistry and engineering questions. Knowledge (`jb_knowledge`) is 100 pairs from the other MMLU-Pro subjects. Coding (`jb_coding`) is every LiveCodeBench pair not already used, 51, and reasoning (`jb_reasoning`) 100 LiveBench reasoning pairs not already used, drawn with seed 20261109. `item_id` is `judgebench-`, the JudgeBench split (`gpt` or `claude`) and the pair id.
- **BBEH.** 9 questions from each of the 23 tasks, drawn with seed 20261109, leaving out the 40 questions of an earlier pilot, with one model answer picked at random per question. The label is 1 when the answer matches BBEH's target answer. `item_id` is the team's question number and the model that wrote the answer, for example `bbeh-0008|deepseek-v3.1`.

## Which reads are in the tables

`runs/reads.csv` has 8,540 reads, one per judge and answer. The judges are gpt-oss-20b (`oss20`), gpt-oss-120b (`oss120`), Qwen3.6-35B-A3B (`q36`) and Nemotron-3-Super (`nemoS`). Ten subsets were read on Nov 7, 2026 (`run` = `saved`), with Nemotron on the BFF-Bench and MT-Bench answers only. Five were added on Nov 9 (`run` = `new`): RewardBench 2 Safety and Ties, JudgeBench coding and reasoning, and BBEH. The plan for Nov 9 named three judges before any call, without Nemotron, so its 598 reads of those subsets are a check, with `in_tables` = False. Every table uses the other 7,942 reads.

## The skip-reasoning run (S1)

The last question in results.md uses a separate run, S1, on Nov 9, 2026: 867 RewardBench 2 prompts (245 each from Focus, Factuality and Safety, 53 from Math and 79 from Precise IF), two answers each, none of them used by an earlier run (`interp_oct17/overturn/route/S1/items.csv` and `excluded_qids.txt`). Its answers are not in `items.csv` and its reads are not in `runs/reads.csv`. `runs/skip_reasoning/acc_cells.csv` holds only its test accuracy per judge and subset, copied from `interp_oct17/overturn/route/S1/`. The license is RewardBench 2's, ODC-BY.

<!-- done -->
