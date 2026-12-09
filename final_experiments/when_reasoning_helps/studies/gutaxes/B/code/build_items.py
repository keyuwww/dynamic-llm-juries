"""Stage B items (PROTOCOL 3.2, 3.5). FinanceBench fb_closed + fb_evidence (SW2 items, prose expert `answer` from the cached HF
PatronusAI/financebench, joined on meta.financebench_id) and PPE math, gpqa, mmlupro (B2 items, `gold_answer` key).
Writes B/data/items.jsonl and B/data/build_log.json. $0, no model call.
Run: ../.venv/bin/python -W ignore overturn/gutaxes/B/code/build_items.py"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C          # noqa: E402  (chdir to interp_oct17)
import pandas as pd         # noqa: E402
import pyarrow as pa        # noqa: E402
sys.path.insert(0, "overturn/checkroute/analysis")

JL = lambda p: [json.loads(l) for l in open(p) if l.strip()]  # noqa: E731
log = {}

# ---------------------------------------------------------------- reads_all join (qcluster, uid, split)
RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
RA = RA[RA.in_primary & ((RA.source == "SW2") & RA.subset.isin(["fb_closed", "fb_evidence"]) |
                         (RA.source == "B2") & RA.subset.isin(["math", "gpqa", "mmlupro"]))]
U = RA.drop_duplicates(["source", "item_id"]).set_index(["source", "item_id"])[["qcluster", "uid", "split", "gold", "subset"]]

# ---------------------------------------------------------------- BRIEF33 checkability labels (unchanged), by uid
import frozen as F         # noqa: E402  (chdir to ROOT as well)
L = F.read_labels().set_index("uid").label.to_dict()

# ---------------------------------------------------------------- FinanceBench
f = glob.glob(os.path.expanduser("~/.cache/huggingface/datasets/PatronusAI___financebench/default/0.0.0/*/financebench-train.arrow"))
assert len(f) == 1, f
try: HF = pa.ipc.open_stream(open(f[0], "rb")).read_all().to_pandas()
except Exception: HF = pa.ipc.open_file(f[0]).read_all().to_pandas()
REF = dict(zip(HF.financebench_id, HF.answer))
items = []
for x in JL("overturn/sweep/SW2/items.jsonl"):
    if x["subset"] not in ("fb_closed", "fb_evidence"): continue
    fid = x["meta"]["financebench_id"]
    assert fid in REF, f"FinanceBench reference missing for {x['id']}: B stops (PROTOCOL 3.2)"
    u = U.loc[("SW2", x["id"])]
    assert u.split == x["split"] and int(u.gold) == int(x["label"])
    x.update(bench="financebench", role="informative", ref=str(REF[fid]).strip(), ref_type="prose", qcluster=u.qcluster, uid=u.uid)
    items.append(x)
log["fb_items"] = len(items); log["fb_ref_join"] = 1.0
log["fb_ref_empty"] = sum(1 for x in items if not x["ref"])

# ---------------------------------------------------------------- PPE (B2 schema -> kit schema; PAIR_IF as B2 used it)
B2_TYPE = {"math": "checkable", "mmlupro": "checkable", "gpqa": "holistic"}   # build_tables.py B2_TYPE (kit needs one type per subset)
n0 = len(items)
for t in JL("overturn/bench/B2/items.jsonl"):
    if t["sub"] not in B2_TYPE: continue
    a, b = (t["good"], t["bad"]) if t["gold"] == 1 else (t["bad"], t["good"])
    assert t["response"] == C.K.pair_text(a, b), t["item_id"]
    u = U.loc[("B2", t["item_id"])]
    assert (u.split == "cal") == bool(t["cal30"]) and int(u.gold) == int(t["gold"])
    items.append(dict(id=t["item_id"], qid=t["qid"], subset=t["sub"], format="pairwise", label=int(t["gold"]), type=B2_TYPE[t["sub"]],
                      split=u.split, question=t["question"], response_a=a, response_b=b, instr="PAIR_IF", noise=0,
                      meta=dict(ppe_qid=t["ppe_qid"], examinee=t["examinee"], mean_score=t["mean_score"], category=t["category"]),
                      bench="ppe", role="positive_control", ref=str(t["gold_answer"]).strip(), ref_type="key",
                      qcluster=u.qcluster, uid=u.uid))
log["ppe_items"] = len(items) - n0

# ---------------------------------------------------------------- labels, split, flags
for x in items:
    x["chk"] = L.get(x["uid"])
    if x["split"] == "cal": x["bsplit"] = "cal"
    else: x["bsplit"] = "dev" if C.h(f"BRIEF34:B:{x['qcluster']}") % 3 == 0 else "conf"
    x["dup"] = bool(x["bsplit"] == "conf" and C.h(f"BRIEF34:DUP:{x['id']}") % 10 == 0)
    x["dup5"] = bool(x["dup"] and C.h(f"BRIEF34:DUP:{x['id']}") % 20 == 0)          # B-lite: 5%, a subset of the 10% set
    x["pl_third"] = bool(x["bsplit"] == "conf" and C.h(f"BRIEF34:PL:{x['qcluster']}") % 3 == 0)
log["unlabelled"] = sum(x["chk"] is None for x in items)
cal_q = {x["qcluster"] for x in items if x["bsplit"] == "cal"}
log["cal_test_cluster_overlap"] = len(cal_q & {x["qcluster"] for x in items if x["bsplit"] != "cal"})
log["dev_conf_cluster_overlap"] = len({x["qcluster"] for x in items if x["bsplit"] == "dev"} & {x["qcluster"] for x in items if x["bsplit"] == "conf"})

# placebo: within subset, sort by (reference length, sha256("BRIEF34:DER:<item_id>")); take the next item's reference (cyclic)
# whose qcluster differs. Rows where the placebo string equals the true reference are dropped (pl_same) and counted.
for s in sorted({x["subset"] for x in items}):
    xs = sorted([x for x in items if x["subset"] == s], key=lambda x: (len(x["ref"]), C.h(f"BRIEF34:DER:{x['id']}")))
    n = len(xs)
    for i, x in enumerate(xs):
        for k in range(1, n):
            y = xs[(i + k) % n]
            if y["qcluster"] != x["qcluster"]: x["pl_ref"], x["pl_src"] = y["ref"], y["id"]; break
        else: raise AssertionError(f"no placebo donor for {x['id']}")
        x["pl_same"] = bool(x["pl_ref"] == x["ref"])
log["pl_same"] = {s: sum(x["pl_same"] for x in items if x["subset"] == s) for s in sorted({x["subset"] for x in items})}
cnt = lambda key: pd.Series([x[key] for x in items]).value_counts().to_dict()  # noqa: E731
log["bsplit"] = cnt("bsplit")
log["bsplit_by_bench"] = pd.DataFrame(items).groupby(["bench", "bsplit"]).size().to_dict()
log["bsplit_clusters"] = pd.DataFrame(items).groupby("bsplit").qcluster.nunique().to_dict()
log["dup"] = sum(x["dup"] for x in items); log["dup5"] = sum(x["dup5"] for x in items)
log["dup_clusters"] = len({x["qcluster"] for x in items if x["dup"]})
log["pl_third_items"] = sum(x["pl_third"] for x in items)
log["chk"] = pd.DataFrame(items).groupby(["bench", "bsplit"]).chk.value_counts().to_dict()
tk = lambda d: {("|".join(map(str, k)) if isinstance(k, tuple) else k): (tk(v) if isinstance(v, dict) else v) for k, v in d.items()}  # noqa: E731
log = tk(log)
C.K.load_items([dict(x) for x in items])          # kit schema check
os.makedirs(f"{C.B}/data", exist_ok=True)
with open(C.ITEMS, "w") as fh:
    for x in items: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
json.dump(log, open(f"{C.B}/data/build_log.json", "w"), indent=1, default=str)
print(json.dumps(log, indent=1, default=str))
