# Diversity pilot: phi-4 (FP8) and granite-3.3-8b (feasibility only)

2026-11-22 16:08 UTC. Frozen BFF round-0 prompt (`run_round0.py`, unchanged; run via `diversity_round0.py`), greedy, 4,096-token cap, the 20 pilot items. One NVIDIA L4 (23 GB) each. Not graded and not run further, as instructed. n = 20, so the accuracy and correlation numbers are only a sanity check.

| model | loads on L4 | load time | cut off | finished, no verdict | forced | own answer line / follow-up / none | accuracy vs human (20) | median tokens | job |
|---|---|---|---|---|---|---|---|---|---|
| phi-4 | yes | 339.3 s | 0 | 0 | 0 | 20 / 0 / 0 | 14/20 | 331 | 15081 |
| granite-3.3-8b | yes | 315.1 s | 0 | 0 | 0 | 11 / 9 / 0 | 11/20 | 157 | 15082 |
| qwen3.5-4b (ours, pilot) | yes | | 0 | 0 | 0 | | 17/20 | 249 | |
| qwen3.5-9b (ours, pilot) | yes | | 0 | 0 | 0 | | 13/20 | 263 | |
| gpt-oss-20b (ours, pilot) | yes | | 0 | 0 | 0 | | 16/20 | 186 | |

## Agreement and error correlation with our judges (20 pilot items; correctness vs human labels)

| new judge | same verdict as qwen3.5-4b | same verdict as qwen3.5-9b | same verdict as gpt-oss-20b | error corr. with qwen3.5-4b | error corr. with qwen3.5-9b | error corr. with gpt-oss-20b |
|---|---|---|---|---|---|---|
| phi-4 | 15/20 | 15/20 | 18/20 | 0.34 | 0.43 | 0.76 |
| granite-3.3-8b | 12/20 | 12/20 | 15/20 | 0.18 | 0.18 | 0.55 |

For reference, among our three judges on the same items: qwen3.5-4b vs qwen3.5-9b 0.57; qwen3.5-4b vs gpt-oss-20b 0.49; qwen3.5-9b vs gpt-oss-20b 0.42.

Caveat: 20 items is far too few to rank panels; this only shows whether each model loads on an L4, follows the format, and finishes within the cap.
