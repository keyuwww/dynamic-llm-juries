#!/usr/bin/env python3
"""BRIEF34: difficulty axis ($0, saved reads) and expert-reference ablation (Modal) for the Gut Check.
  0  plan: 4 planners + literature (parallel) -> red team -> PI protocol -> audit (one revision)
  A  difficulty: blind Claude difficulty labels (parallel batches) -> frozen analysis (dev half, then held-out half) -> skeptic
  B  reference ablation: pilot -> gate -> dev run -> skeptic -> confirmation -> (runs in parallel with A)
  S  audit of A and B -> synthesis with pooled and by-benchmark figures"""
import json, os, threading, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/gutaxes"'))
SC, RT, EVR, RS, SYN = "novel/roles/scout.md", "overturn/v2/roles/redteam.md", "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P, BUDGET = "overturn/gutaxes", 40.0
for d in ("plan", "A", "B", "labels", "figs"): os.makedirs(f"{P}/{d}", exist_ok=True)
if not os.path.exists(f"{P}/budget.json"):
    json.dump({"baseline": json.load(open("ledger/modal_meter.json"))["spend"], "budget": BUDGET, "set": time.ctime()}, open(f"{P}/budget.json", "w"))
HDR = (f"Read {P}/BRIEF34.md fully first, then {P}/PROTOCOL.md if it exists (it binds), overturn/checkroute/RESULTS.md and PROTOCOL.md. "
       "Keep bash calls under 5 minutes; detach long jobs with nohup and a run.lock. Check real spend before each paid batch.\n")
SEARCH = "Search with tools/search.py --arxiv \"short query\" and tools/search.py \"query\", open papers with tools/fetch.py, log queries.\n"

# ------------------------------------------------------------ 0: plan as a team
PL = {"PDIF": "question 1, difficulty: which difficulty measures exist per benchmark in the saved reads (cross-examinee accuracy, benchmark levels, "
              "human tags), the blind Claude difficulty rubric, the crossed design with checkability, and what result would make difficulty the better split",
      "PREF": "question 2, the expert-reference ablation: which benchmarks have expert or reference answers, which saved reference reads exist "
              "(fleet_oct15 jev_p_ref, overturn/gutnext), the exact prompts (match Kensho's BFF setup), the 2 x 2 design, sizes and the flip hypothesis",
      "PSTA": "design and statistics for both: hypotheses and directions, primary metrics and bars, dev and held-out splits (by benchmark for A, by item "
              "for B), power from BRIEF33 effect sizes, noise floors, placebos, multiplicity",
      "PINV": "data inventory and costs: count saved reads per benchmark x judge x condition, what new reads B needs, and real Modal dollars with cold starts"}
par([(k, T(k, f"# {k}: planner (team GX, $0)\n{HDR}Plan {v}. Do not read other planners' files. $0 work only. Write {P}/plan/{k}.md (<= 900 words), "
      "ending with `<!-- done -->`.\n"), SYN, f"{P}/plan/{k}.md") for k, v in PL.items()]
    + [("PLIT", T("PLIT", f"# PLIT: literature (team GX, $0)\n{HDR}{SEARCH}Prior work on: question difficulty and LLM judge accuracy (including 'judges agree "
        "with experts only on questions they can answer'), when reasoning helps judges, reference-guided judging (MT-Bench reference-guided grading and "
        "later work), whether references make chain of thought unnecessary for judges. At least 15 searches, open the 5 closest. Write "
        f"{P}/plan/PLIT.md with per-question NOVELTY: OPEN, PARTIAL or CLOSED and the exact gap. End with `<!-- done -->`.\n"), SC, f"{P}/plan/PLIT.md")], 1.0)
run_one("PRED", T("PRED", f"# PRED: red team (team GX, $0)\n{HDR}Attack every plan in {P}/plan/: confounds (difficulty correlates with checkability and "
    "benchmark; reference leaks the label; ceiling effects with references), circularity (difficulty from gold used to route), lane overlaps, "
    f"power, budget. Write {P}/plan/PRED.md (<= 800 words) ending with `<!-- done -->`.\n"), RT, f"{P}/plan/PRED.md", 0.6)
PROT = ("PROTOCOL.md: frozen hypotheses for A (difficulty) and B (reference), primary metrics and bars, splits, label rubrics (difficulty, reusing "
        "BRIEF33's checkability labels), exact data paths, analysis script paths under overturn/gutaxes/{A,B}/code/, sizes and power, placebos and "
        "noise floors, real-dollar cost per stage (total under $40), and what we report either way. Also write plan/PLAIN.md (<= 180 words, Isaac's style)")
run_one("PPI", T("PPI", f"# PPI: PI writes the protocol (team GX, $0)\n{HDR}Read every file in {P}/plan/. Write {P}/{PROT}. End both with `<!-- done -->`.\n"),
        SYN, f"{P}/PROTOCOL.md", 0.8)
AUD = (f"# {{n}}: protocol audit (team GX, $0)\n{HDR}Audit {P}/PROTOCOL.md: falsifiable hypotheses, non-circular difficulty, splits fixed before reads, "
       f"power checked numerically, budget realistic, lanes respected. Write {P}/plan/{{f}} starting with `VERDICT: APPROVE` or `VERDICT: REVISE`, "
       "then numbered points. End with `<!-- done -->`.\n")
run_one("PAUD", T("PAUD", AUD.format(n="PAUD", f="AUDIT.md")), EVR, f"{P}/plan/AUDIT.md", 0.5)
if tag(f"{P}/plan/AUDIT.md") == "REVISE" and not done(f"{P}/PROTOCOL.md"):   # never redo a finished revision
    os.rename(f"{P}/PROTOCOL.md", f"{P}/plan/PROTOCOL_v1.md")
    run_one("PPI2", T("PPI2", f"# PPI2: revise the protocol (team GX, $0)\n{HDR}Read {P}/plan/PROTOCOL_v1.md and {P}/plan/AUDIT.md. Write the revised {P}/{PROT}, "
        "with a 'Changes from v1' section. End both with `<!-- done -->`.\n"), SYN, f"{P}/PROTOCOL.md", 0.6)
note("BRIEF34 protocol ready", "overturn/gutaxes/plan/PLAIN.md"); log("protocol frozen")

# ------------------------------------------------------------ A and B in parallel
def stage_a():
    run_one("AENG", T("AENG", f"# AENG: difficulty labelling batches (team GX, $0)\n{HDR}Per PROTOCOL.md, build blinded difficulty batches from "
        f"overturn/checkroute/data/items_all.parquet (no gold, verdicts or benchmark names) at {P}/A/batches/D001.jsonl etc. (about 120 items each), "
        f"a 10% QA sample, and {P}/A/MANIFEST.json as {{\"batches\": [...]}}. Compute the label-based difficulty measures for analysis. Write {P}/A/ENG.md "
        "ending with `<!-- done -->`.\n"), RS, f"{P}/A/ENG.md", 1.0)
    B = json.load(open(f"{P}/A/MANIFEST.json"))["batches"]
    for i in range(0, len(B), 8):
        par([(f"DL{b}", T(f"DL{b}", f"# DL{b}: rate difficulty (team GX, $0)\n{HDR}Rate each item in {P}/A/batches/{b}.jsonl with the difficulty rubric in "
              f"PROTOCOL.md, from the text only. Write {P}/labels/{b}.jsonl (one line per uid: uid, difficulty, why <= 12 words) and {P}/labels/{b}.md with "
              "counts, ending with `<!-- done -->`.\n"), RS, f"{P}/labels/{b}.md") for b in B[i:i + 8]], 0.7)
    run_one("ADIS", T("ADIS", f"# ADIS: difficulty analysis, dev then held-out (team GX, $0)\n{HDR}Run the frozen stage A analysis: discovery on the dev "
        "benchmarks, then confirmation on the held-out benchmarks without changing anything; QA agreement for the difficulty labels. Write "
        f"{P}/A/RESULTS.md starting with `VERDICT: CONFIRMED`, `NOT_CONFIRMED` or `UNRESOLVED` per hypothesis, with tables, 95% intervals, 2 examples per "
        f"difficulty level, and figures {P}/figs/A_pooled.png and {P}/figs/A_by_benchmark.png. End with `<!-- done -->`.\n"), RS, f"{P}/A/RESULTS.md", 2.0)
    run_one("ASKP", T("ASKP", f"# ASKP: skeptic for stage A (team GX, $0)\n{HDR}Try to explain {P}/A/RESULTS.md away (difficulty as a proxy for benchmark or "
        f"checkability, label noise, ceiling effects) with free re-analyses. Write {P}/A/SKEPTIC.md starting with `VERDICT: SURVIVES` or `VERDICT: EXPLAINED`, "
        "ending with `<!-- done -->`.\n"), RT, f"{P}/A/SKEPTIC.md", 0.6)

def stage_b():
    if not guard("B pilot"): return
    run_one("BPIL", T("BPIL", f"# BPIL: reference ablation pilot (team GXB, <= $6 real; Isaac raised the stage B budget on Nov 25)\n{HDR}Isaac approved on Nov 25: the GXB ledger cap is now $35 (G0 met), the pilot cap is $6 real, and every new read uses max_tokens 8,192 so long traces finish (log both in DEVIATIONS.md; the 97% parse bar is unchanged). Read B/PILOT_v1_capstop.md first. Build the stage B harness per PROTOCOL.md (reuse saved "
        "reference reads where they exist), unit-test it, dry-run the price, and run the frozen pilot. Check parse rates, that the reference is "
        f"shown as specified, gold leakage, and real dollars. Write {P}/B/PILOT.md ending with `DECISION: PROCEED` or `DECISION: KILL` and `<!-- done -->`.\n"),
        RS, f"{P}/B/PILOT.md", 2.0)
    if tag(f"{P}/B/PILOT.md", "DECISION") != "PROCEED": log("B stopped at pilot"); return
    for nm, txt, role, hrs in (("BDIS", "Run the frozen stage B DISCOVERY (dev items), then the frozen analysis. Write {P}/B/DISC.md starting with "
                                "`VERDICT: PASS` or `VERDICT: FAIL` per hypothesis, with the 2 x 2 x checkability table, 95% intervals per family, noise floors, "
                                "2 real examples, real dollars.", RS, 2.5),
                               ("BSKP", "Try to explain {P}/B/DISC.md away (reference leaks the label, ceiling, parse artefacts, family). Write {P}/B/SKEPTIC.md "
                                "starting with `VERDICT: SURVIVES` or `VERDICT: EXPLAINED`.", RT, 0.6),
                               ("BCON", "Run the frozen stage B CONFIRMATION on held-out items for the hypotheses that passed and survived. Write {P}/B/CONF.md "
                                "starting with `VERDICT: CONFIRMED`, `NOT_CONFIRMED` or `UNRESOLVED` per hypothesis, with figures {P}/figs/B_pooled.png and "
                                "{P}/figs/B_by_benchmark.png.", RS, 2.5)):
        if not guard(nm): return
        out = {"BDIS": "DISC.md", "BSKP": "SKEPTIC.md", "BCON": "CONF.md"}[nm]
        run_one(nm, T(nm, f"# {nm} (team GXB)\n{HDR}{txt.format(P=P)} End with `<!-- done -->`.\n"), role, f"{P}/B/{out}", hrs)

ta, tb = threading.Thread(target=stage_a), threading.Thread(target=stage_b); ta.start(); time.sleep(10); tb.start(); ta.join(); tb.join()

# ------------------------------------------------------------ S: audit and synthesis
run_one("SAUD", T("SAUD", f"# SAUD: independent audit (team GX, $0)\n{HDR}Recompute every deciding number in {P}/A/RESULTS.md and {P}/B/DISC.md and CONF.md "
    f"from raw data with your own code ({P}/audit_work/), check freezes and blinding, grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"),
    EVR, f"{P}/AUDIT.md", 0.8)
run_one("SSYN", T("SSYN", f"# SSYN: synthesis (team GX, $0)\n{HDR}Read everything in {P}/. Write {P}/RESULTS.md (<= 700 words, Isaac's style): the answer to "
    "each question first (is difficulty a better split; does a reference flip the gut vs reasoning pattern), the key tables with 95% intervals, what "
    "it means for the Gut Check and for Kensho, caveats, and novelty from plan/PLIT.md. Point to the figures. End with `<!-- done -->`.\n"),
    SYN, f"{P}/RESULTS.md", 0.6)
note("BRIEF34 done", "overturn/gutaxes/RESULTS.md"); log("BRIEF34 DONE")
