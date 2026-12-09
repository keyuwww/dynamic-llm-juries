#!/usr/bin/env python3
"""BRIEF43: Track R (protocol -> blind Claude label batches in parallel -> frozen analysis -> audit) || Track J (Jev analysis -> audit) -> summary."""
import json, os, threading, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/freshroute"'))
RT, EVR, RS, SYN = "overturn/v2/roles/redteam.md", "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P = "overturn/freshroute"
for d in ("R/batches", "R/labels", "J"): os.makedirs(f"{P}/{d}", exist_ok=True)
HDR = f"Read {P}/BRIEF43.md fully first. $0 on Modal. Keep bash calls under 5 minutes.\n"
def track_r():
    run_one("RENG", T("RENG", f"# RENG: Track R data and protocol (team FR, $0)\n{HDR}Assemble the fresh saved reads (C1, C3) into {P}/R/reads.parquet and items "
        f"into {P}/R/items.parquet, write blinded batches {P}/R/batches/B001.jsonl etc. (about 120 items, fields uid, question, answer if any) and a 10% QA "
        f"sample, {P}/R/MANIFEST.json as {{\"batches\": [...]}}, and the frozen {P}/R/PROTOCOL.md (analysis code path, bars, rubric verbatim from "
        f"overturn/checkroute/PROTOCOL.md). Write {P}/R/ENG.md ending with `<!-- done -->` (PROTOCOL.md too).\n"), RS, f"{P}/R/ENG.md", 1.0)
    B = json.load(open(f"{P}/R/MANIFEST.json"))["batches"]
    RUB = ("Label each question REASONING, HOLISTIC or MIXED with the rubric in R/PROTOCOL.md, from the text only. One JSON line per uid: "
           "{\"uid\": ..., \"label\": ..., \"why\": \"<= 15 words\"}. ")
    for i in range(0, len(B), 8):
        par([(f"RL{b}", T(f"RL{b}", f"# RL{b}: label (team FR, $0)\n{HDR}{RUB}Input {P}/R/batches/{b}.jsonl, output {P}/R/labels/{b}.jsonl and {P}/R/labels/{b}.md "
              "(counts) ending with `<!-- done -->`. Do not read other batches' labels.\n"), RS, f"{P}/R/labels/{b}.md") for b in B[i:i + 8]], 0.7)
    run_one("RQA", T("RQA", f"# RQA: second labeller (team FR, $0)\n{HDR}{RUB}Input the QA sample; do not read R/labels/. Output {P}/R/labels/QA.jsonl and QA.md "
        "(agreement, kappa) ending with `<!-- done -->`.\n"), RS, f"{P}/R/labels/QA.md", 0.6)
    run_one("RANA", T("RANA", f"# RANA: frozen analysis (team FR, $0)\n{HDR}Run exactly {P}/R/PROTOCOL.md. Write {P}/R/RESULTS.md (answer first; pooled and per "
        "benchmark tables: share holistic, accuracy vs always reasoning with 95%, tokens saved, vs random at matched savings and vs metadata classes; per "
        "judge; bars; 2 examples per label; caveats) ending with `<!-- done -->`.\n"), RS, f"{P}/R/RESULTS.md", 1.2)
    run_one("RAUD", T("RAUD", f"# RAUD: audit (team FR, $0)\n{HDR}Recompute every number in {P}/R/RESULTS.md with your own code ({P}/R/audit_work/), check blinding "
        f"and freeze, grade A, B or C. Write {P}/R/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/R/AUDIT.md", 0.6)
def track_j():
    run_one("JANA", T("JANA", f"# JANA: Jev in the Gut Check (team FR, $0)\n{HDR}Do Track J (J1, J2, J3) on the saved Jev predictions joined to our BFF reads. "
        f"Write {P}/J/RESULTS.md (answer first, tables with 95% intervals, every number marked exploratory, cost and latency, the command for fresh Jev "
        "reads once a key exists) ending with `<!-- done -->`.\n"), RS, f"{P}/J/RESULTS.md", 1.2)
    run_one("JAUD", T("JAUD", f"# JAUD: audit (team FR, $0)\n{HDR}Recompute every number in {P}/J/RESULTS.md with your own code ({P}/J/audit_work/), check the join "
        f"(ids, label sets, conditions), grade A, B or C. Write {P}/J/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/J/AUDIT.md", 0.5)
ts = [threading.Thread(target=track_r), threading.Thread(target=track_j)]
for t in ts: t.start(); time.sleep(5)
for t in ts: t.join()
run_one("SUM", T("SUM", f"# SUM: summary (team FR, $0)\n{HDR}Read {P}/R/ and {P}/J/ results and audits. Write {P}/SUMMARY.md (<= 350 words, Isaac's style: "
    "per-question routing on fresh mixed benchmarks, and Jev in the Gut Check, with the key numbers and what they mean) ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.4)
note("BRIEF43 done", "overturn/freshroute/SUMMARY.md"); log("BRIEF43 DONE")
