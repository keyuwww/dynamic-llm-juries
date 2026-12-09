"""C1 build ($0, no model calls). Frozen spec: EVAL.md section C1 (binding), PORTFOLIO.md section 2. From ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/build.py
Benchmarks (HF cache): VerifyBench, FELM, RM-Bench, SciArena-Eval. Kit POINT (absolute) and PAIR_IF (pairwise, kit default) prompts,
no rubric, no reference. Pair order: sha256("BRIEF35:C1:order:<bench>|<id>") % 2 == 0 shows the better (RM-Bench chosen, SciArena voted)
response as A. Filters, in order, with counts: (1) prompt <= 1,800 q36 tokens; (2) question or response text equal to any text in
checkroute items_all.parquet; (3) any item in tests/G05/items.jsonl or tests/G07/data/items_final.jsonl (text equality, or G05 user text
containing the question); (4) a seed-201 or seed-351 cache key in cache/tinker for any gut / medium / low prompt of oss20, oss120, q36;
(5) RM-Bench only: normalised prompt equal to a normalised saved question. Then per benchmark: sort by sha256("BRIEF35:C1:<bench>|<id>"),
round-robin across subsets (rank within subset, then hash), first 30 = cal (pilot and fits), next 180 = test. 5% of test items by
sha256("BRIEF35:C1:dup:<bench>|<id>") get a low-effort duplicate at T 0.7, seed 352. Writes data/items.jsonl, data/item_table.parquet,
data/build.json."""
import ast, glob, hashlib, json, os, re, sys, time
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
W = "overturn/gutpaper/promote/C1"; D = f"{W}/data"; os.makedirs(D, exist_ok=True)
H = os.path.expanduser("~/.cache/huggingface/hub/")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
MAXTOK, NCAL, NTEST, DUP = 1800, 30, 180, 0.05
CLASS = {("verifybench", None): "CHECK", ("felm", "math"): "CHECK", ("felm", "reasoning"): "CHECK", ("felm", "writing_rec"): "HOL",
         ("felm", "wk"): "OTHER", ("felm", "science"): "OTHER", ("rmbench", "math"): "CHECK", ("rmbench", "code"): "CHECK",
         ("rmbench", "chat"): "HOL", ("rmbench", "safety-refuse"): "OTHER", ("rmbench", "safety-response"): "OTHER", ("sciarena", None): "HOL"}
KTYPE = {"CHECK": "checkable", "HOL": "holistic", "OTHER": "mixed"}


def klass(b, s): return CLASS.get((b, s), CLASS.get((b, None)))


def pair(b, i, q, better, worse, sub, qc):
    a_better = int(sha(f"BRIEF35:C1:order:{b}|{i}"), 16) % 2 == 0
    return dict(bench=b, id=i, qid=qc, subset=sub, format="pairwise", question=q, response_a=better if a_better else worse,
                response_b=worse if a_better else better, label=int(a_better))


def load():
    out = []
    f = glob.glob(H + "datasets--ZJU-REAL--VerifyBench/snapshots/*/verify_bench.jsonl")[0]
    for k, l in enumerate(open(f)):
        x = json.loads(l)
        out.append(dict(bench="verifybench", id=f"vb|{k}", qid=f"vb|{x['question_id']}", subset=x["answer_type"], format="absolute",
                        question=x["question"], response=x["completion"], label=int(bool(x["gold_correct"]))))
    f = glob.glob(H + "datasets--hkust-nlp--felm/snapshots/*/all.jsonl")[0]
    for l in open(f):
        x = json.loads(l)
        if not isinstance(x.get("response"), str) or not isinstance(x.get("prompt"), str): continue
        labs = x["labels"] if isinstance(x["labels"], list) else ast.literal_eval(x["labels"])
        # FELM stores newlines in `response` as the two characters backslash n; shown to the judge as real newlines
        out.append(dict(bench="felm", id=f"felm|{x['index']}", qid=f"felm|{x['index']}", subset=x["domain"], format="absolute",
                        question=x["prompt"], response=x["response"].replace("\\n", "\n"), label=int(all(bool(v) for v in labs))))
    f = glob.glob(H + "datasets--THU-KEG--RM-Bench/snapshots/*/total_dataset.json")[0]
    for x in json.load(open(f)):
        out.append(pair("rmbench", f"rmb|{x['id']}", x["prompt"], x["chosen"][0], x["rejected"][0], x["domain"], f"rmb|{x['id']}"))
    f = glob.glob(H + "datasets--yale-nlp--SciArena-Eval/snapshots/*/train.json")[0]
    for x in json.load(open(f)):
        if x["vote"] not in ("A", "B"): continue
        bt, wr = (x["responseA"], x["responseB"]) if x["vote"] == "A" else (x["responseB"], x["responseA"])
        out.append(pair("sciarena", f"sa|{x['id']}", x["question"], bt, wr, x["question type"], f"sa|{x['id']}"))
    return out


def texts(x): return [x["question"]] + ([x["response_a"], x["response_b"]] if x["format"] == "pairwise" else [x["response"]])


norm = lambda s: re.sub(r"\s+", " ", str(s).strip().lower())  # noqa: E731


def main():
    t0 = time.strftime("%Y-%m-%d %H:%M:%S")
    raw = load(); C = pd.DataFrame(raw); assert C.id.is_unique
    C["klass"] = [klass(b, s) for b, s in zip(C.bench, C.subset)]
    kit = [dict(id=x["id"], qid=x["qid"], subset=f"{x['bench']}:{x['subset']}", format=x["format"], type=KTYPE[klass(x["bench"], x["subset"])],
                label=x["label"], split="test", noise=0, question=x["question"],
                **({"response": x["response"]} if x["format"] == "absolute" else {"response_a": x["response_a"], "response_b": x["response_b"]}))
           for x in raw]
    its = K.load_items(kit, cal_n=0); tk = K.S.tok("q36")
    C["q36_tokens"] = [len(tk.encode(K.prompt("q36", x, "reasoned", tokenizer=tk), add_special_tokens=False)) for x in its]
    f1 = C.q36_tokens <= MAXTOK
    # (2) saved text
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
    seen = {sha(str(s)) for s in pd.concat([I.question.dropna(), I.answer.dropna()])}
    f2 = np.array([not any(sha(str(t)) in seen for t in texts(x)) for x in raw])
    # (3) G05 and G07 items
    g7 = [json.loads(l) for l in open("overturn/gutpaper/tests/G07/data/items_final.jsonl")]
    g7t = {sha(str(t)) for x in g7 for t in ([x.get("question"), x.get("response_a"), x.get("response_b"), x.get("response")] +
                                             [m.get("content") for m in (x.get("conv") or [])]) if t}
    g5 = [json.loads(l) for l in open("overturn/gutpaper/tests/G05/items.jsonl")]; g5u = [x.get("user", "") for x in g5]
    f3 = np.array([not (any(sha(str(t)) in g7t for t in texts(x)) or (len(x["question"]) >= 20 and any(x["question"] in u for u in g5u)))
                   if ok else True for x, ok in zip(raw, f1 & f2)])
    # (4) cache keys, seeds 201 and 351, gut / medium / low prompts of the three open judges (only for items still in)
    T = K.T; cache = os.path.join(ROOT, "cache", "tinker"); f4 = []
    for x, ok in zip(its, f1 & f2 & f3):
        hit = False
        if ok:
            for j in ("oss20", "oss120", "q36"):
                m = K.S.model_of(j); fam = K.P.family(m); tj = None if fam == "oss" else tk
                pg = K.prompt(j, x, "gut", tokenizer=tj); pr = K.prompt(j, x, "reasoned", tokenizer=tj)
                ps = [pr] + ([pr.replace("Reasoning: medium", "Reasoning: low", 1)] if fam == "oss" else [])
                for sd in (201, 351):
                    ks = [T._key("sample", m, pg, dict(max_tokens=1, temperature=0.0, n=1, seed=sd, stop=None, topk=1))]
                    ks += [T._key("sample", m, p, dict(max_tokens=K.MAXT[fam], temperature=0.0, n=1, seed=sd, stop=None, topk=0)) for p in ps]
                    if any(os.path.exists(f"{cache}/{k}.json") for k in ks): hit = True
        f4.append(not hit)
    f4 = np.array(f4)
    # (5) RM-Bench prompt vs saved questions, normalised
    sq = {norm(q) for q in I.question.dropna()}
    f5 = np.array([not (x["bench"] == "rmbench" and norm(x["question"]) in sq) for x in raw])
    C["f_len"], C["f_text"], C["f_g5g7"], C["f_key"], C["f_rmb"] = f1.values, f2, f3, f4, f5
    steps = ["f_len", "f_text", "f_g5g7", "f_key", "f_rmb"]; cnt = {}
    for b, G in C.groupby("bench"):
        keep = np.ones(len(G), bool); row = dict(raw=len(G))
        for s in steps: d = keep & ~G[s].values; row[f"drop_{s}"] = int(d.sum()); keep &= G[s].values
        row["kept"] = int(keep.sum()); cnt[b] = row
    C["keep"] = C[steps].all(1)
    # ordering and split
    C["h"] = [sha(f"BRIEF35:C1:{b}|{i}") for b, i in zip(C.bench, C.id)]
    F = C[C.keep].copy(); F["srank"] = F.sort_values("h").groupby(["bench", "subset"]).cumcount()
    F = F.sort_values(["bench", "srank", "h"]); F["rank"] = F.groupby("bench").cumcount()
    F = F[F["rank"] < NCAL + NTEST].copy(); F["split"] = np.where(F["rank"] < NCAL, "cal", "test")
    assert (F.groupby("bench").size() == NCAL + NTEST).all(), F.groupby("bench").size()
    tst = F[F.split == "test"].copy(); tst["hd"] = [sha(f"BRIEF35:C1:dup:{b}|{i}") for b, i in zip(tst.bench, tst.id)]
    F["dup"] = F.id.isin(set(tst.sort_values("hd").id.head(int(round(DUP * len(tst))))))
    KI = {x["id"]: x for x in its}; items = []
    for r in F.itertuples():
        x = dict(KI[r.id]); x.update(split=r.split, noise=int(r.dup), meta=dict(bench=r.bench, klass=r.klass, subset=r.subset, rank=int(r.rank)))
        items.append(x)
    items = K.load_items(items)
    with open(f"{D}/items.jsonl", "w") as fh:
        for x in items: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    F[["id", "bench", "subset", "klass", "qid", "format", "label", "split", "dup", "rank", "h", "q36_tokens"]].rename(columns={"label": "gold"}) \
        .to_parquet(f"{D}/item_table.parquet", index=False)
    summ = dict(built=t0, filter_counts=cnt,
                selected=F.groupby(["bench", "split"]).size().unstack().to_dict("index"),
                test_by_class={f"{a}|{b}": int(v) for (a, b), v in F[F.split == "test"].groupby(["bench", "klass"]).size().items()},
                test_by_subset={f"{a}|{b}": int(v) for (a, b), v in F[F.split == "test"].groupby(["bench", "subset"]).size().items()},
                gold_rate_test=F[F.split == "test"].groupby("bench").label.mean().round(3).to_dict(),
                n_dup=int(F.dup.sum()), n_items=len(F), mean_q36_tokens=round(float(F.q36_tokens.mean()), 1))
    json.dump(summ, open(f"{D}/build.json", "w"), indent=1, default=str); print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()
