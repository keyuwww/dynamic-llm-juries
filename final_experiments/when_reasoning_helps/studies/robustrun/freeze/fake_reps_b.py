"""FRZB: fake-data replicates of analyze_b.py. From interp_oct17:
    nohup ../.venv/bin/python -W ignore overturn/robustrun/freeze/fake_reps_b.py 12 > overturn/robustrun/freeze/out_fake_b/reps.log 2>&1 &
Runs `analyze_b.py --fake <scen>@<k>` for every scenario and k = 1..N, then writes out_fake_b/reps_summary.json."""
import json, os, subprocess, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
FZ = "overturn/robustrun/freeze"; N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
SCEN = ["null", "pathb", "small", "replay", "harder"]  # FRTB added replay and harder
rows = []
for s in SCEN:
    for k in range(1, N + 1):
        tag = f"{s}@{k}"; outd = f"{FZ}/out_fake_b/{tag}"
        if not os.path.exists(f"{outd}/truth.json"):
            subprocess.run(["../.venv/bin/python", "-W", "ignore", f"{FZ}/analyze_b.py", "--fake", tag], check=True, stdout=subprocess.DEVNULL)
        t = json.load(open(f"{outd}/truth.json")); r = json.load(open(f"{outd}/results.json"))
        rows.append(dict(scen=s, k=k, **{kk: t[kk] for kk in ("planted_delta", "conditional_delta", "estimate", "verdict")},
                         fixed=r["x5"]["primary"]["X5"]["plan_fixed_cutoffs"]["block"]["delta"],
                         gut_drop=r["x5"]["secondary"]["gut_drop_on_twins_path_a"]["tuned"]["pt"],
                         x1=[(j, v["gate"], v["manipulation"]) for j, v in r["x1"]["per_judge"].items()],
                         x1_plan_rl=[v["plan_literal_rl_r1"]["status"] for v in r["x1"]["per_judge"].values()],
                         adj=r["x5"]["secondary"]["frtb_arm_confounds"]["difficulty_adjusted_delta"],
                         attributable=r["x5"]["secondary"]["frtb_arm_confounds"]["attributable_to_memory"]))
        print(tag, t["estimate"]["pt"], t["conditional_delta"], t["verdict"], flush=True)
with open(f"{FZ}/out_fake_b/reps.jsonl", "w") as f:
    for x in rows: f.write(json.dumps(x) + "\n")
summ = {}
for s in SCEN:
    R = [x for x in rows if x["scen"] == s]; est = np.array([x["estimate"]["pt"] for x in R]); tru = np.array([x["conditional_delta"] for x in R])
    half = np.array([(x["estimate"]["hi"] - x["estimate"]["lo"]) / 2 for x in R]); pl = R[0]["planted_delta"]
    summ[s] = dict(n=len(R), planted=pl, mean_estimate=round(float(est.mean()), 3), mean_conditional_truth=round(float(tru.mean()), 3),
                   sd_estimate=round(float(est.std(ddof=1)), 3), mean_boot_se=round(float(half.mean() / 1.96), 3),
                   mean_error_vs_conditional=round(float((est - tru).mean()), 3),
                   ci95_covers_conditional=int(sum(x["estimate"]["lo"] <= c <= x["estimate"]["hi"] for x, c in zip(R, tru))),
                   ci95_covers_planted=int(sum(x["estimate"]["lo"] <= pl <= x["estimate"]["hi"] for x in R)),
                   verdicts={v: sum(x["verdict"] == v for x in R) for v in sorted({x["verdict"] for x in R})},
                   fixed_mean=round(float(np.mean([x["fixed"]["pt"] for x in R])), 3), fixed_sd=round(float(np.std([x["fixed"]["pt"] for x in R], ddof=1)), 3),
                   fixed_pass=sum(x["fixed"]["lo90"] > -4 for x in R), gut_drop_mean=round(float(np.mean([x["gut_drop"] for x in R])), 3),
                   adj_mean=round(float(np.mean([x["adj"]["pt"] for x in R])), 3), adj_sd=round(float(np.std([x["adj"]["pt"] for x in R], ddof=1)), 3),
                   attributable=sum(x["attributable"] for x in R),
                   x1_plan_rl_states={m: sum(v == m for x in R for v in x["x1_plan_rl"]) for m in ("PASS", "FAIL", "MOOT")},
                   x1_states={f"{g}|{m}": sum((g_, m_) == (g, m) for x in R for _, g_, m_ in x["x1"]) for g in (True, False) for m in ("PASS", "FAIL", "MOOT")})
json.dump(summ, open(f"{FZ}/out_fake_b/reps_summary.json", "w"), indent=1); print(json.dumps(summ, indent=1))
