#!/usr/bin/env python3
"""BRIEF45 via Shopify (Isaac, Nov 30): JRUN3 (add --via shopify, pilot, full, frozen analysis) -> JAUD3 -> JSUM3 -> notify."""
import os, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/freshroute"'))
EVR, RS, SYN = "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"; P = "overturn/freshroute/JC"
for f in ("RESULTS", "AUDIT", "SUMMARY"):
    if os.path.exists(f"{P}/{f}.md"): os.replace(f"{P}/{f}.md", f"{P}/{f}_blocked.md")
log("jc_shopify: running Jev through the Shopify gateway")
HDR = ("Read overturn/freshroute/BRIEF45.md, JC/PROTOCOL.md (binds), JC/DEVIATIONS.md, JC/RESULTS_blocked.md and JC/run_work/ first. Never print keys. "
       "Keep bash calls under 5 minutes; detach long jobs with nohup and poll.\n")
ACC = ("**Access (Isaac, Nov 30):** Jev is served by the Shopify gateway. Add `--via shopify` to JC/code/run_jev_classify.py: "
       "`TypeSafeClient(api_key=<OPENAI_API_KEY read from ~/Downloads/llm-juries-research/.env at call time, since the key rotates>, "
       "base_url=\"https://proxy.shopify.ai/vendors/typesafe\", model=\"jev-latest\")`. A 3-question test worked (0.3 s, served jev-1.14.0). Record the "
       "served snapshot. Use a new cache namespace, so that jev-1.14.0 answers never mix with the 3,778 partial jev-1.13 answers. Use those only as a "
       "separate version-agreement check on the overlapping questions. Before each call run `ledger.check(\"proxy\", \"JCRUN\")`, and after it "
       "`ledger.charge(\"proxy\", \"JCRUN\", cost)` (usage cost if given, else input tokens times $0.05 per million). Hard stop at $2. Log the deviation "
       "(jev-1.14.0 via Shopify instead of jev-1.13.0 direct, decided before any 1.14 output) in JC/DEVIATIONS.md. The proxy key expires Nov 30 at 18:00 EST, so finish before then.\n")
run_one("JRUN3", T("JRUN3", f"# JRUN3 (team FR, proxy cap $2)\n{HDR}{ACC}Then: pilot 40 and check it; the full run of all 7,908 questions for both classifiers, plus the "
    f"retest and paraphrase sets that resume.sh names; then the frozen analysis exactly once. Write {P}/RESULTS.md (answer first, tables with 95% intervals, "
    "Jev vs Claude kappa, dollars net of Jev cost, the bars, and the version check) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 2.0)
run_one("JAUD3", T("JAUD3", f"# JAUD3 (team FR, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work3/), check the freeze and the "
    f"tuning rules, and grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 0.7)
run_one("JSUM3", T("JSUM3", f"# JSUM3 (team FR, $0)\n{HDR}Rewrite {P}/SUMMARY.md (at most 250 words, Isaac's style, intuitive) ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.4)
note("Jev classifier results", "overturn/freshroute/JC/SUMMARY.md"); log("BRIEF45 FINAL DONE")
