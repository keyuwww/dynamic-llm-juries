"""BRIEF45 JBUILD: the Jev classifier's input tables (PROTOCOL.md sections 1, 4.7, 5 and 6). Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/freshroute/JC/code/build_questions.py
Writes:
  JC/data/questions.parquet  qkey, text, pilot, retest, para (the ONLY table the client reads; question text only)
  JC/data/qmap.parquet       qkey to set, item_key, uid, bench, source, subset, format, n_chars, q_trunc, roles (dev/test/cal)
                             (NOT blinded; the client never opens it)
  JC/data/para_select.jsonl  the 100 texts selected for paraphrase (qkey, text only), the paraphrasing agent's only input
Shown text = the BRIEF33 rule cut(q, 4000, 1500). qkey = "q" + 12 hex of sha256(shown text)."""
import hashlib, json, os
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
JC = "overturn/freshroute/JC"; DD = f"{JC}/data"; os.makedirs(DD, exist_ok=True)
QCAP, QHEAD = 4000, 1500
N_PILOT, N_RETEST, N_PARA = 40, 200, 100


def cut(s, cap, head):  # verbatim from overturn/checkroute/build/make_batches.py
    if s is None or len(s) <= cap: return s, False
    tail = cap - head; return f"{s[:head]}\n\n[... {len(s) - cap:,} characters omitted ...]\n\n{s[-tail:]}", True


qkey_of = lambda t: "q" + hashlib.sha256(t.encode()).hexdigest()[:12]  # noqa: E731
salt = lambda s, k: hashlib.sha256(f"BRIEF45:{s}:{k}".encode()).hexdigest()  # noqa: E731


def items(set_, path, reads_path):
    I = pd.read_parquet(path).copy(); I["set"] = set_
    sh = [cut(q, QCAP, QHEAD) for q in I.question]; I["text"] = [s for s, _ in sh]; I["q_trunc"] = [t for _, t in sh]
    I["qkey"] = [qkey_of(t) for t in I.text]; I["n_chars"] = I.text.str.len()
    R = pd.read_parquet(reads_path); R = R[R.in_primary]
    roles = R.groupby("item_key").split.agg(lambda s: ",".join(sorted(set(s))))
    I["roles"] = I.item_key.map(roles).fillna("")
    keep = ["qkey", "set", "source", "bench", "subset", "format", "item_key", "uid", "qcluster", "n_chars", "q_trunc", "roles", "text"]
    return I[keep]


Q = pd.concat([items("checkroute", "overturn/checkroute/data/items_all.parquet", "overturn/checkroute/data/reads_all.parquet"),
               items("fresh", "overturn/freshroute/R/items.parquet", "overturn/freshroute/R/reads.parquet")], ignore_index=True)
# one uid maps to one shown text in each set
assert (Q.groupby(["set", "uid"]).qkey.nunique() == 1).all(), "a uid maps to two shown texts"
assert (Q.groupby("qkey").text.nunique() == 1).all(), "sha256 prefix collision"
shared = set(Q[Q.set == "checkroute"].qkey) & set(Q[Q.set == "fresh"].qkey)
assert not shared, f"{len(shared)} texts shared across sets"

U = Q.drop_duplicates("qkey")[["qkey", "text"]].sort_values("qkey").reset_index(drop=True)
# pilot: checkroute dev questions, round robin over the 14 benchmarks by smallest sha256("BRIEF45:pilot:<qkey>")
dev = Q[(Q.set == "checkroute") & Q.roles.str.contains("cal")].drop_duplicates(["bench", "qkey"]).copy()
dev["h"] = [salt("pilot", k) for k in dev.qkey]
dev = dev.sort_values(["bench", "h"]).drop_duplicates("qkey")   # a text in two benchmarks counts once, under its first benchmark
dev["rank"] = dev.groupby("bench").cumcount()
pilot = dev.sort_values(["rank", "h"]).head(N_PILOT).qkey.tolist()
# retest: 200 smallest sha256("BRIEF45:retest:<qkey>") over both sets
U["hr"] = [salt("retest", k) for k in U.qkey]; retest = U.sort_values("hr").head(N_RETEST).qkey.tolist()
# paraphrase: 100 checkroute test questions with smallest sha256("BRIEF45:para:<qkey>") within the retest sample
cr_test = set(Q[(Q.set == "checkroute") & Q.roles.str.contains("test")].qkey)
cand = [k for k in retest if k in cr_test]
para = sorted(cand, key=lambda k: salt("para", k))[:N_PARA]
assert len(para) == N_PARA, f"only {len(cand)} checkroute test questions in the retest sample"
U["pilot"] = U.qkey.isin(pilot); U["retest"] = U.qkey.isin(retest); U["para"] = U.qkey.isin(para)
U = U.drop(columns="hr")
U.to_parquet(f"{DD}/questions.parquet", index=False)
Q.drop(columns="text").to_parquet(f"{DD}/qmap.parquet", index=False)
with open(f"{DD}/para_select.jsonl", "w") as f:
    for k in para: f.write(json.dumps(dict(qkey=k, text=U.set_index("qkey").text[k]), ensure_ascii=False) + "\n")

S = Q.drop_duplicates(["set", "qkey"])
summ = {s: dict(items=int((Q.set == s).sum()), questions=int((S.set == s).sum()), truncated=int(S[S.set == s].q_trunc.sum()),
                chars=int(S[S.set == s].n_chars.sum())) for s in ("checkroute", "fresh")}
summ.update(total_questions=len(U), pilot=len(pilot), pilot_benches=int(dev[dev.qkey.isin(pilot)].bench.nunique()),
            retest=len(retest), retest_by_set=S[S.qkey.isin(retest)].set.value_counts().to_dict(), para=len(para),
            para_chars=int(U[U.para].text.str.len().sum()))
json.dump(summ, open(f"{DD}/build_summary.json", "w"), indent=1); print(json.dumps(summ, indent=1))
