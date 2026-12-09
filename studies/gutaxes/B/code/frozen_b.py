"""Stage B frozen analysis (PROTOCOL 3.4, 3.5). From interp_oct17/ with ../.venv/bin/python -W ignore:

  frozen_b.py --selftest            B/out/selftest.txt (prompts, keys, splits, tuned gut = checkroute frame(), estimand identities)
  frozen_b.py --gate                pilot gate on the cal items (B/out/gate.json)
  frozen_b.py --set ox02|dev|conf   B/out/b_<set>_*.csv, b_<set>_summary.json (conf also b_floor.json)

Rows are juror x item. Tuned gut: K.fit_thr(m, gold) per juror x subset x arm on the cal rows (G0 cut-offs for G0 and G0d, G1
cut-offs for G1, Gpl and G1d). gain0 = acc(R0) - acc(G0), gain1 = acc(R1) - acc(G1), A = gain0 - gain1. 95% question-cluster
bootstrap (K.boot over qcluster, B = 2,000, seed 0)."""
import argparse, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C            # noqa: E402
from common import K, S, P    # noqa: E402
import numpy as np, pandas as pd  # noqa: E402
import pairs as PR            # noqa: E402

B_, SEED = 2000, 0
THR_ARM = {"0": "0", "0d": "0", "1": "1", "pl": "1", "1d": "1"}
pt = lambda t: [round(100 * v, 2) for v in t]  # noqa: E731


# ---------------------------------------------------------------- scoring
def thresholds(D):
    c = D[(D.split == "cal") & D.has_g & D.arm.isin(["0", "1"])]
    return {k: K.fit_thr(s.m, s.gold)[2] for k, s in c.groupby(["juror", "subset", "arm"])}


def score(D, thr=None):
    thr = thresholds(D) if thr is None else thr; D = D.copy()
    D["thr"] = [thr.get((j, s, THR_ARM[a]), 0.0) for j, s, a in zip(D.juror, D.subset, D.arm)]
    D["tuned"] = np.where(np.isfinite(D.m.astype(float)), (D.m > D.thr).astype(int), 0)
    D["ok_g"] = (D.tuned == D.gold).astype(float); D["ok_raw"] = (D.gut01 == D.gold).astype(float)
    D["ok_r"] = np.where(D.has_r, (D.rsn01 == D.gold).astype(float), np.nan)
    return D


def wide(D):
    """juror x item, columns <col>_<arm> for every arm present."""
    keys = ["juror", "item_id", "qid", "qcluster", "subset", "bench", "role", "format", "gold", "split", "bsplit", "chk", "klass",
            "family", "dup", "pl_third", "pl_same"]
    W = None
    for a, G in D.groupby("arm"):
        X = G.set_index(keys)[["ok_g", "ok_raw", "ok_r", "tuned", "gut01", "rsn01", "n_out", "m", "has_g", "has_r", "len_stop", "unp"]]
        X.columns = [f"{c}_{a}" for c in X.columns]
        W = X if W is None else W.join(X, how="outer")
    return W.reset_index()


def bt(x, q): x = np.asarray(x, float); return pt(K.boot(x, q, SEED, B_))


def core(W, gut="ok_g"):
    """Rows with all four core cells. Returns dict of estimates in points."""
    m = W[[f"{gut}_0", "ok_r_0", f"{gut}_1", "ok_r_1"]].notna().all(1) & W.has_g_0.eq(True) & W.has_g_1.eq(True) & W.has_r_0.eq(True) & W.has_r_1.eq(True)
    X = W[m]; q = X.qcluster.values
    if len(X) == 0: return dict(n=0)
    g0, r0, g1, r1 = (X[c].values.astype(float) for c in (f"{gut}_0", "ok_r_0", f"{gut}_1", "ok_r_1"))
    return dict(n=len(X), n_q=int(X.qcluster.nunique()), acc_G0=bt(g0, q), acc_R0=bt(r0, q), acc_G1=bt(g1, q), acc_R1=bt(r1, q),
                gain0=bt(r0 - g0, q), gain1=bt(r1 - g1, q), A=bt((r0 - g0) - (r1 - g1), q), G1_R1=bt(g1 - r1, q),
                G1_G0=bt(g1 - g0, q), R1_R0=bt(r1 - r0, q))


def logit_and_error(X):
    """A on the logit scale and the error ratio (1 - acc G1) / (1 - acc R1), cluster bootstrap with the same draws."""
    q = X.qcluster.values; Wt = K.M.cluster_weights(q, B_, SEED); acc = {}
    for c in ("ok_g_0", "ok_r_0", "ok_g_1", "ok_r_1"):
        a = np.clip((Wt * X[c].values.astype(float)).sum(1) / Wt.sum(1), 1e-4, 1 - 1e-4); acc[c] = np.r_[X[c].mean(), a]
    lg = {c: np.log(v / (1 - v)) for c, v in acc.items()}
    Al = (lg["ok_r_0"] - lg["ok_g_0"]) - (lg["ok_r_1"] - lg["ok_g_1"]); er = (1 - acc["ok_g_1"]) / (1 - acc["ok_r_1"])
    ci = lambda v: [round(float(v[0]), 3), round(float(np.percentile(v[1:], 2.5)), 3), round(float(np.percentile(v[1:], 97.5)), 3)]  # noqa: E731
    return dict(A_logit=ci(Al), error_ratio=ci(er))


def bits(D, arm):
    X = D[(D.arm == arm) & (D.split == "test") & D.has_g & D.has_r & ~D.gut_nan].reset_index(drop=True)
    if X.empty or X.qid.nunique() < 2: return X.assign(bits=np.nan)
    X["bits"] = K.crossfit(X, feats=("m",), rcol="rsn01")[0]; return X


def floors(D, W_conf):
    """f_c per core cell from the duplicate reads; F_A and F_B2 scaled to N = rows per cell on the full confirmation set."""
    f = {}
    for a, base in (("0d", "0"), ("1d", "1")):
        X = W_conf.dropna(subset=[f"tuned_{a}"]) if f"tuned_{a}" in W_conf else W_conf.iloc[:0]
        if len(X):
            f["G" + base] = float((X[f"tuned_{a}"] != X[f"tuned_{base}"]).mean())
            Y = X.dropna(subset=[f"rsn01_{a}", f"rsn01_{base}"]); f["R" + base] = float((Y[f"rsn01_{a}"] != Y[f"rsn01_{base}"]).mean())
    N = int(W_conf[["ok_g_0", "ok_r_0", "ok_g_1", "ok_r_1"]].notna().all(1).sum()) if len(W_conf) else 0
    if len(f) < 4 or N == 0: return dict(f=f, N=N, F_A=None, F_B2=None)
    F_A = 1.96 * np.sqrt((f["G0"] + f["R0"] + f["G1"] + f["R1"]) / (2 * N)); F_B2 = 1.96 * np.sqrt((f["G1"] + f["R1"]) / (2 * N))
    return dict(f=f, N=N, n_dup_reads={k: int(W_conf[f"tuned_{k}"].notna().sum()) for k in ("0d", "1d") if f"tuned_{k}" in W_conf},
                F_A=round(100 * F_A, 3), F_B2=round(100 * F_B2, 3))


def calls(c, F):
    """B1 and B2 bars (PROTOCOL 3.4)."""
    out = {}
    if c.get("n", 0) == 0: return out
    a, lo, hi = c["A"]; FA = F.get("F_A")
    out["B1"] = ("holds" if (FA is not None and a >= 3.0 and lo > FA) else "fails" if hi < 3.0 else "unresolved")
    d, lo, hi = c["G1_R1"]; FB = F.get("F_B2")
    out["B2"] = ("holds" if (FB is not None and lo - FB >= -1.0) else "fails" if hi < -1.0 else "unresolved")
    return out


def analyze(D, name):
    D = score(D); T_ = D[D.split == "test"]; W = wide(T_); R = dict(set=name)
    R["pooled"] = core(W); R["pooled_raw_gut"] = core(W, "ok_raw")
    for k, col in (("family", "family"), ("bench", "bench"), ("juror", "juror"), ("chk", "chk"), ("klass", "klass")):
        R[f"by_{k}"] = {v: core(G) for v, G in W.groupby(col)}
    X = W.dropna(subset=["ok_g_0", "ok_r_0", "ok_g_1", "ok_r_1"])
    R["mechanism"] = logit_and_error(X) if len(X) else {}
    nr = X[["n_out_0", "n_out_1"]].astype(float).dropna()
    R["tokens_R1_over_R0"] = [round(v, 3) for v in K.ratio(nr.n_out_1.values, nr.n_out_0.values, X.loc[nr.index, "qcluster"].values, SEED, B_)] if len(nr) else None
    b0, b1 = bits(D, "0"), bits(D, "1")
    if len(b0) and len(b1) and "bits" in b0:
        J = b0[["juror", "item_id", "qcluster", "bits"]].merge(b1[["juror", "item_id", "bits"]], on=["juror", "item_id"], suffixes=("0", "1"))
        q = J.qcluster.values
        R["bits"] = dict(bits0=[round(v, 4) for v in K.boot(J.bits0.values, q, SEED, B_)], bits1=[round(v, 4) for v in K.boot(J.bits1.values, q, SEED, B_)],
                         diff=[round(v, 4) for v in K.boot((J.bits0 - J.bits1).values, q, SEED, B_)], n=len(J))
    if "ok_g_pl" in W:
        Z = W.dropna(subset=["ok_g_pl", "ok_g_1"]); Z = Z[~Z.pl_same]
        R["placebo_G1_minus_Gpl"] = dict(n=len(Z), est=bt(Z.ok_g_1 - Z.ok_g_pl, Z.qcluster.values)) if len(Z) else None
        Z2 = W.dropna(subset=["ok_g_pl", "ok_r_pl", "ok_g_0", "ok_r_0"]); Z2 = Z2[~Z2.pl_same]
        R["copy_vs_check"] = dict(n=len(Z2), est=bt((Z2.ok_r_pl - Z2.ok_r_0) - (Z2.ok_g_pl - Z2.ok_g_0), Z2.qcluster.values)) if len(Z2) else None
    F = floors(D, W) if name in ("conf", "lite") else dict(F_A=0.0, F_B2=0.0, note="no duplicates in this set; bars shown with F = 0")
    R["floor"] = F; R["calls"] = calls(R["pooled"], F)
    sg = lambda v: None if v is None else np.sign(v)  # noqa: E731
    p = R["pooled"]
    if p.get("n"):
        R["sign_checks"] = {k: {v: (None if not c.get("n") else bool(sg(c[k][0]) == sg(p[k][0]))) for v, c in {**R["by_family"], **R["by_bench"]}.items()}
                            for k in ("A", "G1_R1")}
    return R, W


# ---------------------------------------------------------------- bridge and OX02
def bridge(D):
    """Fresh G0 and R0 against the saved reads_all rows of the same items: verdict flip rate and accuracy difference per juror."""
    RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
    RA = RA[RA.in_primary & RA.source.isin(["SW2", "B2"])][["juror", "item_id", "gut01", "r", "gold", "qcluster"]]
    X = D[(D.arm == "0") & D.has_g & D.has_r].merge(RA, on=["juror", "item_id"], suffixes=("", "_saved"))
    out = {}
    for j, G in list(X.groupby("juror")) + [("all", X)]:
        q = G.qcluster.values
        out[j] = dict(n=len(G), gut_flip=round(float((G.gut01 != G.gut01_saved).mean()), 4), rsn_flip=round(float((G.rsn01 != G.r).mean()), 4),
                      d_acc_gut=bt((G.gut01 == G.gold).astype(float) - (G.gut01_saved == G.gold).astype(float), q),
                      d_acc_rsn=bt((G.rsn01 == G.gold).astype(float) - (G.r == G.gold).astype(float), q))
    return out


def ox02_frame():
    """OX02 arms A (no reference) and B (reference), BFF and CMT, seen data. Split from reads_all (WRH kit rule)."""
    O = pd.read_csv("overturn/scale/OX02/pairs.csv"); O = O[O.arm.isin(["A", "B"])].copy()
    RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); RA = RA[RA.source == "WRH"].drop_duplicates("item_id")
    sp = RA.set_index("item_id").split.to_dict(); qc = RA.set_index("item_id").qcluster.to_dict(); uid = RA.set_index("item_id").uid.to_dict()
    sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
    L = F.read_labels().set_index("uid").label.to_dict()
    D = pd.DataFrame(dict(juror=O.juror, arm=np.where(O.arm == "A", "0", "1"), item_id=O.item_id, qid=O.qid, qcluster=O.item_id.map(qc),
                          subset=O.cls, bench=O.bench, role="discovery", format="absolute", gold=O.gold, split=O.item_id.map(sp), bsplit="ox02",
                          chk=O.item_id.map(uid).map(L), dup=False, pl_third=False, pl_same=False, has_g=True, has_r=True,
                          margin=O.margin, rsn01=O.rsn01, n_out=O.n_out, finish=O.finish, unp=(~O.parsed.astype(bool)).astype(int)))
    D["len_stop"] = (D.finish == "length").astype(int); D["m"] = -D.margin; D = K.finish_pairs(D)
    D["klass"] = np.where(D.chk.isin(["HOLISTIC", "MIXED"]), "LOW", "REASONING")   # BFF + CMT MIXED and HOLISTIC pooled (PROTOCOL 3.4)
    D["family"] = np.where(D.juror == "q36", "qwen", "gptoss")
    return D[D.juror.isin(C.JURORS)]


# ---------------------------------------------------------------- pilot gate
def gate(items):
    D = PR.build(items); D = D[D.bsplit == "cal"]; out = dict(n_rows=len(D))
    pr = {}
    for (j, a), G in D.groupby(["juror", "arm"]):
        gc, rc = PR.ARMS[a]
        if G.has_g.any(): pr[f"{j}__{gc}"] = round(float(1 - G[G.has_g].gut_nan.mean()), 4)
        if G.has_r.any(): pr[f"{j}__{rc}"] = round(float(1 - G[G.has_r].unp.mean()), 4)
    out["parse"] = pr; out["parse_ok"] = bool(pr) and all(v >= 0.97 for v in pr.values())
    R_ = D[D.has_r]; out["len_stop"] = {j: round(float(G.len_stop.mean()), 4) for j, G in R_.groupby("juror")}
    out["len_stop_pooled"] = round(float(R_.len_stop.mean()), 4) if len(R_) else None
    out["len_ok"] = out["len_stop_pooled"] is not None and out["len_stop_pooled"] <= 0.05
    W = wide(score(D)); X = W.dropna(subset=["ok_raw_0", "ok_raw_1"])
    out["raw_G1_minus_G0"] = bt(X.ok_raw_1 - X.ok_raw_0, X.qcluster.values) if len(X) else None
    out["raw_G1_minus_G0_ok"] = bool(out["raw_G1_minus_G0"] and out["raw_G1_minus_G0"][0] > 0)
    # foreign cache hits: rows written as cache hits (paid 0 on first write) in any cell file
    fh = {}
    for j in C.JURORS:
        for c in C.stage_cells("pilot"):
            rows = K._rows(C.raw(j, c)); fh[f"{j}__{c}"] = sum(1 for r in rows if not r.get("paid"))
            fr = K._rows(C.raw(j, c, "_forced")); fh[f"{j}__{c}_forced"] = sum(1 for r in fr if not r.get("paid"))
    out["foreign_hits"] = fh; out["foreign_ok"] = sum(fh.values()) == 0
    return out, D


# ---------------------------------------------------------------- self-test
def selftest(write=True):
    lines = []; ok = True

    def chk(name, cond, info=""):
        nonlocal ok; ok &= bool(cond); lines.append(f"{'PASS' if cond else 'FAIL'}  {name} {info}")
    items = C.load_items(); byid = {x["id"]: x for x in items}
    # 1. splits and flags (PROTOCOL 3.2, 3.5)
    n = pd.Series([x["bsplit"] for x in items]).value_counts().to_dict()
    chk("split 150 cal / 426 dev / 874 conf", n == {"cal": 150, "dev": 426, "conf": 874}, n)
    chk("96 duplicate items in 76 clusters", sum(x["dup"] for x in items) == 96 and len({x["qcluster"] for x in items if x["dup"]}) == 76)
    chk("placebo donor has another qcluster", all(byid[x["pl_src"]]["qcluster"] != x["qcluster"] for x in items))
    nxt = 0
    for s in sorted({x["subset"] for x in items}):
        xs = sorted([x for x in items if x["subset"] == s], key=lambda x: (len(x["ref"]), C.h(f"BRIEF34:DER:{x['id']}")))
        for i, x in enumerate(xs):
            k = 1
            while xs[(i + k) % len(xs)]["qcluster"] == x["qcluster"]: k += 1
            nxt += xs[(i + k) % len(xs)]["id"] == x["pl_src"]
    chk("placebo donor is the next item by (length, hash) with another qcluster", nxt == len(items), f"({nxt}/{len(items)})")
    chk("pl_same flags exactly the equal strings", all(x["pl_same"] == (x["pl_ref"] == x["ref"]) for x in items))
    chk("every item has a reference", all(x["ref"] for x in items))
    chk("every item has a BRIEF33 label", all(x["chk"] in ("REASONING", "MIXED", "HOLISTIC") for x in items))
    # 2. prompts: no-reference prompt equals K.prompt byte for byte; reference block once before the final line
    tks = {j: (None if P.family(S.model_of(j)) == "oss" else S.tok(j)) for j in C.JURORS}; bad = 0; nb = 0
    sample = items[::7] + [K.swap(x) for x in items[::29] if x["format"] == "pairwise"]
    for j in C.JURORS:
        for x in sample:
            for rd in ("gut", "reasoned"):
                p0 = C.prompt(j, x, rd, None, tks[j]); bad += p0 != K.prompt(j, x, rd, None, tks[j]); C.check_block(p0, x, None)
                p1 = C.prompt(j, x, rd, x["ref"], tks[j]); nb += C.check_block(p1, x, x["ref"])
                bad += p1.replace(C.REF_BLOCK.format(ref=x["ref"]), "", 1) != p0
    chk("no-ref prompt == K.prompt, ref prompt = no-ref + one block", bad == 0, f"({len(sample)} items x 3 jurors x 2 reads, {nb} ref prompts)")
    # 3. byte identity with the saved reads through their cache keys (seed 201, saved params)
    hit = tot = 0
    for j in C.JURORS:
        for src, path in (("SW2", f"overturn/sweep/SW2/run/raw/{j}__"), ("B2", f"overturn/bench/B2/raw/full/{j}__")):
            for rd in ("gut", "rsn"):
                rows = {r["item_id"]: r for r in K._rows(path + rd + ".jsonl")}
                for x in [y for y in items if (y["bench"] == "financebench") == (src == "SW2")][:40]:
                    r = rows.get(x["id"])
                    if r is None: continue
                    pr = r["params"]; p0 = C.prompt(j, x, "gut" if rd == "gut" else "reasoned", None, tks[j]); tot += 1
                    hit += S.key("sample", S.model_of(j), p0, pr) == r["key"]
    chk("no-ref prompt keys match saved SW2 and B2 reads", hit == tot and tot > 0, f"({hit}/{tot})")
    # 4. a seed-341 job never matches a saved key
    x = items[0]; j = "oss20"; p0 = C.prompt(j, x, "gut", None, None)
    chk("seed 341 key differs from seed 201 key", S.key("sample", S.model_of(j), p0, dict(max_tokens=1, temperature=0.0, topk_logprobs=1, seed=341))
        != S.key("sample", S.model_of(j), p0, dict(max_tokens=1, temperature=0.0, topk_logprobs=1, seed=201)))
    # 5. tuned gut on saved rows equals checkroute frame()
    sys.path.insert(0, "overturn/checkroute/analysis"); import frozen as F
    T0 = F.frame(F.read_labels()); RA = pd.read_parquet("overturn/checkroute/data/reads_all.parquet")
    RA = RA[RA.in_primary & RA.item_id.isin(byid)]
    Dsv = pd.DataFrame(dict(juror=RA.juror, arm="0", item_id=RA.item_id, subset=RA.subset, split=RA.split, gold=RA.gold, m=RA.g, has_g=True))
    Dsv = score(Dsv.assign(gut01=RA.gut01.values, rsn01=RA.r.values, has_r=True))
    Mx = Dsv[Dsv.split == "test"].merge(T0[["juror", "item_id", "tuned"]], on=["juror", "item_id"], suffixes=("", "_f"))
    chk("tuned gut on saved rows == checkroute frame()", len(Mx) > 3000 and (Mx.tuned == Mx.tuned_f).all(), f"({len(Mx)} rows)")
    # 6. synthetic reads run every table; identities
    rng = np.random.default_rng(0); tmp = tempfile.mkdtemp()
    for j in C.JURORS:
        for cell in C.CELLS:
            rd = C.CELLS[cell][0]; rows = []
            for x in items:
                ids = [x["id"]] + ([x["id"] + "-sw"] if (rd == "gut" and x["format"] == "pairwise") else [])
                for i in ids:
                    if rd == "gut": rows.append(dict(item_id=i, key=f"{j}{cell}{i}", margin=float(rng.normal()), v=1, paid=1e-6, cost=1e-6))
                    else:
                        v = int(rng.random() < 0.8) if x["label"] == 1 else int(rng.random() < 0.25)
                        rows.append(dict(item_id=i, key=f"{j}{cell}{i}", v=v, finish="stop", n_out=int(rng.integers(100, 900)), paid=1e-6, cost=1e-6))
            with open(os.path.join(tmp, f"{j}__{cell}.jsonl"), "w") as fh:
                for r in rows: fh.write(json.dumps(r) + "\n")
    Dsyn = PR.build(items, raw=tmp)
    for nm in ("conf", "dev"):
        Rs, Ws = analyze(Dsyn[Dsyn.bsplit.isin(["cal", nm])], nm)
        chk(f"synthetic reads run every table ({nm})", Rs["pooled"]["n"] > 0 and "bits" in Rs and Rs["mechanism"])
    # identities: copied arms give A = 0; G1 := R1 gives B2 = 0; f_c = 0 gives F = 0
    Dc = Dsyn[Dsyn.arm == "0"].copy(); Dc1 = Dc.assign(arm="1"); Dcp = pd.concat([Dc, Dc1])
    Rc, _ = analyze(Dcp[Dcp.bsplit.isin(["cal", "conf"])], "dev"); chk("copied arms give A = 0", Rc["pooled"]["A"] == [0.0, 0.0, 0.0], Rc["pooled"]["A"])
    W = wide(score(Dsyn[Dsyn.bsplit.isin(["cal", "conf"])])); W = W[W.split == "test"].copy(); W["ok_g_1"] = W["ok_r_1"]
    chk("G1 := R1 gives B2 = 0", core(W)["G1_R1"] == [0.0, 0.0, 0.0])
    W2 = wide(score(Dsyn[Dsyn.bsplit.isin(["cal", "conf"])])); W2 = W2[W2.split == "test"].copy()
    for a, b in (("0d", "0"), ("1d", "1")): W2[f"tuned_{a}"] = np.where(W2[f"tuned_{a}"].notna(), W2[f"tuned_{b}"], np.nan); W2[f"rsn01_{a}"] = np.where(W2[f"rsn01_{a}"].notna(), W2[f"rsn01_{b}"], np.nan)
    Fz = floors(None, W2); chk("f_c = 0 gives F = 0", Fz["F_A"] == 0 and Fz["F_B2"] == 0, Fz)
    chk("bars: A point 5, lo 2, F 1 -> holds", calls(dict(n=1, A=[5, 2, 8], G1_R1=[0, -1.5, 1.5]), dict(F_A=1.0, F_B2=0.6)) == {"B1": "holds", "B2": "unresolved"})
    # 7. cell sizes per stage
    sz = {st: {c: len(C.cell_items(items, c, st)) for c in C.stage_cells(st)} for st in ("pilot", "dev", "conf", "lite")}
    chk("pilot: 150 items per core cell", all(sz["pilot"][c] == 150 for c in ("G0", "R0", "G1", "R1")), sz["pilot"])
    chk("conf: 874 core, 96 dup", sz["conf"]["R0"] == 874 and sz["conf"]["R0d"] == 96, sz["conf"])
    # 8. no gold field reaches a prompt: the label never enters user_text
    x = dict(items[0]); p_a = C.prompt("oss20", x, "gut", x["ref"]); x["label"] = 1 - x["label"]
    chk("prompt does not depend on the gold label", p_a == C.prompt("oss20", x, "gut", x["ref"]))
    lines.append("RESULT " + ("PASS" if ok else "FAIL"))
    if write:
        os.makedirs(C.OUT, exist_ok=True); open(f"{C.OUT}/selftest.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines)); return ok


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--gate", action="store_true")
    ap.add_argument("--set"); a = ap.parse_args(); os.makedirs(C.OUT, exist_ok=True)
    if a.selftest: sys.exit(0 if selftest() else 1)
    items = C.load_items()
    if a.gate:
        g, _ = gate(items); json.dump(g, open(f"{C.OUT}/gate.json", "w"), indent=1, default=str); print(json.dumps(g, indent=1, default=str)); return
    if a.set == "ox02": D = ox02_frame(); R, W = analyze(D, "ox02")
    else:
        D = PR.build(items); D = D[D.bsplit.isin(["cal", a.set])]; R, W = analyze(D, a.set); R["bridge"] = bridge(D[D.bsplit == a.set])
    W.to_csv(f"{C.OUT}/b_{a.set}_wide.csv", index=False)
    json.dump(R, open(f"{C.OUT}/b_{a.set}_summary.json", "w"), indent=1, default=str)
    if a.set in ("conf", "lite"): json.dump(R["floor"], open(f"{C.OUT}/b_floor.json", "w"), indent=1, default=str)
    print(json.dumps(R, indent=1, default=str))


if __name__ == "__main__":
    main()
