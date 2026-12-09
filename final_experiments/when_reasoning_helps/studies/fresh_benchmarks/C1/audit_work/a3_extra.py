"""C1 audit, part 3 (agent C1A, $0): spend from raw rows and the ledger, RANDOM@s and dollars (secondaries), and the two hand-read
examples quoted in CONF.md. Run from ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/audit_work/a3_extra.py"""
import glob, json, os, re
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C1"; RAW = f"{W}/data/raw"; OUT = f"{W}/audit_work"
rd = lambda p: [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []  # noqa: E731
res = {}
# ---- spend: sum of paid over raw rows (pilot + main), against the ledger log for team GPC1
paid = {os.path.basename(p): round(sum((r.get("paid") or 0) for r in rd(p)), 4) for p in sorted(glob.glob(f"{RAW}/*.jsonl"))}
res["paid_by_file"] = paid; res["paid_total"] = round(sum(paid.values()), 4)
led = 0.0; n = 0
for l in open("ledger/log.jsonl"):
    try: r = json.loads(l)
    except Exception: continue
    if r.get("team") == "GPC1": led += float(r.get("cost", r.get("usd", 0)) or 0); n += 1
res["ledger_log_GPC1"] = dict(rows=n, total=round(led, 4))
# ---- RANDOM@s and dollars, on my frame from a2 (re-derived here from raw to stay self-contained)
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("a2", f"{OUT}/a2_metrics.py")
# a2 writes its json on import; re-running is cheap and deterministic
a2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(a2)
S = a2.S; s = a2.s
rng = np.random.default_rng(0); pr = np.zeros(len(S))
for _ in range(200):
    S2 = S.assign(rnd=rng.random(len(S))); _, sk, _ = a2.gate(S2, s, a2.fill_greedy, score="rnd"); pr += sk
pr /= 200; okr = pr * S.ok_tuned + (1 - pr) * S.ok_med_v; okc, skip, _ = a2.gate(S, s, a2.fill_greedy)
res["RANDOM"] = dict(acc=a2.bmean(okr, S.q), conf_minus_random=a2.bmean(okc - okr, S.q), low_minus_random=a2.bmean(S.ok_low_v - okr, S.q))
PRICE = {"oss20": (0.18e-6, 0.45e-6), "oss120": (0.33e-6, 0.84e-6)}
pin = np.array([PRICE[j][0] for j in S.judge]); pout = np.array([PRICE[j][1] for j in S.judge])
cm = S.med_nin * pin + S.med_tok * pout; cl = S.low_nin * pin + S.low_tok * pout; cg = S.gut_nin * pin + pout
pol = {"ALWAYS-LOW": cl, "CONF-CAL@s": cg + np.where(skip, 0, cm), "LADDER": np.where(S.klass == "HOL", cg, cl)}
res["dollars_saved_vs_med"] = {k: round(float(1 - v.sum() / cm.sum()), 4) for k, v in pol.items()}
# ---- hand-read examples
def tr(j, a, i):
    r = {x["item_id"]: x for x in rd(f"{RAW}/{j}__{a}.jsonl")}[i]; return dict(n_out=r["n_out"], finish=r["finish"], v=r["v"], final=r.get("final"), tail=r["text"][-300:])
T = pd.read_parquet(f"{W}/data/item_table.parquet").set_index("id")
res["handread"] = {i: dict(gold=int(T.loc[i, "gold"]), split=T.loc[i, "split"], low=tr("oss20", "low", i), med=tr("oss20", "med", i)) for i in ("vb|633", "vb|1614")}
json.dump(res, open(f"{OUT}/a3_extra.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "handread"}, indent=1))
for i, h in res["handread"].items(): print(i, h["gold"], h["split"], {a: (h[a]["n_out"], h[a]["finish"], h[a]["v"]) for a in ("low", "med")}, "\n LOW:", h["low"]["tail"][-250:], "\n MED:", h["med"]["tail"][-250:])
