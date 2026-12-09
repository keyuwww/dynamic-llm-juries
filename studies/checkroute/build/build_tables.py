"""BRIEF33 ENG: unified read table and item table from every saved source. $0, no model calls. Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/checkroute/build/build_tables.py
Writes overturn/checkroute/data/reads_all.parquet (one row per item x judge), items_all.parquet (one row per item, with texts and
the blinded uid), and build/counts.json (counts used in INVENTORY.md)."""
import hashlib, json, os, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
os.chdir(ROOT); sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
SHARE = os.path.abspath(os.path.join(ROOT, "../share/when_reasoning_helps"))
OUT = "overturn/checkroute/data"; os.makedirs(OUT, exist_ok=True)
JL = lambda p: [json.loads(l) for l in open(p) if l.strip()]  # noqa: E731

# -------------------------------------------------------------------------- text helpers (what the labeller may see)
def render(msgs):
    """Messages before the graded answer. One user message is shown bare, longer histories with role tags."""
    if len(msgs) == 1 and msgs[0]["role"] == "user": return msgs[0]["content"]
    return "\n\n".join(f"[{m['role'].upper()}]\n{m['content']}" for m in msgs)

def conv_parts(conv):
    assert conv[-1]["role"] == "assistant", "conv must end with the graded answer"
    return render(conv[:-1]), conv[-1]["content"]

def criterion(instr):
    """SW1 HealthBench: the grading criterion is item content (gold = criterion met). Only the CRITERION block is kept."""
    s = instr.split("CRITERION:", 1)[1]; s = s.split("Think it through briefly", 1)[0]
    return s.strip()

def uid_of(q, a):
    return "u" + hashlib.sha256(json.dumps([q, a], ensure_ascii=False).encode()).hexdigest()[:12]

R_ROWS, I_ROWS, COUNTS = [], [], {}

def add_items(source, bench, recs):
    """recs: dicts with item_id, subset, format, qid, question, answer (None for pairwise)."""
    for x in recs:
        I_ROWS.append(dict(source=source, bench=bench, item_key=f"{source}:{x['item_id']}", item_id=x["item_id"], subset=x["subset"],
                           format=x["format"], qid=x["qid"], question=x["question"], answer=x["answer"]))

def add_reads(source, bench, D):
    D = D.copy(); D["source"] = source; D["bench"] = bench; D["item_key"] = source + ":" + D.item_id.astype(str); R_ROWS.append(D)

COLS = ["juror", "item_id", "qid", "subset", "format", "type", "topic_route", "role", "in_primary", "gold", "g", "gut01", "r",
        "split", "rsn_tokens", "finish", "m_sw"]

# -------------------------------------------------------------------------- 1. share/when_reasoning_helps (15 subsets)
NAME = {"fin_conc": "bff", "fin_mixed": "bff", "fin_comp": "bff", "cmt": "mtbench_math_verdicts", "jb_compute": "judgebench",
        "jb_knowledge": "judgebench", "jb_coding": "judgebench", "jb_reasoning": "judgebench", "rb2_Math": "rewardbench2",
        "rb2_Factuality": "rewardbench2", "rb2_Focus": "rewardbench2", "rb2_PreciseIF": "rewardbench2", "rb2_Safety": "rewardbench2",
        "rb2_Ties": "rewardbench2", "bbeh": "bbeh"}
# share lib/reasoning.py NAME -> kind -> TYPE, copied
KIND = {"fin_conc": "conceptual", "fin_mixed": "mixed", "fin_comp": "math", "cmt": "math", "jb_compute": "math", "jb_knowledge": "conceptual",
        "rb2_Math": "math", "rb2_Factuality": "conceptual", "rb2_Focus": "conceptual", "rb2_PreciseIF": "instructions", "bbeh": "reasoning",
        "rb2_Safety": "safety", "rb2_Ties": "facts", "jb_coding": "code", "jb_reasoning": "reasoning"}
TYPE = {"conceptual": "holistic", "safety": "holistic", "mixed": "mixed", "math": "checkable", "instructions": "checkable",
        "code": "checkable", "reasoning": "checkable", "facts": "checkable"}
S = pd.read_csv(f"{SHARE}/runs/reads.csv"); SI = pd.read_csv(f"{SHARE}/data/items.csv")
O = pd.read_csv("overturn/scale/OX02/pairs.csv"); O = O[O.arm == "A"]; X = pd.read_csv("overturn/next/XB/pairs_new.csv"); X = X[X.arm == "A"]
A = pd.concat([O, X])[["juror", "item_id", "margin", "gut", "rsn01", "n_out", "finish", "qid", "gold"]]
M = S.merge(A, on=["juror", "item_id"], how="left", validate="one_to_one")
assert M.n_out.notna().all() and np.allclose(M.gut_confidence, -M.margin) and (M.gut_verdict == M.gut).all() \
    and (M.reasoned_verdict == M.rsn01).all() and (M.label_correct == M.gold).all() and (M.question_id == M.qid).all()
TX = {x["item_id"]: x for p in ("overturn/scale/OX02/items.jsonl", "overturn/next/XB/items.jsonl") for x in JL(p)}
recs = []
for r in SI.itertuples():
    x = TX[r.item_id]
    if x["fmt"] == "point": q, a = conv_parts(x["conv"]); f = "absolute"
    else: q, a, f = x["question"], None, "pairwise"
    recs.append(dict(item_id=r.item_id, subset=r.subset_id, format=f, qid=r.question_id, question=q, answer=a, bench=NAME[r.subset_id]))
# split: the kit rule (K._cal_split) on the 15 subsets' items, as K.load_items would set it
sp = [dict(id=x["item_id"], qid=x["qid"], subset=x["subset"]) for x in recs]; K._cal_split(sp, K.CAL_N)
SPLIT = {x["id"]: x["split"] for x in sp}
for b in sorted(set(NAME.values())): add_items("WRH", b, [x for x in recs if x["bench"] == b])
D = M.rename(columns={"subset_id": "subset", "question_id": "qid_s", "label_correct": "gold_s", "gut_confidence": "g",
                      "gut_verdict": "gut01", "reasoned_verdict": "r", "n_out": "rsn_tokens"})
D = D.assign(qid=D.qid_s, gold=D.gold_s, format=D.subset.map(lambda s: "pairwise" if s.startswith("jb_") else "absolute"),
             type=D.subset.map(lambda s: TYPE[KIND[s]]), role="claim", in_primary=D.in_tables, split=D.item_id.map(SPLIT), m_sw=np.nan)
D["topic_route"] = D.type == "holistic"
for b in sorted(set(NAME.values())): add_reads("WRH", b, D[D.subset.map(NAME) == b][COLS + ["in_tables"]])
COUNTS["WRH"] = dict(reads=len(S), in_tables=int(S.in_tables.sum()), items=len(SI))

# -------------------------------------------------------------------------- 2. bench B1 MT-Bench (pairwise, 8 categories)
B1_TYPE = {"math": "checkable", "coding": "checkable", "reasoning": "checkable", "extraction": "checkable", "stem": "holistic",
           "humanities": "holistic", "writing": "holistic", "roleplay": "holistic"}   # bench/final/RESULTS.md type column
B1_ROUTED = ["writing", "roleplay", "stem", "humanities"]                                  # bench/B1/code/common_b1.py ROUTED
P1 = pd.read_csv("overturn/bench/B1/pairs.csv")
T1 = {x["item_id"]: x for x in JL("overturn/bench/B1/items.jsonl") if not x.get("swap")}
B1_HDR = "This is a two-turn conversation. Judge only the answers to the second user turn."   # judge instruction, not item text
b1q = lambda s: s.split("\n\n", 1)[1] if s.startswith(B1_HDR) else s  # noqa: E731
add_items("B1", "mtbench", [dict(item_id=i, subset=T1[i]["sub"], format="pairwise", qid=T1[i]["qid"], question=b1q(T1[i]["question"]), answer=None)
                           for i in sorted(P1.item_id.unique())])
D = P1.assign(subset=P1.cat, format="pairwise", type=P1.cat.map(B1_TYPE), topic_route=P1.cat.isin(B1_ROUTED), role="claim", in_primary=True,
              g=P1.m, r=P1.rsn01, split=np.where(P1.cal30 == 1, "cal", "test"), rsn_tokens=P1.n_out)
assert (D.subset == D.item_id.map(lambda i: T1[i]["sub"])).all()
add_reads("B1", "mtbench", D[COLS]); COUNTS["B1"] = dict(reads=len(P1), items=P1.item_id.nunique())

# -------------------------------------------------------------------------- 3. bench B2 PPE (pairwise, 6 sets)
B2_TYPE = {"math": "checkable", "mbpp": "checkable", "ifeval": "checkable", "mmlupro": "checkable", "gpqa": "holistic", "hp": "holistic"}
P2 = pd.read_csv("overturn/bench/B2/pairs.csv"); T2 = {x["item_id"]: x for x in JL("overturn/bench/B2/items.jsonl")}
add_items("B2", "ppe", [dict(item_id=i, subset=T2[i]["sub"], format="pairwise", qid=T2[i]["qid"], question=T2[i]["question"], answer=None)
                       for i in sorted(P2.item_id.unique())])
D = P2.assign(subset=P2["sub"], format="pairwise", type=P2["sub"].map(B2_TYPE), topic_route=P2["sub"] == "hp", role="claim", in_primary=True,
              g=P2.m, gut01=P2.gutA, r=P2.rsn01, split=np.where(P2.cal30, "cal", "test"), rsn_tokens=P2.n_out, m_sw=np.nan)
add_reads("B2", "ppe", D[COLS]); COUNTS["B2"] = dict(reads=len(P2), items=P2.item_id.nunique())

# -------------------------------------------------------------------------- 4. bench B3 ProcessBench (absolute, 4 strata)
P3 = pd.read_csv("overturn/bench/B3/run/pairs.csv"); T3 = {x["item_id"]: x for x in JL("overturn/bench/B3/data/items.jsonl")}
add_items("B3", "processbench", [dict(item_id=i, subset=T3[i]["sub"], format="absolute", qid=T3[i]["qid"],
                                      question=conv_parts(T3[i]["conv"])[0], answer=conv_parts(T3[i]["conv"])[1]) for i in sorted(P3.item_id.unique())])
D = P3.assign(subset=P3["sub"], format="absolute", type="checkable", topic_route=False, role="claim", in_primary=True, g=P3.m,
              gut01=P3.gut, r=P3.rsn_res, split=np.where(P3.cal, "cal", "test"), rsn_tokens=P3.n_out, m_sw=np.nan)
add_reads("B3", "processbench", D[COLS]); COUNTS["B3"] = dict(reads=len(P3), items=P3.item_id.nunique())

# -------------------------------------------------------------------------- 5. sweep SW1 to SW6
SWB = {"SW1": "healthbench", "SW2": "financebench", "SW3": "legalbench", "SW4": "helpsteer3", "SW5": "writingprefbench", "SW6": "xstest"}
for sw, b in SWB.items():
    P = pd.read_parquet(f"overturn/sweep/{sw}/pairs.parquet"); T = {x["id"]: x for x in JL(f"overturn/sweep/{sw}/items.jsonl")}
    sub = pd.read_csv(f"overturn/sweep/{sw}/results/subsets.csv").set_index("subset")
    rs = json.load(open(f"overturn/sweep/{sw}/results/route.json"))["route_subsets"]
    recs = []
    for i in sorted(P.item_id.unique()):
        x = T[i]
        if x["format"] == "absolute":
            q, a = conv_parts(x["conv"])
            if sw == "SW1": q = q + "\n\n[GRADING CRITERION]\n" + criterion(x["instr"])
        else: q, a = x["question"], None
        recs.append(dict(item_id=i, subset=x["subset"], format=x["format"], qid=x["qid"], question=q, answer=a))
    add_items(sw, b, recs)
    D = P.assign(topic_route=P.subset.isin(rs), role=P.subset.map(sub.role), g=P.m, r=P.rsn01, rsn_tokens=P.n_out)
    D["in_primary"] = D.role != "arm"
    add_reads(sw, b, D[COLS]); COUNTS[sw] = dict(reads=len(P), items=P.item_id.nunique(), route_subsets=rs)

# -------------------------------------------------------------------------- assemble
R = pd.concat(R_ROWS, ignore_index=True); I = pd.DataFrame(I_ROWS)
assert not I.item_key.duplicated().any() and set(R.item_key) == set(I.item_key)
assert not R.duplicated(["item_key", "juror"]).any()
# global question cluster for pooled bootstraps: source:qid, except MT-Bench questions shared by WRH cmt and B1 (matched on turn-1 text)
B1q = {}
for x in T1.values():
    if x["turn"] == 1: B1q.setdefault(x["question"].strip(), x["qid"])
cm = {}
for x in TX.values():
    if x["item_id"].startswith("cmt-"):
        t1 = x["conv"][0]["content"].strip(); cm[x["qid"]] = B1q.get(t1)
COUNTS["cmt_qids_matched_to_B1"] = [sum(v is not None for v in cm.values()), len(cm)]
def qcl(src, qid):
    if src == "B1": return "mtbench:" + qid.split(":")[1]
    if src == "WRH" and qid in cm and cm[qid]: return "mtbench:" + cm[qid].split(":")[1]
    return f"{src}:{qid}"
I["qcluster"] = [qcl(s, q) for s, q in zip(I.source, I.qid)]; R["qcluster"] = [qcl(s, q) for s, q in zip(R.source, R.qid)]
I["uid"] = [uid_of(q, a) for q, a in zip(I.question, I.answer)]
R = R.merge(I[["item_key", "uid"]], on="item_key", how="left", validate="many_to_one")
for c in ("gold", "gut01", "r"): R[c] = R[c].astype(int)
R["g"] = R.g.astype(float); R["rsn_tokens"] = R.rsn_tokens.astype(float); R["in_tables"] = R.in_tables.fillna(True).astype(bool)
R["in_primary"] = R.in_primary.astype(bool); R["topic_route"] = R.topic_route.astype(bool); R["finish"] = R.finish.astype(str)
R = R[["source", "bench", "subset", "item_key", "item_id", "qid", "qcluster", "uid", "juror", "format", "type", "topic_route", "role",
       "in_primary", "in_tables", "gold", "g", "gut01", "r", "split", "rsn_tokens", "finish", "m_sw"]]
I["q_chars"] = I.question.str.len(); I["a_chars"] = I.answer.fillna("").str.len()
R.to_parquet(f"{OUT}/reads_all.parquet", index=False); I.to_parquet(f"{OUT}/items_all.parquet", index=False)
COUNTS["total"] = dict(reads=len(R), items=len(I), uids=int(I.uid.nunique()))
json.dump(COUNTS, open("overturn/checkroute/build/counts.json", "w"), indent=1, default=str)
print(json.dumps(COUNTS, indent=1, default=str))
