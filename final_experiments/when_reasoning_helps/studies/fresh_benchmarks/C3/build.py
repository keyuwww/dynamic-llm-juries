"""C3 build ($0, no judge call). Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/gutpaper/promote/C3/build.py
Spec: EVAL.md section 5 (shared benchmarks, filters, disjointness) and C3. Six benchmarks: VerifyBench, FELM, RM-Bench, SciArena-Eval,
MM-Eval (no lang_res), SummEdits held-out (G07's labelled 600-item pool minus every item G07 sent to a judge).
Filters, in order, counts logged per step (G07 build.py rules, extended by EVAL section 5):
  1 len      q36 reasoned prompt <= 1,800 tokens (kit.prompt, POINT / PAIR_IF, no rubric, no reference)
  2 seentext question or any response text identical to a question or answer in checkroute items_all.parquet
  3 prior    item id in tests/G05/items.jsonl or tests/G07/data/items_final.jsonl, or question or response text identical to one
             of their texts (for SummEdits this drops every summary of a document G07 sent)
  4 seenkey  seed-201 or seed-351 gut / reasoned cache key of oss20, oss120 or q36 in cache/tinker, written before Phase 4 started
             (driver launched C1C at Nov 25 01:22:47; later seed-351 keys are C1 / C2 reads, overlap allowed by EVAL section 5)
  5 rmb_q    RM-Bench prompt (lowercased, whitespace collapsed) equal to any saved question
Order: within each benchmark, rank by sha256("BRIEF35:C3:<bench>|<id>") within subset, then round-robin over subsets (G07 rule).
Split: first 30 cal, next 60 test; the first 5 test items per benchmark are pilot (dev, never scored).
Pair order: response A is the chosen one iff int(sha256("BRIEF35:C3:order:<bench>|<id>")) % 2 == 0.
Writes data/items.jsonl (kit items + frontier system / user text), data/item_table.parquet, data/filter_counts.csv, data/build_log.json."""
import ast, glob, hashlib, json, os, re, sys, time
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
C3 = "overturn/gutpaper/promote/C3"; os.makedirs(f"{C3}/data", exist_ok=True)
H = os.path.expanduser("~/.cache/huggingface/hub/")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
MAXTOK, N_CAL, N_TEST, N_PILOT = 1800, 30, 60, 5
PHASE4_START = time.mktime(time.strptime("2026-11-25 01:22:47", "%Y-%m-%d %H:%M:%S"))
JL = lambda p: [json.loads(l) for l in open(p) if l.strip()]  # noqa: E731
snap = lambda pat: glob.glob(H + pat)[0]  # noqa: E731


def one_text(x):
    """RM-Bench / MM-Eval fields can be a list or a list repr; take the string (join turns if several)."""
    if isinstance(x, (list, tuple, np.ndarray)): return "\n\n".join(str(t) for t in x) if len(x) != 1 else str(x[0])
    if isinstance(x, str) and x.startswith("[") and x.endswith("]"):
        try:
            v = ast.literal_eval(x)
            if isinstance(v, list) and all(isinstance(t, str) for t in v): return "\n\n".join(v)
        except Exception: pass
    return x


# ------------------------------------------------------------------------------------------- benchmarks
def verifybench():
    out, X = [], JL(snap("datasets--ZJU-REAL--VerifyBench/snapshots/*/verify_bench.jsonl"))
    cnt = pd.Series([x["completion_id"] for x in X]).value_counts()
    for x in X:   # 98 rows share a completion_id (some with different gold or question): all of them are dropped
        if cnt[x["completion_id"]] > 1: continue
        g = x["gold_correct"]; g = g if isinstance(g, bool) else str(g) == "True"
        out.append(dict(bench="verifybench", id=f"vb|{x['completion_id']}", qid=f"vb|{x['question_id']}", subset=x["answer_type"],
                        question=x["question"], response=x["completion"], label=int(g), format="absolute", mclass="CHECK"))
    return out


def felm():
    out, MC = [], {"math": "CHECK", "reasoning": "CHECK", "writing_rec": "HOL", "wk": "OTHER", "science": "OTHER"}
    for x in JL(snap("datasets--hkust-nlp--felm/snapshots/*/all.jsonl")):
        lab = x["labels"]; lab = ast.literal_eval(lab) if isinstance(lab, str) else lab
        assert all(isinstance(v, bool) for v in lab) and len(lab) > 0, x["index"]
        out.append(dict(bench="felm", id=f"felm|{x['index']}", qid=f"felm|{x['index']}", subset=x["domain"], question=x["prompt"],
                        response=x["response"], label=int(all(lab)), format="absolute", mclass=MC[x["domain"]]))
    return out


def rmbench():
    out, MC = [], {"math": "CHECK", "code": "CHECK", "chat": "HOL", "safety-refuse": "OTHER", "safety-response": "OTHER"}
    for x in json.load(open(snap("datasets--THU-KEG--RM-Bench/snapshots/*/total_dataset.json"))):
        out.append(dict(bench="rmbench", id=f"rmb|{x['id']}", qid=f"rmb|{x['id']}", subset=x["domain"], question=one_text(x["prompt"]),
                        pos=x["chosen"][0], neg=x["rejected"][0], format="pairwise", mclass=MC[x["domain"]]))
    return out


def sciarena():
    out = []
    for x in json.load(open(snap("datasets--yale-nlp--SciArena-Eval/snapshots/*/train.json"))):
        assert x["vote"] in ("A", "B"), x["vote"]
        a, b = x["responseA"], x["responseB"]; pos, neg = (a, b) if x["vote"] == "A" else (b, a)
        out.append(dict(bench="sciarena", id=f"sci|{x['id']}", qid=f"sci|{x['id']}", subset=x["question type"], question=x["question"],
                        pos=pos, neg=neg, format="pairwise", mclass="HOL"))
    return out


def mmeval():
    M = pd.read_parquet(snap("datasets--prometheus-eval--MM-Eval/snapshots/*/data/test-00000-of-00001.parquet")); M = M[M.subset != "lang_res"]
    return [dict(bench="mmeval", id=f"mm|{r.id}", qid=f"mm|{r.id}", subset=r.subset, question=one_text(r.prompt), pos=one_text(r.chosen),
                 neg=one_text(r.rejected), format="pairwise", mclass="NA", language=r.language) for r in M.itertuples()]


def summedits_heldout():
    """G07's labelled SummEdits pool (pool_rank < 600) minus every item G07 sent to a judge (items_final.jsonl)."""
    S = json.load(open(snap("datasets--Salesforce--summedits/snapshots/*/summedits.json")))
    PU = pd.read_parquet("overturn/gutpaper/tests/G07/data/pool_uids.parquet"); pool = set(PU[PU.bench == "summedits"].id)
    sent = {x["id"] for x in JL("overturn/gutpaper/tests/G07/data/items_final.jsonl")}
    out = []
    for x in S:
        i = f"se|{x['id']}"
        if str(x["label"]) not in ("0", "1") or i not in pool or i in sent: continue
        out.append(dict(bench="summedits", id=i, qid="se|" + sha(x["doc"])[:16], subset=x["domain"],
                        question=f"Summarize the following document.\n\n{x['doc']}", response=x["summary"], label=int(x["label"]),
                        format="absolute", mclass="CHECK"))
    return out, dict(g07_pool=len(pool), g07_sent_summedits=sum(s.startswith("se|") for s in sent))


TYPE = {"CHECK": "checkable", "HOL": "holistic", "OTHER": "mixed", "NA": "mixed"}


def to_kit(x):
    d = dict(id=x["id"], qid=x["qid"], subset=f"{x['bench']}:{x['subset']}", format=x["format"], type=TYPE[x["mclass"]], split="test", noise=0)
    if x["format"] == "pairwise":
        a_pos = int(sha(f"BRIEF35:C3:order:{x['bench']}|{x['id']}"), 16) % 2 == 0
        d.update(question=x["question"], response_a=x["pos"] if a_pos else x["neg"], response_b=x["neg"] if a_pos else x["pos"], label=int(a_pos))
    else:
        d.update(question=x["question"], response=x["response"], label=x["label"])
    return d


def norm(s): return re.sub(r"\s+", " ", str(s).lower()).strip()


def main():
    se, se_log = summedits_heldout()
    raw = verifybench() + felm() + rmbench() + sciarena() + mmeval() + se
    C = pd.DataFrame(raw); assert C.id.is_unique
    # subset type must be unique per subset for the kit; MC is per bench x subset by construction
    its = K.load_items([to_kit(x) for x in raw], cal_n=0)
    tk = K.S.tok("q36")
    C["label"] = [x["label"] for x in its]
    texts = lambda x: [x["question"]] + ([x["response_a"], x["response_b"]] if x["format"] == "pairwise" else [x["response"]])  # noqa: E731
    # 1 length
    C["q36_tokens"] = [len(tk.encode(K.prompt("q36", x, "reasoned", tokenizer=tk), add_special_tokens=False)) for x in its]
    C["f_len"] = C.q36_tokens > MAXTOK
    # 2 seen text (checkroute items_all)
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
    seen = {sha(str(s)) for s in pd.concat([I.question.dropna(), I.answer.dropna()])}
    C["f_seentext"] = [any(sha(str(p)) in seen for p in texts(x)) for x in its]
    # 3 prior tests (G05 items, G07 items_final): ids and texts
    G5 = JL("overturn/gutpaper/tests/G05/items.jsonl"); G7 = JL("overturn/gutpaper/tests/G07/data/items_final.jsonl")
    pid = {x["item_id"] for x in G5} | {x["item_key"] for x in G5} | {x["id"] for x in G7}
    G7k = K.load_items(G7, cal_n=0)
    ptxt = set()
    for x in G7k:
        for p in texts(x): ptxt.add(sha(str(p)))
    for x in G5:   # G05 prompts: saved items, their texts are in items_all; add the user text whole as well
        ptxt.add(sha(str(x["user"])))
    C["f_prior"] = [(x["id"] in pid) or any(sha(str(p)) in ptxt for p in texts(x)) for x in its]
    # 4 seen cache key (seed 201 or 351, before Phase 4), only on items that pass 1 to 3 (G07 checked length-ok items only)
    T = K.T; cache = os.path.join(ROOT, "cache", "tinker"); hits, late = [], 0
    pre = ~(C.f_len | C.f_seentext | C.f_prior)
    for x, ok in zip(its, pre):
        hit = False
        if ok:
            for j in ("oss20", "oss120", "q36"):
                m = K.S.model_of(j); fam = K.P.family(m); tj = None if fam == "oss" else tk
                pg = K.prompt(j, x, "gut", tokenizer=tj); pr = K.prompt(j, x, "reasoned", tokenizer=tj)
                for seed in (201, 351):
                    for kk in (T._key("sample", m, pg, dict(max_tokens=1, temperature=0.0, n=1, seed=seed, stop=None, topk=1)),
                               T._key("sample", m, pr, dict(max_tokens=K.MAXT[fam], temperature=0.0, n=1, seed=seed, stop=None, topk=0))):
                        p = f"{cache}/{kk}.json"
                        if os.path.exists(p):
                            if os.path.getmtime(p) < PHASE4_START: hit = True
                            else: late += 1
        hits.append(hit)
    C["f_seenkey"] = hits
    # 5 RM-Bench prompt equal to a saved question
    sq = {norm(q) for q in I.question.dropna()}
    C["f_rmbq"] = (C.bench == "rmbench") & C.question.map(lambda q: norm(q) in sq)
    # sequential counts
    steps = ["f_len", "f_seentext", "f_prior", "f_seenkey", "f_rmbq"]; alive = pd.Series(True, index=C.index); rows = []
    for b in C.bench.unique():
        m = C.bench == b; a = m.copy(); r = dict(bench=b, n=int(m.sum()))
        for s in steps: d = a & C[s]; r[s] = int(d.sum()); a = a & ~C[s]
        r["kept"] = int(a.sum()); rows.append(r)
    for s in steps: alive &= ~C[s]
    C["keep"] = alive
    FC = pd.DataFrame(rows); FC.to_csv(f"{C3}/data/filter_counts.csv", index=False); print(FC.to_string())
    # order and split
    C["h"] = [sha(f"BRIEF35:C3:{b}|{i}") for b, i in zip(C.bench, C.id)]
    F = C[C.keep].copy()
    F["srank"] = F.sort_values("h").groupby(["bench", "subset"]).cumcount()
    F = F.sort_values(["bench", "srank", "h"]); F["rank"] = F.groupby("bench").cumcount()
    F = F[F["rank"] < N_CAL + N_TEST].copy()
    F["role"] = np.where(F["rank"] < N_CAL, "cal", np.where(F["rank"] < N_CAL + N_PILOT, "pilot", "scored"))
    assert (F.groupby("bench").size() == N_CAL + N_TEST).all(), F.groupby("bench").size()
    byid = {x["id"]: x for x in its}; out = []
    for r in F.itertuples():
        x = dict(byid[r.id]); x.update(bench=r.bench, raw_subset=r.subset, mclass=r.mclass, role=r.role, rank=int(r.rank), h=r.h,
                                       q36_tokens=int(r.q36_tokens), split="cal" if r.role == "cal" else "test",
                                       system=K.instruction(x), user=K.R.user_text(K._ov07(x)))
        x.pop("conv", None) if x["format"] == "pairwise" else None
        out.append(x)
    # frontier text must equal the oss harmony split (G05 rule)
    for x in out[:50]:
        assert K.prompt("oss20", x, "gut") == K.P.oss(x["system"], x["user"], fast=True)
    with open(f"{C3}/data/items.jsonl", "w") as fh:
        for x in out: fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    F.drop(columns=["question", "response", "pos", "neg"], errors="ignore").to_parquet(f"{C3}/data/item_table.parquet", index=False)
    log = dict(summedits=se_log, late_seed351_keys_ignored=late, n_items=len(out), filter_counts=rows,
               by_bench_role=F.groupby(["bench", "role"]).size().unstack().to_dict("index"),
               by_bench_subset={f"{a}|{b}": int(n) for (a, b), n in F.groupby(["bench", "subset"]).size().items()},
               mclass_scored={f"{a}|{b}": int(n) for (a, b), n in F[F.role == "scored"].groupby(["bench", "mclass"]).size().items()},
               gold_rate=F.groupby("bench").label.mean().round(3).to_dict(),
               q36_tokens=dict(mean=float(F.q36_tokens.mean()), max=int(F.q36_tokens.max())))
    json.dump(log, open(f"{C3}/data/build_log.json", "w"), indent=1, default=str)
    print(json.dumps(log, indent=1, default=str))


if __name__ == "__main__":
    main()
