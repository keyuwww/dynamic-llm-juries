#!/usr/bin/env python3
"""BRIEF46: S1 parallel prep -> labels -> plant and generator (Modal) -> freeze + red team -> Modal session || proxy X4 -> frozen analysis -> audit -> summary."""
import glob, json, os, threading, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/robustrun"').replace("BRIEF29 budget", "BRIEF46 budget"))
RTR, EVR, RS, SYN = "overturn/v2/roles/redteam.md", "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P = "overturn/robustrun"; BUDGET = 60.0
if not os.path.exists(f"{P}/budget.json"):
    json.dump({"baseline": json.load(open("ledger/modal_meter.json"))["spend"], "budget": BUDGET, "set": time.ctime()}, open(f"{P}/budget.json", "w"))
for d in ("X0", "X1", "X2/batches", "X2/labels", "X3", "X4", "X5", "infra", "freeze"): os.makedirs(f"{P}/{d}", exist_ok=True)
HDR = (f"Read {P}/BRIEF46.md fully first, then overturn/robustplan/plan/PLAN.md (it binds) and the parts of D.md, RT.md, C1.md, C2.md and F1.md "
       f"your task needs, then {P}/DEVIATIONS.md and {P}/STATUS.md if they exist. Append one line to {P}/STATUS.md when you finish.\n")
def job(n, text, role, deliv, hours): return (n, T(n, f"# {n} (team RB)\n{HDR}{text}\nEnd {deliv} with `<!-- done -->`.\n"), role, deliv)
# S1: prep in parallel
par([job("X0", "Do X0 (saved-read audit, $0, with infini-gram mini exposure terciles). Write X0/RESULTS.md.", RS, f"{P}/X0/RESULTS.md", 2.0),
     job("DSE", "Build the X2 Stack Exchange set (posted Jul 1 to Oct 31, 2026; anonymous API quota; checkpoint every page). Write X2/SE.md "
         "(counts per site and class, vote-gold rules) and X2/se_items.parquet.", RS, f"{P}/X2/SE.md", 3.0),
     job("DSM", "Build the X2 SmallMath set (download, contest dates, generator count, pairs per the plan). Write X2/SMALLMATH.md and "
         "X2/sm_items.parquet.", RS, f"{P}/X2/SMALLMATH.md", 2.0),
     job("INF", "Build the Modal infra (BRIEF46 item 5): the plant train-and-serve path for gpt-oss-20b, and a Nemotron 3 Nano 30B generator "
         "server, each smoke-tested for at most $3; and the proxy frontier clients with F1 §8 checks (gut gate, effort controls, logprobs) "
         "using at most $1 on RBX4P. Write infra/INFRA.md (how to call each, the smoke results, the measured costs).", RS, f"{P}/infra/INFRA.md", 3.0),
     job("X5T", "Write the X5 templates for 400 MATH test problems (L3 to L5, numeric answers) with code-verified twin answers. Write "
         "X5/TEMPLATES.md.", RS, f"{P}/X5/TEMPLATES.md", 2.5),
     job("X3T", "Write both X3 twin types for every item the plan lists, plus the fresh controls and the 300 plant items. Run the code checks "
         "and BRIEF46 item 6's two-checker validation, using separate sub-agents through `pi -p` so the checkers are blind. Write X3/TWINS.md.",
         RS, f"{P}/X3/TWINS.md", 4.0)], 4.0)
# S2: X2 labels (blind, batched)
run_one("LBAT", T("LBAT", f"# LBAT (team RB)\n{HDR}Write blinded label batches of X2 units ({P}/X2/batches/B001.jsonl etc., about 150 each) and a 10% QA "
    f"sample, plus {P}/X2/MANIFEST.json as {{\"batches\": [...], \"qa\": path}}, using the rubric the plan names. End {P}/X2/LBAT.md with `<!-- done -->`.\n"), RS, f"{P}/X2/LBAT.md", 0.7)
try: B = json.load(open(f"{P}/X2/MANIFEST.json"))["batches"]
except Exception: B = []
RUB = "Label each unit with the plan's rubric, from the text only. One JSON line per uid with uid, label and why (15 words at most). "
for i in range(0, len(B), 8):
    par([(f"L{b}", T(f"L{b}", f"# L{b} (team RB, $0)\n{HDR}{RUB}Input {P}/X2/batches/{b}.jsonl, output {P}/X2/labels/{b}.jsonl and {b}.md (counts) ending "
          "with `<!-- done -->`. Do not read other labels.\n"), RS, f"{P}/X2/labels/{b}.md") for b in B[i:i + 8]], 0.7)
if B: run_one("LQA", T("LQA", f"# LQA (team RB, $0)\n{HDR}{RUB}Second labeller on the QA sample, blind to {P}/X2/labels/. Output {P}/X2/labels/QA.jsonl "
    "and QA.md (agreement, kappa) ending with `<!-- done -->`.\n"), RS, f"{P}/X2/labels/QA.md", 0.5)
# S3: plant and generator on Modal
if guard("plant and generator"):
    par([job("X3P", "Run the X3 plant on Modal (team RBX3P) per the plan's dose rule, and measure the transfer ratio r for both twin types. "
             "Pick the twin type by the frozen rule. Write X3/PLANT.md.", RS, f"{P}/X3/PLANT.md", 4.0),
         job("X5G", "Generate the X5 responses on the Modal generator (team RBX5G), and build the 1,600 correct and wrong pairs. Write X5/PAIRS.md.",
             RS, f"{P}/X5/PAIRS.md", 3.0)], 4.0)
# S4: freeze, then red team
run_one("FRZ", T("FRZ", f"# FRZ (team RB, $0)\n{HDR}Write {P}/freeze/PROTOCOL.md (every primary, bar and stop rule from PLAN.md §5 verbatim, with the item "
    f"lists and their hashes) and {P}/freeze/analyze.py, and run it on fake data with known effects. Write {P}/freeze/FREEZE.md (hashes, the "
    "fake-data recovery) ending with `<!-- done -->`.\n"), RS, f"{P}/freeze/FREEZE.md", 2.0)
run_one("FRT", T("FRT", f"# FRT (team RB, $0)\n{HDR}Red team the freeze: leakage, bars changed from the plan, pilots touching test items, analysis bugs. "
    f"Fix them before any test read and log the fixes in {P}/freeze/FRT.md ending with `<!-- done -->`. Re-hash if anything changes.\n"), RTR, f"{P}/freeze/FRT.md", 0.7)
# S5: Modal session || proxy X4
def modal_session():
    if guard("Modal session"):
        run_one("RUNM", T("RUNM", f"# RUNM (team RB)\n{HDR}Run the Modal session: a 10% pilot of X1, X2, X3 and X5 (team RBPIL), check it, then the main reads "
            f"(teams RBX1, RBX2, RBX3, RBX5), checkpointed and resumable. Do not analyze test outcomes. Write {P}/RUNM.md (counts, failures, "
            "real cost) ending with `<!-- done -->`.\n"), RS, f"{P}/RUNM.md", 9.0)
def proxy_session():
    run_one("RUNP", T("RUNP", f"# RUNP (team RB)\n{HDR}Run X4 on the proxy: a 30-item pilot per judge (team RBX4P), check the gut gate and cost, then the main "
        f"reads (RBX4T, RBX4S, RBX4O), checkpointed. Stop any judge that would pass its cap. Write {P}/RUNP.md ending with `<!-- done -->`.\n"), RS, f"{P}/RUNP.md", 7.0)
ts = [threading.Thread(target=modal_session), threading.Thread(target=proxy_session)]
for t in ts: t.start(); time.sleep(5)
for t in ts: t.join()
# S6: analysis once, audit, summary
run_one("ANA", T("ANA", f"# ANA (team RB, $0)\n{HDR}Check the freeze hashes, then run {P}/freeze/analyze.py once. Write {P}/RESULTS.md (answer first; every primary "
    "against its bar with 95% intervals; the plan §9 reading for each; secondaries labelled; costs) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 1.5)
run_one("AUD", T("AUD", f"# AUD (team RB, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work/), check the freeze, blinding, "
    f"pilots and deviations, and grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 1.0)
run_one("SUM", T("SUM", f"# SUM (team RB, $0)\n{HDR}Write {P}/SUMMARY.md (at most 300 words, Isaac's style, intuitive: for memorization and for frontier judges, "
    f"what we found, and what the paper can now say), plus {P}/FOR_PAPER.md, both ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.5)
note("Contamination and frontier results", "overturn/robustrun/SUMMARY.md"); log("BRIEF46 DONE")
