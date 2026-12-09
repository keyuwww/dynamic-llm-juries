| step | judge | finished outputs | old parser: parsed | new parser: parsed | forced → parsed | parsed agrees with forced verdict | no verdict → parsed | old-parsed outputs whose verdict changes |
|---|---|---|---|---|---|---|---|---|
| round0 | gpt-oss-20b | 20 | 20 | 20 | 0 | 0 / 0 | 0 | 0 |
| round0 | gemma-3-12b | 20 | 20 | 20 | 0 | 0 / 0 | 0 | 0 |
| round0 | mistral-small-3.2-24b | 20 | 20 | 20 | 0 | 0 / 0 | 0 | 0 |
| round0 | llama-3.1-8b | 20 | 18 | 18 | 0 | 0 / 0 | 0 | 0 |
| round0 | phi-4 | 20 | 20 | 20 | 0 | 0 / 0 | 0 | 0 |
| evidence r1 | gpt-oss-20b | 14 | 8 | 8 | 0 | 0 / 0 | 0 | 0 |
| evidence r1 | gemma-3-12b | 14 | 12 | 12 | 0 | 0 / 0 | 0 | 0 |
| evidence r1 | mistral-small-3.2-24b | 14 | 12 | 12 | 0 | 0 / 0 | 0 | 0 |
| evidence r1 | llama-3.1-8b | 14 | 12 | 12 | 0 | 0 / 0 | 0 | 0 |
| evidence r1 | phi-4 | 14 | 8 | 11 | 3 | 3 / 3 | 0 | 0 |
| self r1 | gpt-oss-20b | 14 | 11 | 11 | 0 | 0 / 0 | 0 | 0 |
| self r1 | gemma-3-12b | 14 | 12 | 12 | 0 | 0 / 0 | 0 | 0 |
| self r1 | mistral-small-3.2-24b | 14 | 13 | 13 | 0 | 0 / 0 | 0 | 0 |
| self r1 | llama-3.1-8b | 14 | 6 | 6 | 0 | 0 / 0 | 0 | 0 |
| self r1 | phi-4 | 14 | 11 | 11 | 0 | 0 / 0 | 0 | 0 |
| **total** | | | | | **3** | 3 / 3 | **0** | 0 |

Newly parsed outputs (step, judge, pair, last 80 characters, was, forced verdict, new parsed verdict; 1 = A, 0 = B):

- evidence r1 / phi-4 / 2b19b4ec: `'due to the high rate of ATP hydrolysis during intense exercise. \n\n**Verdict: A**'` → was forced (forced 1), parsed 1
- evidence r1 / phi-4 / cdb1b311: `'ts it as vacuously true without addressing the misleading claim.\n\n**Verdict: B**'` → was forced (forced 0), parsed 0
- evidence r1 / phi-4 / efdba68a: `" to increased stability, aligning with Assistant A's conclusion.\n\n**Verdict: A**"` → was forced (forced 1), parsed 1
