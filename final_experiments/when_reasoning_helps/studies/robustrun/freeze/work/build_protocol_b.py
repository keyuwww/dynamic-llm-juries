"""FRZB: assemble freeze/PROTOCOL_B.md from work/PROTOCOL_B.src.md, PLAN.md section 5 lines (verbatim) and freeze/items_b.json."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
FZ = "overturn/robustrun/freeze"; L = open("overturn/robustplan/plan/PLAN.md").read().split("\n")
src = open(f"{FZ}/work/PROTOCOL_B.src.md").read()
shared = "\n".join(L[75:81]); x3 = "\n".join(L[115:149]).rstrip(); x5 = "\n".join(L[149:171]).rstrip()
assert shared.startswith("**Shared rules**") and x3.startswith("### X3.") and x5.startswith("### X5.") and "Path (a) shows up too" in x5
J = json.load(open(f"{FZ}/items_b.json"))
how = {"x5_test_pairs": "X5G's test pairs, 2 per problem per arm", "x5_test_problems": "X5G's test problems (`x5_id`)",
       "x5_cal_pairs": "X5G's cal pairs (13 problems), the fixed-cut-off row and part of the bag pool",
       "x5_pilot_pairs": "52 cal rows plus all pairs of the 28 test problems with the smallest sha256(`BRIEF46:FRZB:x5pilot\\|x5_id`)",
       "x5_noise_pairs": "all pairs of the 40 test problems with the smallest sha256(`BRIEF46:FRZB:x5noise\\|x5_id`)",
       "x1_items": "397 originals, 397 twins, 150 GSM8K, 100 SmallMath (`x1_uid` = `x1:<group>:<id>`)",
       "x1_pilot": "10% per group by sha256(`BRIEF46:FRZB:x1pilot\\|id`); originals and twins by the same problems",
       "x1_sm_negatives": "25 per level, smallest sha256(`BRIEF46:FRZB:x1sm\\|uid`)", "x1_gsm8k": "ProcessBench `gsm8k`, one per question cluster (uids)",
       "x3_plant_items": "X3T's 300 plant items (`item_key`), recorded only: X3 is stopped"}
rows = [f"| `{k}` | {v['n']:,} | {how[k]} | `{v['sha']}` |" for k, v in J.items() if isinstance(v, dict) and k in how]
out = src.replace("@@SHARED@@", shared).replace("@@X3@@", x3).replace("@@X5@@", x5).replace("@@LISTS@@", "\n".join(rows))
assert "@@" not in out
open(f"{FZ}/PROTOCOL_B.md", "w").write(out); print("wrote PROTOCOL_B.md", len(out))
