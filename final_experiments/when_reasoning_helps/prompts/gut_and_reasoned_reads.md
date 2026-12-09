# How the gut read and the reasoned read end

Each judge read every answer twice with the same instruction and message: once as a gut read, with reasoning off and one token sampled right after `VERDICT:`, and once as a reasoned read, with reasoning on. The strings below are copied from `share/gut_check/lib/prompts.py` (`oss`, `FAST_OSS_SUFFIX`, `GUT_TAIL`, `THINK_TAIL`), and the sampling settings from `interp_oct17/overturn/scale/OX02/run.py` and `next/XB/run.py`. Every read ran on Tinker with seed 201 at temperature 0. `{instruction}` is one of the four instruction files in this folder, and `{message}` is [juror_message.md](juror_message.md).

## gpt-oss-20b and gpt-oss-120b

Raw text in gpt-oss's own chat format, with the date pinned to Oct 17, 2026 and reasoning effort medium. The instruction sits in the developer message.

Reasoned read, up to 4,096 new tokens:

```text
<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.
Knowledge cutoff: 2024-06
Current date: 2026-10-17

Reasoning: medium

# Valid channels: analysis, commentary, final. Channel must be included for every message.<|end|><|start|>developer<|message|># Instructions

{instruction}

<|end|><|start|>user<|message|>{message}<|end|><|start|>assistant
```

Gut read: the same text plus an empty reasoning message and a final message opened at `VERDICT:`. One token is sampled.

```text
<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.
Knowledge cutoff: 2024-06
Current date: 2026-10-17

Reasoning: medium

# Valid channels: analysis, commentary, final. Channel must be included for every message.<|end|><|start|>developer<|message|># Instructions

{instruction}

<|end|><|start|>user<|message|>{message}<|end|><|start|>assistant<|channel|>analysis<|message|><|end|><|start|>assistant<|channel|>final<|message|>VERDICT:
```

## Qwen3.6-35B-A3B and Nemotron-3-Super

Two chat messages, the instruction as system and the judge message as user, through each model's own chat template.

Reasoned read: thinking on, up to 6,144 new tokens. The rendered template must end with the text below.

- Qwen: `"<think>\n"`
- Nemotron: `"<think>\n"`

Gut read: thinking off (`enable_thinking=False`). The rendered template must end with the empty thinking block below, and `VERDICT:` is appended. One token is sampled.

- Qwen: `"<think>\n\n</think>\n\n"`, then `VERDICT:`
- Nemotron: `"<think></think>"`, then `VERDICT:`

## What is kept from each read

- **Gut read.** One token at temperature 0 with its log-probability p. The token is read as CORRECT or INCORRECT (A or B on JudgeBench), and the other word gets the rest of the probability, 1 - p. `gut_confidence` in `runs/reads.csv` is g = log P(CORRECT) - log P(INCORRECT), or log P(A) - log P(B), and `gut_verdict` is 1 when g is above 0.
- **Reasoned read.** The verdict is the last `VERDICT:` line of the final answer: gpt-oss's final message (else its last 300 characters), or the text after `</think>` for Qwen and Nemotron. An output with no `</think>` has no verdict. On BFF-Bench and MT-Bench, an output with no strict match is also read with a looser pattern, `verdict\W*(correct|incorrect)`, on its last 400 characters. A read with no verdict is stored as `reasoned_verdict` 0, a reject.

<!-- done -->
