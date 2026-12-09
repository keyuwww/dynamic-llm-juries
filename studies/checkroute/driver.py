#!/usr/bin/env python3
"""BRIEF33: Claude labels each item REASONING / HOLISTIC / MIXED (blind), then route the judge's reasoning per item on saved reads. $0 Modal.
  1  ENG (unified table + blinded batches + PROTOCOL.md)  ||  LIT (novelty check)
  2  CLS agents label batches in parallel (8 at a time)    ->  QA second labeller on a 10% sample
  3  ANA (pooled holistic vs reasoning, by benchmark, routing vs always-reason and topic)  ->  AUD (independent recompute)"""
import glob, json, os, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/checkroute"'))
SC, RT, EVR, RS, SYN = "novel/roles/scout.md", "overturn/v2/roles/redteam.md", "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P = "overturn/checkroute"
for d in ("data", "labels", "figs"): os.makedirs(f"{P}/{d}", exist_ok=True)
HDR = f"Read {P}/BRIEF33.md fully first, then {P}/PROTOCOL.md if it exists (it binds). Keep bash calls under 5 minutes.\n"

par([("ENG", T("ENG", f"# ENG: unified table, blinded batches and protocol (team CR, $0)\n{HDR}Build {P}/data/reads_all.parquet with one row per "
      "(item, judge) from every saved source in BRIEF33, with the fields it lists, and an item table {P}/data/items_all.parquet (one row per question: "
      "item_id, bench, subset, question, answer text if pointwise). Check counts against each source's reported numbers and log them in "
      f"{P}/data/INVENTORY.md. Write blinded labelling batches {P}/data/batches/B001.jsonl etc. (about 120 questions each, fields only: uid, question, "
      "answer if any; uid is a hash, with no benchmark or subset names), shuffled across benchmarks. Write a 10% QA sample to data/qa_sample.jsonl "
      f"in the same blinded format, and {P}/data/MANIFEST.json as {{\"batches\": [\"B001\", ...]}}. Then write {P}/PROTOCOL.md (the frozen "
      "analysis from BRIEF33 with exact code paths, and the labelling rubric below, verbatim). Rubric: REASONING = the answer can be checked "
      "(math, code, a rule or format constraint, a count, a fact the judge can derive or verify from the item); HOLISTIC = taste, style, "
      "open-ended quality or judgement with no checkable core; MIXED = both. End INVENTORY.md and PROTOCOL.md with `<!-- done -->`.\n"),
      RS, f"{P}/PROTOCOL.md"),
     ("LIT", T("LIT", f"# LIT: novelty check (team CR, $0)\n{HDR}Search (tools/search.py --arxiv \"short query\", tools/search.py \"query\", "
      "tools/fetch.py) for prior work on: when chain of thought or reasoning helps (2409.12183 To CoT or not to CoT), reasoning models as judges "
      "(2504.00050 JudgeLRM and others), routing reasoning on and off per item (2601.18146 Think When Needed, adaptive thinking), calibrated "
      "one-token or logprob judge verdicts, and routing LLM judges' reasoning by item type. At least 15 logged searches; open the 5 closest. "
      f"Write {P}/LIT.md starting with `VERDICT: NOVEL`, `VERDICT: PARTIAL` or `VERDICT: ALREADY_SHOWN` for 'route an LLM judge's reasoning per "
      "item by checkability, with a calibrated one-token gut, tested across held-out benchmarks', with the closest works and our exact delta. "
      "End with `<!-- done -->`.\n"), SC, f"{P}/LIT.md")], 1.5)

B = json.load(open(f"{P}/data/MANIFEST.json"))["batches"]; log(f"{len(B)} label batches")
RUB = ("Label each question in the batch REASONING, HOLISTIC or MIXED using the rubric in PROTOCOL.md, judging only from the text: could a careful "
       "judge check the answer (math, code, a rule or format constraint, a count, a fact derivable or verifiable from the item)? Do not guess the "
       "benchmark. Write one JSON line per uid: {\"uid\": ..., \"label\": \"REASONING|HOLISTIC|MIXED\", \"why\": \"<= 15 words\"}. ")
for i in range(0, len(B), 8):
    par([(f"CLS{b}", T(f"CLS{b}", f"# CLS{b}: label batch {b} (team CR, $0)\n{HDR}{RUB}Input {P}/data/batches/{b}.jsonl. Output {P}/labels/{b}.jsonl "
          f"(every uid exactly once), then {P}/labels/{b}.md with counts per label and 3 hard cases, ending with `<!-- done -->`. Do not read other "
          "batches' labels.\n"), RS, f"{P}/labels/{b}.md") for b in B[i:i + 8]], 0.8)
run_one("QA", T("QA", f"# QA: independent second labeller (team CR, $0)\n{HDR}{RUB}Input {P}/data/qa_sample.jsonl. Do not read {P}/labels/. Output "
    f"{P}/labels/QA.jsonl, then compare with the first labels (join by uid) and write {P}/labels/QA.md: agreement, Cohen's kappa (MIXED folded into "
    "REASONING and three-way), and the disagreements by type. End with `<!-- done -->`.\n"), RS, f"{P}/labels/QA.md", 0.8)
run_one("ANA", T("ANA", f"# ANA: frozen analysis (team CR, $0)\n{HDR}Join {P}/labels/B*.jsonl to the items by uid and run exactly the analysis in "
    f"PROTOCOL.md. Write {P}/RESULTS.md (<= 800 words, Isaac's style): the answer first; table 1 pooled HOLISTIC vs REASONING (gut, tuned gut, "
    "reasoned, gain, 95%); table 2 by benchmark (share HOLISTIC, gain on each side); table 3 routing (CLAUDE-ROUTE vs ALWAYS-R and TOPIC, tokens "
    "saved, pooled and per benchmark) against the frozen bars; label reliability from labels/QA.md; 2 examples of each label; caveats. Save "
    f"{P}/figs/pooled.png and {P}/figs/by_benchmark.png (clean, legends, intervals) and the CSVs behind them in {P}/data/. End with `<!-- done -->`.\n"),
    RS, f"{P}/RESULTS.md", 2.0)
run_one("AUD", T("AUD", f"# AUD: independent audit (team CR, $0)\n{HDR}Recompute every number in {P}/RESULTS.md from data/ and labels/ with your own code "
    f"({P}/audit_work/), check the blinding and that PROTOCOL.md was frozen before the join, and grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"),
    EVR, f"{P}/AUDIT.md", 0.8)
note("Checkability routing done", "overturn/checkroute/RESULTS.md"); log("BRIEF33 DONE")
