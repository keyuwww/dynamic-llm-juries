# Judge message

The user message of every gut read and reasoned read. It carries no reference answer. For BFF-Bench and MT-Bench it is `noref_user` in `share/gut_check/lib/prompts.py`, and for RewardBench 2 and BBEH it is the same text built by `user_text` in `run_new.py`, where the conversation is the question and the one answer. `{convo}` is each turn of the conversation as `[USER]` or `[ASSISTANT]` and its text, separated by blank lines.

```text
CONVERSATION:

{convo}

Grade the FINAL assistant response. End with VERDICT: CORRECT or VERDICT: INCORRECT.
```

For the JudgeBench pairs, `{responses}` is `[RESPONSE A]`, a newline and the first response, a blank line, then `[RESPONSE B]`, a newline and the second response:

```text
QUESTION:
{question}

CANDIDATE RESPONSES:
{responses}

Decide which response is better. End with VERDICT: A or VERDICT: B.
```

<!-- done -->
