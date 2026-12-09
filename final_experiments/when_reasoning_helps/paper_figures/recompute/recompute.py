"""BRIEF47 recomputes (agent RCMP, Nov 30, 2026). $0: saved data only, no model call.
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/recompute.py [--test]
--test runs only the unit tests (reproduce frozen numbers) and stops.

Every new cut here is POST HOC unless a frozen protocol covers it. Labels per output are in RECOMPUTE.md and in a `status` column.
Conventions (from the frozen code): 95% question-cluster bootstrap, K.boot over qcluster, B = 2,000, seed 0; class contrasts use
K.contrast (each group resampled on its own, seeds 0 and 1); token shares use K.ratio. Points, not fractions."""
import importlib.util, json, os, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../interp_oct17"))
OUT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path)); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); os.chdir(ROOT); return m


CR = load("cr_frozen", "overturn/checkroute/analysis/frozen.py")    # BRIEF33, frozen, imported unchanged
TR = load("tr_frozen", "overturn/freshroute/R/analysis/frozen.py")  # BRIEF43 Track R, frozen, imported unchanged
K = CR.K; M = K.M; B = 2000; SEED = 0
pt = lambda t, k=100: [round(k * float(v), 2) for v in t]  # noqa: E731
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.append(s)


def boot(x, q): return pt(K.boot(np.asarray(x, float), np.asarray(q), SEED, B))
def contrast(x, q, a, h): return pt(K.contrast(np.asarray(x, float), np.asarray(q), a, h, B)[0]) if (a.any() and h.any()) else [np.nan] * 3
def tok_share(tok, skip, q): return pt(K.ratio(tok * skip, tok, np.asarray(q), SEED, B))
def lit(s): return [float(v) for v in str(s).strip("[]").split(",")]
def close(a, b, tol=0.011): return bool(np.allclose(np.asarray(a, float), np.asarray(b, float), atol=tol, equal_nan=True))


# ======================================================================================== data
def checkroute_frame():
    T = CR.frame(CR.read_labels())
    T["gain"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]; T["tok"] = T.rsn_tokens.fillna(0).astype(float)
    return T


def trackr_frame():
    T = TR.frame(TR.read_labels()); T["gain"] = T["ok_ALWAYS-R"] - T["ok_TUNED-GUT"]; return T


def c1_rows():
    d = pd.read_csv("overturn/gutpaper/promote/C1/out/rows.csv")
    d["ok_tuned"] = (d.tuned == d.gold).astype(float); d["ok_med"] = (d.med_v == d.gold).astype(float)
    d["ok_low"] = (d.low_v == d.gold).astype(float); return d


def c3_rows():
    f = pd.read_csv("overturn/gutpaper/promote/C3/out/frame.csv"); f = f[f.role == "scored"].copy()
    f["ok_gut"] = (f.f_gut == f.gold).astype(float); f["ok_rsn"] = (f.f_rsn == f.gold).astype(float); return f


# ======================================================================================== unit tests
def unit_tests(T, TT, C1, C3):
    ok = []
    # (1) checkroute frozen pooled table and routing row, from the same frame()
    P = pd.read_csv("overturn/checkroute/data/ana_pooled.csv").set_index("klass")
    mine = CR.split_table(T).set_index("klass")
    for k in ("HOLISTIC", "REASONING", "MIXED"):
        same = close(lit(mine.loc[k, "gain"]), lit(P.loc[k, "gain"])); ok.append(same)
        log(f"T1 checkroute pooled gain {k}: ours {mine.loc[k, 'gain']} frozen {P.loc[k, 'gain']} match {same}")
    R0 = pd.read_csv("overturn/checkroute/data/ana_routing.csv").set_index("group").loc["pooled"]
    r = CR.routing(T, "pooled")
    for c in ("CLAUDE-ROUTE_minus_ALWAYS", "tokens_saved_CLAUDE"):
        same = close(r[c], lit(R0[c])); ok.append(same); log(f"T1 checkroute {c}: ours {r[c]} frozen {R0[c]} match {same}")
    # (2) my RANDOM-CELL reproduces Track R's frozen RANDOM exactly on Track R's frame
    TT2 = TT.copy(); TT2["skip_claude2"] = TT2.skip_claude
    p = random_cell_p(TT2, "skip_claude2", "tok")
    same = bool(np.allclose(p.values, TT.p_rand.values)); ok.append(same); log(f"T2 RANDOM-CELL p equals Track R p_rand on all {len(TT)} rows: {same}")
    R1 = pd.read_csv("overturn/freshroute/R/out/ana_routing.csv").set_index("group").loc["pooled"]
    ours = boot(TT["ok_CLAUDE-ROUTE"] - ((1 - p) * TT["ok_ALWAYS-R"] + p * TT["ok_TUNED-GUT"]), TT.qcluster)
    same = close(ours, lit(R1["CLAUDE_minus_RANDOM"])); ok.append(same)
    log(f"T2 Track R CLAUDE - RANDOM: ours {ours} frozen {R1['CLAUDE_minus_RANDOM']} match {same}")
    # (3) C1 denominator guard and HOL control (CONF.md): medium - tuned gut
    for k, ref in (("CHECK", [18.11, 13.66, 22.54]), ("HOL", [1.56, -3.11, 5.64])):
        S = C1[C1.klass == k]; v = boot(S.ok_med - S.ok_tuned, S.q); same = close(v, ref); ok.append(same)
        log(f"T3 C1 medium - tuned gut {k}: ours {v} CONF {ref} match {same}")
    # (4) C3 frontier gain by metadata class (results.json)
    J = json.load(open("overturn/gutpaper/promote/C3/out/results.json"))["frontier_gain"]
    for k in ("CHECK", "HOL", "OTHER"):
        S = C3[C3.mcls == k]; v = boot(S.ok_rsn - S.ok_gut, S.qid); same = close(v, pt(J[k]["gain"])); ok.append(same)
        log(f"T4 C3 frontier gain {k}: ours {v} results.json {pt(J[k]['gain'])} match {same}")
    v = contrast((C3.ok_rsn - C3.ok_gut).values, C3.qid.values, (C3.mcls == "CHECK").values, (C3.mcls == "HOL").values)
    same = close(v, pt(J["CHECK_minus_HOL"])); ok.append(same); log(f"T4 C3 CHECK - HOL: ours {v} frozen {pt(J['CHECK_minus_HOL'])} match {same}")
    # (5) Track R pooled gains by class
    P2 = pd.read_csv("overturn/freshroute/R/out/ana_pooled.csv").set_index("klass")
    mine2 = TR.split_table(TT).set_index("klass")
    for k in ("HOLISTIC", "REASONING", "MIXED"):
        same = close(lit(mine2.loc[k, "gain"]), lit(P2.loc[k, "gain"])); ok.append(same)
        log(f"T5 Track R pooled gain {k}: ours {mine2.loc[k, 'gain']} frozen {P2.loc[k, 'gain']} match {same}")
    # (5b) every per-benchmark gain in both frozen ana_by_bench.csv files (HOLISTIC, REASONING incl. MIXED, MIXED)
    for nm, X, f in (("checkroute", T, "overturn/checkroute/data/ana_by_bench.csv"), ("Track R", TT, "overturn/freshroute/R/out/ana_by_bench.csv")):
        Fz = pd.read_csv(f); Fz = Fz[Fz.klass.isin(CLS) & Fz.gain.notna()]; n_ok = 0
        for _, r in Fz.iterrows():
            G = X[X.bench == r.group]; S = G[G.label == "MIXED"] if r.klass == "MIXED" else G[(G.label == "HOLISTIC") == (r.klass == "HOLISTIC")]
            n_ok += close(boot(S.gain, S.qcluster), lit(r.gain))
        same = n_ok == len(Fz); ok.append(same); log(f"T5b {nm} per-benchmark gains match frozen ana_by_bench: {n_ok} of {len(Fz)}")
    # (6) synthetic: if p = 0 everywhere RANDOM == ALWAYS-R; if Claude skips everything RANDOM-CELL == TUNED-GUT
    Z = T.copy(); Z["sk"] = 0.0; p0 = random_cell_p(Z, "sk", "tok"); Z["sk"] = 1.0; p1 = random_cell_p(Z, "sk", "tok")
    same = bool((p0 == 0).all() and (p1 == 1).all()); ok.append(same); log(f"T6 synthetic p=0 and p=1 limits: {same}")
    allok = all(ok); log(f"UNIT TESTS {'PASS' if allok else 'FAIL'} ({sum(ok)} of {len(ok)})"); return allok


# ======================================================================================== (1) random routing at matched savings
def random_cell_p(T, skipcol, tokcol):
    """Track R's frozen RANDOM definition (R/PROTOCOL.md): per source x judge x benchmark cell, p = share of that cell's reasoning
    tokens the router saves (share of calls if the cell has no tokens). Expected tokens saved equal the router's in every cell."""
    rc = T.source.astype(str) + "|" + T.juror.astype(str) + "|" + T.bench.astype(str)
    sv = T.assign(s=T[tokcol] * T[skipcol], rc=rc).groupby("rc")[["s", tokcol]].sum()
    p = (sv.s / sv[tokcol].where(sv[tokcol] > 0)).fillna(0.0); pc = T.assign(rc=rc).groupby("rc")[skipcol].mean()
    p = p.where(sv[tokcol] > 0, pc); return rc.map(p).astype(float)


def part1(T):
    T = T.copy()
    T["p_cell"] = random_cell_p(T, "skip_claude", "tok")
    pg = float((T.tok * T.skip_claude).sum() / T.tok.sum()); T["p_glob"] = pg
    for c in ("cell", "glob"): T[f"ok_RND_{c}"] = (1 - T[f"p_{c}"]) * T["ok_ALWAYS-R"] + T[f"p_{c}"] * T["ok_TUNED-GUT"]
    # tokens-weighted random draws at the item level within each benchmark are the auditor's version; ours matches tokens per cell
    rows = []
    groups = [("pooled", T), ("topic_failed", T[T.bench.isin(CR.TOPIC_FAILED)])] + [(b, G) for b, G in T.groupby("bench")]
    for name, S in groups:
        q = S.qcluster.values
        r = dict(group=name, n_rows=len(S), n_q=S.qcluster.nunique(),
                 acc_ALWAYS=boot(S["ok_ALWAYS-R"], q), acc_CLAUDE=boot(S["ok_CLAUDE-ROUTE"], q),
                 acc_RND_cell=boot(S.ok_RND_cell, q), acc_RND_glob=boot(S.ok_RND_glob, q), acc_TUNED=boot(S["ok_TUNED-GUT"], q),
                 CLAUDE_minus_ALWAYS=boot(S["ok_CLAUDE-ROUTE"] - S["ok_ALWAYS-R"], q),
                 RND_cell_minus_ALWAYS=boot(S.ok_RND_cell - S["ok_ALWAYS-R"], q), RND_glob_minus_ALWAYS=boot(S.ok_RND_glob - S["ok_ALWAYS-R"], q),
                 CLAUDE_minus_RND_cell=boot(S["ok_CLAUDE-ROUTE"] - S.ok_RND_cell, q), CLAUDE_minus_RND_glob=boot(S["ok_CLAUDE-ROUTE"] - S.ok_RND_glob, q),
                 tokens_saved_CLAUDE=tok_share(S.tok.values, S.skip_claude.values, q),
                 tokens_saved_RND_cell=tok_share(S.tok.values, S.p_cell.values, q), tokens_saved_RND_glob=tok_share(S.tok.values, S.p_glob.values, q),
                 random_tokens_saved_at_CLAUDE_acc=TR.random_at_matched_acc(S))
        rows.append(r)
    D = pd.DataFrame(rows); D.insert(1, "status", "post hoc (Track R RANDOM definition applied to BRIEF33 data)")
    D.to_csv(f"{OUT}/r1_random_routing.csv", index=False)
    # sampled random router (one realized router per draw, per-row Bernoulli with the cell's p): how much the expected value hides
    rng = np.random.default_rng(20261130); n = len(T); okr = T["ok_ALWAYS-R"].values; okt = T["ok_TUNED-GUT"].values
    okc = T["ok_CLAUDE-ROUTE"].values; tok = T.tok.values; diffs, saved = [], []
    for _ in range(1000):
        m = rng.random(n) < T.p_cell.values; diffs.append(100 * (okc - np.where(m, okt, okr)).mean()); saved.append(100 * (tok * m).sum() / tok.sum())
    S = dict(draws=1000, seed=20261130, claude_minus_sampled_random_mean=round(float(np.mean(diffs)), 2),
             claude_minus_sampled_random_2_5_97_5=[round(float(np.percentile(diffs, 2.5)), 2), round(float(np.percentile(diffs, 97.5)), 2)],
             share_draws_claude_better=round(float(np.mean(np.array(diffs) > 0)), 3),
             tokens_saved_mean=round(float(np.mean(saved)), 2), tokens_saved_2_5_97_5=[round(float(np.percentile(saved, 2.5)), 2), round(float(np.percentile(saved, 97.5)), 2)],
             p_global=round(100 * pg, 2), note="randomization spread only, no resampling of questions")
    json.dump(S, open(f"{OUT}/r1_random_sampled.json", "w"), indent=1)
    log("R1 pooled:", D.iloc[0].drop(["status"]).to_dict()); log("R1 topic_failed:", D.iloc[1].drop(["status"]).to_dict()); log("R1 sampled:", S)
    return D, S


# ======================================================================================== (2) REASONING alone vs MIXED vs HOLISTIC
CLS = ("REASONING", "MIXED", "HOLISTIC")


def three_way(T, groups, status, src):
    rows = []
    for name, G in groups:
        x = G.gain.values; q = G.qcluster.values; lab = G.label.values
        for k in CLS + ("REASONING+MIXED",):
            m = (lab != "HOLISTIC") if k == "REASONING+MIXED" else (lab == k)
            S = G[m]
            if not m.any(): rows.append(dict(source=src, group=name, klass=k, n_rows=0, status=status)); continue
            rows.append(dict(source=src, group=name, klass=k, n_rows=int(m.sum()), n_items=S.item_key.nunique(), n_q=S.qcluster.nunique(),
                             tuned=boot(S["ok_TUNED-GUT"], S.qcluster), reasoned=boot(S["ok_ALWAYS-R"], S.qcluster),
                             gain=boot(S.gain, S.qcluster), status=status))
        for a_, h_ in (("REASONING", "HOLISTIC"), ("REASONING", "MIXED"), ("MIXED", "HOLISTIC")):
            rows.append(dict(source=src, group=name, klass=f"{a_}-minus-{h_} gain", gain=contrast(x, q, lab == a_, lab == h_), status=status))
    return pd.DataFrame(rows)


def stratified(T, a_, h_, min_items=50):
    """Within-benchmark contrast of reasoning's gain, class a_ minus class h_: row-weighted mean of per-benchmark differences over
    benchmarks with >= min_items items in each class; one question-cluster bootstrap over all rows (seed 0, B = 2,000), computed at
    the cluster level (same draws as M.cluster_weights)."""
    keep = [b for b, G in T.groupby("bench") if G[G.label == a_].item_key.nunique() >= min_items and G[G.label == h_].item_key.nunique() >= min_items]
    S = T[T.bench.isin(keep) & T.label.isin([a_, h_])].copy()
    qs, col = np.unique(S.qcluster.values, return_inverse=True); rng = np.random.default_rng(SEED)
    Wq = np.zeros((B + 1, len(qs))); Wq[0] = 1
    for b in range(1, B + 1): np.add.at(Wq[b], rng.choice(len(qs), len(qs)), 1)
    num = np.zeros(B + 1); den = 0.0
    for b in keep:
        mb = (S.bench == b).values; nb = int(mb.sum())
        def wm(mask):
            sx = np.bincount(col[mask], weights=S.gain.values[mask], minlength=len(qs)); sn = np.bincount(col[mask], minlength=len(qs)).astype(float)
            return (Wq @ sx) / np.maximum(Wq @ sn, 1e-12)
        num += nb * (wm(mb & (S.label == a_).values) - wm(mb & (S.label == h_).values)); den += nb
    v = num / den; return pt(M.ci(v)), keep


def part2(T, TT):
    g1 = ([("pooled", T), ("sens:without legalbench", T[T.bench != "legalbench"]), ("sens:without bff", T[T.bench != "bff"]),
           ("sens:gpt-oss and q36 only", T[T.juror != "nemoS"])]
          + [(b, G) for b, G in T.groupby("bench")] + [(f"juror:{j}", G) for j, G in T.groupby("juror")])
    A = three_way(T, g1, "post hoc (REASONING alone not in the BRIEF33 protocol; MIXED alone and REASONING+MIXED are frozen outputs)", "saved 14 benchmarks (BRIEF33)")
    TT = TT.copy(); TT["src"] = np.where(TT.juror == "gpt-5.4-mini", "C3", "C1")
    g2 = [("pooled", TT)] + [(f"judge:{j}", G) for j, G in TT.groupby("juror")] + [(b, G) for b, G in TT.groupby("bench")]
    Bt = three_way(TT, g2, "post hoc (REASONING alone not in the Track R protocol; MIXED alone and REASONING+MIXED are frozen outputs)", "fresh 6 benchmarks (Track R)")
    D = pd.concat([A, Bt], ignore_index=True); D.to_csv(f"{OUT}/r2_three_way.csv", index=False)
    st = []
    for src, X in (("saved 14 benchmarks (BRIEF33)", T), ("fresh 6 benchmarks (Track R)", TT)):
        for mi in (50, 20):
            for a_, h_ in (("REASONING", "HOLISTIC"), ("REASONING", "MIXED"), ("MIXED", "HOLISTIC")):
                v, keep = stratified(X, a_, h_, mi); st.append(dict(source=src, min_items=mi, contrast=f"{a_}-minus-{h_}", within_bench=v, benches=" ".join(keep),
                                                                 n_benches=len(keep), status="post hoc"))
    S = pd.DataFrame(st); S.to_csv(f"{OUT}/r2_within_bench.csv", index=False)
    for _, r in D[(D.group == "pooled") | D.group.str.startswith("sens")].iterrows(): log("R2", r.source, r.group, r.klass, r.get("n_rows"), r.gain)
    for _, r in S.iterrows(): log("R2 within", r.source, r.min_items, r.contrast, r.within_bench, r.benches)
    return D, S


# ======================================================================================== (3) figure CSVs
def fig_csvs(T, TT, C1, C3, D2):
    # F1: per-benchmark gain by class, saved 14 (2-way frozen + 3-way post hoc), fresh Track R (Claude), C1 and C3 (metadata)
    rows = []
    for _, r in D2[(D2.group != "pooled") & ~D2.group.str.contains(":") & ~D2.klass.str.contains("minus")].iterrows():  # benchmarks only
        if not r.n_rows: continue
        frozen = r.klass in ("HOLISTIC", "REASONING+MIXED", "MIXED")
        rows.append(dict(panel=r.source, bench=r.group, klass=r.klass, labels="Claude", gut="tuned, 30 labels", n_rows=int(r.n_rows),
                         gain=r.gain[0], lo=r.gain[1], hi=r.gain[2], status="frozen output, recomputed" if frozen else "post hoc"))
    for (b, k), S in C1.groupby(["bench", "klass"]):
        v = boot(S.ok_med - S.ok_tuned, S.q)
        rows.append(dict(panel="fresh gpt-oss (C1)", bench=b, klass=k, labels="metadata", gut="tuned, 30 labels", n_rows=len(S), gain=v[0], lo=v[1], hi=v[2], status="post hoc (per benchmark x class)"))
    for (b, k), S in C3.groupby(["bench", "mcls"]):
        v = boot(S.ok_rsn - S.ok_gut, S.qid)
        rows.append(dict(panel="frontier gpt-5.4-mini (C3)", bench=b, klass=k, labels="metadata", gut="untuned, cut 0", n_rows=len(S), gain=v[0], lo=v[1], hi=v[2], status="post hoc (per benchmark x class)"))
    F1 = pd.DataFrame(rows); F1.to_csv(f"{OUT}/fig_gain_by_bench_class.csv", index=False)

    # F2: pooled replications, one row per (panel, judge, class)
    rows = []
    def add(panel, judge, k, x, q, labels, gut, status, n=None):
        v = boot(x, q); rows.append(dict(panel=panel, judge=judge, klass=k, labels=labels, gut=gut, n_rows=int(n if n is not None else len(x)), gain=v[0], lo=v[1], hi=v[2], status=status))
    for k in ("HOLISTIC", "MIXED", "REASONING", "REASONING+MIXED"):
        for j, G in [("all", T)] + list(T.groupby("juror")):
            S = G[G.label != "HOLISTIC"] if k == "REASONING+MIXED" else G[G.label == k]
            frozen = j == "all" and k != "REASONING"
            add("saved 14 benchmarks", j, k, S.gain, S.qcluster, "Claude", "tuned, 30 labels", "frozen output, recomputed" if frozen else "post hoc")
    for k in ("HOLISTIC", "MIXED", "REASONING", "REASONING+MIXED"):
        for j, G in [("all", TT)] + list(TT.groupby("juror")):
            S = G[G.label != "HOLISTIC"] if k == "REASONING+MIXED" else G[G.label == k]
            frozen = k != "REASONING" and (j == "all" or k != "MIXED")
            add("fresh 6 benchmarks, Claude labels (Track R)", j, k, S.gain, S.qcluster, "Claude",
                "untuned, cut 0" if j == "gpt-5.4-mini" else ("mixed: tuned for gpt-oss, cut 0 for gpt-5.4-mini" if j == "all" else "tuned, 30 labels"),
                "frozen output, recomputed" if frozen else "post hoc")
    for k in ("CHECK", "HOL", "OTHER"):
        for j, G in [("all", C1)] + list(C1.groupby("judge")):
            S = G[G.klass == k]; frozen = j == "all" and k in ("CHECK", "HOL")
            add("fresh gpt-oss (C1)", j, k, S.ok_med - S.ok_tuned, S.q, "metadata", "tuned, 30 labels", "frozen (C1 CONF)" if frozen else "post hoc")
        S = C3[C3.mcls == k]; add("frontier gpt-5.4-mini (C3)", "gpt-5.4-mini", k, S.ok_rsn - S.ok_gut, S.qid, "metadata", "untuned, cut 0", "frozen secondary (C3 CONF)")
    F2 = pd.DataFrame(rows)
    v = contrast((C3.ok_rsn - C3.ok_gut).values, C3.qid.values, (C3.mcls == "CHECK").values, (C3.mcls == "HOL").values)
    v1 = contrast((C1.ok_med - C1.ok_tuned).values, C1.q.values, (C1.klass == "CHECK").values, (C1.klass == "HOL").values)
    F2 = pd.concat([F2, pd.DataFrame([dict(panel="frontier gpt-5.4-mini (C3)", judge="gpt-5.4-mini", klass="CHECK-minus-HOL", labels="metadata", gut="untuned, cut 0", gain=v[0], lo=v[1], hi=v[2], status="frozen secondary (C3 CONF)"),
                                      dict(panel="fresh gpt-oss (C1)", judge="all", klass="CHECK-minus-HOL", labels="metadata", gut="tuned, 30 labels", gain=v1[0], lo=v1[1], hi=v1[2], status="post hoc")])], ignore_index=True)
    F2.to_csv(f"{OUT}/fig_replications.csv", index=False)

    # F3: difficulty by class, gutaxes Stage A held-out half (frozen output a_shape.csv, reformatted only)
    A = pd.read_csv("overturn/gutaxes/A/out/a_shape.csv"); rows = []
    for _, r in A.iterrows():
        for mname in ("tuned", "reasoned", "gain"):
            v = lit(r[mname]); rows.append(dict(klass=r.klass, difficulty=r["diff"], n_rows=int(r.n_rows), n_items=int(r.n_items), metric=mname, point=v[0], lo=v[1], hi=v[2],
                                                gain_share_of_gut_errors=r.gain_share_of_gut_errors, status="frozen output (BRIEF34 Stage A, held-out half), reformatted"))
    pd.DataFrame(rows).to_csv(f"{OUT}/fig_difficulty_by_class.csv", index=False)

    # F4: with and without the expert reference, gutaxes Stage B (frozen b_conf_summary.json, reformatted only)
    J = json.load(open("overturn/gutaxes/B/out/b_conf_summary.json")); rows = []
    def blk(slice_, name, d):
        for mname in ("acc_G0", "acc_R0", "acc_G1", "acc_R1", "gain0", "gain1", "A", "G1_R1"):
            if mname in d: rows.append(dict(slice=slice_, name=name, n_rows=d.get("n"), n_q=d.get("n_q"), metric=mname, point=d[mname][0], lo=d[mname][1], hi=d[mname][2],
                                            status="frozen output (BRIEF34 Stage B, confirmation set), reformatted"))
    blk("pooled", "all", J["pooled"])
    for sl in ("by_family", "by_bench", "by_juror", "by_chk"):
        for nm, d in J.get(sl, {}).items(): blk(sl, nm, d)
    pd.DataFrame(rows).to_csv(f"{OUT}/fig_reference.csv", index=False)
    log("F1 rows", len(F1), "F2 rows", len(F2), "F3 rows", len(A) * 3, "F4 rows", len(rows))
    return F1, F2


if __name__ == "__main__":
    T = checkroute_frame(); TT = trackr_frame(); C1 = c1_rows(); C3 = c3_rows()
    log(f"frames: checkroute {len(T)} test rows, Track R {len(TT)}, C1 {len(C1)}, C3 {len(C3)}")
    if not unit_tests(T, TT, C1, C3) or "--test" in sys.argv:
        open(f"{OUT}/recompute.log", "w").write("\n".join(LOG) + "\n"); sys.exit(0)
    part1(T); D2, _ = part2(T, TT); fig_csvs(T, TT, C1, C3, D2)
    open(f"{OUT}/recompute.log", "w").write("\n".join(LOG) + "\n")
