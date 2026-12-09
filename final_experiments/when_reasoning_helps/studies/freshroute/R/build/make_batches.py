"""BRIEF43 Track R (RENG): blinded labelling batches. Same rules as overturn/checkroute/build/make_batches.py, with the BRIEF43 salt.
Run from ROOT:  ../.venv/bin/python -W ignore overturn/freshroute/R/build/make_batches.py
One unit per distinct shown text (`uid`) among the scored test rows of the routable judges (cal and pilot items are not labelled).
Lines carry only uid, question and, for pointwise items, answer. No benchmark, subset, gold, judge or verdict. Writes R/batches/B###.jsonl,
R/qa_sample.jsonl (10% simple random sample, second salted hash), R/MANIFEST.json and R/build/units.parquet (uid -> batch, QA flag,
truncation; NOT blinded, labellers must not read it)."""
import hashlib, json, math, os, re
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
P = "overturn/freshroute/R"; BD = f"{P}/batches"; os.makedirs(BD, exist_ok=True)
for f in os.listdir(BD):
    if re.fullmatch(r"B\d{3}\.jsonl", f): os.remove(f"{BD}/{f}")
QCAP, QHEAD = 4000, 1500      # question over 4,000 characters: first 1,500 and last 2,500 (the ask is usually at the end)
ACAP, AHEAD = 2500, 1500      # answer over 2,500 characters: first 1,500 and last 1,000
PER = 120

def cut(s, cap, head):
    if s is None or len(s) <= cap: return s, False
    tail = cap - head; return f"{s[:head]}\n\n[... {len(s) - cap:,} characters omitted ...]\n\n{s[-tail:]}", True

h = lambda salt, u: hashlib.sha256(f"BRIEF43:{salt}:{u}".encode()).hexdigest()  # noqa: E731
R = pd.read_parquet(f"{P}/reads.parquet"); I = pd.read_parquet(f"{P}/items.parquet")
need = set(R[R.in_primary & (R.split == "test")].uid)
I = I[I.uid.isin(need)]
U = I.groupby("uid").agg(question=("question", "first"), answer=("answer", "first"), n_items=("item_key", "size")).reset_index()
chk = I.groupby("uid").agg(nq=("question", "nunique"), na=("answer", lambda s: s.fillna("\0").nunique()))
assert (chk.nq == 1).all() and (chk.na == 1).all(), "a uid maps to two texts"
assert set(U.uid) == need
U[["q_shown", "q_trunc"]] = [cut(q, QCAP, QHEAD) for q in U.question]
ans = [a if isinstance(a, str) else None for a in U.answer]; U["pointwise"] = [a is not None for a in ans]
U[["a_shown", "a_trunc"]] = [cut(a, ACAP, AHEAD) if a is not None else (None, False) for a in ans]
U["order"] = [h("order", u) for u in U.uid]; U = U.sort_values("order").reset_index(drop=True)
nb = math.ceil(len(U) / PER); parts = np.array_split(np.arange(len(U)), nb)
names = [f"B{k + 1:03d}" for k in range(nb)]; U["batch"] = ""
line = lambda r: {"uid": r.uid, "question": r.q_shown, **({"answer": r.a_shown} if isinstance(r.a_shown, str) else {})}  # noqa: E731
for name, ix in zip(names, parts):
    U.loc[ix, "batch"] = name
    with open(f"{BD}/{name}.jsonl", "w") as f:
        for r in U.loc[ix].itertuples(): f.write(json.dumps(line(r), ensure_ascii=False) + "\n")
U["qa_key"] = [h("QA", u) for u in U.uid]; nqa = int(round(0.10 * len(U)))
QA = U.sort_values("qa_key").head(nqa); U["in_qa"] = U.uid.isin(QA.uid)
with open(f"{P}/qa_sample.jsonl", "w") as f:
    for r in QA.itertuples(): f.write(json.dumps(line(r), ensure_ascii=False) + "\n")
json.dump({"batches": names, "qa": f"{P}/qa_sample.jsonl"}, open(f"{P}/MANIFEST.json", "w"))
U["shown_chars"] = U.q_shown.str.len() + U.a_shown.map(lambda a: len(a) if isinstance(a, str) else 0)
U[["uid", "batch", "in_qa", "n_items", "pointwise", "q_trunc", "a_trunc", "shown_chars"]].to_parquet(f"{P}/build/units.parquet", index=False)
bs = U.groupby("batch").agg(n=("uid", "size"), chars=("shown_chars", "sum"))
st = dict(units=len(U), batches=nb, batch_n=[int(bs.n.min()), int(bs.n.max())], batch_chars=[int(bs.chars.min()), int(bs.chars.median()), int(bs.chars.max())],
          q_trunc=int(U.q_trunc.sum()), a_trunc=int(U.a_trunc.sum()), qa=nqa, pointwise_units=int(U.pointwise.sum()))
json.dump(st, open(f"{P}/build/batches.json", "w"), indent=1); print(st)
