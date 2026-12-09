"""C1 audit, part 1 (agent C1A, $0): rebuild gold, class, pair order, clusters and the selection from the HF files with my own loader;
check the freeze hashes; check disjointness with stricter tests than the build (normalised text, containment).
Run from ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/audit_work/a1_items.py"""
import ast, glob, hashlib, json, os, re, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C1"; OUT = f"{W}/audit_work"; HF = os.path.expanduser("~/.cache/huggingface/hub/")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
norm = lambda s: re.sub(r"\s+", " ", str(s).strip().lower())  # noqa: E731
res = {}

# ---- freeze: recompute every hash in FREEZE.json, and file mtimes against the first paid call (spend.log 01:31:22)
FZ = json.load(open(f"{W}/FREEZE.json")); fz = {}
for p, hv in FZ["sha256"].items():
    path = {"kit.py": "overturn/sweep/kit/kit.py", "frozen.py": "overturn/checkroute/analysis/frozen.py"}.get(p, f"{W}/{p}")
    if p == "all_prompts": continue
    fz[p] = hashlib.sha256(open(path, "rb").read()).hexdigest() == hv
# all_prompts: rebuild with the kit prompt builder (the frozen builder itself) and the frozen items
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
its = [json.loads(l) for l in open(f"{W}/data/items.jsonl")]; pr = []
for j in ("oss20", "oss120"):
    for x in its:
        g = K.prompt(j, x, "gut"); m = K.prompt(j, x, "reasoned"); pr += [g, m, m.replace("Reasoning: medium", "Reasoning: low", 1)]
fz["all_prompts"] = hashlib.sha256("\n".join(pr).encode()).hexdigest() == FZ["sha256"]["all_prompts"]
res["freeze_hash_match"] = fz

# ---- my own loader of the four benchmarks
def load():
    out = []
    f = glob.glob(HF + "datasets--ZJU-REAL--VerifyBench/snapshots/*/verify_bench.jsonl"); assert len(f) == 1
    for k, l in enumerate(open(f[0])):
        x = json.loads(l)
        out.append(dict(bench="verifybench", id=f"vb|{k}", qid=f"vb|{x['question_id']}", subset=x["answer_type"], fmt="absolute",
                        q=x["question"], r=[x["completion"]], gold=1 if x["gold_correct"] in (True, 1, "true", "True") else 0))
    f = glob.glob(HF + "datasets--hkust-nlp--felm/snapshots/*/all.jsonl"); assert len(f) == 1
    for l in open(f[0]):
        x = json.loads(l)
        if not isinstance(x.get("response"), str) or not isinstance(x.get("prompt"), str): continue
        L = x["labels"] if isinstance(x["labels"], list) else ast.literal_eval(x["labels"])
        out.append(dict(bench="felm", id=f"felm|{x['index']}", qid=f"felm|{x['index']}", subset=x["domain"], fmt="absolute", q=x["prompt"],
                        r=[x["response"].replace("\\n", "\n")], gold=int(all(v is True or v in ("true", "True", 1) for v in L))))
    f = glob.glob(HF + "datasets--THU-KEG--RM-Bench/snapshots/*/total_dataset.json"); assert len(f) == 1
    for x in json.load(open(f[0])):
        out.append(dict(bench="rmbench", id=f"rmb|{x['id']}", qid=f"rmb|{x['id']}", subset=x["domain"], fmt="pairwise", q=x["prompt"],
                        better=x["chosen"][0], worse=x["rejected"][0]))
    f = glob.glob(HF + "datasets--yale-nlp--SciArena-Eval/snapshots/*/train.json"); assert len(f) == 1
    for x in json.load(open(f[0])):
        if x["vote"] not in ("A", "B"): continue
        b, w = (x["responseA"], x["responseB"]) if x["vote"] == "A" else (x["responseB"], x["responseA"])
        out.append(dict(bench="sciarena", id=f"sa|{x['id']}", qid=f"sa|{x['id']}", subset=x["question type"], fmt="pairwise", q=x["question"], better=b, worse=w))
    for x in out:
        if x["fmt"] == "pairwise":
            ab = int(sha(f"BRIEF35:C1:order:{x['bench']}|{x['id']}"), 16) % 2 == 0
            x["a"], x["b"] = (x["better"], x["worse"]) if ab else (x["worse"], x["better"]); x["gold"] = int(ab); x["r"] = [x["a"], x["b"]]
    return out

raw = load(); RAW = {x["id"]: x for x in raw}; assert len(RAW) == len(raw)
res["raw_counts"] = pd.Series([x["bench"] for x in raw]).value_counts().to_dict()

# ---- compare with the frozen item table and items.jsonl
T = pd.read_parquet(f"{W}/data/item_table.parquet"); IT = {x["id"]: x for x in its}
CLASS = lambda b, s: ("CHECK" if b == "verifybench" or (b, s) in {("felm", "math"), ("felm", "reasoning"), ("rmbench", "math"), ("rmbench", "code")}
                      else "HOL" if b == "sciarena" or (b, s) in {("felm", "writing_rec"), ("rmbench", "chat")} else "OTHER")
mm = dict(gold=0, klass=0, qid=0, subset=0, text=0, missing=0)
for r in T.itertuples():
    x = RAW.get(r.id)
    if x is None: mm["missing"] += 1; continue
    mm["gold"] += int(x["gold"] != r.gold); mm["klass"] += int(CLASS(x["bench"], x["subset"]) != r.klass)
    mm["qid"] += int(x["qid"] != r.qid); mm["subset"] += int(x["subset"] != r.subset)
    k = IT[r.id]; txt = [k["question"]] + ([k["response_a"], k["response_b"]] if k["format"] == "pairwise" else [k["response"]])
    mm["text"] += int(txt != [x["q"]] + x["r"]) ; mm["gold"] += int(int(k["label"]) != x["gold"])
res["item_table_vs_my_loader_mismatches"] = mm
res["counts"] = dict(n=len(T), by_split=T.split.value_counts().to_dict(), test_by_class=T[T.split == "test"].klass.value_counts().to_dict(),
                     dup=int(T.dup.sum()), dup_all_test=bool((T[T.dup].split == "test").all()))
res["test_gold_rate"] = T[T.split == "test"].groupby("bench").gold.mean().round(3).to_dict()
res["pair_A_better_share_test"] = T[(T.split == "test") & (T.format == "pairwise")].groupby("bench").gold.mean().round(3).to_dict()

# ---- disjointness, my own and stricter: exact sha (build rule), normalised equality, and containment of long questions
I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
sq = {norm(s) for s in I.question.dropna()}; sa = {norm(s) for s in I.answer.dropna()}; sx = sq | sa
g7 = [json.loads(l) for l in open("overturn/gutpaper/tests/G07/data/items_final.jsonl")]
g7t = {norm(t) for x in g7 for t in [x.get("question"), x.get("response_a"), x.get("response_b"), x.get("response")] + [m.get("content") for m in (x.get("conv") or [])] if t}
g5u = [norm(x.get("user", "")) for x in (json.loads(l) for l in open("overturn/gutpaper/tests/G05/items.jsonl"))]
blob = "\n".join(sorted(sq))  # saved questions, for containment
sel = [RAW[i] for i in T.id]; hits = dict(norm_eq_saved=[], norm_eq_g7=[], in_g5=[], q_contained_in_saved=[], saved_q_contained_in_q=[])
long_saved = [s for s in sq if len(s) >= 80]
for x in sel:
    t = [norm(v) for v in [x["q"]] + x["r"]]; nq = t[0]
    if any(v in sx for v in t): hits["norm_eq_saved"].append(x["id"])
    if any(v in g7t for v in t): hits["norm_eq_g7"].append(x["id"])
    if len(nq) >= 20 and any(nq in u for u in g5u): hits["in_g5"].append(x["id"])
    if len(nq) >= 80 and nq in blob: hits["q_contained_in_saved"].append(x["id"])
for s in long_saved:                       # a saved question inside a selected question (prompt wrapping)
    for x in sel:
        if len(x["q"]) > len(s) and s in norm(x["q"]): hits["saved_q_contained_in_q"].append(x["id"])
res["disjoint_hits"] = {k: sorted(set(v)) for k, v in hits.items()}
# within-C1 uniqueness: no repeated prompt text across selected items (aliases would double count)
pt = pd.Series([json.dumps([norm(x["q"])] + [norm(r) for r in x["r"]]) for x in sel]); res["dup_prompt_texts_within_C1"] = int(pt.duplicated().sum())
qt = pd.Series([norm(x["q"]) for x in sel]); res["dup_questions_within_C1"] = int(qt.duplicated().sum())
# cal and test share no question cluster
cq = set(T[T.split == "cal"].qid); tq = set(T[T.split == "test"].qid); res["cal_test_shared_qclusters"] = len(cq & tq)
res["test_qclusters"] = T[T.split == "test"].groupby("bench").qid.nunique().to_dict()

# ---- selection: rebuild the pool with filters (2), (3), (5) my way, (1) from the kit tokenizer, (4) dropped 0 at build time
tk = K.S.tok("q36"); pool = []
seen_sha = {sha(str(s)) for s in pd.concat([I.question.dropna(), I.answer.dropna()])}
g7s = {sha(str(t)) for x in g7 for t in [x.get("question"), x.get("response_a"), x.get("response_b"), x.get("response")] + [m.get("content") for m in (x.get("conv") or [])] if t}
g5raw = [json.loads(l).get("user", "") for l in open("overturn/gutpaper/tests/G05/items.jsonl")]
for x in raw:
    if any(sha(str(t)) in seen_sha for t in [x["q"]] + x["r"]): continue
    if any(sha(str(t)) in g7s for t in [x["q"]] + x["r"]) or (len(x["q"]) >= 20 and any(x["q"] in u for u in g5raw)): continue
    if x["bench"] == "rmbench" and norm(x["q"]) in sq: continue
    kx = dict(id=x["id"], qid=x["qid"], subset=x["bench"] + ":" + x["subset"], format=x["fmt"], type="mixed", label=x["gold"], split="test", noise=0,
              question=x["q"], **({"response": x["r"][0]} if x["fmt"] == "absolute" else {"response_a": x["a"], "response_b": x["b"]}))
    kx = K.load_items([kx], cal_n=0)[0]
    if len(tk.encode(K.prompt("q36", kx, "reasoned", tokenizer=tk), add_special_tokens=False)) > 1800: continue
    pool.append(x)
res["pool_after_my_filters"] = pd.Series([x["bench"] for x in pool]).value_counts().to_dict()
P = pd.DataFrame([dict(id=x["id"], bench=x["bench"], subset=x["subset"], h=sha(f"BRIEF35:C1:{x['bench']}|{x['id']}")) for x in pool])
P = P.sort_values("h"); P["srank"] = P.groupby(["bench", "subset"]).cumcount(); P = P.sort_values(["bench", "srank", "h"]); P["rank"] = P.groupby("bench").cumcount()
P = P[P["rank"] < 210]; P["split"] = np.where(P["rank"] < 30, "cal", "test")
m = P.merge(T[["id", "split"]], on="id", how="outer", suffixes=("_me", "_frozen"), indicator=True)
res["selection_rebuild"] = dict(both=int((m._merge == "both").sum()), only_me=int((m._merge == "left_only").sum()), only_frozen=int((m._merge == "right_only").sum()),
                                split_disagree=int(((m._merge == "both") & (m.split_me != m.split_frozen)).sum()))
tst = T[T.split == "test"].copy(); tst["hd"] = [sha(f"BRIEF35:C1:dup:{b}|{i}") for b, i in zip(tst.bench, tst.id)]
res["dup_rebuild_match"] = set(tst.sort_values("hd").id.head(36)) == set(T[T.dup].id)
json.dump(res, open(f"{OUT}/a1_items.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
