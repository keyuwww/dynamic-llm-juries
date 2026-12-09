"""C2 build (BRIEF35 EVAL.md C2). Run from ROOT: ../.venv/bin/python -W ignore overturn/gutpaper/promote/C2/build.py
No judge read happens here. Makes the frozen item table for C2 from three fresh pairwise benchmarks (RM-Bench, SciArena-Eval,
MM-Eval without lang_res), applies EVAL.md section 5's filters in order and logs the count dropped at each step:
  0  data quality: chosen text identical to rejected text (no gold possible)
  1  prompt <= 1,800 q36 tokens (q36 reasoned prompt, as G07 build.py)
  2  question or either response text identical to any question / answer in overturn/checkroute/data/items_all.parquet
  3  question or either response text identical to any item in tests/G05/items.jsonl or tests/G07/data/items_final.jsonl
  4  a seed-201 or seed-351 gut or reasoned prompt key (oss20, oss120, q36; both shown orders) already in cache/tinker, written
     before the promote phase started (PHASE_T0). Keys written after it by C1 / C3 are allowed overlap (EVAL.md section 5).
  5  RM-Bench only: prompt (lowercased, whitespace collapsed) equal to any saved question in items_all.parquet
Then per cell (benchmark x subset): sort by sha256("BRIEF35:C2:<bench>|<subset>|<id>"), cal pool = first min(60, floor(0.4 n)),
test = next <= 80. Pilot (dev) = sha256("BRIEF35:C2:pilot:<id>") % 10 == 0. Shown order by sha256("BRIEF35:C2:order:<bench>|<id>")
% 2 (0: chosen shown as A). Writes data/items.jsonl (kit format), data/item_table.parquet and data/filter_counts.json."""
import ast, glob, hashlib, json, os, re, sys, time
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
W = "overturn/gutpaper/promote/C2"; os.makedirs(f"{W}/data", exist_ok=True)
H = os.path.expanduser("~/.cache/huggingface/hub/")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
MAXTOK, CAL_MAX, CAL_FRAC, TEST_MAX = 1800, 60, 0.40, 80
PHASE_T0 = time.mktime(time.strptime("2026-11-25 01:20:00", "%Y-%m-%d %H:%M:%S"))   # promote phase start (C1C / C2C / C3C launched 01:22)
CLASS = {"rmbench": {"math": "CHECK", "code": "CHECK", "chat": "HOL", "safety-refuse": "OTHER", "safety-response": "OTHER"},
         "sciarena": "HOL", "mmeval": "OTHER"}   # metadata classes (EVAL.md shared table); MM-Eval has none ("not used in C1")
TYPE = {"CHECK": "checkable", "HOL": "holistic", "OTHER": "mixed"}


def render_mm(p):
    """MM-Eval chat prompts are stringified lists of turns (user, assistant, user, ...). One turn: the text. Several: a transcript."""
    if not p.startswith("["): return p
    try: v = ast.literal_eval(p)
    except Exception: return p
    if not isinstance(v, list) or not all(isinstance(t, str) for t in v): return p
    if len(v) == 1: return v[0]
    return "\n\n".join(f"[{'USER' if k % 2 == 0 else 'ASSISTANT'}]\n{t}" for k, t in enumerate(v))


def raw_items():
    out = []
    R = json.load(open(glob.glob(H + "datasets--THU-KEG--RM-Bench/snapshots/*/total_dataset.json")[0]))
    for x in R:
        out.append(dict(bench="rmbench", id=f"rmb|{x['id']}", qcluster=f"rmb|{x['id']}", subset=x["domain"], question=x["prompt"],
                        good=x["chosen"][0], bad=x["rejected"][0], raw_prompt=x["prompt"]))
    S = json.load(open(glob.glob(H + "datasets--yale-nlp--SciArena-Eval/snapshots/*/train.json")[0]))
    for x in S:
        a, b = x["responseA"], x["responseB"]; g, bd = (a, b) if x["vote"] == "A" else (b, a)
        out.append(dict(bench="sciarena", id=f"sci|{x['id']}", qcluster=f"sci|{x['id']}", subset=x["question type"], question=x["question"],
                        good=g, bad=bd, raw_prompt=x["question"]))
    M = pd.read_parquet(glob.glob(H + "datasets--prometheus-eval--MM-Eval/snapshots/*/data/*.parquet")[0]); M = M[M.subset != "lang_res"]
    for r in M.itertuples():
        out.append(dict(bench="mmeval", id=f"mme|{r.id}", qcluster=f"mme|{r.id}", subset=r.subset, question=render_mm(r.prompt),
                        good=r.chosen, bad=r.rejected, raw_prompt=r.prompt, language=r.language))
    for x in out:
        c = CLASS[x["bench"]]; x["klass"] = c if isinstance(c, str) else c[x["subset"]]
        x["cell"] = f"{x['bench']}|{x['subset']}"
        x["a_good"] = int(sha(f"BRIEF35:C2:order:{x['bench']}|{x['id']}"), 16) % 2 == 0
    return out


def to_kit(x):
    a, b = (x["good"], x["bad"]) if x["a_good"] else (x["bad"], x["good"])
    return dict(id=x["id"], qid=x["qcluster"], subset=x["cell"], format="pairwise", type=TYPE[x["klass"]], split="test", noise=0,
                question=x["question"], response_a=a, response_b=b, label=int(x["a_good"]))


def norm(s): return re.sub(r"\s+", " ", str(s).lower()).strip()


def main():
    raw = raw_items(); C = pd.DataFrame(raw); assert C.id.is_unique
    its = K.load_items([to_kit(x) for x in raw], cal_n=0); tk = K.S.tok("q36")
    cnt = {"start": C.groupby("bench").size().to_dict()}
    keep = pd.Series(True, index=C.index)
    def step(name, bad):
        nonlocal keep
        drop = keep & bad; cnt[name] = C[drop].groupby("bench").size().reindex(["rmbench", "sciarena", "mmeval"], fill_value=0).to_dict()
        keep = keep & ~bad; cnt[name + "_kept"] = C[keep].groupby("bench").size().to_dict()
    # 0 identical pair
    step("0_identical_pair", pd.Series([x["good"] == x["bad"] for x in raw]))
    # 1 length
    C["q36_tokens"] = [len(tk.encode(K.prompt("q36", x, "reasoned", tokenizer=tk), add_special_tokens=False)) for x in its]
    step("1_len_gt_1800", C.q36_tokens > MAXTOK)
    # 2 seen text in items_all
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
    seen = {sha(str(s)) for s in pd.concat([I.question.dropna(), I.answer.dropna()])}
    step("2_text_in_items_all", pd.Series([any(sha(str(p)) in seen for p in (x["question"], x["good"], x["bad"], x["raw_prompt"])) for x in raw]))
    # 3 text in G05 / G07 items
    g5 = [json.loads(l) for l in open("overturn/gutpaper/tests/G05/items.jsonl")]
    g7 = [json.loads(l) for l in open("overturn/gutpaper/tests/G07/data/items_final.jsonl")]
    s57 = {sha(str(v)) for r in g5 + g7 for k, v in r.items() if k in ("question", "response", "response_a", "response_b", "user", "system") and v}
    s57n = {norm(v) for r in g5 + g7 for k, v in r.items() if k in ("question", "user") and v}
    step("3_in_G05_G07", pd.Series([any(sha(str(p)) in s57 for p in (x["question"], x["good"], x["bad"])) or norm(x["question"]) in s57n for x in raw]))
    # 4 cache keys (seed 201 / 351, gut / reasoned, oss20 / oss120 / q36, both orders), only on items still kept
    cache = os.path.join(ROOT, "cache", "tinker"); hit, late = [], 0
    for x, ok in zip(its, keep):
        h = False
        if ok:
            for it in (x, K.swap(x)):
                for j in ("oss20", "oss120", "q36"):
                    m = K.S.model_of(j); fam = K.P.family(m); tj = None if fam == "oss" else tk
                    pg = K.prompt(j, it, "gut", tokenizer=tj); pr = K.prompt(j, it, "reasoned", tokenizer=tj)
                    for sd in (201, 351):
                        for kk in (K.T._key("sample", m, pg, dict(max_tokens=1, temperature=0.0, n=1, seed=sd, stop=None, topk=1)),
                                   K.T._key("sample", m, pr, dict(max_tokens=K.MAXT[fam], temperature=0.0, n=1, seed=sd, stop=None, topk=0))):
                            f = f"{cache}/{kk}.json"
                            if os.path.exists(f):
                                if os.path.getmtime(f) < PHASE_T0: h = True
                                else: late += 1
        hit.append(h)
    step("4_cache_key_seen", pd.Series(hit)); cnt["4_note_keys_written_after_phase_start_allowed"] = late
    # 5 RM-Bench prompt vs saved questions
    sq = {norm(q) for q in I.question.dropna()}
    step("5_rmbench_prompt_in_saved", pd.Series([x["bench"] == "rmbench" and norm(x["raw_prompt"]) in sq for x in raw]))
    C["keep"] = keep.values
    # ordering, split, pilot
    C["h"] = [sha(f"BRIEF35:C2:{b}|{s}|{i}") for b, s, i in zip(C.bench, C.subset, C.id)]
    F = C[C.keep].sort_values("h").copy(); F["rank"] = F.groupby("cell").cumcount(); n = F.groupby("cell").id.transform("size")
    ncal = np.minimum(CAL_MAX, np.floor(CAL_FRAC * n)).astype(int)
    F["split"] = np.where(F["rank"] < ncal, "cal", np.where(F["rank"] < ncal + TEST_MAX, "test", "unused"))
    F["pilot"] = [int(sha(f"BRIEF35:C2:pilot:{i}"), 16) % 10 == 0 for i in F.id]
    F = F[F.split != "unused"].copy()
    byid = {x["id"]: x for x in its}; out = []
    for r in F.sort_values(["bench", "cell", "rank"]).itertuples():
        x = dict(byid[r.id]); x["split"] = r.split; x["meta"] = dict(bench=r.bench, cell=r.cell, sub=r.subset, klass=r.klass, pilot=bool(r.pilot),
                                                                      rank=int(r.rank), q36_tokens=int(r.q36_tokens))
        out.append(x)
    with open(f"{W}/data/items.jsonl", "w") as fh:
        for x in out: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    T = F[["id", "bench", "subset", "cell", "klass", "qcluster", "split", "pilot", "rank", "q36_tokens", "a_good"]].reset_index(drop=True)
    T.to_parquet(f"{W}/data/item_table.parquet", index=False)
    cnt["cells"] = {c: dict(n_kept=int((C.keep & (C.cell == c)).sum()), cal=int(((T.cell == c) & (T.split == "cal")).sum()),
                            test=int(((T.cell == c) & (T.split == "test")).sum()),
                            test_scored=int(((T.cell == c) & (T.split == "test") & ~T.pilot).sum()),
                            pilot=int(((T.cell == c) & T.pilot).sum()),
                            cal_gold_A=float(T[(T.cell == c) & (T.split == "cal")].a_good.mean())) for c in sorted(T.cell.unique())}
    cnt["totals"] = dict(items=len(T), cal=int((T.split == "cal").sum()), test=int((T.split == "test").sum()),
                         test_scored=int(((T.split == "test") & ~T.pilot).sum()), pilot=int(T.pilot.sum()),
                         mean_q36_tokens=float(T.q36_tokens.mean()))
    json.dump(cnt, open(f"{W}/data/filter_counts.json", "w"), indent=1)
    print(json.dumps(cnt, indent=1))


if __name__ == "__main__":
    main()
