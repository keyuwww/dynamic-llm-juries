#!/usr/bin/env python3
"""BRIEF45 resume: poll the OpenRouter key every 5 minutes (free endpoint, key never printed). Once credit is back: resume.sh -> JRUN2 (finish, frozen
analysis) -> JAUD2 -> JSUM2 -> notify."""
import os, subprocess, time, requests
exec(open(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17/overturn/ragrank/driver.py")).read().split("SC, RT, CH, EVR, RS, SYN =")[0]
     .replace('V = "overturn/ragrank"', 'V = "overturn/freshroute"'))
EVR, RS, SYN = "novel/roles/evaluator.md", "overturn/roles/researcher.md", "novel/roles/synthesizer.md"; P = "overturn/freshroute/JC"
def remaining():
    k = next(l.split("=", 1)[1].strip() for l in open(os.path.expanduser("~/Downloads/llm-juries-research/.env")) if l.startswith("OPENROUTER_API_KEY="))
    try:
        d = requests.get("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {k}"}, timeout=30).json()["data"]
        c = requests.get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {k}"}, timeout=30).json()["data"]
        key_left = d["limit_remaining"] if d.get("limit") is not None else 1e9
        return min(key_left, c["total_credits"] - c["total_usage"])
    except Exception: return 0.0
log("jc_resume: waiting for OpenRouter credit")
while remaining() < 0.6: time.sleep(300)
log("jc_resume: credit found, running resume.sh")
for f in ("RESULTS", "AUDIT", "SUMMARY"):
    if os.path.exists(f"{P}/{f}.md"): os.replace(f"{P}/{f}.md", f"{P}/{f}_blocked.md")   # the blocked status reports; run_one skips done files
r = subprocess.run(["bash", f"{P}/run_work/resume.sh"], capture_output=True, text=True); log(f"resume.sh exit {r.returncode}")
HDR = ("Read overturn/freshroute/BRIEF45.md, JC/PROTOCOL.md (binds), JC/DEVIATIONS.md, JC/RESULTS.md and JC/run_work/ first. Never print keys. "
       "Keep bash calls under 5 minutes.\n")
run_one("JRUN2", T("JRUN2", f"# JRUN2 (team FR, OpenRouter cap $2)\n{HDR}The OpenRouter credit is back and resume.sh has run (exit {r.returncode}). Check that full.json "
    f"covers all 7,908 questions for both classifiers, finishing any gaps with the cached, ledgered client. Then run the frozen analysis exactly once "
    f"(`analyze.py --model typesafe/jev-1.13-20260917`). Rewrite {P}/RESULTS.md (answer first, tables with 95% intervals, Jev vs Claude kappa, "
    "dollars net of Jev cost, the bars) ending with `<!-- done -->`.\n"), RS, f"{P}/RESULTS.md", 2.0)
run_one("JAUD2", T("JAUD2", f"# JAUD2 (team FR, $0)\n{HDR}Recompute every number in {P}/RESULTS.md with your own code ({P}/audit_work2/), check the freeze and the "
    f"tuning rules, and grade A, B or C. Write {P}/AUDIT.md ending with `<!-- done -->`.\n"), EVR, f"{P}/AUDIT.md", 0.7)
run_one("JSUM2", T("JSUM2", f"# JSUM2 (team FR, $0)\n{HDR}Rewrite {P}/SUMMARY.md (at most 250 words, Isaac's style, intuitive) ending with `<!-- done -->`.\n"), SYN, f"{P}/SUMMARY.md", 0.4)
note("Jev classifier results", "overturn/freshroute/JC/SUMMARY.md"); log("BRIEF45 FINAL DONE")
