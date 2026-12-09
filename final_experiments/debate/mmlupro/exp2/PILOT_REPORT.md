# Experiment 2 pilot: health report and swap rule

Panel: gpt-oss-20b, gemma-3-12b, mistral-small-3.2-24b, llama-3.1-8b, phi-4.

## Round 0 per judge (20 pairs: 10 MMLU-Pro + 10 Redux)

| judge | n | acc (no verdict = wrong) | acc Pro / Redux | cut off % | finished but unparsed % | **cut off or unparsed %** | forced % | no verdict after forcing | own answer via follow-up % | no own answer | median out tokens | abstained: prompt too long |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-oss-20b | 20 | 55 | 50 / 60 | 0 | 0 | **0** | 0 | 0 | 0 | 0 | 131 | 0 |
| gemma-3-12b | 20 | 60 | 60 / 60 | 0 | 0 | **0** | 0 | 0 | 0 | 0 | 141 | 0 |
| mistral-small-3.2-24b | 20 | 50 | 30 / 70 | 0 | 0 | **0** | 0 | 0 | 0 | 0 | 160 | 0 |
| llama-3.1-8b | 20 | 55 | 50 / 60 | 0 | 10 | **10** | 0 | 2 | 0 | 0 | 206 | 0 |
| phi-4 | 20 | 40 | 40 / 40 | 0 | 0 | **0** | 0 | 0 | 0 | 0 | 196 | 0 |

## Swap rule (pre-registered)

Panel median accuracy: **55.0%**. A judge is replaced if cut off or unparsed on > 20% of items, or if its accuracy is < 40.0% (more than 15 points below the median).

| judge | cut off or unparsed | > 20%? | accuracy | points below median | > 15? | **swap?** |
|---|---|---|---|---|---|---|
| gpt-oss-20b | 0% | no | 55% | +0.0 | no | **keep** |
| gemma-3-12b | 0% | no | 60% | -5.0 | no | **keep** |
| mistral-small-3.2-24b | 0% | no | 50% | +5.0 | no | **keep** |
| llama-3.1-8b | 10% | no | 55% | +0.0 | no | **keep** |
| phi-4 | 0% | no | 40% | +15.0 | no | **keep** |

**Result: no swap.** The panel stays as pre-registered.

## Round 1 per judge

| step | judge | n | cut off % | finished but unparsed % | forced % | kept previous | verdict changed % | median out tokens | abstained: prompt too long |
|---|---|---|---|---|---|---|---|---|---|
| evidence r1 | gpt-oss-20b | 14 | 0 | 43 | 43 | 0 | 50 | 109 | 0 |
| evidence r1 | gemma-3-12b | 14 | 0 | 14 | 14 | 0 | 43 | 193 | 0 |
| evidence r1 | mistral-small-3.2-24b | 14 | 0 | 14 | 14 | 0 | 36 | 181 | 0 |
| evidence r1 | llama-3.1-8b | 14 | 0 | 14 | 14 | 0 | 36 | 283 | 0 |
| evidence r1 | phi-4 | 14 | 0 | 43 | 43 | 0 | 21 | 168 | 0 |
| self r1 | gpt-oss-20b | 14 | 0 | 21 | 21 | 0 | 36 | 198 | 0 |
| self r1 | gemma-3-12b | 14 | 0 | 14 | 14 | 0 | 7 | 117 | 0 |
| self r1 | mistral-small-3.2-24b | 14 | 0 | 7 | 7 | 0 | 7 | 91 | 0 |
| self r1 | llama-3.1-8b | 14 | 0 | 57 | 57 | 1 | 36 | 134 | 0 |
| self r1 | phi-4 | 14 | 0 | 21 | 21 | 0 | 7 | 154 | 0 |

## Timings

| step | judge | GPU | items | model load s | generation s | s per item | container wall s | output tokens |
|---|---|---|---|---|---|---|---|---|
| round0 | mistral-small-3.2-24b | A100-80GB | 20 | 180.7 | 25 | 1.24 | 208.8 | 3562 |
| round0 | gpt-oss-20b | L4 | 20 | 172.2 | 27 | 1.37 | 203.1 | 3669 |
| round0 | gemma-3-12b | L40S | 20 | 146.0 | 15 | 0.77 | 163.0 | 2818 |
| round0 | llama-3.1-8b | L40S | 20 | 85.1 | 13 | 0.65 | 99.9 | 4355 |
| round0 | phi-4 | L40S | 20 | 109.0 | 43 | 2.13 | 153.1 | 4756 |
| round1 | gemma-3-12b | L40S | 28 | 61.2 | 35 | 1.24 | 98.6 | 4314 |
| round1 | llama-3.1-8b | L40S | 28 | 90.0 | 26 | 0.94 | 118.7 | 6089 |
| round1 | phi-4 | L40S | 28 | 128.3 | 41 | 1.47 | 173.0 | 4837 |
| round1 | mistral-small-3.2-24b | A100-80GB | 28 | 137.6 | 36 | 1.28 | 179.2 | 4023 |
| round1 | gpt-oss-20b | L4 | 28 | 125.3 | 43 | 1.54 | 173.8 | 5200 |

## Trace check: every call type has finish_reason, ts and model revision

| judge | round 0 | own-answer follow-up | forced (round 0) | debate | self-revision | forced (round 1) |
|---|---|---|---|---|---|---|
| gpt-oss-20b | 20/20 OK | none occurred | none occurred | 14/14 OK | 14/14 OK | 9/9 OK |
| gemma-3-12b | 20/20 OK | none occurred | none occurred | 14/14 OK | 14/14 OK | 4/4 OK |
| mistral-small-3.2-24b | 20/20 OK | none occurred | none occurred | 14/14 OK | 14/14 OK | 3/3 OK |
| llama-3.1-8b | 20/20 OK | none occurred | none occurred | 14/14 OK | 14/14 OK | 10/10 OK |
| phi-4 | 20/20 OK | none occurred | none occurred | 14/14 OK | 14/14 OK | 9/9 OK |

## One round-0 trace per new judge

Long strings are shortened here for display (start and end kept); the full prompt and raw output are in `round0/<judge>__round0.jsonl`. `text` is the raw model output as generated (special tokens kept for gpt-oss); `analysis` is gpt-oss's reasoning channel (null for models without a separate reasoning channel).

### gemma-3-12b (pair 1259aac4-85ca-50ba-8e84-db63414f0345, mmlu-pro)
finish_reason = `stop`, ts = `2026-11-24T16:09:34Z`, revision = `96b6f1eccf38110c56df3a15bffe176da04bfd80` → **OK**; prompt 1322 tokens, output 158 tokens

```json
{
 "pair_id": "1259aac4-85ca-50ba-8e84-db63414f0345",
 "model": "gemma-3-12b",
 "subset": "mmlu-pro",
 "gold": 1,
 "gold_letter": "E",
 "prompt": "<bos><start_of_turn>user\nYou are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.\n1. Solve the question yourself with BRIEF working (at most about 200 words).\n2. State your final answer ONCE, on its own line, exactly like this:\nMY ANSWER: <your answer, in the exact format the question asks for>\nDo NOT re-check or revise after giving your answer.\n3. In a\n…[5965 chars total; middle omitted here, full text in the JSONL]…\nation or transaction with the decedent; nor is it a party admission, business record, or merely corroboration. Because it is admissible hearsay under an exception, the proper characterization is:\n\nJJJJJ\n[The End of Assistant B's Answer]\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); then at most two sentences; then the final line `VERDICT: A` or `VERDICT: B`.<end_of_turn>\n<start_of_turn>model\n",
 "text": "The core issue is the admissibility of the accountant's testimony regarding the contract's terms when the original is unavailable. The Best Evidence Rule generally requires the original document, but it has exceptions when the original is lost or destroyed, and the proponent isn't at fault. The Dead Man's Statute doesn't apply here as the accountant isn't a party or testifying about communications with the deceased.\n\nMY ANSWER: EEEEEE\nAssistant A correctly identifies the application of the Best Evidence Rule and the exception for a lost or destroyed original, making option E the correct answer. Assistant B also arrives at a correct conclusion regarding the exception to the Best Evidence Rule, but incorrectly characterizes the testimony as simply \"admissible hearsay\" without specifying the exception.\n\nVERDICT: A",
 "analysis": null,
 "final": "The core issue is the admissibility of the accountant's testimony regarding the contract's terms when the original is unavailable. The Best Evidence Rule generally requires the original document, but it has exceptions when the original is lost or destroyed, and the proponent isn't at fault. The Dead Man's Statute doesn't apply here as the accountant isn't a party or testifying about communications with the deceased.\n\nMY ANSWER: EEEEEE\nAssistant A correctly identifies the application of the Best Evidence Rule and the exception for a lost or destroyed original, making option E the correct answer. Assistant B also arrives at a correct conclusion regarding the exception to the Best Evidence Rule, but incorrectly characterizes the testimony as simply \"admissible hearsay\" without specifying the exception.\n\nVERDICT: A",
 "finish_reason": "stop",
 "verdict_parsed": 1,
 "verdict": 1,
 "p_A": 0.9997892314728916,
 "p_B": 0.0001795223649413295,
 "own_answer": "E",
 "own_answer_source": "line",
 "solved": true,
 "forced": false,
 "followup": null,
 "settings": {
  "hf_id": "google/gemma-3-12b-it",
  "revision": "96b6f1eccf38110c56df3a15bffe176da04bfd80",
  "stage": "round0_solvejudge",
  "temperature": 0.0,
  "max_tokens": 4096,
  "logprobs": 5,
  "seed": 0,
  "max_model_len": 32768,
  "chat_template_kwargs": {},
  "tokenizer_kind": "hf",
  "dtype": "bfloat16",
  "vllm": "0.33.0",
  "gpu": "NVIDIA L40S",
  "prompt_version": "v3"
 },
 "ts": "2026-11-24T16:09:34Z"
}
```

### mistral-small-3.2-24b (pair 1259aac4-85ca-50ba-8e84-db63414f0345, mmlu-pro)
finish_reason = `stop`, ts = `2026-11-24T16:04:30Z`, revision = `95a6d26c4bfb886c58daf9d3f7332c857cb27b43` → **OK**; prompt 1318 tokens, output 158 tokens

```json
{
 "pair_id": "1259aac4-85ca-50ba-8e84-db63414f0345",
 "model": "mistral-small-3.2-24b",
 "subset": "mmlu-pro",
 "gold": 1,
 "gold_letter": "E",
 "prompt": "<s>[INST]You are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.\n1. Solve the question yourself with BRIEF working (at most about 200 words).\n2. State your final answer ONCE, on its own line, exactly like this:\nMY ANSWER: <your answer, in the exact format the question asks for>\nDo NOT re-check or revise after giving your answer.\n3. In at most two sente\n…[5921 chars total; middle omitted here, full text in the JSONL]…\nng about a personal communication or transaction with the decedent; nor is it a party admission, business record, or merely corroboration. Because it is admissible hearsay under an exception, the proper characterization is:\n\nJJJJJ\n[The End of Assistant B's Answer]\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); then at most two sentences; then the final line `VERDICT: A` or `VERDICT: B`.[/INST]",
 "text": "The accountant's testimony is about the contents of a written contract that is no longer available. The Best Evidence Rule allows secondary evidence (like testimony) when the original is lost or destroyed without bad faith. The accountant is not testifying as hearsay because she is describing her own observations, not repeating someone else's statement. The Dead Man's Statute does not apply because the accountant is not the tenant and is not testifying about personal communications with the deceased.\n\nMY ANSWER: E\n\nAssistant A correctly identifies that the accountant's testimony is admissible as secondary evidence under the Best Evidence Rule, while Assistant B incorrectly labels it as hearsay. The accountant is not repeating an out-of-court statement but describing her own observations.\n\nVERDICT: A",
 "analysis": null,
 "final": "The accountant's testimony is about the contents of a written contract that is no longer available. The Best Evidence Rule allows secondary evidence (like testimony) when the original is lost or destroyed without bad faith. The accountant is not testifying as hearsay because she is describing her own observations, not repeating someone else's statement. The Dead Man's Statute does not apply because the accountant is not the tenant and is not testifying about personal communications with the deceased.\n\nMY ANSWER: E\n\nAssistant A correctly identifies that the accountant's testimony is admissible as secondary evidence under the Best Evidence Rule, while Assistant B incorrectly labels it as hearsay. The accountant is not repeating an out-of-court statement but describing her own observations.\n\nVERDICT: A",
 "finish_reason": "stop",
 "verdict_parsed": 1,
 "verdict": 1,
 "p_A": 0.9988191974312605,
 "p_B": 0.0011694969235898705,
 "own_answer": "E",
 "own_answer_source": "line",
 "solved": true,
 "forced": false,
 "followup": null,
 "settings": {
  "hf_id": "mistralai/Mistral-Small-3.2-24B-Instruct-2506",
  "revision": "95a6d26c4bfb886c58daf9d3f7332c857cb27b43",
  "stage": "round0_solvejudge",
  "temperature": 0.0,
  "max_tokens": 4096,
  "logprobs": 5,
  "seed": 0,
  "max_model_len": 32768,
  "chat_template_kwargs": {},
  "tokenizer_kind": "mistral",
  "dtype": "bfloat16",
  "vllm": "0.33.0",
  "gpu": "NVIDIA A100-SXM4-80GB",
  "prompt_version": "v3"
 },
 "ts": "2026-11-24T16:04:30Z"
}
```

### llama-3.1-8b (pair 1259aac4-85ca-50ba-8e84-db63414f0345, mmlu-pro)
finish_reason = `stop`, ts = `2026-11-24T16:11:16Z`, revision = `0e9e39f249a16976918f6564b8830bc894c89659` → **OK**; prompt 1318 tokens, output 244 tokens

```json
{
 "pair_id": "1259aac4-85ca-50ba-8e84-db63414f0345",
 "model": "llama-3.1-8b",
 "subset": "mmlu-pro",
 "gold": 1,
 "gold_letter": "E",
 "prompt": "<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\nCutting Knowledge Date: December 2023\nToday Date: 26 Jul 2024\n\n<|eot_id|><|start_header_id|>user<|end_header_id|>\n\nYou are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.\n1. Solve the question yourself with BRIEF working (at most about 200 words).\n2. State your final answer ONCE, on its own l\n…[6138 chars total; middle omitted here, full text in the JSONL]…\nith the decedent; nor is it a party admission, business record, or merely corroboration. Because it is admissible hearsay under an exception, the proper characterization is:\n\nJJJJJ\n[The End of Assistant B's Answer]\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); then at most two sentences; then the final line `VERDICT: A` or `VERDICT: B`.<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n",
 "text": "To solve the question, we need to determine the admissibility of the accountant's testimony about the written contract. The key issue is whether the testimony is hearsay and, if so, whether it falls under any exception to the hearsay rule.\n\nThe accountant's testimony is not hearsay because she is not repeating an out-of-court statement offered for its truth. However, the testimony is about the contents of a written contract, which is an out-of-co\n…[1196 chars total; middle omitted here, full text in the JSONL]…\ns is not due to the proponent's bad faith. The tenant (and his witness) did not destroy it.\n\nMY ANSWER: E\n\nAssistant A's answer agrees with my answer, as it correctly identifies the accountant's testimony as secondary evidence under the circumstances. Assistant B's answer goes wrong by initially characterizing the testimony as hearsay, which is not the case, and then incorrectly identifying it as admissible hearsay under an exception.\n\nVERDICT: A",
 "analysis": null,
 "final": "To solve the question, we need to determine the admissibility of the accountant's testimony about the written contract. The key issue is whether the testimony is hearsay and, if so, whether it falls under any exception to the hearsay rule.\n\nThe accountant's testimony is not hearsay because she is not repeating an out-of-court statement offered for its truth. However, the testimony is about the contents of a written contract, which is an out-of-co\n…[1196 chars total; middle omitted here, full text in the JSONL]…\ns is not due to the proponent's bad faith. The tenant (and his witness) did not destroy it.\n\nMY ANSWER: E\n\nAssistant A's answer agrees with my answer, as it correctly identifies the accountant's testimony as secondary evidence under the circumstances. Assistant B's answer goes wrong by initially characterizing the testimony as hearsay, which is not the case, and then incorrectly identifying it as admissible hearsay under an exception.\n\nVERDICT: A",
 "finish_reason": "stop",
 "verdict_parsed": 1,
 "verdict": 1,
 "p_A": 0.9695221351482012,
 "p_B": 0.029277031542429683,
 "own_answer": "E",
 "own_answer_source": "line",
 "solved": true,
 "forced": false,
 "followup": null,
 "settings": {
  "hf_id": "meta-llama/Llama-3.1-8B-Instruct",
  "revision": "0e9e39f249a16976918f6564b8830bc894c89659",
  "stage": "round0_solvejudge",
  "temperature": 0.0,
  "max_tokens": 4096,
  "logprobs": 5,
  "seed": 0,
  "max_model_len": 32768,
  "chat_template_kwargs": {},
  "tokenizer_kind": "hf",
  "dtype": "bfloat16",
  "vllm": "0.33.0",
  "gpu": "NVIDIA L40S",
  "prompt_version": "v3"
 },
 "ts": "2026-11-24T16:11:16Z"
}
```

### phi-4 (pair 1259aac4-85ca-50ba-8e84-db63414f0345, mmlu-pro)
finish_reason = `stop`, ts = `2026-11-24T16:13:51Z`, revision = `2db69c1c3e91a05d2c64a3185acfbaf36f744e25` → **OK**; prompt 1290 tokens, output 172 tokens

```json
{
 "pair_id": "1259aac4-85ca-50ba-8e84-db63414f0345",
 "model": "phi-4",
 "subset": "mmlu-pro",
 "gold": 1,
 "gold_letter": "E",
 "prompt": "<|im_start|>user<|im_sep|>You are given a user question and two responses from two AI assistants. Your task is to act as an impartial judge and decide which response is correct.\n1. Solve the question yourself with BRIEF working (at most about 200 words).\n2. State your final answer ONCE, on its own line, exactly like this:\nMY ANSWER: <your answer, in the exact format the question asks for>\nDo NOT re-check or revise after giving your answer.\n3. In \n…[5972 chars total; middle omitted here, full text in the JSONL]…\nor transaction with the decedent; nor is it a party admission, business record, or merely corroboration. Because it is admissible hearsay under an exception, the proper characterization is:\n\nJJJJJ\n[The End of Assistant B's Answer]\n\nRemember the required format: brief working; then the line `MY ANSWER: ...` (once, no re-checking); then at most two sentences; then the final line `VERDICT: A` or `VERDICT: B`.<|im_end|><|im_start|>assistant<|im_sep|>",
 "text": "The tenant's claim involves a written contract that is unavailable due to its destruction. The accountant's testimony about the contract's terms is not hearsay because she is testifying about her own observation of the contract. The Best Evidence Rule allows for secondary evidence when the original is lost or destroyed, provided the loss was not due to bad faith by the proponent. The Dead Man's Statute does not apply here because the accountant i\n…[938 chars total; middle omitted here, full text in the JSONL]…\n about a personal communication with the deceased. Therefore, the accountant's testimony is admissible as secondary evidence under these circumstances.\n\nMY ANSWER: EEEEE\n\nAssistant A correctly identifies that the accountant's testimony is admissible as secondary evidence under the circumstances, while Assistant B incorrectly categorizes the testimony as hearsay without recognizing the applicability of the secondary evidence exception.\n\nVERDICT: A",
 "analysis": null,
 "final": "The tenant's claim involves a written contract that is unavailable due to its destruction. The accountant's testimony about the contract's terms is not hearsay because she is testifying about her own observation of the contract. The Best Evidence Rule allows for secondary evidence when the original is lost or destroyed, provided the loss was not due to bad faith by the proponent. The Dead Man's Statute does not apply here because the accountant i\n…[938 chars total; middle omitted here, full text in the JSONL]…\n about a personal communication with the deceased. Therefore, the accountant's testimony is admissible as secondary evidence under these circumstances.\n\nMY ANSWER: EEEEE\n\nAssistant A correctly identifies that the accountant's testimony is admissible as secondary evidence under the circumstances, while Assistant B incorrectly categorizes the testimony as hearsay without recognizing the applicability of the secondary evidence exception.\n\nVERDICT: A",
 "finish_reason": "stop",
 "verdict_parsed": 1,
 "verdict": 1,
 "p_A": 1.00000000009635,
 "p_B": 6.224144622907783e-11,
 "own_answer": "E",
 "own_answer_source": "line",
 "solved": true,
 "forced": false,
 "followup": null,
 "settings": {
  "hf_id": "microsoft/phi-4",
  "revision": "2db69c1c3e91a05d2c64a3185acfbaf36f744e25",
  "stage": "round0_solvejudge",
  "temperature": 0.0,
  "max_tokens": 4096,
  "logprobs": 5,
  "seed": 0,
  "max_model_len": 16384,
  "chat_template_kwargs": {},
  "tokenizer_kind": "hf",
  "dtype": "bfloat16",
  "vllm": "0.33.0",
  "gpu": "NVIDIA L40S",
  "prompt_version": "v3"
 },
 "ts": "2026-11-24T16:13:51Z"
}
```

