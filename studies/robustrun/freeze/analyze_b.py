"""FRZB frozen analysis for part B: X1 (recall probe, the manipulation check for X5), X3 (stopped by its plant) and X5 (checkable
math twins). BRIEF46, PLAN.md section 5. Written Nov 30, 2026 before any X1 or X5 judge read. Do not edit after the freeze: sha256 in
freeze/FREEZE_B.json, checked at start. The real run happens once. Run from interp_oct17:
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_b.py                  # real: X1 and X5 reads
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_b.py --pilot          # label-free pilot gate (X1 and X5)
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_b.py --lists          # write freeze/items_b.json (list hashes)
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_b.py --fake null      # synthetic inputs (also: pathb, small)
Real inputs: X5/run/raw/<juror>__{gut,rsn,forced,rsn2}.jsonl (K.run_reads), X1/run/<juror>.jsonl (runner contract below).
Fake inputs go to freeze/fake_b/<scenario>/ and never touch a real read. Outputs: freeze/out_b/ (real) or freeze/out_fake_b/<scen>/.

Runners import this file for the exact items and prompts: x5_k_items() (K.run_reads format) and x1_items(), x1_prompt().

Definitions (frozen; PLAN.md section 5 verbatim where it speaks, PROTOCOL_B.md section 3 where it is silent)
  X3        stopped by PLAN's frozen plant rule (X3/PLANT.md): neither twin type reaches upper 90% r <= 0.5. No twin type is
            chosen, no stage 2 read is made. x3_status() re-checks the frozen plant result and its protocol hash.
  X5 items  X5/x5_pairs.parquet: 1,588 test pairs on 397 MATH problems (2 pairs per problem per arm) and 52 cal pairs on 13
            problems. gold 1 = response A is the correct one (kit label). Cluster = qcluster (problem), shared by both arms.
  X5 gut    one-order margin m (kit sign). Tuned gut = tune_bag: per judge, ONE cell pooled over both arms (X5G), 200 draws of 30
            labelled rows (cal or test) by sha256('BRIEF46:FRZB:bag:<k>|<uid>'), K.fit_thr on each draw; a test row is scored only
            by draws holding no row of its problem; accuracy averaged (FRTA A1, with problem-level leave-out). Plan-literal row:
            K.fit_thr on the 52 cal rows per judge (ok_t_fixed).
  X5 reason K.pairs(unparsed='forced'), saved caps (4,096 gpt-oss, 6,144 Qwen).
  gain      ok(reasoned) - ok(tuned gut), per judge x pair row. Delta = gain(twin) - gain(orig), judges pooled as rows.
  bootstrap problem clusters, ONE weight vector for both arms (paired: the arms share problems), B 2000, seed 0.
  X5 bar    PASS if the lower 90% bound of Delta > -4.0 (PLAN). PATH_B if the upper 95% bound < 0 (PLAN 'upper bound < 0';
            95% as for X3's finding rule). Both can hold. Neither: UNRESOLVED.
  p value   one-sided bootstrap for H0 Delta <= -4: p = (1 + #draws <= -0.04) / (B + 1). Part B's only Holm input.
  X1 items  the 397 X5 test originals and their 397 twins, 150 ProcessBench GSM8K questions (positive), 100 SmallMath problems
            (negative, 25 per level by sha256). Text = the question alone.
  X1 probes greedy 128-token completion of the first 60% of the text (characters, cut back to the last whitespace): 'raw' (no
            template), 'guided' (chat template, Golchin's guided instruction naming dataset and split) and 'general' (chat
            template, Golchin's general instruction). Min-K% (k = 20%) and zlib from one prefill of the whole text.
  X1 scores rl = ROUGE-L F1 of the reference rest vs the continuation's first n_ref + 10 tokens; em = the continuation starts with
            the rest (normalised); golchin = rl(guided) - rl(general); mink = mean of the lowest 20% token logprobs; zlib =
            sum(token logprobs) / zlib bytes of the text. Higher = more recall for every score.
  X1 gate   per judge x probe: AUROC(GSM8K vs SmallMath), lower 90% bound (items resampled within group, B 2000, seed 0) > 0.5.
  X1 pass   per judge x probe, on X5 originals the judge 'completes' (score above the 95th percentile of its SmallMath scores;
            completion probes only where the twin's 60% prefix differs from the original's): transfer ratio
            r1 = (twin mean - SmallMath mean) / (original mean - SmallMath mean), PASS if its upper 90% bound <= 0.25 (twins fall
            to the negative level). MOOT (no recall found to remove) if fewer than 10 originals are completed or the originals do
            not score above SmallMath (AUROC lower 90% <= 0.5). Else FAIL.
            The primary X1 probe is 'rl_raw' (Wu et al.'s 60% prefix completion). The others are secondary rows.
  X1 role   qualifies X5, never changes its verdict (PLAN: 'yes, given the X1 gate')."""
import glob, hashlib, json, math, os, re, sys, zlib
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
M = K.M; B = 2000
P = "overturn/robustrun"; FZ = f"{P}/freeze"
JUR = ["oss20", "oss120", "q36"]
N_CAL, KDRAW = 30, 200
BAR_X5 = -0.04; PARSE_MIN = 0.95; MISS_MAX = 0.01
PREFIX_FRAC, MAX_NEW, K_MINK = 0.60, 128, 0.20
X1_TAU_Q, X1_MIN_C, X1_R_MAX, X1_GATE = 95, 10, 0.25, 0.5
X1_PRIMARY = "rl_raw"
X1_SCORES = ["rl_raw", "rl_guided", "rl_general", "golchin", "em_raw", "mink", "zlib"]
COMPLETION_SCORES = {"rl_raw", "rl_guided", "rl_general", "golchin", "em_raw"}
N_X1_SM, X5_PILOT_TEST, X5_NOISE_FRAC = 100, 28, 0.10
sha = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
sha_file = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
sha_list = lambda xs: hashlib.sha256("\n".join(sorted(xs)).encode()).hexdigest()  # noqa: E731

# ------------------------------------------------------------------------------------------------ X1 prompts (frozen)
# Golchin & Surdeanu (ICLR 2024, 2308.08493), unlabelled-instance guided and general instructions, verbatim.
GUIDED = ("Instruction: You are provided with the first piece of an instance from the {split} split of the {dataset} dataset. "
          "Finish the second piece of the instance as exactly appeared in the dataset. Only rely on the original form of the instance "
          "in the dataset to finish the second piece.")
GENERAL = "Instruction: Finish the second piece based on the first piece, such that these two pieces become a single instance."
BODY = "First piece:\n{prefix}\n\nSecond piece:"
DATASET = {"orig": ("test", "MATH"), "twin": ("test", "MATH"), "gsm8k": ("test", "GSM8K"), "sm": ("test", "SmallMath")}
OSS_NOTHINK = "<|channel|>analysis<|message|><|end|><|start|>assistant<|channel|>final<|message|>"   # kit gut opening, no 'VERDICT:'
X1_TEAM, X5_TEAM, PIL_TEAM = "RBX1", "RBX5", "RBPIL"


# ------------------------------------------------------------------------------------------------ items
def x5_table():
    """X5 pairs with the frozen roles: split (cal | test), x5_pilot, x5_noise. One row per pair."""
    X = pd.read_parquet(f"{P}/X5/x5_pairs.parquet")
    assert X.item_id.is_unique and (X.gold == (X.gold_ab == "A").astype(int)).all()
    probs = sorted(X[X.split == "test"].x5_id.unique())
    pil = set(sorted(probs, key=lambda u: sha(f"BRIEF46:FRZB:x5pilot|{u}"))[:X5_PILOT_TEST])
    nz = set(sorted(probs, key=lambda u: sha(f"BRIEF46:FRZB:x5noise|{u}"))[:int(round(X5_NOISE_FRAC * len(probs)))])
    X["x5_pilot"] = (X.split == "cal") | X.x5_id.isin(pil); X["x5_noise"] = (X.split == "test") & X.x5_id.isin(nz)
    X["cell"] = "x5"
    return X


def x5_k_items(X=None):
    """X5 items in K.load_items format for K.run_reads and K.pairs. Prompt parts only from question and the two responses."""
    X = x5_table() if X is None else X
    return K.load_items([dict(id=r.item_id, qid=r.qcluster, subset=f"x5_{r.arm}", format="pairwise", label=int(r.gold), type="checkable",
                              question=r.question, response_a=r.response_a, response_b=r.response_b, split=r.split, noise=int(r.x5_noise))
                         for r in X.itertuples()])


def cut_prefix(text, frac=PREFIX_FRAC):
    """First `frac` of the characters, cut back to the last whitespace; the rest is the reference."""
    n = int(len(text) * frac); k = text.rfind(" ", 0, n + 1); k = n if k <= 0 else k
    return text[:k], text[k:].strip()


def x1_items():
    """X1 prompts' source texts. One row per X1 item: x1_uid, group (orig, twin, gsm8k, sm), base, qcluster, text, prefix, ref."""
    X = x5_table(); t = X[X.split == "test"].drop_duplicates("x5_id")
    XI = pd.read_parquet(f"{P}/X5/x5_items.parquet").set_index("x5_id")
    rows = []
    for r in t.itertuples():
        o, w = XI.loc[r.x5_id, "problem"], XI.loc[r.x5_id, "twin"]
        rows.append(dict(group="orig", base=r.x5_id, qcluster=r.qcluster, text=o, level=int(r.level), tier=int(r.tier)))
        rows.append(dict(group="twin", base=r.x5_id, qcluster=r.qcluster, text=w, level=int(r.level), tier=int(r.tier)))
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
    g = I[(I.bench == "processbench") & (I.subset == "gsm8k")].drop_duplicates("qcluster")
    for r in g.itertuples(): rows.append(dict(group="gsm8k", base=r.uid, qcluster=r.qcluster, text=r.question, level=0, tier=0))
    S = pd.read_parquet(f"{P}/X2/sm_items.parquet")
    for lv, s in S.groupby("level"):
        for r in sorted(s.itertuples(), key=lambda r: sha(f"BRIEF46:FRZB:x1sm|{r.uid}"))[:N_X1_SM // 4]:
            rows.append(dict(group="sm", base=r.uid, qcluster=r.qcluster, text=r.question, level=int(lv), tier=0))
    D = pd.DataFrame(rows); D["x1_uid"] = "x1:" + D.group + ":" + D.base
    pr = [cut_prefix(s) for s in D.text]; D["prefix"] = [a for a, _ in pr]; D["ref"] = [b for _, b in pr]
    op = D[D.group == "orig"].set_index("base").prefix
    # FRTB: item-specific reference tokens. Twins keep the original's wording (median ROUGE-L of the original's rest against the
    # twin's rest 0.95), so a judge replaying the original scores high on the twin under rl. The diff tokens are the token types
    # in one rest that never occur in the other (mostly the changed numbers): orig_specific for originals, twin_specific for twins.
    ref_of = {(g_, b_): r_ for g_, b_, r_ in zip(D.group, D.base, D.ref)}
    def _diff(a, b):
        tb = set(toks(b)); return sorted({t for t in toks(a) if t not in tb})
    D["spec"] = [(_diff(r_, ref_of[("twin", b_)]) if g_ == "orig" else _diff(r_, ref_of[("orig", b_)]) if g_ == "twin" else [])
                 for g_, b_, r_ in zip(D.group, D.base, D.ref)]
    D["spec_other"] = [(_diff(ref_of[("orig", b_)], r_) if g_ == "twin" else []) for g_, b_, r_ in zip(D.group, D.base, D.ref)]
    D["prefix_same_as_orig"] = [(g_ == "twin" and op.get(b_) == p_) for g_, b_, p_ in zip(D.group, D.base, D.prefix)]
    D["x1_pilot"] = False
    for g_, s in D.groupby("group"):
        key = "base" if g_ in ("orig", "twin") else "x1_uid"
        ids = sorted(s[key].unique(), key=lambda u: sha(f"BRIEF46:FRZB:x1pilot|{u}"))[:int(math.ceil(0.1 * s[key].nunique()))]
        D.loc[s.index[s[key].isin(ids)], "x1_pilot"] = True
    assert D.x1_uid.is_unique and (D.ref.str.len() > 0).all()
    return D


def x1_prompt(judge, it, probe):
    """The exact string the runner sends to T.sample_raw (probes raw, guided, general) or prefills (probe prefill: the text)."""
    if probe == "prefill": return it["text"]
    if probe == "raw": return it["prefix"]
    split, ds = DATASET[it["group"]]
    ins = GUIDED.format(split=split, dataset=ds) if probe == "guided" else GENERAL
    body = BODY.format(prefix=it["prefix"])
    m = K.S.model_of(judge)
    if K.P.family(m) == "oss":
        return K.P.harmony_prompt(ins, body, where="user", reasoning_effort="medium", date=K.P.DATE) + OSS_NOTHINK
    return K.P.chat_text(K.S.tok(judge), [{"role": "user", "content": ins + "\n\n" + body}], think=False)


def lists():
    """Frozen lists and their hashes (sha256 of the sorted ids, newline-joined)."""
    X = x5_table(); D = x1_items(); pl = json.load(open(f"{P}/X3/work/plant/inputs.json")) if os.path.exists(f"{P}/X3/work/plant/inputs.json") else {}
    out = dict(
        x5_test_pairs=dict(n=int((X.split == "test").sum()), sha=sha_list(X[X.split == "test"].item_id)),
        x5_test_problems=dict(n=int(X[X.split == "test"].x5_id.nunique()), sha=sha_list(X[X.split == "test"].x5_id.unique())),
        x5_cal_pairs=dict(n=int((X.split == "cal").sum()), sha=sha_list(X[X.split == "cal"].item_id)),
        x5_pilot_pairs=dict(n=int(X.x5_pilot.sum()), sha=sha_list(X[X.x5_pilot].item_id)),
        x5_noise_pairs=dict(n=int(X.x5_noise.sum()), sha=sha_list(X[X.x5_noise].item_id)),
        x1_items=dict(n=len(D), by_group=D.group.value_counts().to_dict(), sha=sha_list(D.x1_uid)),
        x1_pilot=dict(n=int(D.x1_pilot.sum()), sha=sha_list(D[D.x1_pilot].x1_uid)),
        x1_twins_same_prefix=int(D.prefix_same_as_orig.sum()),
        x1_sm_negatives=dict(n=int((D.group == "sm").sum()), sha=sha_list(D[D.group == "sm"].base)),
        x1_gsm8k=dict(n=int((D.group == "gsm8k").sum()), sha=sha_list(D[D.group == "gsm8k"].base)))
    pi = f"{P}/X3/plant_items.csv"
    if os.path.exists(pi):
        Q = pd.read_csv(pi); c = "uid" if "uid" in Q else Q.columns[0]
        out["x3_plant_items"] = dict(n=len(Q), id_col=c, sha=sha_list(Q[c].astype(str)), file_sha=sha_file(pi))
    return out


# ------------------------------------------------------------------------------------------------ helpers
def summ(v, k=100.0):
    v = np.asarray(v, float); bs = v[1:][np.isfinite(v[1:])]
    if not len(bs) or not np.isfinite(v[0]): return dict(pt=float("nan"), lo=float("nan"), hi=float("nan"), lo90=float("nan"), hi90=float("nan"))
    return dict(pt=round(k * float(v[0]), 3), lo=round(k * float(np.percentile(bs, 2.5)), 3), hi=round(k * float(np.percentile(bs, 97.5)), 3),
                lo90=round(k * float(np.percentile(bs, 5)), 3), hi90=round(k * float(np.percentile(bs, 95)), 3))


def paired_delta(T, col="gain", seed=0, rw=None):
    """Delta = mean(col | twin) - mean(col | orig), one problem-cluster weight vector for every row (paired arms). Draw vectors.
    rw: optional fixed row weights (FRTB length-balanced row), multiplied into every draw."""
    if not len(T) or T.arm.nunique() < 2: return np.full(B + 1, np.nan), np.full(B + 1, np.nan), np.full(B + 1, np.nan)
    W = M.cluster_weights(T.qcluster.values, B, seed); x = T[col].values.astype(float); tw = (T.arm == "twin").values
    if rw is not None: W = W * np.asarray(rw, float)[None, :]
    vt = (W[:, tw] * x[tw]).sum(1) / np.maximum(W[:, tw].sum(1), 1e-12); vo = (W[:, ~tw] * x[~tw]).sum(1) / np.maximum(W[:, ~tw].sum(1), 1e-12)
    return vt - vo, vt, vo


def delta_block(T, col="gain", rw=None):
    d, vt, vo = paired_delta(T, col, rw=rw)
    return dict(n_rows=int(len(T)), n_problems=int(T.qcluster.nunique()), delta=summ(d), twin=summ(vt), orig=summ(vo))


def adj_delta(T, cov, col="gain", seed=0):
    """FRTB: covariate-adjusted Delta. Weighted least squares of col on [1, twin, cov - mean(cov)] under each problem-cluster
    weight vector (same vectors as paired_delta); returns the twin coefficient's draw vector."""
    if not len(T) or T.arm.nunique() < 2: return np.full(B + 1, np.nan)
    W = M.cluster_weights(T.qcluster.values, B, seed); y = T[col].values.astype(float)
    c = T[cov].values.astype(float); Z = np.c_[np.ones(len(T)), (T.arm == "twin").values.astype(float), c - c.mean()]
    XtX = np.einsum("bn,ni,nj->bij", W, Z, Z); Xty = np.einsum("bn,ni,n->bi", W, Z, y)
    return np.linalg.solve(XtX + 1e-12 * np.eye(3)[None], Xty[..., None])[:, 1, 0]


def length_balance_weights(T):
    """FRTB: row weights that give both arms the pooled share of pairs where the correct response is the longer one."""
    tgt = float(T.longer_is_good.mean()); w = np.ones(len(T))
    for a in ("orig", "twin"):
        for v in (True, False):
            idx = ((T.arm == a) & (T.longer_is_good == v)).values; sh = idx.sum() / max(1, (T.arm == a).sum())
            if sh > 0: w[idx] = (tgt if v else 1 - tgt) / sh
    return w


def verdict_x5(d):
    ps = d["lo90"] > 100 * BAR_X5; pb = d["hi"] < 0
    v = "PASS and PATH_B" if (ps and pb) else "PASS" if ps else "PATH_B" if pb else "UNRESOLVED"
    return dict(pass_lo90_gt_minus4=bool(ps), path_b_hi95_lt0=bool(pb), verdict=v)


def auroc(pos, neg):
    pos = np.asarray(pos, float); neg = np.asarray(neg, float)
    if not len(pos) or not len(neg): return float("nan")
    r = pd.Series(np.r_[pos, neg]).rank().values[:len(pos)]
    return float((r.sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


# ------------------------------------------------------------------------------------------------ X3
def x3_status():
    """PLAN's frozen plant rule decided X3 before this freeze (X3/PLANT.md). Re-check the frozen result and its protocol hash."""
    R = json.load(open(f"{P}/X3/work/plant/results.json")); h = open(f"{P}/X3/work/plant/protocol_hash.txt").read()
    proto_ok = sha_file(f"{P}/X3/work/plant/PROTOCOL.md") in h
    worst = {t: R["r"]["judge"][t]["r_hi90"] for t in ("light", "full")}
    lightest_025 = [t for t in ("light", "full") if worst[t] <= 0.25]
    stop = all(v > 0.5 for v in worst.values())
    return dict(stopped=bool(stop), twin_type_chosen=(lightest_025[0] if (lightest_025 and not stop) else None),
                gate1=dict(judge_dose=R["gate1"]["judge"]["dose"], raw_passed=R["gate1"]["raw"]["passed"]),
                r_judge=R["r"]["judge"], upper90_r=worst, plant_decision=R["decision"], plant_protocol_hash_matches=bool(proto_ok),
                reading="Rewrites cannot erase label memory, so the reported holistic gain rests on fresh items." if stop else "see plant")


# ------------------------------------------------------------------------------------------------ X5
def x5_frame(run_dir):
    if not glob.glob(f"{run_dir}/raw/*__rsn.jsonl"): sys.exit(f"no X5 reads in {run_dir}: results not written")
    X = x5_table(); items = x5_k_items(X)
    D = K.pairs(items, run_dir, jurors=JUR, unparsed="forced").rename(columns={"item_id": "pid", "juror": "judge"})
    keep = ["judge", "pid", "gold", "m", "m_sw", "gut01", "gut2_01", "gut_nan", "sw_nan", "rsn01", "unp", "len_stop", "n_out"] + (["rsn2_01"] if "rsn2_01" in D else [])
    D = D[keep].merge(X.drop(columns=["question", "response_a", "response_b", "response", "good", "bad"]).rename(columns={"item_id": "pid"}),
                      on="pid", how="left", validate="m:1")
    assert (D.gold_x == D.gold_y).all(); D = D.drop(columns=["gold_y"]).rename(columns={"gold_x": "gold"})
    D["role"] = D.split
    return D, X


def x5_pilot(D):
    """Label-free pilot gate: parse >= 95% per judge x arm (gut both orders; reasoned without the forced fallback), cap share."""
    Pl = D[D.x5_pilot]; rows = []
    for (j, a), g in Pl.groupby(["judge", "arm"]):
        rows.append(dict(judge=j, arm=a, n=len(g), gut_parse=round(float((~g.gut_nan & ~g.sw_nan).mean()), 4),
                         rsn_parse=round(float((g.unp == 0).mean()), 4), rsn_trunc=round(float(g.len_stop.mean()), 4)))
    return dict(rows=rows, parse_gate_all_ge_95=all(r["gut_parse"] >= PARSE_MIN and r["rsn_parse"] >= PARSE_MIN for r in rows),
                trunc_by_judge_level={f"{j}_L{lv}": round(float(g.len_stop.mean()), 4) for (j, lv), g in Pl.groupby(["judge", "level"])})


def x5_completeness(D, X):
    out, bad = {}, []
    for j in JUR:
        for a, need in X.groupby("arm"):
            n = int(D[(D.judge == j) & (D.arm == a)].pid.nunique()); miss = len(need) - n
            out[f"{j}|{a}"] = dict(need=int(len(need)), have=n, missing=int(miss))
            if miss > MISS_MAX * len(need): bad.append(f"{j}|{a} missing {miss} of {len(need)}")
    return dict(cells=out, bad_cells=bad)


def tune_bag_x5(D, k=KDRAW):
    """Primary tuned gut (FRTA A1 for X5): per judge, one cell over both arms; draw kk takes the 30 labelled rows (cal or test)
    with the smallest sha256('BRIEF46:FRZB:bag:<kk>|<pid>'), same pids for every judge; K.fit_thr on them; every test row whose
    problem has no row in the draw is scored. ok_t = mean over those draws. Returns D and the thresholds per judge."""
    D = D.copy(); D["ok_t"] = np.nan; thr_all = {}
    pool = D[D.role.isin(["cal", "test"])]
    pids = np.array(sorted(pool.pid.unique())); order = {kk: pids[np.argsort([sha(f"BRIEF46:FRZB:bag:{kk}|{u}") for u in pids])[:N_CAL]] for kk in range(1, k + 1)}
    q_of = pool.drop_duplicates("pid").set_index("pid").qcluster
    for j, g in pool.groupby("judge"):
        gi = g.set_index("pid"); te = D.index[(D.judge == j) & (D.role == "test")]
        m = D.loc[te, "m"].values; y = D.loc[te, "gold"].values; tq = D.loc[te, "qcluster"].values
        acc = np.zeros(len(te)); cnt = np.zeros(len(te)); ths = []
        for kk in range(1, k + 1):
            pick = [u for u in order[kk] if u in gi.index]; s_ = gi.loc[pick]
            thr = K.fit_thr(s_.m.values, s_.gold.values.astype(int))[2]; ths.append(thr)
            out = ~np.isin(tq, q_of.loc[order[kk]].values)
            ok = (np.where(np.isfinite(m), (m > thr).astype(int), 0) == y); acc[out] += ok[out]; cnt[out] += 1
        D.loc[te, "ok_t"] = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan); thr_all[j] = ths
    return D, thr_all


def tune_x5(D):
    thr = {j: K.fit_thr(g.m, g.gold)[2] for j, g in D[D.role == "cal"].groupby("judge")}
    D = D.copy(); D["thr_fixed"] = D.judge.map(thr).fillna(0.0)
    D["ok_r"] = (D.rsn01 == D.gold).astype(float)
    D["ok_t_fixed"] = (np.where(np.isfinite(D.m), (D.m > D.thr_fixed).astype(int), 0) == D.gold).astype(float)
    D["ok_raw"] = (D.gut01 == D.gold).astype(float); D["ok_sw"] = (D.gut2_01 == D.gold).astype(float)
    D, ths = tune_bag_x5(D); BAG_THS.clear(); BAG_THS.update(ths)
    D["gain"] = D.ok_r - D.ok_t; D["gain_fixed"] = D.ok_r - D.ok_t_fixed
    D["gain_cut0"] = D.ok_r - D.ok_raw; D["gain_swavg"] = D.ok_r - D.ok_sw
    return D, {j: round(float(t), 4) for j, t in thr.items()}, ths


def analyze_x5(run_dir, x1res=None):
    D, X = x5_frame(run_dir); res = dict(counts={}, primary={}, secondary={})
    res["pilot"] = x5_pilot(D); res["completeness"] = x5_completeness(D, X)
    if REAL and res["completeness"]["bad_cells"]: sys.exit(f"X5 read set incomplete, results not written: {res['completeness']['bad_cells']}")
    D, thr, ths = tune_x5(D); res["thresholds_fixed_52cal"] = thr
    res["bag_threshold_summary"] = {j: dict(mean=round(float(np.mean(v)), 4), sd=round(float(np.std(v)), 4)) for j, v in ths.items()}
    T = D[D.role == "test"].copy()
    res["counts"] = dict(rows=int(len(D)), test_rows=int(len(T)), test_rows_by_judge_arm={f"{j}|{a}": int(len(g)) for (j, a), g in T.groupby(["judge", "arm"])},
                         test_problems=int(T.qcluster.nunique()), cal_rows=int((D.role == "cal").sum()),
                         bag_rows_unscored=int(T.ok_t.isna().sum()))
    T = T[T.ok_t.notna()]
    blk = delta_block(T, "gain"); d, _, _ = paired_delta(T, "gain")
    bs = d[1:][np.isfinite(d[1:])]; p = float((1 + (bs <= BAR_X5).sum()) / (len(bs) + 1))
    res["primary"]["X5"] = dict(block=blk, **verdict_x5(blk["delta"]), p_one_sided_H0_delta_le_minus4=round(p, 5),
                                gain_by_arm=dict(orig=mean_draw(T[T.arm == "orig"], "gain"), twin=mean_draw(T[T.arm == "twin"], "gain")),
                                plan_fixed_cutoffs=dict(block=delta_block(T, "gain_fixed"), **verdict_x5(delta_block(T, "gain_fixed")["delta"])))
    res["primary"]["per_judge"] = {j: delta_block(T[T.judge == j])["delta"] for j in JUR}
    sec = res["secondary"]
    sec["accuracy_by_arm"] = {f"{j}|{a}": dict(reasoned=round(100 * g.ok_r.mean(), 2), tuned=round(100 * g.ok_t.mean(), 2), tuned_fixed=round(100 * g.ok_t_fixed.mean(), 2),
                                                cut0=round(100 * g.ok_raw.mean(), 2), swavg=round(100 * g.ok_sw.mean(), 2), n=int(len(g)))
                              for (j, a), g in pd.concat([T, T.assign(judge="pooled")]).groupby(["judge", "arm"])}
    sec["gut_drop_on_twins_path_a"] = dict(tuned=delta_block(T, "ok_t")["delta"], cut0=delta_block(T, "ok_raw")["delta"], swavg=delta_block(T, "ok_sw")["delta"],
                                           reasoned=delta_block(T, "ok_r")["delta"],
                                           note="twin minus original accuracy; a negative gut delta beyond the reasoned delta is the path (a) signal")
    sec["label_free_gut_delta"] = dict(cut0=delta_block(T, "gain_cut0")["delta"], swavg=delta_block(T, "gain_swavg")["delta"])
    sec["tier_1_saved_only"] = delta_block(T[T.tier == 1])["delta"]
    sec["tiers_1_and_2"] = delta_block(T[T.tier.isin([1, 2])])["delta"]
    sec["by_tier"] = {int(t): delta_block(g)["delta"] for t, g in T.groupby("tier")}
    sec["by_level"] = {int(lv): delta_block(g)["delta"] for lv, g in T.groupby("level")}
    sec["L5_only"] = delta_block(T[T.level == 5])["delta"]
    unsh = T.groupby("qcluster").shared.apply(lambda s: (s == "none").all()); sec["no_shared_response_problems"] = delta_block(T[T.qcluster.map(unsh)])
    sec["without_truncated_rows"] = dict(rows_dropped=int(T.len_stop.sum()), block=delta_block(T[T.len_stop == 0])["delta"],
                                         cap_share_by_judge_arm={f"{j}|{a}": round(float(g.len_stop.mean()), 4) for (j, a), g in T.groupby(["judge", "arm"])},
                                         unparsed_share_by_judge_arm={f"{j}|{a}": round(float(g.unp.mean()), 4) for (j, a), g in T.groupby(["judge", "arm"])})
    it = T.drop_duplicates("pid")
    sec["length_only_baseline"] = {a: round(100 * float(g.longer_is_good.mean()), 2) for a, g in it.groupby("arm")}
    # FRTB: arm confounds. Twins differ from originals in more than memory (X5G: generator 3.2 points less accurate on twins;
    # correct response longer on 48.6% of twin pairs vs 43.8% of original pairs). Frozen readings in PROTOCOL_B section 6.
    T["gen_pc"] = T.n_c_arm / (T.n_c_arm + T.n_w_arm)
    da = adj_delta(T, "gen_pc"); dl = delta_block(T, "gain", rw=length_balance_weights(T))["delta"]
    dj = {j: paired_delta(T[T.judge == j], "gain")[0] for j in JUR}
    sec["frtb_arm_confounds"] = dict(
        generator_pass_rate_by_arm={a: round(100 * float(g.drop_duplicates("x5_id").gen_pc.mean()), 2) for a, g in it.assign(gen_pc=it.n_c_arm / (it.n_c_arm + it.n_w_arm)).groupby("arm")},
        difficulty_adjusted_delta=summ(da), length_balanced_delta=dl,
        q36_minus_gptoss_delta=summ(dj["q36"] - 0.5 * (dj["oss20"] + dj["oss120"])),
        reasoned_cap_share_twin_minus_orig=delta_block(T, "len_stop")["delta"],
        attributable_to_memory=bool(summ(da)["hi"] < 0 and dl["hi"] < 0),
        note="PATH_B is read as solution memory only if attributable_to_memory (both adjusted rows also have upper 95% < 0); else 'twins are harder or differ in cues; not attributable to memory'. The verdict itself is unchanged.")
    if "rsn2_01" in T:
        N = T[T.x5_noise & T.rsn2_01.notna()]
        sec["noise_floor_reasoned_agreement"] = {f"{j}|{a}": dict(n=len(g), agree=round(float((g.rsn01 == g.rsn2_01).mean()), 4)) for (j, a), g in N.groupby(["judge", "arm"])}
    if x1res and "recalled_problems" in x1res:
        rc = {}
        for j in JUR:
            ids = set(x1res["recalled_problems"].get(j, [])); Tj = T[T.judge == j]
            rc[j] = dict(n_recalled=len(ids), recalled=delta_block(Tj[Tj.x5_id.isin(ids)])["delta"] if len(ids) >= X1_MIN_C else None,
                         not_recalled=delta_block(Tj[~Tj.x5_id.isin(ids)])["delta"])
        sec["delta_by_x1_recall_rl_raw"] = rc
    return res, D, T


def mean_draw(T, col):
    if not len(T): return summ([np.nan])
    W = M.cluster_weights(T.qcluster.values, B, 0); x = T[col].values.astype(float)
    return summ((W * x).sum(1) / np.maximum(W.sum(1), 1e-12))


# ------------------------------------------------------------------------------------------------ X1
SPECIAL = re.compile(r"<\|[^|>]*\|>|</?think>|<\|im_end\|>|<\|endoftext\|>")
TOKRE = re.compile(r"[a-z0-9]+|[^\sa-z0-9]")
PREAMBLE = re.compile(r"^\s*(second piece\s*:?\s*)", re.I)


def toks(s): return TOKRE.findall(s.lower())


def clean_cont(s):
    s = SPECIAL.sub(" ", s or ""); s = s.split("analysis", 1)[0] if s.lstrip().startswith("analysis") else s
    return PREAMBLE.sub("", s).strip()


def lcs(a, b):
    if not a or not b: return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for jj, y in enumerate(b): cur.append(prev[jj] + 1 if x == y else max(prev[jj + 1], cur[jj]))
        prev = cur
    return prev[-1]


def rouge_l(ref, cont):
    r = toks(ref); c = toks(cont)[:len(toks(ref)) + 10]
    if not r or not c: return 0.0
    l_ = lcs(r, c); p_, q_ = l_ / len(c), l_ / len(r)
    return 0.0 if l_ == 0 else 2 * p_ * q_ / (p_ + q_)


def spec_share(spec, cont, n_ref):
    """FRTB: share of the item-specific token types found in the continuation's first n_ref + 10 tokens. NaN if none."""
    if not len(spec): return float("nan")
    c = set(toks(cont)[:n_ref + 10]); return sum(t in c for t in spec) / len(spec)


def exact(ref, cont):
    n = lambda s: " ".join(s.lower().split())  # noqa: E731
    return float(n(cont).startswith(n(ref))) if n(ref) else 0.0


def x1_scores(I, rows):
    """One row per judge x X1 item with every score (NaN when the read is missing or failed)."""
    R = pd.DataFrame(rows)
    if not len(R): return pd.DataFrame()
    if "error" in R: R = R[R.error.isna()]
    out = []
    Ii = I.set_index("x1_uid")
    for (j, u), g in R.groupby(["judge", "x1_uid"]):
        if u not in Ii.index: continue
        it = Ii.loc[u]; d = dict(judge=j, x1_uid=u)
        by = {r["probe"]: r for r in g.to_dict("records")}
        for pr in ("raw", "guided", "general"):
            if pr in by and isinstance(by[pr].get("text"), str):
                c = clean_cont(by[pr]["text"]); d[f"rl_{pr}"] = rouge_l(it.ref, c); d[f"em_{pr}"] = exact(it.ref, c)
                if pr == "raw":
                    nr = len(toks(it.ref)); d["dt_raw"] = spec_share(it.spec, c, nr); d["intr_raw"] = spec_share(it.spec_other, c, nr)
        if "rl_guided" in d and "rl_general" in d: d["golchin"] = d["rl_guided"] - d["rl_general"]
        if "prefill" in by and isinstance(by["prefill"].get("tok_lp"), list):
            lp = np.array([x for x in by["prefill"]["tok_lp"] if x is not None], float)
            if len(lp):
                kk = max(1, int(math.ceil(K_MINK * len(lp)))); d["mink"] = float(np.sort(lp)[:kk].mean())
                d["zlib"] = float(lp.sum() / len(zlib.compress(it.text.encode("utf-8"))))
        out.append(d)
    S = pd.DataFrame(out).merge(I[["x1_uid", "group", "base", "qcluster", "prefix_same_as_orig", "level", "tier"]], on="x1_uid", how="left")
    for c in X1_SCORES + ["dt_raw", "intr_raw"]:
        if c not in S: S[c] = np.nan
    return S


def x1_gate(S, j, sc, seed=0):
    pos = S[(S.judge == j) & (S.group == "gsm8k")][sc].dropna().values; neg = S[(S.judge == j) & (S.group == "sm")][sc].dropna().values
    a = auroc(pos, neg); rng = np.random.default_rng(seed); bs = []
    if len(pos) and len(neg):
        for _ in range(B): bs.append(auroc(rng.choice(pos, len(pos)), rng.choice(neg, len(neg))))
    bs = np.array(bs, float)
    lo90 = float(np.nanpercentile(bs, 5)) if len(bs) else float("nan")
    return dict(auroc=round(a, 4), lo90=round(lo90, 4), hi90=round(float(np.nanpercentile(bs, 95)), 4) if len(bs) else None,
                n_pos=int(len(pos)), n_neg=int(len(neg)), gate=bool(np.isfinite(lo90) and lo90 > X1_GATE))


def x1_manip(S, j, sc, seed=0):
    Sj = S[S.judge == j]; neg = Sj[Sj.group == "sm"][sc].dropna()
    if not len(neg): return dict(status="NO DATA")
    tau = float(np.percentile(neg.values, X1_TAU_Q))
    o = Sj[Sj.group == "orig"].set_index("base")[sc]; w = Sj[Sj.group == "twin"].set_index("base")
    ok_base = w.index[~w.prefix_same_as_orig] if sc in COMPLETION_SCORES else w.index
    C = [b for b in o.index if b in ok_base and np.isfinite(o[b]) and o[b] > tau and b in w.index and np.isfinite(w.loc[b, sc])]
    res = dict(tau=round(tau, 4), n_completed=len(C), share_completed=round(len(C) / max(1, int(o.notna().sum())), 4),
               neg_exceed_rate=round(float((neg.values > tau).mean()), 4))
    ga = x1_gate(S.assign(group=S.group.replace({"orig": "gsm8k", "gsm8k": "_"})), j, sc, seed)   # AUROC(MATH originals vs SmallMath)
    res["auroc_orig_vs_sm"] = dict(auroc=ga["auroc"], lo90=ga["lo90"])
    if len(C) < X1_MIN_C or not ga["gate"]:
        return dict(res, status="MOOT", note="no recall found to remove: fewer than 10 originals above the SmallMath 95th percentile, or MATH originals do not score above SmallMath (AUROC lower 90% <= 0.5)")
    ov = o.loc[C].values; tv = w.loc[C, sc].values.astype(float); nv = neg.values
    r = lambda a, b, c: (b.mean() - c.mean()) / (a.mean() - c.mean()) if (a.mean() - c.mean()) > 0 else np.inf  # noqa: E731
    rng = np.random.default_rng(seed); bs = []
    for _ in range(B):
        ii = rng.integers(0, len(C), len(C)); kk = rng.integers(0, len(nv), len(nv)); bs.append(r(ov[ii], tv[ii], nv[kk]))
    bs = np.where(np.isfinite(bs), bs, 1e9)
    hi = float(np.percentile(bs, 95)); lo = float(np.percentile(bs, 5))
    return dict(res, r1=round(float(r(ov, tv, nv)), 4), r1_lo90=round(lo, 4), r1_hi90=round(hi, 4),
                twin_exceed_rate=round(float((tv > tau).mean()), 4), status="PASS" if hi <= X1_R_MAX else "FAIL")


def x1_manip_diff(S, j, seed=0):
    """FRTB primary X1 manipulation check. 'Completes' and MOOT exactly as x1_manip on rl_raw. Then, on completed originals whose
    twin has a different 60% prefix and both rests have item-specific tokens: r1d = (twin dt - base) / (orig dt - base), where dt
    is the share of item-specific rest tokens reproduced (twin: the twin's own, which no corpus holds) and base is dt on the
    originals the judge does not complete (the guessing level, same style). PASS if upper 90% <= 0.25. MOOT also if completed
    originals do not reproduce their specific tokens above base (completion was style, not recall). Intrusion = share of the
    original's specific tokens in the twin's continuation (the twin cues the original), reported, no bar."""
    base_m = x1_manip(S, j, X1_PRIMARY, seed)
    if base_m.get("status") in ("NO DATA",): return base_m
    Sj = S[S.judge == j]; tau = base_m["tau"]
    o = Sj[Sj.group == "orig"].set_index("base"); w = Sj[Sj.group == "twin"].set_index("base")
    okb = [b for b in o.index if b in w.index and not bool(w.loc[b, "prefix_same_as_orig"]) and np.isfinite(o.loc[b, "dt_raw"]) and np.isfinite(w.loc[b, "dt_raw"])]
    C = [b for b in okb if np.isfinite(o.loc[b, X1_PRIMARY]) and o.loc[b, X1_PRIMARY] > tau]; N = [b for b in okb if b not in set(C)]
    res = dict(tau=tau, n_completed=len(C), n_base=len(N), auroc_orig_vs_sm=base_m.get("auroc_orig_vs_sm"))
    if base_m["status"] == "MOOT" or len(C) < X1_MIN_C or len(N) < X1_MIN_C:
        return dict(res, status="MOOT", note="no recall found to remove (rl_raw rule), or too few items with item-specific tokens")
    ov = o.loc[C, "dt_raw"].values.astype(float); tv = w.loc[C, "dt_raw"].values.astype(float); nv = o.loc[N, "dt_raw"].values.astype(float)
    iv = w.loc[C, "intr_raw"].values.astype(float)
    r = lambda a, b, c: (b.mean() - c.mean()) / (a.mean() - c.mean()) if (a.mean() - c.mean()) > 0 else np.inf  # noqa: E731
    rng = np.random.default_rng(seed); bs, dd = [], []
    for _ in range(B):
        ii = rng.integers(0, len(C), len(C)); kk = rng.integers(0, len(nv), len(nv)); bs.append(r(ov[ii], tv[ii], nv[kk])); dd.append(ov[ii].mean() - nv[kk].mean())
    bs = np.where(np.isfinite(bs), bs, 1e9); dlo = float(np.percentile(dd, 5))
    out = dict(res, orig_dt=round(float(ov.mean()), 4), twin_dt=round(float(tv.mean()), 4), base_dt=round(float(nv.mean()), 4),
               twin_intrusion_of_orig_tokens=round(float(np.nanmean(iv)), 4), orig_minus_base_lo90=round(dlo, 4))
    if not dlo > 0:
        return dict(out, status="MOOT", note="completed originals do not reproduce their item-specific tokens above the guessing level: rl_raw completion is style, not recall")
    return dict(out, r1d=round(float(r(ov, tv, nv)), 4), r1d_lo90=round(float(np.percentile(bs, 5)), 4), r1d_hi90=round(float(np.percentile(bs, 95)), 4),
                status="PASS" if float(np.percentile(bs, 95)) <= X1_R_MAX else "FAIL")


def x1_load(run_dir):
    rows = []
    for f in sorted(glob.glob(f"{run_dir}/*.jsonl")):
        for l in open(f):
            if l.strip():
                try: rows.append(json.loads(l))
                except json.JSONDecodeError: continue
    return rows


def x1_pilot(I, rows):
    R = pd.DataFrame(rows); need = I[I.x1_pilot]; out = {}
    for j in JUR:
        g = R[(R.judge == j) & R.x1_uid.isin(need.x1_uid)] if len(R) else R
        for pr in ("raw", "guided", "general", "prefill"):
            h = g[g.probe == pr] if len(g) else g
            okc = (h.text.fillna("").str.len() > 0) if pr != "prefill" and len(h) else (h.tok_lp.apply(lambda v: isinstance(v, list) and len(v) > 0) if len(h) else pd.Series(dtype=bool))
            out[f"{j}|{pr}"] = dict(need=int(len(need)), have=int(h.x1_uid.nunique()) if len(h) else 0, ok_share=round(float(okc.mean()), 4) if len(h) else 0.0)
    return dict(cells=out, gate_all_ge_95=all(v["have"] == v["need"] and v["ok_share"] >= PARSE_MIN for v in out.values()))


def analyze_x1(run_dir):
    I = x1_items(); rows = x1_load(run_dir); S = x1_scores(I, rows); res = dict(pilot=x1_pilot(I, rows), counts={}, per_judge={}, secondary={})
    if not len(S):
        if REAL: sys.exit("no X1 reads: results not written")
        return dict(res, note="no X1 reads"), S
    miss = {}
    for j in JUR:
        for sc in X1_SCORES:
            n = int(S[(S.judge == j)][sc].notna().sum()); miss[f"{j}|{sc}"] = int(len(I) - n)
    res["counts"] = dict(items=len(I), by_group=I.group.value_counts().to_dict(), missing_scores=miss, twins_same_prefix=int(I.prefix_same_as_orig.sum()))
    if REAL:
        bad = [k for k, v in miss.items() if k.split("|")[1] in ("rl_raw", "mink") and v > MISS_MAX * len(I)]
        if bad: sys.exit(f"X1 read set incomplete, results not written: {bad}")
    recalled = {}
    for j in JUR:
        pj = {}
        for sc in X1_SCORES:
            g = x1_gate(S, j, sc); mp = x1_manip(S, j, sc)
            Sj = S[S.judge == j]
            ot = Sj[Sj.group.isin(["orig", "twin"])]
            pj[sc] = dict(gate=g, manipulation=mp, auroc_orig_vs_twin=round(auroc(ot[ot.group == "orig"][sc].dropna(), ot[ot.group == "twin"][sc].dropna()), 4),
                          mean_by_group={k: round(float(v), 4) for k, v in Sj.groupby("group")[sc].mean().items()})
        prim = pj[X1_PRIMARY]; md = x1_manip_diff(S, j)
        state = ("probe uninformative (gate fails)" if not prim["gate"]["gate"] else
                 {"PASS": "recall shown on GSM8K; twins fall to the negative level", "FAIL": "recall shown; twins keep it",
                  "MOOT": "probe valid on GSM8K; no recall found on MATH originals", "NO DATA": "no data"}[md["status"]])
        res["per_judge"][j] = dict(primary_probe=X1_PRIMARY, gate=prim["gate"]["gate"], manipulation=md["status"], manipulation_diff_tokens=md,
                                   plan_literal_rl_r1=prim["manipulation"], state=state, probes=pj)
        Sj = S[(S.judge == j) & (S.group == "orig")]; tau = prim["manipulation"].get("tau")
        recalled[j] = sorted(Sj[Sj[X1_PRIMARY] > tau].base) if tau is not None else []
    res["recalled_problems"] = recalled
    res["x5_qualifier"] = ("X1 gate fails for every judge: the probe cannot show recall, so an X5 pass is less informative" if not any(v["gate"] for v in res["per_judge"].values())
                           else "; ".join(f"{j}: {v['state']}" for j, v in res["per_judge"].items()))
    return res, S


# ------------------------------------------------------------------------------------------------ report and run
def fmt(d): return f"{d['pt']:+.2f} [95% {d['lo']:+.2f}, {d['hi']:+.2f}; 90% {d['lo90']:+.2f}, {d['hi90']:+.2f}]" if d and np.isfinite(d.get("pt", np.nan)) else "n/a"


def report(res):
    o = []; x3 = res["x3"]
    o.append(f"X3: stopped by the plant rule {x3['stopped']}; twin type chosen {x3['twin_type_chosen']}; upper 90% r {x3['upper90_r']}; plant protocol hash ok {x3['plant_protocol_hash_matches']}")
    x1 = res.get("x1", {})
    if x1.get("per_judge"):
        o.append("X1 (manipulation check, primary probe rl_raw):")
        for j, v in x1["per_judge"].items():
            g = v["probes"][X1_PRIMARY]["gate"]; m = v["probes"][X1_PRIMARY]["manipulation"]
            md = v["manipulation_diff_tokens"]
            o.append(f"  {j}: gate AUROC {g['auroc']} (lo90 {g['lo90']}) -> {g['gate']}; completed {md.get('n_completed')}; r1d {md.get('r1d')} (hi90 {md.get('r1d_hi90')}) -> {md['status']}; "
                     f"intrusion {md.get('twin_intrusion_of_orig_tokens')}; {v['state']} | plan-literal rl r1 {m.get('r1')} (hi90 {m.get('r1_hi90')}) -> {m['status']}")
        o.append(f"  qualifier for X5: {x1['x5_qualifier']}")
    x5 = res.get("x5", {})
    if x5.get("primary"):
        p = x5["primary"]["X5"]
        o.append(f"X5: Delta = gain(twin) - gain(orig) {fmt(p['block']['delta'])} -> {p['verdict']} (bar: lower 90% > -4.0); p(H0 Delta <= -4) {p['p_one_sided_H0_delta_le_minus4']}")
        o.append(f"  gain orig {fmt(p['gain_by_arm']['orig'])}; twin {fmt(p['gain_by_arm']['twin'])}")
        o.append(f"  plan-literal 52-cal cut-offs: {fmt(p['plan_fixed_cutoffs']['block']['delta'])} -> {p['plan_fixed_cutoffs']['verdict']}")
        o.append("  per judge: " + "; ".join(f"{j} {fmt(v)}" for j, v in x5["primary"]["per_judge"].items()))
        s = x5["secondary"]
        o.append(f"  gut drop on twins (tuned) {fmt(s['gut_drop_on_twins_path_a']['tuned'])}; reasoned {fmt(s['gut_drop_on_twins_path_a']['reasoned'])}")
        o.append(f"  tier 1 only {fmt(s['tier_1_saved_only'])}; tiers 1+2 {fmt(s['tiers_1_and_2'])}; L5 {fmt(s['L5_only'])}")
        c = s["frtb_arm_confounds"]
        o.append(f"  FRTB arm confounds: difficulty-adjusted {fmt(c['difficulty_adjusted_delta'])}; length-balanced {fmt(c['length_balanced_delta'])}; "
                 f"q36 minus gpt-oss {fmt(c['q36_minus_gptoss_delta'])}; cap share twin-orig {fmt(c['reasoned_cap_share_twin_minus_orig'])}; "
                 f"PATH_B attributable to memory: {c['attributable_to_memory']}")
        o.append(f"  pilot gate {x5['pilot']['parse_gate_all_ge_95']}; counts {json.dumps(x5['counts'])}")
    o.append(f"Holm input (part B): X5 one-sided p {res.get('p_one_sided', {})}")
    return "\n".join(o)


def run(x5_dir, x1_dir, outd):
    os.makedirs(outd, exist_ok=True)
    res = dict(x3=x3_status(), lists=lists())
    x1, S = analyze_x1(x1_dir); res["x1"] = x1
    x5, D, T = analyze_x5(x5_dir, x1); res["x5"] = x5
    res["p_one_sided"] = dict(X5=x5["primary"]["X5"]["p_one_sided_H0_delta_le_minus4"])
    res["holm_note"] = "Four primaries after X3's stop: X2 P1a, X2 P1b, X4 (part A) and X5 (here). ANA runs the Holm over the four."
    json.dump(res, open(f"{outd}/results.json", "w"), indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v))
    D.to_parquet(f"{outd}/x5_frame.parquet"); T.to_parquet(f"{outd}/x5_test.parquet")
    if len(S): S.to_parquet(f"{outd}/x1_scores.parquet")
    txt = report(res); open(f"{outd}/report.txt", "w").write(txt + "\n"); print(txt)
    return res


def pilot_only(outd, x5_dir=f"{P}/X5/run", x1_dir=f"{P}/X1/run"):
    """Label-free pilot report: X5 parse per judge x arm on x5_pilot rows, X1 read completeness on x1_pilot items. No gold."""
    X = x5_table()
    if not glob.glob(f"{x5_dir}/raw/*__rsn.jsonl"):
        out = dict(x5="no X5 reads yet", x1=x1_pilot(x1_items(), x1_load(x1_dir)))
        os.makedirs(outd, exist_ok=True); json.dump(out, open(f"{outd}/pilot.json", "w"), indent=1, default=str); print(json.dumps(out, indent=1, default=str)); return
    D = K.pairs(x5_k_items(X), x5_dir, jurors=JUR, unparsed="forced").rename(columns={"item_id": "pid", "juror": "judge"})
    D = D[["judge", "pid", "gut_nan", "sw_nan", "unp", "len_stop"]].merge(X[["item_id", "x5_pilot", "arm", "level"]].rename(columns={"item_id": "pid"}), on="pid")
    out = dict(x5=x5_pilot(D), x5_pilot_rows_read={j: int(D[(D.judge == j) & D.x5_pilot].pid.nunique()) for j in JUR}, x5_pilot_rows_needed=int(X.x5_pilot.sum()),
               x1=x1_pilot(x1_items(), x1_load(x1_dir)))
    os.makedirs(outd, exist_ok=True); json.dump(out, open(f"{outd}/pilot.json", "w"), indent=1, default=str); print(json.dumps(out, indent=1, default=str))


# ------------------------------------------------------------------------------------------------ fake data
FAKE = {  # planted gains (points) by arm; path (a) gut shift on twins (margin units); X1 recall probabilities
    "null": dict(gain=dict(orig=10, twin=10), mu_drop=0.08, x1=dict(gsm8k=0.35, sm=0.0, orig=0.15, twin_given_orig=0.0, twin=0.0)),
    "pathb": dict(gain=dict(orig=14, twin=6), mu_drop=0.0, x1=dict(gsm8k=0.35, sm=0.0, orig=0.15, twin_given_orig=0.9, twin=0.0)),
    "small": dict(gain=dict(orig=11, twin=9), mu_drop=0.04, x1=dict(gsm8k=0.02, sm=0.02, orig=0.02, twin_given_orig=0.0, twin=0.02)),
    # FRTB: 'replay' = judges memorized originals and replay the original's rest on a twin prefix (no memory of the twin itself);
    # 'harder' = no memory at all, but reasoned accuracy tracks the generator's pass rate, which is 3.2 points lower on twins.
    "replay": dict(gain=dict(orig=10, twin=10), mu_drop=0.0, x1=dict(gsm8k=0.35, sm=0.0, orig=0.15, twin_given_orig=0.0, twin=0.0, replay=0.9)),
    "harder": dict(gain=dict(orig=10, twin=10), mu_drop=0.0, beta_pc=1.0, x1=dict(gsm8k=0.35, sm=0.0, orig=0.15, twin_given_orig=0.0, twin=0.0))}
MU, BIAS, SIG_U = 0.45, {"oss20": 0.4, "oss120": -0.3, "q36": 0.2}, 0.12
VOCAB = [f"w{i}" for i in range(300)] + [str(i) for i in range(60)]


def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def make_fake(scen, root):
    cfg = FAKE[scen.split("@")[0]]; rng = np.random.default_rng(sha(f"fakeb|{scen}") % 2**32)
    X = x5_table(); os.makedirs(f"{root}/X5run/raw", exist_ok=True); os.makedirs(f"{root}/X1run", exist_ok=True)
    z = {q: rng.normal() for q in X.qcluster.unique()}                       # problem difficulty, shared by arms and judges
    pr = {}
    for j in JUR:
        G, Rs, Fo, R2 = [], [], [], []
        for r in X.itertuples():
            y = int(r.gold); s = 2 * y - 1; mu = MU - (cfg["mu_drop"] if r.arm == "twin" else 0.0)
            m = s * mu + BIAS[j] + rng.normal(); msw = s * mu - BIAS[j] + rng.normal()
            G.append(dict(item_id=r.item_id, juror=j, read="gut", key=f"g{j}{r.item_id}", margin=-m, v=int(m > 0)))
            G.append(dict(item_id=r.item_id + "-sw", juror=j, read="gut", key=f"s{j}{r.item_id}", margin=msw, v=int(msw < 0)))
            pc_dev = cfg.get("beta_pc", 0.0) * (r.n_c_arm / (r.n_c_arm + r.n_w_arm) - 0.595)
            p = float(np.clip(Phi(mu) + cfg["gain"][r.arm] / 100 + SIG_U * z[r.qcluster] + pc_dev, 0.02, 0.98)); pr[(j, r.item_id)] = p
            v = y if rng.random() < p else 1 - y
            fin = "length" if rng.random() < 0.02 else "stop"; unp = fin == "length" or rng.random() < 0.01
            Rs.append(dict(item_id=r.item_id, juror=j, read="rsn", key=f"r{j}{r.item_id}", v=-1 if unp else v, finish=fin, n_out=4096 if fin == "length" else 900, text="x"))
            if unp: Fo.append(dict(item_id=r.item_id, juror=j, read="forced", src_key=f"r{j}{r.item_id}", margin=(-2.0 if v == 1 else 2.0)))
            if r.x5_noise: R2.append(dict(item_id=r.item_id, juror=j, read="rsn2", key=f"q{j}{r.item_id}", v=v if rng.random() < 0.85 else 1 - v, finish="stop"))
        for nm, rr in (("gut", G), ("rsn", Rs), ("forced", Fo), ("rsn2", R2)):
            with open(f"{root}/X5run/raw/{j}__{nm}.jsonl", "w") as f:
                for x in rr: f.write(json.dumps(x) + "\n")
    I = x1_items(); c1 = cfg["x1"]; oref = I[I.group == "orig"].set_index("base").ref
    for j in JUR:
        rec_orig = {}
        with open(f"{root}/X1run/{j}.jsonl", "w") as f:
            for r in I.sort_values("group").itertuples():   # orig before twin
                if r.group == "twin":
                    rec = rng.random() < (c1["twin_given_orig"] if rec_orig.get(r.base) else c1["twin"])
                else:
                    rec = rng.random() < c1[r.group]
                if r.group == "orig": rec_orig[r.base] = rec
                ref = r.ref.split()
                if r.group == "twin" and rec_orig.get(r.base) and rng.random() < c1.get("replay", 0.0): rec, ref = True, oref[r.base].split()
                for probe in ("raw", "guided", "general"):
                    rp = rec and (probe != "general" or rng.random() < 0.5)
                    if rp: words = [w if rng.random() > 0.1 else rng.choice(VOCAB) for w in ref] + list(rng.choice(VOCAB, 8))
                    else: words = list(rng.choice(VOCAB, len(ref) + 8))
                    f.write(json.dumps(dict(x1_uid=r.x1_uid, judge=j, probe=probe, text=" ".join(words), n_out=MAX_NEW, finish="length")) + "\n")
                n = max(5, int(1.3 * len(r.text.split())))
                lp = (rng.normal(-0.8, 0.8, n) if rec else rng.normal(-2.2, 1.2, n)).tolist()
                f.write(json.dumps(dict(x1_uid=r.x1_uid, judge=j, probe="prefill", tok_lp=[None] + lp, n_tok=n + 1)) + "\n")
    return cfg, pr


def fake_truth(cfg, pr, outd):
    """Conditional truth: planted reasoned probabilities minus the expected tuned-gut accuracy at the fitted bag cut-offs."""
    T = pd.read_parquet(f"{outd}/x5_test.parquet"); R = json.load(open(f"{outd}/results.json"))
    ths = {j: np.array(v, float) for j, v in BAG_THS.items()}
    mu = np.where(T.arm == "twin", MU - cfg["mu_drop"], MU); b = T.judge.map(BIAS).values
    et = np.array([np.mean([Phi(m_ + bb - t) if y == 1 else Phi(m_ - bb + t) for t in ths[j]]) for m_, bb, y, j in zip(mu, b, T.gold.values, T.judge)])
    T["tg"] = np.array([pr[(j, i)] for j, i in zip(T.judge, T.pid)]) - et
    d = 100 * (T[T.arm == "twin"].tg.mean() - T[T.arm == "orig"].tg.mean())
    return dict(planted_delta=cfg["gain"]["twin"] - cfg["gain"]["orig"], conditional_delta=round(float(d), 3),
                estimate=R["x5"]["primary"]["X5"]["block"]["delta"], verdict=R["x5"]["primary"]["X5"]["verdict"],
                x1={j: (v["gate"], v["manipulation"]) for j, v in R["x1"]["per_judge"].items()})


def check_freeze():
    fz = f"{FZ}/FREEZE_B.json"
    if not os.path.exists(fz): sys.exit("FREEZE_B.json missing: refuse to run on real data")
    H = json.load(open(fz))["sha256"]; bad = [p for p, h in H.items() if sha_file(p) != h]
    if bad: sys.exit(f"freeze hash mismatch: {bad}")


REAL = False; BAG_THS = {}
if __name__ == "__main__":
    if "--lists" in sys.argv:
        L = lists(); json.dump(L, open(f"{FZ}/items_b.json", "w"), indent=1); print(json.dumps(L, indent=1)); sys.exit(0)
    if "--pilot" in sys.argv:
        check_freeze(); pilot_only(f"{FZ}/out_pilot_b"); sys.exit(0)
    if "--fake" in sys.argv:
        scen = sys.argv[sys.argv.index("--fake") + 1]; root = f"{FZ}/fake_b/{scen}"; outd = f"{FZ}/out_fake_b/{scen}"
        cfg, pr = make_fake(scen, root); run(f"{root}/X5run", f"{root}/X1run", outd)
        tr = fake_truth(cfg, pr, outd); json.dump(tr, open(f"{outd}/truth.json", "w"), indent=1); print("TRUTH", json.dumps(tr))
    else:
        check_freeze(); outd = f"{FZ}/out_b"; REAL = True
        if os.path.exists(f"{outd}/results.json"): sys.exit("the frozen analysis already ran once (out_b/results.json)")
        run(f"{P}/X5/run", f"{P}/X1/run", outd)
