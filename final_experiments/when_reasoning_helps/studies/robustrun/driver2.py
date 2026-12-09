#!/usr/bin/env python3
"""BRIEF46, parallel version (Nov 30). The old driver waited for X0 before anything else. Now four tracks run at once:
 T-label: LBAT -> all label batches at once -> LQA
 T-fresh: FRZA (freeze X2 + X4) -> FRTA -> RUNP (X4 on the proxy, before the key expires at 18:00) || RUNMA (X2 on Modal)
 T-plant: X3P || X5G -> FRZB (freeze X1, X3, X5) -> FRTB -> RUNMB (Modal)
 T-audit: X0 (already running; run_one reattaches)
then ANA (both frozen analyses, once) -> AUD -> SUM."""
import json, os, threading, time
exec(open("driver.py").read().split("# S1: prep in parallel")[0])
def t_label():
    run_one("LBAT", T("LBAT", f"# LBAT (team RB)\n{HDR}Write blinded label batches of X2 units ({P}/X2/batches/B001.jsonl etc., about 150 each) and a 10% QA "
        f"sample, plus {P}/X2/MANIFEST.json as {{\"batches\": [...], \"qa\": path}}, using the rubric the plan names. End {P}/X2/LBAT.md with `<!-- done -->`.\n"), RS, f"{P}/X2/LBAT.md", 0.7)
    try: B = json.load(open(f"{P}/X2/MANIFEST.json"))["batches"]
    except Exception: B = []
    RUB = "Label each unit with the plan's rubric, from the text only. One JSON line per uid with uid, label and why (15 words at most). "
    par([(f"L{b}", T(f"L{b}", f"# L{b} (team RB, $0)\n{HDR}{RUB}Input {P}/X2/batches/{b}.jsonl, output {P}/X2/labels/{b}.jsonl and {b}.md (counts) ending "
          "with `<!-- done -->`. Do not read other labels.\n"), RS, f"{P}/X2/labels/{b}.md") for b in B], 0.8)
    if B: run_one("LQA", T("LQA", f"# LQA (team RB, $0)\n{HDR}{RUB}Second labeller on the QA sample, blind to {P}/X2/labels/. Output {P}/X2/labels/QA.jsonl "
        "and QA.md (agreement, kappa) ending with `<!-- done -->`.\n"), RS, f"{P}/X2/labels/QA.md", 0.5)
    log("T-label done")
def t_fresh():
    run_one(*job("FRZA", "Freeze part A now, since its items exist: X2 and X4. Write freeze/PROTOCOL_A.md (every X2 and X4 primary, bar and stop rule from PLAN.md "
        "§5 verbatim, item lists with hashes; the blind labels arrive later and are joined only inside the analysis) and freeze/analyze_a.py. Run it on fake "
        "data with known effects. Write freeze/FREEZE_A.md (hashes, the fake-data recovery).", RS, f"{P}/freeze/FREEZE_A.md", 1.5), 1.5)
    run_one(*job("FRTA", "Red-team freeze A: leakage, bars changed from the plan, pilots touching test items, analysis bugs. Fix before any test read and re-hash. "
        "Write freeze/FRTA.md.", RTR, f"{P}/freeze/FRTA.md", 0.6), 0.6)
    def proxy():
        run_one(*job("RUNP", "Run X4 on the proxy: a 30-item pilot per judge (team RBX4P); check the gut gate and cost; then the main reads (RBX4T, RBX4S, RBX4O), "
            "checkpointed. Stop any judge that would pass its cap. The proxy key expires Nov 30 at 18:00 EST: tools/llm.py rereads .env on every call, so a new "
            "key works with no restart. If calls fail with 401, pause, poll every 5 minutes and resume. Do not analyze test outcomes. Write RUNP.md.", RS, f"{P}/RUNP.md", 7.0), 7.0)
    def modal():
        if guard("X2 Modal reads"):
            run_one(*job("RUNMA", "Run the Modal reads for X2 (team RBPIL for a 10% pilot, then RBX2), checkpointed and resumable, per freeze A. Do not analyze test "
                "outcomes. Write RUNM_A.md (counts, failures, real cost).", RS, f"{P}/RUNM_A.md", 6.0), 6.0)
    ts = [threading.Thread(target=proxy), threading.Thread(target=modal)]
    for t in ts: t.start(); time.sleep(5)
    for t in ts: t.join()
    log("T-fresh done")
def t_plant():
    if guard("plant and generator"):
        par([job("X3P", "Run the X3 plant on Modal (team RBX3P) per the plan's dose rule, and measure the transfer ratio r for both twin types. Pick the twin type "
                 "by the frozen rule. Write X3/PLANT.md.", RS, f"{P}/X3/PLANT.md", 4.0),
             job("X5G", "Generate the X5 responses on the Modal generator (team RBX5G), and build the 1,600 correct and wrong pairs. Write X5/PAIRS.md.",
                 RS, f"{P}/X5/PAIRS.md", 3.0)], 4.0)
    run_one(*job("FRZB", "Freeze part B: X1, X3 and X5. Write freeze/PROTOCOL_B.md (every primary, bar and stop rule from PLAN.md §5 verbatim, item lists with "
        "hashes, the X3 twin type chosen by the plant) and freeze/analyze_b.py. Run it on fake data. Write freeze/FREEZE_B.md.", RS, f"{P}/freeze/FREEZE_B.md", 1.5), 1.5)
    run_one(*job("FRTB", "Red-team freeze B the same way as FRTA. Write freeze/FRTB.md.", RTR, f"{P}/freeze/FRTB.md", 0.6), 0.6)
    if guard("X1 X3 X5 Modal reads"):
        run_one(*job("RUNMB", "Run the Modal reads for X1, X3 and X5 (team RBPIL for a 10% pilot, then RBX1, RBX3, RBX5), checkpointed, per freeze B. Do not analyze "
            "test outcomes. Write RUNM_B.md.", RS, f"{P}/RUNM_B.md", 8.0), 8.0)
    log("T-plant done")
def t_audit():
    run_one(*job("X0", "Do X0 (saved-read audit, $0, with infini-gram mini exposure terciles). Write X0/RESULTS.md.", RS, f"{P}/X0/RESULTS.md", 2.0), 2.0)
    log("T-audit done")
log("driver2: four parallel tracks (label, fresh, plant, audit)")
ts = [threading.Thread(target=f) for f in (t_label, t_fresh, t_plant, t_audit)]
for t in ts: t.start(); time.sleep(6)
for t in ts: t.join()
run_one("ANA", T("ANA", f"# ANA (team RB, $0)\n{HDR}Check the freeze hashes, then run {P}/freeze/analyze_a.py and analyze_b.py once each. Write {P}/RESULTS.md (answer "
    "first; every primary against its bar with 95% intervals; the plan §9 reading for each; secondaries labelled; costs) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 1.5)
run_one("AUD", T("AUD", f"# AUD (team RB, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work/), check the freeze, blinding, "
    f"pilots and deviations, and grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 1.0)
run_one("SUM", T("SUM", f"# SUM (team RB, $0)\n{HDR}Write {P}/SUMMARY.md (at most 300 words, Isaac's style, intuitive: for memorization and for frontier judges, "
    f"what we found, and what the paper can now say), plus {P}/FOR_PAPER.md, both ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.5)
note("Contamination and frontier results", "overturn/robustrun/SUMMARY.md"); log("BRIEF46 DONE")
