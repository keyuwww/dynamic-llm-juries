"""BRIEF43 Track R frozen analysis (R/PROTOCOL.md section 3). Written and self-tested by RENG on Nov 29, 2026, before any Claude label
existed (R/labels/ empty). Adapted from overturn/checkroute/analysis/frozen.py (BRIEF33). Do not edit after the freeze (sha256 in
R/FREEZE.json). Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/freshroute/R/analysis/frozen.py              # real labels: R/labels/B*.jsonl, R/labels/QA.jsonl
    ../.venv/bin/python -W ignore overturn/freshroute/R/analysis/frozen.py --selftest   # synthetic labels only, no real label read
Outputs (real run) in overturn/freshroute/R/out/: ana_pooled.csv, ana_by_bench.csv, ana_by_juror.csv, ana_routing.csv, ana_sens.csv,
ana_cells.csv, ana_reliability.json, ana_summary.json, ana_handcheck.csv."""
import glob, hashlib, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
M = K.M; B = 2000; SEED = 0
P = "overturn/freshroute/R"; OUT = f"{P}/out"
LABELS = ("REASONING", "HOLISTIC", "MIXED")
# Benchmarks whose own metadata classes mix checkable and holistic items (BRIEF43: "prefer benchmarks that mix item types"). Frozen.
MIXED_TYPE = ["felm", "rmbench"]
POL = ("ALWAYS-R", "TUNED-GUT", "RAW-GUT", "METADATA", "CLAUDE-ROUTE", "RANDOM", "ORACLE-SUBSET")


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


def frame(L, rcol="r", tokcol="rsn_tokens"):
    """Primary test rows with the tuned gut and every policy. L: DataFrame uid, label. rcol/tokcol pick the reasoning arm."""
    R = pd.read_parquet(f"{P}/reads.parquet"); R = R[R.in_primary].copy()
    # tuned gut: K.fit_thr on the 30 cal labels of each source x judge x benchmark (C1's frozen fit). No cal rows (gpt-5.4-mini) -> cut 0.
    thr = {k: K.fit_thr(s.g, s.gold)[2] for k, s in R[R.split == "cal"].groupby(["source", "juror", "bench"])}
    T = R[R.split == "test"].copy().reset_index(drop=True)
    T = T[T[rcol].notna()].reset_index(drop=True)
    T["thr"] = [thr.get((s, j, b), 0.0) for s, j, b in zip(T.source, T.juror, T.bench)]
    T["tuned"] = np.where(np.isfinite(T.g), (T.g > T.thr).astype(int), 0)
    T["r_"] = T[rcol].astype(int); T["tok"] = T[tokcol].fillna(0).astype(float)
    T = T.merge(L[["uid", "label"]], on="uid", how="left")
    T["unlabelled"] = T.label.isna(); T["label"] = T.label.fillna("REASONING")    # a missing label is routed to reasoning, and counted
    T["klass"] = np.where(T.label == "HOLISTIC", "HOLISTIC", "REASONING")        # MIXED is routed and pooled as REASONING
    T["ALWAYS-R"] = T.r_; T["TUNED-GUT"] = T.tuned; T["RAW-GUT"] = T.gut01
    T["METADATA"] = np.where(T.meta_class == "HOL", T.tuned, T.r_)               # the benchmarks' own classes: HOL -> tuned gut
    T["CLAUDE-ROUTE"] = np.where(T.klass == "HOLISTIC", T.tuned, T.r_)
    T["skip_claude"] = (T.klass == "HOLISTIC").astype(float); T["skip_meta"] = (T.meta_class == "HOL").astype(float)
    # RANDOM at matched savings (expected value): within each source x judge x benchmark, skip reasoning with probability p = the
    # share of that cell's reasoning tokens CLAUDE-ROUTE saves. Expected tokens saved equal CLAUDE-ROUTE's in every cell.
    T["rcell"] = T.source + "|" + T.juror + "|" + T.bench
    sv = T.assign(s=T.tok * T.skip_claude).groupby("rcell")[["s", "tok"]].sum(); p = (sv.s / sv.tok.where(sv.tok > 0)).fillna(0.0)
    pc = T.groupby("rcell").skip_claude.mean(); p = p.where(sv.tok > 0, pc)
    T["p_rand"] = T.rcell.map(p).astype(float); T["skip_random"] = T.p_rand
    # ORACLE-SUBSET (reference only, in sample): per source:bench:subset, whichever of ALWAYS-R and TUNED-GUT scores higher, judges pooled
    T["scell"] = T.cell + ":" + T.subset.astype(str)
    best = T.assign(a=(T.r_ == T.gold), t=(T.tuned == T.gold)).groupby("scell")[["a", "t"]].mean()
    gut_cells = set(best.index[best.t > best.a]); T["ORACLE-SUBSET"] = np.where(T.scell.isin(gut_cells), T.tuned, T.r_)
    T["skip_oracle"] = T.scell.isin(gut_cells).astype(float)
    for p_ in ("ALWAYS-R", "TUNED-GUT", "RAW-GUT", "METADATA", "CLAUDE-ROUTE", "ORACLE-SUBSET"): T["ok_" + p_] = (T[p_] == T.gold).astype(float)
    T["ok_RANDOM"] = (1 - T.p_rand) * T["ok_ALWAYS-R"] + T.p_rand * T["ok_TUNED-GUT"]
    return T


# ------------------------------------------------------------------------------------------- metrics
pt = lambda t, k=100: [round(k * v, 2) for v in t]  # noqa: E731

def acc_block(S):
    q = S.qcluster.values
    return dict(n_rows=len(S), n_items=S.item_key.nunique(), n_q=S.qcluster.nunique(),
                gut=pt(K.boot(S["ok_RAW-GUT"].values, q, SEED, B)), tuned=pt(K.boot(S["ok_TUNED-GUT"].values, q, SEED, B)),
                reasoned=pt(K.boot(S["ok_ALWAYS-R"].values, q, SEED, B)),
                gain=pt(K.boot((S["ok_ALWAYS-R"] - S["ok_TUNED-GUT"]).values, q, SEED, B)))

def split_table(T, by=None):
    """HOLISTIC vs REASONING (MIXED folded in), plus MIXED alone and the REASONING - HOLISTIC contrast of reasoning's gain."""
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
    tok = S.tok.values
    return pt(K.ratio(tok * S[col].values, tok, S.qcluster.values, SEED, B))      # percent of reasoning tokens

def random_at_matched_acc(S):
    """Descriptive: tokens a uniform random router saves when it reaches CLAUDE-ROUTE's accuracy, s* = (R - C) / (R - G) clipped to
    [0, 1] (R always reasoning, C CLAUDE-ROUTE, G tuned gut). 100 when the gut is at least as accurate as reasoning. Same draws."""
    W = M.cluster_weights(S.qcluster.values, B, SEED); wm = lambda x: (W * x).sum(1) / np.maximum(W.sum(1), 1e-12)  # noqa: E731
    def s_of(r, c, g):
        d = r - g; return np.where(d > 0, np.clip((r - c) / np.where(d > 0, d, 1), 0, 1), 1.0)
    r, c, g = (S[k].values for k in ("ok_ALWAYS-R", "ok_CLAUDE-ROUTE", "ok_TUNED-GUT"))
    pt0 = float(s_of(np.array([r.mean()]), np.array([c.mean()]), np.array([g.mean()]))[0])
    v = s_of(wm(r), wm(c), wm(g)); return pt((pt0, float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))))

def routing(S, name):
    q = S.qcluster.values; r = dict(group=name, n_rows=len(S), n_items=S.item_key.nunique(), n_q=S.qcluster.nunique())
    for p in POL: r["acc_" + p] = pt(K.boot(S["ok_" + p].values, q, SEED, B))
    for p in ("CLAUDE-ROUTE", "METADATA", "RANDOM", "TUNED-GUT", "ORACLE-SUBSET"):
        r[p + "_minus_ALWAYS"] = pt(K.boot((S["ok_" + p] - S["ok_ALWAYS-R"]).values, q, SEED, B))
    r["CLAUDE_minus_RANDOM"] = pt(K.boot((S["ok_CLAUDE-ROUTE"] - S["ok_RANDOM"]).values, q, SEED, B))
    r["CLAUDE_minus_METADATA"] = pt(K.boot((S["ok_CLAUDE-ROUTE"] - S["ok_METADATA"]).values, q, SEED, B))
    r["tokens_saved_CLAUDE"] = tok_share(S, "skip_claude"); r["tokens_saved_RANDOM"] = tok_share(S, "skip_random")
    r["tokens_saved_METADATA"] = tok_share(S, "skip_meta"); r["tokens_saved_ORACLE"] = tok_share(S, "skip_oracle")
    r["random_tokens_saved_at_CLAUDE_acc"] = random_at_matched_acc(S)
    r["calls_saved_CLAUDE"] = round(100 * float(S.skip_claude.mean()), 1); r["calls_saved_METADATA"] = round(100 * float(S.skip_meta.mean()), 1)
    r["share_holistic_items"] = round(100 * float(S.drop_duplicates("item_key").skip_claude.mean()), 1)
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
    r = routing(T, "pooled"); d = r["CLAUDE-ROUTE_minus_ALWAYS"]; dr = r["CLAUDE_minus_RANDOM"]; tok = r["tokens_saved_CLAUDE"]
    A = "holds" if d[1] >= -1.0 else ("fails" if d[2] < -1.0 else "unresolved")
    Bv = "beats" if dr[1] > 0 else ("worse" if dr[2] < 0 else "unresolved")
    rm = routing(T[T.bench.isin(MIXED_TYPE)], "mixed_type"); dm = rm["CLAUDE_minus_METADATA"]
    Mv = "beats" if dm[1] > 0 else ("worse" if dm[2] < 0 else "unresolved")
    return dict(A_within_1pt=A, claude_minus_always=d, B_vs_random=Bv, claude_minus_random=dr, tokens_saved=tok,
                C_saves_30pct=bool(tok[0] >= 30.0), random_tokens_saved_at_claude_acc=r["random_tokens_saved_at_CLAUDE_acc"],
                routing_works=bool(A == "holds" and Bv == "beats"),
                secondary_vs_metadata_on_mixed_type=Mv, claude_minus_metadata_mixed_type=dm)


# ------------------------------------------------------------------------------------------- reliability, hand checks
def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b)); po = float((a == b).mean())
    pe = sum(float((a == c).mean()) * float((b == c).mean()) for c in cats); return po, (po - pe) / (1 - pe) if pe < 1 else np.nan

def reliability(L, qa_path=f"{P}/labels/QA.jsonl"):
    if not os.path.exists(qa_path): return dict(note="no QA labels")
    Q = read_labels(qa_path); J = Q.merge(L, on="uid", suffixes=("_qa", "_first"))
    if not len(J): return dict(note="no shared uids")
    two = lambda s: np.where(s == "HOLISTIC", "HOLISTIC", "REASONING")  # noqa: E731
    a3, k3 = kappa(J.label_first, J.label_qa); a2, k2 = kappa(two(J.label_first), two(J.label_qa))
    return dict(n=len(J), agree_2way=round(a2, 4), kappa_2way=round(k2, 4), agree_3way=round(a3, 4), kappa_3way=round(k3, 4),
                kappa_below_0_5=bool(k2 < 0.5), confusion=pd.crosstab(J.label_first, J.label_qa).to_dict())

def handcheck(T, n=20):
    """Per benchmark, the n units with the smallest sha256("BRIEF43:HC:<uid>"), with label and text, for a reader to check by hand."""
    I = pd.read_parquet(f"{P}/items.parquet").drop_duplicates("uid").set_index("uid")
    U = T.drop_duplicates(["bench", "uid"])[["bench", "uid", "label"]].copy()
    U["k"] = [hashlib.sha256(f"BRIEF43:HC:{u}".encode()).hexdigest() for u in U.uid]
    H = U.sort_values("k").groupby("bench").head(n).sort_values(["bench", "k"])
    H["question"] = H.uid.map(I.question).str[:600]; H["answer"] = H.uid.map(I.answer).fillna("").str[:400]
    return H.drop(columns="k")


# ------------------------------------------------------------------------------------------- run
def _trunc():
    U = pd.read_parquet(f"{P}/build/units.parquet"); return set(U[U.q_trunc | U.a_trunc].uid)

def run(L, tag="", write=True):
    T = frame(L)
    pooled = split_table(T); by_bench = split_table(T, "bench"); by_juror = split_table(T, "juror")
    rout = pd.DataFrame([routing(T, "pooled"), routing(T[T.bench.isin(MIXED_TYPE)], "mixed_type (felm, rmbench)")]
                        + [routing(G, f"bench:{b}") for b, G in T.groupby("bench")]
                        + [routing(G, f"source:{s}") for s, G in T.groupby("source")]
                        + [routing(G, f"juror:{j}") for j, G in T.groupby("juror")])
    TL = frame(L, rcol="r_low", tokcol="low_tokens")             # C1 only: low effort as the reasoning arm
    sens = pd.DataFrame([
        dict(check="without truncated units", **{k: v for k, v in routing(T[~T.uid.isin(_trunc())], "x").items() if k != "group"}),
        dict(check="C1 only, low effort as the reasoning arm", **{k: v for k, v in routing(TL, "x").items() if k != "group"}),
        dict(check="benchmarks weighted equally", CLAUDE_minus_ALWAYS_eq=equal_weight(T, "ok_CLAUDE-ROUTE", "ok_ALWAYS-R"),
             CLAUDE_minus_RANDOM_eq=equal_weight(T, "ok_CLAUDE-ROUTE", "ok_RANDOM"),
             CLAUDE_minus_METADATA_eq=equal_weight(T, "ok_CLAUDE-ROUTE", "ok_METADATA"))])
    cells = T.groupby(["source", "juror", "bench", "subset", "meta_class"]).agg(
        rows=("uid", "size"), share_holistic=("skip_claude", "mean"), share_mixed=("label", lambda s: (s == "MIXED").mean()),
        acc_always=("ok_ALWAYS-R", "mean"), acc_tuned=("ok_TUNED-GUT", "mean"), acc_claude=("ok_CLAUDE-ROUTE", "mean"),
        acc_meta=("ok_METADATA", "mean"), acc_random=("ok_RANDOM", "mean"), tokens=("tok", "sum")).reset_index()
    summ = dict(n_test_rows=len(T), unlabelled_rows=int(T.unlabelled.sum()), unlabelled_items=int(T[T.unlabelled].item_key.nunique()),
                unlabelled_share=round(float(T.unlabelled.mean()), 4), bars=bars(T))
    if write:
        os.makedirs(OUT, exist_ok=True)
        pooled.to_csv(f"{OUT}/ana_pooled{tag}.csv", index=False); by_bench.to_csv(f"{OUT}/ana_by_bench{tag}.csv", index=False)
        by_juror.to_csv(f"{OUT}/ana_by_juror{tag}.csv", index=False); rout.to_csv(f"{OUT}/ana_routing{tag}.csv", index=False)
        sens.to_csv(f"{OUT}/ana_sens{tag}.csv", index=False); cells.to_csv(f"{OUT}/ana_cells{tag}.csv", index=False)
        handcheck(T).to_csv(f"{OUT}/ana_handcheck{tag}.csv", index=False)
        json.dump(summ, open(f"{OUT}/ana_summary{tag}.json", "w"), indent=1)
    return dict(T=T, pooled=pooled, by_bench=by_bench, routing=rout, sens=sens, cells=cells, summary=summ)


def selftest():
    """Synthetic labels only (no file in R/labels/ is read). Writes R/analysis/selftest.txt."""
    R = pd.read_parquet(f"{P}/reads.parquet"); U = R[R.in_primary & (R.split == "test")].drop_duplicates("uid")
    msgs, oks = [], []
    # (1) labels copying the metadata class (HOL -> HOLISTIC) give CLAUDE-ROUTE == METADATA on uids with one class
    mc = R[R.in_primary & (R.split == "test")].groupby("uid").meta_class.agg(lambda s: set(s))
    one = mc[mc.map(len) == 1]; L1 = pd.DataFrame(dict(uid=one.index, label=np.where(one.map(lambda s: "HOL" in s), "HOLISTIC", "REASONING")))
    T1 = frame(L1); ok = bool((T1[T1.uid.isin(one.index)]["CLAUDE-ROUTE"] == T1[T1.uid.isin(one.index)]["METADATA"]).all())
    oks.append(ok); msgs.append(f"(1) CLAUDE == METADATA when labels copy the metadata class: {ok} (uids with two classes: {int((mc.map(len) > 1).sum())})")
    # (2) all REASONING -> ALWAYS-R, 0 tokens saved, RANDOM == ALWAYS-R
    T2 = frame(pd.DataFrame(dict(uid=U.uid, label="REASONING")))
    ok = bool((T2["CLAUDE-ROUTE"] == T2["ALWAYS-R"]).all() and T2.skip_claude.sum() == 0 and np.allclose(T2.ok_RANDOM, T2["ok_ALWAYS-R"]))
    oks.append(ok); msgs.append(f"(2) all REASONING -> CLAUDE == ALWAYS-R == RANDOM, 0 saved: {ok}")
    # (3) all HOLISTIC -> TUNED-GUT, RANDOM == TUNED-GUT
    T3 = frame(pd.DataFrame(dict(uid=U.uid, label="HOLISTIC")))
    ok = bool((T3["CLAUDE-ROUTE"] == T3["TUNED-GUT"]).all() and np.allclose(T3.ok_RANDOM, T3["ok_TUNED-GUT"]))
    oks.append(ok); msgs.append(f"(3) all HOLISTIC -> CLAUDE == TUNED-GUT == RANDOM: {ok}")
    # (4) tuned gut and reasoned verdicts equal the sources' frozen outputs
    c1 = pd.read_csv("overturn/gutpaper/promote/C1/out/rows.csv"); c3 = pd.read_csv("overturn/gutpaper/promote/C3/out/frame.csv")
    a = T2[T2.source == "C1"].merge(c1, left_on=["juror", "item_id"], right_on=["judge", "id"])
    b = T2[T2.source == "C3"].merge(c3, left_on="item_id", right_on="id")
    ok = bool(len(a) == 1440 and (a.tuned_x == a.tuned_y).all() and (a.r_ == a.med_v).all() and len(b) == 330
              and (b.tuned == b.f_gut).all() and (b.r_ == b.f_rsn).all())
    oks.append(ok); msgs.append(f"(4) tuned gut and reasoned verdict equal C1 rows.csv (1,440) and C3 frame.csv (330, gut at cut 0): {ok}")
    # (5) headline accuracies equal the sources' results.json
    r1 = json.load(open("overturn/gutpaper/promote/C1/out/results.json")); r3 = json.load(open("overturn/gutpaper/promote/C3/out/results.json"))
    acc1 = round(100 * a["ok_ALWAYS-R"].mean(), 1); tg1 = round(100 * a["ok_TUNED-GUT"].mean(), 1)
    acc3 = round(100 * b["ok_ALWAYS-R"].mean(), 1); g3 = round(100 * b["ok_TUNED-GUT"].mean(), 1)
    ok = bool(abs(acc1 - 78.3) < 0.051 and abs(tg1 - 68.8) < 0.051 and abs(acc3 - 100 * r3["acc"]["frontier_rsn"]) < 0.051
              and abs(g3 - 100 * r3["acc"]["frontier_gut"]) < 0.051)
    oks.append(ok); msgs.append(f"(5) C1 ALWAYS-MED {acc1} (CONF.md 78.3), C1 tuned gut {tg1} (68.8); C3 reasoned {acc3} "
                                f"({round(100 * r3['acc']['frontier_rsn'], 1)}), C3 gut {g3} ({round(100 * r3['acc']['frontier_gut'], 1)}): {ok}")
    # (6) random labels: RANDOM's expected tokens saved equal CLAUDE-ROUTE's in every cell; every table runs
    rng = np.random.default_rng(7); Lr = pd.DataFrame(dict(uid=U.uid, label=rng.choice(LABELS, len(U), p=[0.5, 0.35, 0.15])))
    T6 = frame(Lr); g = T6.assign(a=T6.tok * T6.skip_claude, b=T6.tok * T6.skip_random).groupby("rcell")[["a", "b"]].sum()
    ok6 = bool(np.allclose(g.a, g.b)); res = run(Lr, write=False)
    oks.append(ok6); msgs.append(f"(6) RANDOM tokens saved == CLAUDE tokens saved per cell: {ok6}; random-label smoke run: {json.dumps(res['summary'])}")
    msgs.append(f"SELFTEST {'PASS' if all(oks) else 'FAIL'}")
    open(f"{P}/analysis/selftest.txt", "w").write("\n".join(msgs) + "\n"); print("\n".join(msgs)); return all(oks)


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    L = read_labels(); res = run(L); rel = reliability(L)
    json.dump(rel, open(f"{OUT}/ana_reliability.json", "w"), indent=1, default=str)
    print(json.dumps(res["summary"], indent=1)); print(json.dumps(rel, indent=1, default=str))
