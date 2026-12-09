---
license: cc-by-nc-sa-4.0
language:
- en
pretty_name: SmallMath
size_categories:
- n<1K
dataset_info:
  features:
  - name: problem_idx
    dtype: int64
  - name: answer
    dtype: string
  - name: problem
    dtype: string
  - name: original_problem
    dtype: string
  - name: source
    dtype: string
  - name: stable_id
    dtype: string
  - name: source_competition
    dtype: string
  - name: source_year
    dtype: string
  - name: source_round
    dtype: string
  - name: source_problem
    dtype: string
  - name: source_url
    dtype: string
  - name: solution_url
    dtype: string
  - name: original_answer
    dtype: string
  - name: transformation
    dtype: string
  - name: difficulty_risk
    dtype: string
  - name: diagram_handling
    dtype: string
  - name: level
    dtype: int64
  - name: problem_type
    list: string
  splits:
  - name: train
    num_bytes: 965614
    num_examples: 600
  download_size: 400647
  dataset_size: 965614
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train-*
---

### Homepage and repository

- **Homepage:** [https://matharena.ai/](https://matharena.ai/)
- **Repository:** [https://github.com/eth-sri/matharena](https://github.com/eth-sri/matharena)

### Dataset Summary

This dataset contains 600 questions from SmallMath used for the MathArena leaderboard. Each of the six difficulty levels contains 100 questions.

### Data Fields

The dataset contains the following fields:

- `problem_idx` (`int64`): Problem index within the corresponding MathArena benchmark.
- `answer` (`string`): Gold final answer, stored as a string to preserve the exact integer.
- `problem` (`string`): Problem statement shown to the model, stored as LaTeX source.
- `original_problem` (`string`): Source problem statement retained for reference.
- `problem_type` (`list[string]`): Topic labels for the problem.
- `source` (`string`): Source or provenance identifier for the problem.
- `stable_id` (`string`): Stable identifier for the problem in the source collection.
- `source_competition` (`string`): Name of the source competition.
- `source_year` (`string`): Year of the source competition.
- `source_round` (`string`): Round or division of the source competition.
- `source_problem` (`string`): Problem number or label in the source competition.
- `source_url` (`string`): URL for the source problem.
- `solution_url` (`string`, optional): URL for the source solution, when available.
- `original_answer` (`string`): Answer to the problem before adaptation for SmallMath.
- `transformation` (`string`): Changes made to the source problem or its answer format.
- `difficulty_risk` (`string`): Curation notes on changes that may affect difficulty.
- `diagram_handling` (`string`): How any source diagram was represented.
- `level` (`int64`): Difficulty level, from 1 (easiest) to 6 (hardest).

### Source Data

The original questions were drawn from mathematics competitions held in 2026. The questions were converted to LaTeX, rephrased, and verified. Where needed, they were adapted to have a single integer answer.

### Licensing Information

This dataset is licensed under the Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0). Please abide by the license when using the provided data.

### Citation Information

```bibtex
@article{dekoninck2026matharena,
      title={Beyond Benchmarks: MathArena as an Evaluation Platform for Mathematics with LLMs},
      author={Jasper Dekoninck and Nikola Jovanović and Tim Gehrunger and Kári Rögnvaldsson and Ivo Petrov and Chenhao Sun and Martin Vechev},
      year={2026},
      eprint={2605.00674},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2605.00674},
}
```
