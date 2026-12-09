"""BRIEF43 Track R (RENG): unified read and item tables from the saved fresh reads of C1 and C3. $0, no model calls. Run from ROOT:
    ../.venv/bin/python -W ignore overturn/freshroute/R/build/build_tables.py
Sources (read only, nothing in them changes):
  C1  overturn/gutpaper/promote/C1: oss20, oss120; gut (1 token) and medium-effort reasoned reads on 840 items (120 cal, 720 test);
      low-effort reads kept as extra columns. Verdicts by C1's frozen frame_real() (parsed, else forced margin sign, else 0).
  C3  overturn/gutpaper/promote/C3: gpt-5.4-mini gut (effort none) and reasoned (effort medium) on 360 items (30 pilot, 330 scored);
      oss20, oss120, q36 gut only on 540 items. Verdicts by C3's frozen load_items(), real_reads(), add_conf().
Writes overturn/freshroute/R/reads.parquet (one row per item x judge), R/items.parquet (one row per item, texts and uid) and
R/build/counts.json. Checks: C1 tuned gut, medium verdict and tokens equal C1 out/rows.csv; C3 frontier gut, reasoned verdict and
tokens equal C3 out/frame.csv."""
import hashlib, importlib.util, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
P = "overturn/freshroute/R"; C1 = "overturn/gutpaper/promote/C1"; C3 = "overturn/gutpaper/promote/C3"
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731


def load_mod(name, path):
    argv = sys.argv; sys.argv = [path]                      # C1 analyze reads flags at import; keep it on the real-read path
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    sys.argv = argv; os.chdir(ROOT); return m


def uid_of(q, a):  # same rule as overturn/checkroute/build/build_tables.py
    return "u" + hashlib.sha256(json.dumps([q, a], ensure_ascii=False).encode()).hexdigest()[:12]




# ------------------------------------------------------------------ items
def items_of(path, source, bench_of, sub_of, split_of, meta_of):
    out = []
    for l in open(path):
        x = json.loads(l)
        if x["format"] == "absolute": q, a = x["question"], x["response"]
        else: q, a = x["question"], None
        out.append(dict(source=source, bench=bench_of(x), item_id=x["id"], item_key=f"{source}:{x['id']}", subset=sub_of(x), format=x["format"],
                        qid=x["qid"], split=split_of(x), meta_class=meta_of(x), gold=int(x["label"]), question=q, answer=a))
    return out


A1 = load_mod("c1_analyze", f"{C1}/analyze.py"); A3 = load_mod("c3_analyze", f"{C3}/analyze.py")
I1 = items_of(f"{C1}/data/items.jsonl", "C1", lambda x: x["meta"]["bench"], lambda x: x["meta"]["subset"], lambda x: x["split"],
              lambda x: x["meta"]["klass"])
I3 = items_of(f"{C3}/data/items.jsonl", "C3", lambda x: x["bench"], lambda x: x["raw_subset"],
              lambda x: {"cal": "cal", "pilot": "pilot", "scored": "test"}[x["role"]], lambda x: A3.mclass(x["bench"], x["raw_subset"]))
I = pd.DataFrame(I1 + I3)
I["uid"] = [uid_of(q, a) for q, a in zip(I.question, I.answer)]
I["q_chars"] = I.question.str.len(); I["a_chars"] = I.answer.fillna("").str.len()

# question clusters: union of (source, qid) and (bench, question text), so a question read in both C1 and C3, or with several
# completions, is one cluster
par = {}
def find(k):
    while par.setdefault(k, k) != k: par[k] = par[par[k]]; k = par[k]
    return k
for s, b, q, t in zip(I.source, I.bench, I.qid, I.question):
    a, c = find(f"qid:{s}:{q}"), find(f"txt:{b}:{sha(t)}")
    if a != c: par[a] = c
I["qcluster"] = [b + ":" + sha(find(f"qid:{s}:{q}"))[:12] for s, b, q in zip(I.source, I.bench, I.qid)]

# ------------------------------------------------------------------ C1 reads (oss20, oss120)
R1, _ = A1.prepare(A1.frame_real())
chk = pd.read_csv(f"{C1}/out/rows.csv")
m = R1[R1.split == "test"].merge(chk, on=["judge", "id"], suffixes=("", "_c"))
assert len(m) == len(chk) == 1440, len(m)
assert (m.tuned == m.tuned_c).all() and (m.med_v == m.med_v_c).all() and (m.low_v == m.low_v_c).all()
assert np.allclose(m.med_n_out, m.med_n_out_c) and np.allclose(m.g, m.g_c)
D1 = pd.DataFrame(dict(source="C1", item_id=R1.id, juror=R1.judge, g=R1.g.astype(float), gut01=R1.raw.astype(int),
                       r=R1.med_v.astype(float), rsn_tokens=R1.med_n_out.astype(float), finish=R1.med_finish.astype(str),
                       r_parsed=R1.med_parsed.astype(float), r_low=R1.low_v.astype(float), low_tokens=R1.low_n_out.astype(float),
                       routable=True))

# ------------------------------------------------------------------ C3 reads (gpt-5.4-mini routable; open judges gut only)
It3 = A3.load_items(); It3, _G, _noise = A3.real_reads(It3); It3, _fits = A3.add_conf(It3)
fr = pd.read_csv(f"{C3}/out/frame.csv"); mm = It3.merge(fr, on="id", suffixes=("", "_c"))
assert len(mm) == len(fr) == 330
assert (mm.f_gut == mm.f_gut_c).all() and (mm.f_rsn == mm.f_rsn_c).all() and np.allclose(mm.f_out, mm.f_out_c) and np.allclose(mm.fg, mm.fg_c)
F = It3[It3.f_has_gut & It3.f_has_rsn]
D3f = pd.DataFrame(dict(source="C3", item_id=F.id, juror="gpt-5.4-mini", g=F.fg.astype(float), gut01=(F.fg > 0).astype(int),
                        r=F.f_rsn.astype(float), rsn_tokens=pd.to_numeric(F.f_out, errors="coerce").astype(float), finish=F.f_finish.astype(str),
                        r_parsed=(~F.f_rsn_unparsed).astype(float), r_low=np.nan, low_tokens=np.nan, routable=True))
D3o = []
for j in ("oss20", "oss120", "q36"):
    D3o.append(pd.DataFrame(dict(source="C3", item_id=It3.id, juror=j, g=It3[f"g_{j}"].astype(float),
                                 gut01=(It3[f"g_{j}"] > 0).astype(int), r=np.nan, rsn_tokens=np.nan, finish="none", r_parsed=np.nan,
                                 r_low=np.nan, low_tokens=np.nan, routable=False)))
R = pd.concat([D1, D3f] + D3o, ignore_index=True)
R["item_key"] = R.source + ":" + R.item_id
R = R.merge(I.drop(columns=["question", "answer", "item_id", "source", "q_chars", "a_chars"]), on="item_key", how="left", validate="many_to_one")
assert R.uid.notna().all() and not R.duplicated(["item_key", "juror"]).any()
# in_primary: routable judges (a reasoned read exists), cal and test rows. Test rows are scored; cal rows only fit the tuned gut.
R["in_primary"] = R.routable & R.split.isin(["cal", "test"])
assert R[R.in_primary & (R.split == "test")].r.notna().all()
R["cell"] = R.source + ":" + R.bench
R = R[["source", "bench", "subset", "cell", "item_key", "item_id", "qid", "qcluster", "uid", "juror", "format", "meta_class", "split",
       "routable", "in_primary", "gold", "g", "gut01", "r", "r_parsed", "rsn_tokens", "finish", "r_low", "low_tokens"]]
R.to_parquet(f"{P}/reads.parquet", index=False)
I = I[["source", "bench", "subset", "item_key", "item_id", "qid", "qcluster", "uid", "format", "meta_class", "split", "gold", "question",
       "answer", "q_chars", "a_chars"]]
I.to_parquet(f"{P}/items.parquet", index=False)

T = R[R.in_primary & (R.split == "test")]
counts = dict(
    reads_total=len(R), reads_primary=int(R.in_primary.sum()), test_rows=len(T), cal_rows=int((R.in_primary & (R.split == "cal")).sum()),
    test_rows_by_source_juror={f"{s}|{j}": int(v) for (s, j), v in T.groupby(["source", "juror"]).size().items()},
    test_rows_by_bench=T.groupby("bench").size().to_dict(), test_items=int(T.item_key.nunique()), test_uids=int(T.uid.nunique()),
    test_qclusters=int(T.qcluster.nunique()), uids_in_both_sources=int(len(set(T[T.source == "C1"].uid) & set(T[T.source == "C3"].uid))),
    test_rows_by_meta=T.groupby(["bench", "meta_class"]).size().rename(lambda x: x).to_dict(),
    reasoned_unparsed_test=int((T.r_parsed == 0).sum()), rsn_tokens_mean_by_juror=T.groupby("juror").rsn_tokens.mean().round(1).to_dict(),
    items=len(I), uids=int(I.uid.nunique()),
    checks="C1 tuned, medium, low verdicts, medium tokens and g equal out/rows.csv (1,440 rows); C3 frontier gut, reasoned, tokens and g equal out/frame.csv (330 rows)")
counts["test_rows_by_meta"] = {f"{b}|{c}": int(v) for (b, c), v in T.groupby(["bench", "meta_class"]).size().items()}
json.dump(counts, open(f"{P}/build/counts.json", "w"), indent=1, default=str); print(json.dumps(counts, indent=1, default=str))
