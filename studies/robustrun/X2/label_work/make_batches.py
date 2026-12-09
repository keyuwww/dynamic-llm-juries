"""BRIEF46 LBAT: blinded label batches for every X2 unit (SE and SmallMath, cal and test). Run from interp_oct17:
    ../.venv/bin/python -W ignore overturn/robustrun/X2/label_work/make_batches.py
Port of overturn/checkroute/build/make_batches.py (BRIEF33). One unit per X2 item, keyed by the item's own `uid` so labels join to
se_items.parquet, sm_items.parquet and X3/work/controls.py without a map. Lines carry only uid and question (pairwise items show the
question only, BRIEF33 PROTOCOL §1). No site, source, level, split, gold, votes or answers. Units are shuffled by a salted hash, so SE
and SmallMath mix within every batch. Writes X2/batches/B###.jsonl, X2/qa_sample.jsonl, X2/MANIFEST.json and
X2/label_work/units.parquet plus build.json (NOT blinded: labellers must not read label_work/)."""
import hashlib, json, math, os, re
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
P = "overturn/robustrun/X2"; BD = f"{P}/batches"; W = f"{P}/label_work"; os.makedirs(BD, exist_ok=True)
for f in os.listdir(BD):
    if re.fullmatch(r"B\d{3}\.jsonl", f): os.remove(f"{BD}/{f}")
QCAP, QHEAD = 4000, 1500      # BRIEF33's cut: a question over 4,000 characters shows its first 1,500 and last 2,500
PER = 150                     # brief: about 150 units per batch
SALT = "BRIEF46-LBAT"
h = lambda tag, u: hashlib.sha256(f"{SALT}:{tag}:{u}".encode()).hexdigest()  # noqa: E731

def cut(s, cap, head):
    if len(s) <= cap: return s, False
    tail = cap - head; return f"{s[:head]}\n\n[... {len(s) - cap:,} characters omitted ...]\n\n{s[-tail:]}", True

S = pd.read_parquet(f"{P}/se_items.parquet"); M = pd.read_parquet(f"{P}/sm_items.parquet")
S["src"] = "se"; S["split0"] = ""          # SE cal/test is set by FRZ from these labels
M["src"] = "sm"; M["split0"] = M.split
U = pd.concat([S[["uid", "question", "src", "split0"]], M[["uid", "question", "src", "split0"]]], ignore_index=True)
assert U.uid.is_unique and U.question.notna().all() and (U.question.str.strip().str.len() > 0).all()
assert not U.question.duplicated().any(), "two units share a question text"
U[["q_shown", "q_trunc"]] = [cut(q, QCAP, QHEAD) for q in U.question]
U["order"] = [h("order", u) for u in U.uid]; U = U.sort_values("order").reset_index(drop=True)
nb = math.ceil(len(U) / PER); parts = np.array_split(np.arange(len(U)), nb)
names = [f"B{k + 1:03d}" for k in range(nb)]; U["batch"] = ""
line = lambda r: {"uid": r.uid, "question": r.q_shown}  # noqa: E731
for name, ix in zip(names, parts):
    U.loc[ix, "batch"] = name
    with open(f"{BD}/{name}.jsonl", "w") as f:
        for r in U.loc[ix].itertuples(): f.write(json.dumps(line(r), ensure_ascii=False) + "\n")
# QA: 10% simple random sample of units by a second salted hash, written in that hash order (not batch order)
U["qa_key"] = [h("QA", u) for u in U.uid]; nqa = int(round(0.10 * len(U)))
QA = U.sort_values("qa_key").head(nqa); U["in_qa"] = U.uid.isin(QA.uid)
QP = f"{P}/qa_sample.jsonl"
with open(QP, "w") as f:
    for r in QA.itertuples(): f.write(json.dumps(line(r), ensure_ascii=False) + "\n")
json.dump({"batches": names, "qa": QP}, open(f"{P}/MANIFEST.json", "w"), indent=1)
U["shown_chars"] = U.q_shown.str.len()
U[["uid", "src", "split0", "batch", "in_qa", "q_trunc", "shown_chars"]].to_parquet(f"{W}/units.parquet", index=False)

# checks on the written files
seen = []
for name in names:
    for l in open(f"{BD}/{name}.jsonl"):
        j = json.loads(l); assert set(j) == {"uid", "question"}; seen.append(j["uid"])
assert sorted(seen) == sorted(U.uid) and len(seen) == len(set(seen))
qa = [json.loads(l)["uid"] for l in open(QP)]; assert len(qa) == nqa == len(set(qa)) and set(qa) <= set(seen)
bs = U.groupby("batch").agg(n=("uid", "size"), sm=("src", lambda s: int((s == "sm").sum())), chars=("shown_chars", "sum"))
st = dict(units=len(U), se=int((U.src == "se").sum()), sm=int((U.src == "sm").sum()), batches=nb,
          batch_n=[int(bs.n.min()), int(bs.n.max())], batch_sm=[int(bs.sm.min()), int(bs.sm.max())],
          batch_chars=[int(bs.chars.min()), int(bs.chars.median()), int(bs.chars.max())],
          q_trunc=int(U.q_trunc.sum()), qa=nqa, qa_se=int(U[U.in_qa].src.eq("se").sum()), qa_sm=int(U[U.in_qa].src.eq("sm").sum()),
          sha256={os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
                  for p in [f"{BD}/{n}.jsonl" for n in names] + [QP, f"{P}/MANIFEST.json"]})
json.dump(st, open(f"{W}/build.json", "w"), indent=1); print({k: v for k, v in st.items() if k != "sha256"})
