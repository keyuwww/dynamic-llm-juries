"""FRZA fake-data replicates: run analyze_a.py --fake <scen>@<k> for k in a range and compare each primary with its planted truth.
From interp_oct17:  ../.venv/bin/python -W ignore overturn/robustrun/freeze/fake_reps_a.py effect 1 10
Appends one JSON line per replicate to freeze/out_fake_a/reps_frta.jsonl and prints a summary over every line for the scenario."""
import json, os, subprocess, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
FZ = "overturn/robustrun/freeze"; PY = "../.venv/bin/python"
scen, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
for k in range(a, b + 1):
    name = f"{scen}@{k}"
    subprocess.run([PY, "-W", "ignore", f"{FZ}/analyze_a.py", "--fake", name], check=True, capture_output=True)
    r = json.load(open(f"{FZ}/out_fake_a/{name}/results.json")); tt = json.load(open(f"{FZ}/fake_a/{name}/truth.json")); t = tt["expected_S"]
    pl = tt["planted_S"]; rf = r["x2"]["secondary"]["cutoff_refit_interval"]
    p = r["x2"]["primary"]; x = r["x4"]["primary"]
    est = dict(P1a=p["P1a"]["block"]["S"], P1b=p["P1b"]["block"]["S"], P1b_se_check_gain=p["P1b"]["block"]["gain_check"],
               X4=x["X4"]["pooled"]["S"], X4_terra=x["X4"]["per_vendor"]["terra"]["S"], X4_sonnet=x["X4"]["per_vendor"]["sonnet"]["S"],
               bridge_S_lp_minus_S_sp=x["bridge_terra"]["S_logprob_minus_S_stated"], opus_S_dose=x["opus_ceiling"]["S_dose"]["S"])
    line = dict(scen=scen, k=k, verdicts=dict(P1a=p["P1a"]["verdict"], P1b=p["P1b"]["verdict"], P1a_fixed=p["P1a"]["plan_fixed_cutoffs"]["verdict"], P1b_fixed=p["P1b"]["plan_fixed_cutoffs"]["verdict"], X4=x["X4"]["verdict"],
                                              bridge=x["bridge_terra"]["equivalent_within_4"], L6_dropped=r["x2"]["pilot"]["drop_oss20_L6"]),
                est={k_: v["pt"] for k_, v in est.items()}, truth={k_: t[k_] for k_ in est},
                covered={k_: bool(v["lo"] <= t[k_] <= v["hi"]) for k_, v in est.items()},
                planted=pl, est_fixed={k_: p[k_]["plan_fixed_cutoffs"]["block"]["S"]["pt"] for k_ in ("P1a", "P1b")}, refit={k_: rf[k_]["S"] for k_ in ("P1a", "P1b")},
                planted_covered_primary={k_: bool(est[k_]["lo"] <= pl[k_] <= est[k_]["hi"]) for k_ in ("P1a", "P1b")},
                planted_covered_refit={k_: bool(rf[k_]["S"]["lo"] <= pl[k_] <= rf[k_]["S"]["hi"]) for k_ in ("P1a", "P1b")})
    with open(f"{FZ}/out_fake_a/reps_frta.jsonl", "a") as f: f.write(json.dumps(line) + "\n")
    print(json.dumps(line), flush=True)
L = [json.loads(l) for l in open(f"{FZ}/out_fake_a/reps_frta.jsonl") if json.loads(l)["scen"] == scen]
L = list({l["k"]: l for l in L}.values())
print(f"\n{scen}: {len(L)} replicates")
for key in L[0]["est"]:
    e = np.array([l["est"][key] for l in L]); tr = np.array([l["truth"][key] for l in L]); c = np.mean([l["covered"][key] for l in L])
    print(f"  {key:24s} mean estimate {e.mean():+7.2f}  mean truth {tr.mean():+7.2f}  mean error {np.mean(e - tr):+6.2f}  sd {e.std(ddof=1):5.2f}  95% CI covers truth {c:.2f}")
for key in ("P1a", "P1b"):
    print(f"  {key} planted S {np.mean([l['planted'][key] for l in L]):+.2f}: primary 95% CI covers it {np.mean([l['planted_covered_primary'][key] for l in L]):.2f}, "
          f"cut-off refit CI covers it {np.mean([l['planted_covered_refit'][key] for l in L]):.2f}; sd of primary estimate {np.std([l['est'][key] for l in L], ddof=1):.2f}, "
          f"mean primary half-width {np.mean([(l['refit'][key]['hi'] - l['refit'][key]['lo']) / 2 for l in L]):.2f} (refit)")
for v in L[0]["verdicts"]:
    vals = [str(l["verdicts"][v]) for l in L]; print(f"  {v}: " + ", ".join(f"{x} {vals.count(x)}" for x in sorted(set(vals))))
