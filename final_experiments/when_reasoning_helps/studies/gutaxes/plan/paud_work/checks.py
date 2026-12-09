# PAUD $0: facts behind AUDIT.md points 1 to 6. Reads saved files only.
import json, hashlib, collections, numpy as np, pandas as pd, os
os.chdir(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
F = I[I.bench == "financebench"].assign(comp=lambda d: d.item_id.str.split("-").str[-1])
print("1 FinanceBench rows per completion:", F.groupby("comp").size().value_counts().to_dict(), "| subsets", F.subset.value_counts().to_dict())
P = pd.read_parquet("overturn/sweep/SW2/pairs.parquet"); P = P[P.subset.isin(["fb_closed", "fb_evidence"])]
N = P[P.noise == 1]; fl = (N.rsn01 != N.rsn2_01).mean()
print(f"2 SW2 noise rows {len(N)}, r vs r2 flip {fl:.3f}; per-arm SD on 288 reads {100*np.sqrt(fl/288):.2f} pts; F_A SD about {100*np.sqrt(2*fl/288):.2f}")
fb = P.groupby("juror")[["gut_cost", "rsn_cost"]].mean().sum()
B = pd.read_csv("overturn/bench/B2/pairs.csv"); B = B[B["sub"].isin(["math", "gpqa", "mmlupro"])]
pp = B.groupby("juror").cost.mean().sum()
# Stage B reads per item: 3 gut cells (G0 G1 Gpl), 2 reasoned (R0 R1), Rpl on dev + a third of conf (~0.55), dups 10% of conf x 4 cells
fb_led = 1000 * (3.2 * fb.gut_cost + 2.65 * fb.rsn_cost); pp_led = 450 * (2.65 * pp) * 1.15
print(f"3 ledger estimate (Tinker prices): FinanceBench ${fb_led:.1f}, PPE ${pp_led:.1f}, total ${fb_led+pp_led:.1f} vs GXB cap $14.0")
U = pd.read_parquet("overturn/checkroute/data/units.parquet")
print("4 units.parquet has q_chars/a_chars:", {"q_chars", "a_chars"} <= set(U.columns), "| pairwise a_chars max", int(I[I.format == "pairwise"].a_chars.max()))
s = [json.loads(l) for l in open("overturn/sweep/SW3/items.jsonl")]
print("5 LegalBench n_pd_pairs:", collections.Counter((y["subset"], y["meta"].get("n_pd_pairs")) for y in s if y["split"] == "test"))
m = json.load(open("ledger/modal_meter.json")); print("6 meter live", round(m["live"], 3), "billing", m["billing"], "spend", m["spend"])
