#!/usr/bin/env python
"""Last job of the BFF chain (dependency afterany on every other job, so it always runs).
If RESULTS.md was written by this chain (gate.py on a stop, or score_bff.py on success), leave it. Otherwise the chain broke:
write the reason (job states from sacct and the tail of the first failed job's log) to RESULTS.md.

  python finalize.py --results RESULTS.md --ids runs/full/chain_jobs.tsv
ids file: first line "# start <unix time>", then lines "<jobid>\t<name>".
"""
import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from progress_log import log  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--results", required=True)
ap.add_argument("--ids", required=True)
a = ap.parse_args()
lines = open(a.ids).read().splitlines()
start = float(lines[0].split()[-1])
jobs = [l.split("\t") for l in lines[1:] if l.strip()]
if os.path.exists(a.results) and os.path.getmtime(a.results) > start:
    head = open(a.results).readline()
    if "results" in head or "STOPPED" in head:
        print("RESULTS.md already written by the chain:", head.strip())
        raise SystemExit(0)
rows, first_bad = [], None
for jid, name in jobs:
    out = subprocess.run(["sacct", "-j", jid, "-X", "-n", "-P", "-o", "State,ExitCode,Elapsed"], capture_output=True, text=True).stdout.strip()
    state = out.splitlines()[0] if out else "unknown"
    rows.append(f"| {jid} | {name} | {state.replace('|', ' | ')} |")
    if first_bad is None and not state.startswith("COMPLETED") and not state.startswith("CANCELLED"):
        first_bad = (jid, name, state)
if first_bad is None:
    first_bad = next(((j, n, "") for (j, n), r in zip(jobs, rows) if "CANCELLED" in r), None)
tail = ""
if first_bad:
    logpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", f"slurm-{first_bad[1]}-{first_bad[0]}.out")
    if os.path.exists(logpath):
        tail = "".join(open(logpath, errors="replace").readlines()[-40:])
stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
txt = (f"# BFF-Bench confirmation test: STOPPED (job error)\n\n{stamp}, `finalize.py`: the chain did not finish and no step wrote results.\n\n"
       + (f"First job that did not complete: **{first_bad[0]} ({first_bad[1]})**, state `{first_bad[2]}`.\n\n" if first_bad else "")
       + "| job | name | state | exit code | elapsed |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
       + (f"\nLast 40 lines of its log:\n\n```\n{tail}```\n" if tail else ""))
open(a.results, "w").write(txt)
log("chain STOPPED by a job error" + (f": first failed job {first_bad[0]} ({first_bad[1]}), {first_bad[2]}" if first_bad else "") + ". See bff/RESULTS.md.")
print(txt)
