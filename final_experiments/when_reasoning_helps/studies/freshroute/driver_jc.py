#!/usr/bin/env python3
"""BRIEF45: JPLAN -> JCRIT -> JBUILD (mock) -> notify -> wait for TYPESAFE_API_KEY in .env -> JRUN -> JAUD -> JSUM."""
import os, re, time
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/freshroute"'))
RTR, EVR, RS, SYN = "overturn/v2/roles/redteam.md", "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"
P = "overturn/freshroute/JC"; ENV = os.path.expanduser("~/Downloads/llm-juries-research/.env")
HDR = f"Read overturn/freshroute/BRIEF45.md fully first. Never print or log keys. Keep bash calls under 5 minutes.\n"
run_one("JPLAN", T("JPLAN", f"# JPLAN (team FR, $0)\n{HDR}Do JPLAN. Write {P}/PROTOCOL.md ending with `<!-- done -->`.\n"), SYN, f"{P}/PROTOCOL.md", 0.6)
run_one("JCRIT", T("JCRIT", f"# JCRIT (team FR, $0)\n{HDR}Do JCRIT: edit {P}/PROTOCOL.md in place, log changes in {P}/JCRIT.md ending with `<!-- done -->`.\n"), RTR, f"{P}/JCRIT.md", 0.4)
run_one("JBUILD", T("JBUILD", f"# JBUILD (team FR, $0, mock only)\n{HDR}Do JBUILD. Test end to end with --mock. Write {P}/READY.md (how to run, mock check, "
    "cost estimate) ending with `<!-- done -->`.\n"), RS, f"{P}/READY.md", 1.0)
note("Jev classifier ready", "add TYPESAFE_API_KEY to .env to run it")
has_key = lambda: any(re.match(r"\s*(export\s+)?TYPESAFE_API_KEY\s*=\s*\S", l) for l in open(ENV))
while not has_key(): time.sleep(120)
log("key found, starting JRUN")
run_one("JRUN", T("JRUN", f"# JRUN (team FR, cap $5)\n{HDR}Do Phase 2: load .env, pilot 40, check it, full run, then run {P}/PROTOCOL.md exactly. Write {P}/RESULTS.md "
    "(answer first, tables with 95% intervals, Jev vs Claude kappa, dollars net of Jev cost) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 1.4)
run_one("JAUD", T("JAUD", f"# JAUD (team FR, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work/), check the freeze and the "
    f"tuning rules, grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 0.5)
run_one("JSUM", T("JSUM", f"# JSUM (team FR, $0)\n{HDR}Write {P}/SUMMARY.md (<= 250 words, Isaac's style) ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.3)
note("Jev classifier done", "overturn/freshroute/JC/SUMMARY.md"); log("BRIEF45 DONE")
