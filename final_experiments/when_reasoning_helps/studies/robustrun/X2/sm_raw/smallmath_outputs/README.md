---
language:
- en
license: cc-by-nc-sa-4.0
size_categories:
- 10K<n<100K
pretty_name: Model Outputs SmallMath
dataset_info:
  features:
  - name: problem_idx
    dtype: string
  - name: problem
    dtype: string
  - name: model_name
    dtype: string
  - name: model_config
    dtype: string
  - name: idx_answer
    dtype: int64
  - name: all_messages
    dtype: string
  - name: user_message
    dtype: string
  - name: answer
    dtype: string
  - name: input_tokens
    dtype: int64
  - name: output_tokens
    dtype: int64
  - name: cost
    dtype: float64
  - name: input_cost_per_tokens
    dtype: float64
  - name: output_cost_per_tokens
    dtype: float64
  - name: level
    dtype: int64
  - name: source
    dtype: string
  - name: gold_answer
    dtype: string
  - name: parsed_answer
    dtype: string
  - name: correct
    dtype: bool
  splits:
  - name: train
    num_bytes: 588934003
    num_examples: 33600
  download_size: 251707436
  dataset_size: 588934003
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

This dataset contains model answers to the questions from SmallMath generated using the MathArena repository. There are 33,600 attempts from 28 model configurations, with two attempts per configuration on each of the 600 questions.

### Data Fields

The dataset contains the following fields:

- `problem_idx` (`string`): Problem index within the corresponding MathArena benchmark.
- `problem` (`string`): Problem statement shown to the model.
- `model_name` (`string`): Human-readable model name shown in MathArena results.
- `model_config` (`string`): Path to the model configuration used to produce this response.
- `idx_answer` (`int64`): Attempt index for this model/problem pair.
- `all_messages` (`string`): JSON-serialized saved conversation for this attempt.
- `user_message` (`string`): User prompt sent to the model for this attempt.
- `answer` (`string`): Final model response.
- `input_tokens` (`int64`): Number of input tokens billed or counted for this attempt.
- `output_tokens` (`int64`): Number of output tokens generated for this attempt.
- `cost` (`float64`): Estimated cost in USD for this attempt.
- `input_cost_per_tokens` (`float64`): Input-token price used for cost estimation, in USD per one million tokens.
- `output_cost_per_tokens` (`float64`): Output-token price used for cost estimation, in USD per one million tokens.
- `source` (`string`): Source or provenance identifier for the problem.
- `gold_answer` (`string`): Gold answer used for automatic scoring.
- `parsed_answer` (`string`): Answer extracted from the model response by the MathArena parser.
- `correct` (`bool`): Whether the parsed answer matched the gold answer.
- `level` (`int64`): Difficulty level of the problem, from 1 (easiest) to 6 (hardest).

### Source Data

The questions are from the [SmallMath dataset](https://huggingface.co/datasets/MathArena/smallmath). The model responses were generated using MathArena.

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
