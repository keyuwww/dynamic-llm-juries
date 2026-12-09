"""BRIEF33 frozen analysis (PROTOCOL.md section 3). Written and self-tested by ENG on Nov 23, 2026, before any Claude label existed.
Do not edit after the freeze (sha256 in data/FREEZE.json). Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/checkroute/analysis/frozen.py              # real labels: labels/B*.jsonl
    ../.venv/bin/python -W ignore overturn/checkroute/analysis/frozen.py --selftest   # synthetic labels only, no real labels read
Outputs (real run) in overturn/checkroute/data/: ana_pooled.csv, ana_by_bench.csv, ana_routing.csv, ana_sens.csv, ana_cells.csv,
ana_reliability.json, ana_summary.json."""
import glob, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
M = K.M; B = 2000; SEED = 0
P = "overturn/checkroute"; D = f"{P}/data"
LABELS = ("REASONING", "HOLISTIC", "MIXED")
# Benchmarks where TOPIC failed (TOPIC - ALWAYS-R upper 95% bound < 0), computed on reads_all.parquet from verdicts only, before any
# label existed (build/validate.txt, Nov 23, 2026). Frozen.
TOPIC_FAILED = ["financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "xstest"]


# ------------------------------------------------------------------------------------------- inputs
def read_labels(pattern=f"{P}/labels/B*.jsonl"):
    """uid -> label from the first labeller. Lines must parse and carry a valid label. A uid labelled twice keeps its first line."""
    rows = []
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            if not l.strip(): continue
            try: x = json.loads(l)
            except json.JSONDecodeError: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in LABELS and x.get("uid"): rows.append(dict(uid=x["uid"], label=lab, file=os.path.basename(f)))
    L = pd.DataFrame(rows, columns=["uid", "label", "file"])
    return L.drop_duplicates("uid", keep="first")


def frame(L):
    """Primary test rows with the tuned gut and every policy. L: DataFrame uid, label."""
    R = pd.read_parquet(f"{D}/reads_all.parquet"); R = R[R.in_primary].copy()
    R["cell"] = R.source + ":" + R.subset                     # subset key (subset names repeat across sources)
    # tuned gut: K.fit_thr on the 30 calibration labels of each juror x subset (same cut-off as K.route TUNED-GUT)
    thr = {k: K.fit_thr(s.g, s.gold)[2] for k, s in R[R.split == "cal"].groupby(["juror", "cell"])}
    T = R[R.split == "test"].copy().reset_index(drop=True)
    T["thr"] = [thr.get((j, c), 0.0) for j, c in zip(T.juror, T.cell)]
    T["tuned"] = np.where(np.isfinite(T.g), (T.g > T.thr).astype(int), 0)
    T = T.merge(L[["uid", "label"]], on="uid", how="left")
    T["unlabelled"] = T.label.isna(); T["label"] = T.label.fillna("REASONING")    # a missing label is routed to reasoning, and counted
    T["klass"] = np.where(T.label == "HOLISTIC", "HOLISTIC", "REASONING")        # MIXED is routed and pooled as REASONING
    T["ALWAYS-R"] = T.r; T["TUNED-GUT"] = T.tuned; T["RAW-GUT"] = T.gut01
    T["TOPIC"] = np.where(T.topic_route, T.tuned, T.r)
    T["CLAUDE-ROUTE"] = np.where(T.klass == "HOLISTIC", T.tuned, T.r)
    # ORACLE-SUBSET (reference only): per subset, whichever of ALWAYS-R and TUNED-GUT has the higher test accuracy, juror-pooled
    best = T.assign(a=(T.r == T.gold), t=(T.tuned == T.gold)).groupby("cell")[["a", "t"]].mean()
    gut_cells = set(best.index[best.t > best.a]); T["ORACLE-SUBSET"] = np.where(T.cell.isin(gut_cells), T.tuned, T.r)
    for p in ("ALWAYS-R", "TUNED-GUT", "RAW-GUT", "TOPIC", "CLAUDE-ROUTE", "ORACLE-SUBSET"): T["ok_" + p] = (T[p] == T.gold).astype(float)
    T["skip_topic"] = T.topic_route.astype(float); T["skip_claude"] = (T.klass == "HOLISTIC").astype(float)
    T["skip_oracle"] = T.cell.isin(gut_cells).astype(float)
    return T


# ------------------------------------------------------------------------------------------- metrics
pt = lambda t, k=100: [round(k * v, 2) for v in t]  # noqa: E731

def acc_block(S):
    """gut, tuned gut and reasoned accuracy and reasoning's gain over the tuned gut, question-cluster bootstrap over all rows (judges pooled)."""
    q = S.qcluster.values
    return dict(n_rows=len(S), n_items=S.item_key.nunique(), n_q=S.qcluster.nunique(),
                gut=pt(K.boot(S["ok_RAW-GUT"].values, q, SEED, B)), tuned=pt(K.boot(S["ok_TUNED-GUT"].values, q, SEED, B)),
                reasoned=pt(K.boot(S["ok_ALWAYS-R"].values, q, SEED, B)),
                gain=pt(K.boot((S["ok_ALWAYS-R"] - S["ok_TUNED-GUT"]).values, q, SEED, B)))

def split_table(T, by=None):
    """Output 1 (by=None) and output 2 (by='bench'): HOLISTIC vs REASONING (MIXED folded in), plus MIXED alone and the contrast."""
    rows = []
    for key, G in ([("all", T)] if by is None else T.groupby(by)):
        for k in ("HOLISTIC", "REASONING", "MIXED"):
            S = G[G.label == "MIXED"] if k == "MIXED" else G[G.klass == k]
            if not len(S): rows.append(dict(group=key, klass=k, n_rows=0)); continue
            rows.append(dict(group=key, klass=k, **acc_block(S)))
        h = (G.klass == "HOLISTIC").values; a = ~h; x = (G["ok_ALWAYS-R"] - G["ok_TUNED-GUT"]).values
        con = K.contrast(x, G.qcluster.values, a, h, B)[0] if (h.any() and a.any()) else (np.nan,) * 3
        it = G.drop_duplicates("item_key")
        rows.append(dict(group=key, klass="REASONING-minus-HOLISTIC gain", gain=pt(con),
                         share_holistic_items=round(float((it.klass == "HOLISTIC").mean()), 4),
                         share_holistic_rows=round(float(h.mean()), 4), share_mixed_items=round(float((it.label == "MIXED").mean()), 4)))
    return pd.DataFrame(rows)

def tok_share(S, col):
    tok = S.rsn_tokens.fillna(0).values
    return pt(K.ratio(tok * S[col].values, tok, S.qcluster.values, SEED, B))      # percent of reasoning tokens

def routing(S, name):
    q = S.qcluster.values; r = dict(group=name, n_rows=len(S), n_q=S.qcluster.nunique())
    for p in ("ALWAYS-R", "TUNED-GUT", "TOPIC", "CLAUDE-ROUTE", "ORACLE-SUBSET"): r["acc_" + p] = pt(K.boot(S["ok_" + p].values, q, SEED, B))
    for p in ("TOPIC", "CLAUDE-ROUTE", "ORACLE-SUBSET"): r[p + "_minus_ALWAYS"] = pt(K.boot((S["ok_" + p] - S["ok_ALWAYS-R"]).values, q, SEED, B))
    r["CLAUDE_minus_TOPIC"] = pt(K.boot((S["ok_CLAUDE-ROUTE"] - S["ok_TOPIC"]).values, q, SEED, B))
    r["tokens_saved_CLAUDE"] = tok_share(S, "skip_claude"); r["tokens_saved_TOPIC"] = tok_share(S, "skip_topic")
    r["tokens_saved_ORACLE"] = tok_share(S, "skip_oracle")
    r["calls_saved_CLAUDE"] = round(100 * float(S.skip_claude.mean()), 1); r["calls_saved_TOPIC"] = round(100 * float(S.skip_topic.mean()), 1)
    return r

def equal_weight(T, col_a, col_b):
    """Benchmarks weighted equally: mean over benchmarks of the per-benchmark mean difference; each benchmark's question clusters
    resampled with its own weights (seed 0), draws averaged across benchmarks."""
    pts, draws = [], []
    for _, G in T.groupby("bench"):
        x = (G[col_a] - G[col_b]).values; W = M.cluster_weights(G.qcluster.values, B, SEED)
        pts.append(x.mean()); draws.append((W * x).sum(1) / np.maximum(W.sum(1), 1e-12))
    v = np.mean(draws, 0); return pt((float(np.mean(pts)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))))

def bars(T):
    r = routing(T, "pooled"); lo = r["CLAUDE-ROUTE_minus_ALWAYS"][1]; tok = r["tokens_saved_CLAUDE"][0]
    F = T[T.bench.isin(TOPIC_FAILED)]; rf = routing(F, "topic_failed")
    return dict(holds=bool(lo >= -1.0 and tok >= 30.0), claude_minus_always=r["CLAUDE-ROUTE_minus_ALWAYS"], tokens_saved=r["tokens_saved_CLAUDE"],
                beats_topic=bool(rf["CLAUDE_minus_TOPIC"][0] > 0 and rf["CLAUDE_minus_TOPIC"][1] > 0), claude_minus_topic_on_failed=rf["CLAUDE_minus_TOPIC"])


# ------------------------------------------------------------------------------------------- reliability
def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b)); po = float((a == b).mean())
    pe = sum(float((a == c).mean()) * float((b == c).mean()) for c in cats); return po, (po - pe) / (1 - pe) if pe < 1 else np.nan

def reliability(L, qa_path=f"{P}/labels/QA.jsonl"):
    if not os.path.exists(qa_path): return dict(note="no QA labels")
    Q = read_labels(qa_path); J = Q.merge(L, on="uid", suffixes=("_qa", "_first"))
    two = lambda s: np.where(s == "HOLISTIC", "HOLISTIC", "REASONING")  # noqa: E731
    a3, k3 = kappa(J.label_first, J.label_qa); a2, k2 = kappa(two(J.label_first), two(J.label_qa))
    return dict(n=len(J), agree_2way=round(a2, 4), kappa_2way=round(k2, 4), agree_3way=round(a3, 4), kappa_3way=round(k3, 4),
                kappa_below_0_5=bool(k2 < 0.5), confusion=pd.crosstab(J.label_first, J.label_qa).to_dict())


# ------------------------------------------------------------------------------------------- run
def run(L, tag="", write=True):
    T = frame(L)
    pooled = split_table(T); by_bench = split_table(T, "bench")
    rout = pd.DataFrame([routing(T, "pooled"), routing(T[T.bench.isin(TOPIC_FAILED)], "topic_failed")]
                        + [routing(G, b) for b, G in T.groupby("bench")])
    sens = pd.DataFrame([
        dict(check="without legalbench (bare labels)", **{k: v for k, v in routing(T[T.bench != "legalbench"], "x").items() if k != "group"}),
        dict(check="without truncated units", **{k: v for k, v in routing(T[~T.uid.isin(_trunc())], "x").items() if k != "group"}),
        dict(check="benchmarks weighted equally", CLAUDE_minus_ALWAYS_eq=equal_weight(T, "ok_CLAUDE-ROUTE", "ok_ALWAYS-R"),
             CLAUDE_minus_TOPIC_eq=equal_weight(T, "ok_CLAUDE-ROUTE", "ok_TOPIC"))])
    cells = T.groupby(["bench", "source", "subset", "type", "topic_route"]).agg(
        rows=("uid", "size"), items=("item_key", "nunique"), share_holistic=("skip_claude", "mean"), share_mixed=("label", lambda s: (s == "MIXED").mean()),
        acc_always=("ok_ALWAYS-R", "mean"), acc_tuned=("ok_TUNED-GUT", "mean"), acc_claude=("ok_CLAUDE-ROUTE", "mean"), acc_topic=("ok_TOPIC", "mean")).reset_index()
    summ = dict(n_test_rows=len(T), unlabelled_rows=int(T.unlabelled.sum()), unlabelled_items=int(T[T.unlabelled].item_key.nunique()), bars=bars(T))
    if write:
        pooled.to_csv(f"{D}/ana_pooled{tag}.csv", index=False); by_bench.to_csv(f"{D}/ana_by_bench{tag}.csv", index=False)
        rout.to_csv(f"{D}/ana_routing{tag}.csv", index=False); sens.to_csv(f"{D}/ana_sens{tag}.csv", index=False)
        cells.to_csv(f"{D}/ana_cells{tag}.csv", index=False); json.dump(summ, open(f"{D}/ana_summary{tag}.json", "w"), indent=1)
    return dict(T=T, pooled=pooled, by_bench=by_bench, routing=rout, sens=sens, cells=cells, summary=summ)

def _trunc():
    U = pd.read_parquet(f"{D}/units.parquet"); return set(U[U.q_trunc | U.a_trunc].uid)


def selftest():
    """Synthetic labels only. (1) HOLISTIC exactly where TOPIC routes -> CLAUDE-ROUTE == TOPIC on every row. (2) all REASONING ->
    CLAUDE-ROUTE == ALWAYS-R, 0 tokens saved. (3) all HOLISTIC -> CLAUDE-ROUTE == TUNED-GUT. (4) TOPIC - ALWAYS per sweep benchmark
    equals the kit's route.json. (5) the tuned gut equals K.route's TUNED-GUT on B1."""
    R = pd.read_parquet(f"{D}/reads_all.parquet"); U = R.drop_duplicates("uid")
    # (1) a uid shared by a routed and an unrouted subset cannot copy TOPIC; check on rows whose uid is single-routed
    rt = R[R.in_primary].groupby("uid").topic_route.agg(["min", "max"]); mixed_uid = set(rt.index[rt["min"] != rt["max"]])
    L1 = pd.DataFrame(dict(uid=rt.index, label=np.where(rt["max"], "HOLISTIC", "REASONING")))
    T = frame(L1); ok1 = bool((T[~T.uid.isin(mixed_uid)]["CLAUDE-ROUTE"] == T[~T.uid.isin(mixed_uid)]["TOPIC"]).all())
    T2 = frame(pd.DataFrame(dict(uid=U.uid, label="REASONING"))); ok2 = bool((T2["CLAUDE-ROUTE"] == T2["ALWAYS-R"]).all() and T2.skip_claude.sum() == 0)
    T3 = frame(pd.DataFrame(dict(uid=U.uid, label="HOLISTIC"))); ok3 = bool((T3["CLAUDE-ROUTE"] == T3["TUNED-GUT"]).all())
    msgs = [f"(1) CLAUDE == TOPIC when labels copy the topic type: {ok1} (uids in both routed and unrouted subsets: {len(mixed_uid)})",
            f"(2) all REASONING -> ALWAYS-R: {ok2}", f"(3) all HOLISTIC -> TUNED-GUT: {ok3}"]
    ok4 = True
    for sw, b in {"SW1": "healthbench", "SW2": "financebench", "SW3": "legalbench", "SW4": "helpsteer3", "SW5": "writingprefbench", "SW6": "xstest"}.items():
        rep = json.load(open(f"overturn/sweep/{sw}/results/route.json"))["vs_always"]["DOMAIN"]["dacc"]
        ours = routing(T[T.bench == b], b)["TOPIC_minus_ALWAYS"]; same = np.allclose(ours, [round(100 * v, 2) for v in rep])
        ok4 &= same; msgs.append(f"(4) {sw} TOPIC - ALWAYS ours {ours} route.json {[round(100 * v, 2) for v in rep]} equal {same}")
    B1 = R[(R.source == "B1")]
    kf = pd.DataFrame(dict(juror=B1.juror, item_id=B1.item_key, qid=B1.qcluster, subset=B1.subset, format=B1.format, type=B1.type, gold=B1.gold,
                           split=B1.split, m=B1.g, gut_nan=False, gut01=B1.gut01, rsn01=B1.r, n_out=B1.rsn_tokens, rsn_cost=0.0, m2=B1.g))
    kr = K.route(kf.reset_index(drop=True), route_subsets=[])["frame"]
    ours = T[T.source == "B1"].set_index(["juror", "item_key"])["TUNED-GUT"]
    ok5 = bool((kr.set_index(["juror", "item_id"])["TUNED-GUT"].reindex(ours.index) == ours).all())
    msgs.append(f"(5) tuned gut equals K.route TUNED-GUT on B1: {ok5}")
    # (6) a smoke run of every table on random synthetic labels (seed 7), nothing written
    rng = np.random.default_rng(7); Lr = pd.DataFrame(dict(uid=U.uid, label=rng.choice(LABELS, len(U), p=[0.5, 0.35, 0.15])))
    res = run(Lr, write=False); msgs.append(f"(6) random-label smoke run: {res['summary']}")
    allok = ok1 and ok2 and ok3 and ok4 and ok5; msgs.append(f"SELFTEST {'PASS' if allok else 'FAIL'}")
    open(f"{P}/analysis/selftest.txt", "w").write("\n".join(msgs) + "\n"); print("\n".join(msgs)); return allok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    L = read_labels(); res = run(L); rel = reliability(L); json.dump(rel, open(f"{D}/ana_reliability.json", "w"), indent=1, default=str)
    print(json.dumps(res["summary"], indent=1)); print(json.dumps(rel, indent=1, default=str))
