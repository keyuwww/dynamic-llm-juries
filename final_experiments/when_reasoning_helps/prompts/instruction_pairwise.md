# Grading instruction, JudgeBench pairs

The system message for every read of the JudgeBench pairs (math and reasoning, knowledge, coding and reasoning). JudgeBench shows two responses to one question, and the judge picks the better one. It is `PAIR` in `interp_oct17/overturn/research/OV07_work/run_new.py`. It is 321 characters long. In `runs/reads.csv` a verdict of 1 means response A, and `label_correct` is 1 when A is the better response.

```text
You are an expert grader. Read the user's question and two candidate responses, A and B, and decide which response better answers it. Key facts, calculations, numbers and conclusions must be correct; wording and formatting do not matter. Think it through briefly, then end with exactly one line: VERDICT: A or VERDICT: B.
```

<!-- done -->
