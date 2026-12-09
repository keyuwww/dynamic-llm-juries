"""BRIEF34 AENG: blinded difficulty labelling batches. Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/make_batches.py
PROTOCOL.md 2.2 says the labeller inputs are BRIEF33's batches reused unchanged. This script rebuilds them from
overturn/checkroute/data/items_all.parquet with BRIEF33's frozen rule (same salts, caps and order) and asserts that every line is
byte-identical to overturn/checkroute/data/batches/B###.jsonl and qa_sample.jsonl. D### is B### renamed (D001 = B001).
The 10% QA sample (881 uids) is split into Q01..Q08 so the driver's per-batch labellers can rate it as the second labeller.
Lines carry only uid, question and (pointwise) answer: no gold, verdict, benchmark, subset or source.
Writes A/batches/D###.jsonl, A/batches/Q##.jsonl, A/MANIFEST.json, A/data/diff_units.parquet (NOT blinded), A/out/batches.json."""
import hashlib, json, math, os, re
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
CR, A = "overturn/checkroute/data", "overturn/gutaxes/A"
BD = f"{A}/batches"
for d in (BD, f"{A}/data", f"{A}/out"): os.makedirs(d, exist_ok=True)
for f in os.listdir(BD):
    if re.fullmatch(r"[DQ]\d+\.jsonl", f): os.remove(f"{BD}/{f}")
QCAP, QHEAD, ACAP, AHEAD, PER, QA_PARTS = 4000, 1500, 2500, 1500, 120, 8   # BRIEF33 values, unchanged

def cut(s, cap, head):
    if s is None or len(s) <= cap: return s, False
    tail = cap - head; return f"{s[:head]}\n\n[... {len(s) - cap:,} characters omitted ...]\n\n{s[-tail:]}", True

h = lambda salt, u: hashlib.sha256(f"BRIEF33:{salt}:{u}".encode()).hexdigest()  # noqa: E731
I = pd.read_parquet(f"{CR}/items_all.parquet")
U = I.groupby("uid").agg(question=("question", "first"), answer=("answer", "first"), n_items=("item_key", "size")).reset_index()
chk = I.groupby("uid").agg(nq=("question", "nunique"), na=("answer", lambda s: s.fillna("\0").nunique()))
assert (chk.nq == 1).all() and (chk.na == 1).all(), "a uid maps to two texts"
U[["q_shown", "q_trunc"]] = [cut(q, QCAP, QHEAD) for q in U.question]
ans = [a if isinstance(a, str) else None for a in U.answer]; U["pointwise"] = [a is not None for a in ans]
U[["a_shown", "a_trunc"]] = [cut(a, ACAP, AHEAD) if a is not None else (None, False) for a in ans]
U["order"] = [h("order", u) for u in U.uid]; U = U.sort_values("order").reset_index(drop=True)
nb = math.ceil(len(U) / PER); parts = np.array_split(np.arange(len(U)), nb)
line = lambda r: json.dumps({"uid": r.uid, "question": r.q_shown, **({"answer": r.a_shown} if isinstance(r.a_shown, str) else {})}, ensure_ascii=False) + "\n"  # noqa: E731

names, U["batch"], U["b33_batch"] = [], "", ""
for k, ix in enumerate(parts):
    d, b = f"D{k + 1:03d}", f"B{k + 1:03d}"; names.append(d)
    txt = "".join(line(r) for r in U.loc[ix].itertuples())
    assert txt == open(f"{CR}/batches/{b}.jsonl", encoding="utf-8").read(), f"{d} differs from BRIEF33 {b}"
    open(f"{BD}/{d}.jsonl", "w", encoding="utf-8").write(txt); U.loc[ix, "batch"] = d; U.loc[ix, "b33_batch"] = b

U["qa_key"] = [h("QA", u) for u in U.uid]; nqa = int(round(0.10 * len(U)))
QA = U.sort_values("qa_key").head(nqa)
assert "".join(line(r) for r in QA.itertuples()) == open(f"{CR}/qa_sample.jsonl", encoding="utf-8").read(), "QA differs from BRIEF33"
U["qa_batch"] = ""; qn = []
for k, ix in enumerate(np.array_split(np.arange(len(QA)), QA_PARTS)):
    q = f"Q{k + 1:02d}"; qn.append(q); sub = QA.iloc[ix]
    open(f"{BD}/{q}.jsonl", "w", encoding="utf-8").write("".join(line(r) for r in sub.itertuples()))
    U.loc[U.uid.isin(sub.uid), "qa_batch"] = q

# blinding scan: keys only, and no benchmark or source name planted by the build (names inside item text are the item's own text)
BN = sorted(set(I.bench) | set(I.source) | set(I.subset))
hits = {}
for f in names + qn:
    for ln in open(f"{BD}/{f}.jsonl", encoding="utf-8"):
        o = json.loads(ln); assert set(o) <= {"uid", "question", "answer"}, set(o)
        low = (o["question"] + (o.get("answer") or "")).lower()
        for b in BN:
            if len(b) > 3 and b.lower() in low: hits[b] = hits.get(b, 0) + 1

json.dump({"batches": names + qn}, open(f"{A}/MANIFEST.json", "w"))
U["shown_chars"] = U.q_shown.str.len() + U.a_shown.map(lambda a: len(a) if isinstance(a, str) else 0)
U[["uid", "batch", "b33_batch", "qa_batch", "n_items", "pointwise", "q_trunc", "a_trunc", "shown_chars"]].to_parquet(f"{A}/data/diff_units.parquet", index=False)
bs = U.groupby("batch").agg(n=("uid", "size"), chars=("shown_chars", "sum"))
qs = U[U.qa_batch != ""].groupby("qa_batch").size()
st = dict(units=len(U), batches=nb, batch_n=[int(bs.n.min()), int(bs.n.max())],
          batch_chars=[int(bs.chars.min()), int(bs.chars.median()), int(bs.chars.max())], qa=nqa, qa_batches=len(qn),
          qa_n=[int(qs.min()), int(qs.max())], q_trunc=int(U.q_trunc.sum()), a_trunc=int(U.a_trunc.sum()),
          pointwise_units=int(U.pointwise.sum()), identical_to_brief33=True, name_hits_in_item_text=hits)
json.dump(st, open(f"{A}/out/batches.json", "w"), indent=1); print(st)
