#!/usr/bin/env python3
"""BRIEF45 via OpenRouter (Isaac, Nov 30): wait for JBUILD -> stop the key-waiting driver_jc.py -> JRUN (OpenRouter jev-1.13, team JCRUN, $2) -> JAUD -> JSUM."""
import os, subprocess, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/freshroute"'))
EVR, RS, SYN = "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P = "overturn/freshroute/JC"
while not done(f"{P}/READY.md"): time.sleep(60)
for l in subprocess.run(["pgrep", "-f", "python driver_jc.py"], capture_output=True, text=True).stdout.split(): subprocess.call(["kill", l])
log("driver_jc.py stopped (key wait); running Jev through OpenRouter per Isaac")
HDR = ("Read overturn/freshroute/BRIEF45.md fully first, then JC/PROTOCOL.md (binds), JC/JCRIT.md and JC/READY.md. Never print or log keys. "
       "Keep bash calls under 5 minutes; detach long jobs with nohup and poll.\n")
OR = ("**Access change (Isaac, Nov 30, before any real Jev output):** there is no TypeSafe key. Run Jev through OpenRouter, the route Isaac's "
      "jev_audit notebook uses: add `--via openrouter` to JC/code/run_jev_classify.py, which builds `TypeSafeClient(api_key=<OPENROUTER_API_KEY read "
      "from ~/Downloads/llm-juries-research/.env at runtime>, base_url=\"https://openrouter.ai/api\", model=\"jev-1.13\")`. Keep the cache and resume. "
      "Before each call run `ledger.check(\"openrouter\", \"JCRUN\")` and after it `ledger.charge(\"openrouter\", \"JCRUN\", cost)` (usage cost if given, "
      "else input tokens × $0.05 per million); hard stop at the $2 cap. Record the served snapshot from the responses. Log this as a deviation "
      "(jev-1.13 on OpenRouter instead of jev-1.13.0 direct) in JC/DEVIATIONS.md. A 3-question test already worked (0.5 s, $0.0001).\n")
run_one("JRUN", T("JRUN", f"# JRUN (team FR, OpenRouter cap $2)\n{HDR}{OR}Then do Phase 2: pilot 40 and check it, the full run, then run {P}/PROTOCOL.md exactly. "
    f"Write {P}/RESULTS.md (answer first, tables with 95% intervals, Jev vs Claude kappa, dollars net of Jev cost) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 2.5)
run_one("JAUD", T("JAUD", f"# JAUD (team FR, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work/), check the freeze and the "
    f"tuning rules, grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 0.7)
run_one("JSUM", T("JSUM", f"# JSUM (team FR, $0)\n{HDR}Write {P}/SUMMARY.md (at most 250 words, Isaac's style, intuitive) ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.4)
note("Jev classifier done", "overturn/freshroute/JC/SUMMARY.md"); log("BRIEF45 DONE")
