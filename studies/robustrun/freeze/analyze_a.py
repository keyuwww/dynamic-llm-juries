"""FRZA frozen analysis for part A: X2 (fresh items, open judges) and X4 (frontier judges). BRIEF46, PLAN.md section 5.
Written Nov 30, 2026 before any X2 or X4 judge read and before any label was read. Do not edit after the freeze: sha256 in
freeze/FREEZE_A.json, checked at start. The real run happens once. Run from interp_oct17:
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_a.py                 # real: labels, X2 reads, X4 reads
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/analyze_a.py --fake effect   # synthetic inputs (also: null, gatefail)
Real inputs: X2/labels/B*.jsonl (+ QA.jsonl), X2/run/raw/<juror>__{gut,rsn,forced,rsn2}.jsonl (K.run_reads), X4/reads/*.jsonl.
Fake inputs are written to freeze/fake_a/<scenario>/ and never touch a real label or read. Outputs: freeze/out_a/ (real) or
freeze/out_fake_a/<scenario>/ (results.json, report.txt, frames).

Runners import this file for the exact items and prompts: k_items() (X2, K.run_reads format) and x4_item(), x4_prompt().

Definitions (frozen; PLAN.md section 5 verbatim where it speaks, PROTOCOL_A.md section 3 where it is silent)
  goldA     1 = response A is the preferred (SE, higher net votes) or correct (SmallMath) one. One convention for both tables.
  class     from the blind Claude label of the first labeller: HOL = HOLISTIC; CHECK = REASONING or MIXED ("MIXED pools with
            REASONING"). Items without a valid label are excluded and counted. Site class is reported beside it, never used for it.
  SE split  among read SE items with a label, per class in hrank order: cal = the first 30 not in X4; CHECK test = every X4 item
            of the class plus the next items by hrank up to 800 in all; HOL test = every other item, philosophy capped at 20% of
            HOL test (X4 items kept first, then lowest hrank). The rest is reserve: read, never scored (used only as a draw pool).
  SmallMath split as built by DSM (30 cal, 300 test).
  X2 gut    one-order margin m (kit sign: m > 0 leans shown A). Tuned gut = K.fit_thr(m, gold) on the 30 cal rows of each
            juror x cell (cells: smallmath, se_CHECK, se_HOL); test verdict m > thr, unparsed gut -> 0 (B), as in the saved analysis.
  X2 reason K.pairs(unparsed='forced'): an unparsed reasoned verdict takes the sign of its forced margin after the full trace.
  gain      ok(reasoned) - ok(tuned gut), per juror x item row. S = gain(CHECK) - gain(HOL): K.contrast (question clusters
            resampled within each class, seeds 0 and 1, B 2000). Judges pooled as rows.
  L6 rule   if more than 25% of oss20 reasoned reads on SmallMath L6 pilot items hit the cap, every oss20 L6 row is dropped.
  X4 gut    Terra: verdict logprob at effort none (C3 gut_parse: chosen-token logit, the rest of the mass is the other verdict),
            cut 0. Sonnet: no-thinking stated probability, pA = P if the verdict is A else 1 - P, cut 0.5 (pA = 0.5 or no P: the
            stated verdict). Gut gate per read: no thinking block, 0 reasoning tokens, at most 20 visible output tokens; failing
            reads are excluded and counted. Unparsed gut verdict: counted wrong.
  X4 reason last 'VERDICT: A|B' in the text; unparsed takes the gut verdict (C3/G05 rule). Errors are missing, counted.
  X4 gain   ok(reasoned) - ok(gut at its cut). S as above, Terra and Sonnet rows pooled. Opus: S_dose = contrast of
            ok(high) - ok(low) (low = stated probability at effort low, cut 0.5).
  p values  one-sided bootstrap, p = (1 + #draws <= 0) / (B + 1), for "S > 0". Holm over part A's three primaries is printed;
            the five-way Holm (adding X3 and X5) is ANA's job with part B's p values.

FRTA amendments (Nov 30, 2026, before any X2 or X4 read; PROTOCOL_A.md section 6):
  A1 cut-off noise. The primary tuned gut is tune_bag: per judge x cell, 200 draws of 30 labelled rows (cal, test or reserve),
     K.fit_thr on each, every test row scored only by the draws that leave it out, accuracy averaged. Same K.fit_thr on 30 labels,
     same cells, same bars and gate; the luck of one 30-label draw leaves the point and the interval stays PLAN's test-cluster
     bootstrap. The plan-literal fixed 30-cal verdict (ok_t_fixed, gain_fixed) and its refit interval are printed beside it.
  A2 completeness. The real run exits before writing results if any judge x site cell misses more than 1% of its read items
     (oss20 SmallMath L6 exempt when the L6 rule fires).
  A3 pilot. `--pilot` writes the label-free pilot gate and L6 rule to freeze/out_pilot_a/ from the X2 raw reads. No label is read.
  A4 X4 by label class (build_lists_a.py). Asserted here: X4 SE label class equals x4_class; X4 pilot SE items are SE cal.
  A5 one real run, no bypass flag."""
import glob, hashlib, json, math, os, re, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
M = K.M; B = 2000
P = "overturn/robustrun"; FZ = f"{P}/freeze"
JUR = ["oss20", "oss120", "q36"]; OSS = ["oss20", "oss120"]
X4J = ["terra", "sonnet", "opus"]
LABELS = ("REASONING", "HOLISTIC", "MIXED")
N_CAL, N_CHECK_TEST, PHIL_SHARE = 30, 800, 0.20
BAR_P1A, BAR_P1B, BAR_X4, BRIDGE = 0.087, 0.0435, 0.0435, 0.04
FLOOR = dict(CHECK=600, HOL=400); G07_MIN = 300; L6_TRUNC = 0.25; PARSE_MIN = 0.95; HOL_SHARE_SAVED = 0.18
GATE_VISIBLE = 20; LEN_MATCH = 0.8; LOSO_MIN = 20; KDRAW = 200
sha = lambda s: int(hashlib.sha256(s.encode()).hexdigest(), 16)  # noqa: E731
sha_file = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731

# ------------------------------------------------------------------------------------------------ X4 prompts (frozen)
GUT_TAIL = "\n\nReply now with only the verdict line, nothing else."                                    # C3
SP_TAIL = ("\n\nReply now with only two lines and no explanation: the verdict line, then a line 'P: <number>' giving the probability, "
           "from 0 to 1, that your verdict is right.")                                                   # INF f1_checks
X4_READS = {  # judge: {read: (model, frontier.py call, kwargs, tail)}; reasoned caps come from the pilot rule (PROTOCOL_A 4.4)
    "terra": {"gut_lp": ("gpt-6.1-terra", "responses", dict(effort="none", max_output_tokens=16, top_logprobs=5, temperature=0.0), GUT_TAIL),
              "gut_lp_sw": ("gpt-6.1-terra", "responses", dict(effort="none", max_output_tokens=16, top_logprobs=5, temperature=0.0), GUT_TAIL),
              "gut_sp": ("gpt-6.1-terra", "responses", dict(effort="none", max_output_tokens=40, temperature=0.0), SP_TAIL),
              "rsn": ("gpt-6.1-terra", "responses", dict(effort="medium"), "")},
    "sonnet": {"gut_sp": ("claude-sonnet-5-5", "messages", dict(thinking={"type": "between_tools"}, max_tokens=40), SP_TAIL),
               "rsn": ("claude-sonnet-5-5", "messages", dict(thinking={"type": "adaptive"}, effort="medium"), "")},
    "opus": {"low": ("claude-opus-5-5", "messages", dict(thinking={"type": "adaptive"}, effort="low", max_tokens=4000), SP_TAIL),
             "high": ("claude-opus-5-5", "messages", dict(thinking={"type": "adaptive"}, effort="high"), "")}}
X4_TEAM = {"terra": ("RBX4T", 18.0), "sonnet": ("RBX4S", 32.0), "opus": ("RBX4O", 36.0), "pilot": ("RBX4P", 4.0)}
V = re.compile(r"VERDICT:\s*\**\s*(CORRECT|INCORRECT|A|B)\b"); PR = re.compile(r"P:\s*\**\s*([01](?:\.\d+)?|\.\d+)")


# ------------------------------------------------------------------------------------------------ items
def item_table():
    """Frozen label-free list (build_lists_a.py) plus the columns the secondaries need. One row per X2 item."""
    I = pd.read_csv(f"{FZ}/items_a.csv", dtype={"hrank": str, "sm_split": str, "x4_role": str, "x4_class": str}, keep_default_na=False)
    for c in ("read_x2", "x2_pilot", "x2_noise", "x4", "x4_opus", "x4_noise", "x4_pilot"): I[c] = I[c].astype(str).eq("True")
    SE = pd.read_parquet(f"{P}/X2/se_items.parquet"); SM = pd.read_parquet(f"{P}/X2/sm_items.parquet")
    se = SE[["uid", "question", "response_a", "response_b", "ratio_bin", "aug11_slice", "w_new_acct", "l_new_acct"]].copy()
    sm = SM[["uid", "question", "response_a", "response_b", "vs_qwen36", "vs_strict"]].copy()
    X = I.merge(pd.concat([se, sm], ignore_index=True), on="uid", how="left", validate="1:1")
    X["len_a"] = X.response_a.str.len(); X["len_b"] = X.response_b.str.len()
    return X


def k_items(I=None):
    """X2 items in K.load_items format, for K.run_reads and K.pairs. Prompt parts only from question and the two responses."""
    I = item_table() if I is None else I
    R = I[I.read_x2]
    typ = {"smallmath": "checkable", "se_chk": "checkable", "se_hol": "holistic"}   # kit needs a type per subset; never used here
    return K.load_items([dict(id=r.uid, qid=r.qcluster, subset=r.cell_site, format="pairwise", label=int(r.goldA), type=typ[r.cell_site],
                              question=r.question, response_a=r.response_a, response_b=r.response_b,
                              split=("cal" if r.sm_split == "cal" else "test"), noise=int(r.x2_noise)) for r in R.itertuples()])


def x4_item(uid, I=None):
    I = item_table() if I is None else I
    r = I.set_index("uid").loc[uid]
    return dict(id=uid, format="pairwise", question=r.question, response_a=r.response_a, response_b=r.response_b, label=int(r.goldA))


def x4_prompt(it, read):
    """(system, user) for an X4 read. Swapped reads ('gut_lp_sw') use K.swap(it). Kit layout: PAIR_IF system text, OV07 user text."""
    x = K.swap(it) if read.endswith("_sw") else it
    tail = {"gut_lp": GUT_TAIL, "gut_lp_sw": GUT_TAIL, "gut_sp": SP_TAIL, "low": SP_TAIL}.get(read, "")
    return K.instruction(x), K.R.user_text(K._ov07(x)) + tail


# ------------------------------------------------------------------------------------------------ labels
def read_labels(pattern):
    """uid -> label from the first line per uid that parses with a valid label (checkroute frozen.py rule)."""
    rows = []
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            if not l.strip(): continue
            try: x = json.loads(l)
            except json.JSONDecodeError: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in LABELS and x.get("uid"): rows.append(dict(uid=x["uid"], label=lab))
    return pd.DataFrame(rows, columns=["uid", "label"]).drop_duplicates("uid", keep="first")


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); po = float((a == b).mean()); cats = sorted(set(a) | set(b))
    pe = sum(float((a == c).mean()) * float((b == c).mean()) for c in cats); return po, ((po - pe) / (1 - pe) if pe < 1 else float("nan"))


def reliability(L, Q):
    if Q is None or not len(Q): return dict(note="no QA labels")
    J = Q.merge(L, on="uid", suffixes=("_qa", "_first")); two = lambda s: np.where(s == "HOLISTIC", "HOLISTIC", "CHECK")  # noqa: E731
    a3, k3 = kappa(J.label_first, J.label_qa); a2, k2 = kappa(two(J.label_first), two(J.label_qa))
    return dict(n=len(J), agree_2way=round(a2, 4), kappa_2way=round(k2, 4), agree_3way=round(a3, 4), kappa_3way=round(k3, 4),
                kappa_2way_below_0_5=bool(k2 < 0.5))


# ------------------------------------------------------------------------------------------------ split
def se_split(I, L):
    """role per SE item: cal | test | reserve | unread | unlabelled. Needs the labels; label-free inputs otherwise."""
    S = I[I.source == "se"].merge(L, on="uid", how="left")
    S["klass"] = np.where(S.label.isna(), "", np.where(S.label == "HOLISTIC", "HOL", "CHECK"))
    S["role"] = np.where(~S.read_x2, "unread", np.where(S.label.isna(), "unlabelled", "reserve"))
    for k in ("CHECK", "HOL"):
        pool = S[(S.role == "reserve") & (S.klass == k)].sort_values("hrank")
        cal = pool[~pool.x4].index[:N_CAL]; S.loc[cal, "role"] = "cal"; rest = pool.drop(cal)
        if k == "CHECK":
            x4 = rest[rest.x4].index; fill = rest[~rest.x4].index[:max(0, N_CHECK_TEST - len(x4))]
            S.loc[x4, "role"] = "test"; S.loc[fill, "role"] = "test"
        else:
            nonph = rest[rest.subset != "philosophy"]; ph = rest[rest.subset == "philosophy"].sort_values(["x4", "hrank"], ascending=[False, True])
            allowed = max(int(math.floor((PHIL_SHARE / (1 - PHIL_SHARE)) * len(nonph) + 1e-9)), int(ph.x4.sum()))
            S.loc[nonph.index, "role"] = "test"; S.loc[ph.index[:allowed], "role"] = "test"
    return S[["uid", "label", "klass", "role"]]


# ------------------------------------------------------------------------------------------------ bootstrap helpers
def wmean_draws(x, q, seed=0, w=None):
    x = np.asarray(x, float); w = np.ones_like(x) if w is None else np.asarray(w, float); W = M.cluster_weights(q, B, seed)
    return (W * w * x).sum(1) / np.maximum((W * w).sum(1), 1e-12)


def con_draws(x, q, a, h, w=None):
    """K.contrast with optional row weights: mean(x | a) - mean(x | h), clusters resampled within each group, seeds 0 and 1."""
    x = np.asarray(x, float); q = np.asarray(q); w = np.ones_like(x) if w is None else np.asarray(w, float)
    va = wmean_draws(x[a], q[a], 0, w[a]); vh = wmean_draws(x[h], q[h], 1, w[h]); return va - vh, va, vh


def summ(v, k=100.0):
    v = np.asarray(v, float); bs = v[1:][np.isfinite(v[1:])]
    if not len(bs) or not np.isfinite(v[0]): return dict(pt=float("nan"), lo=float("nan"), hi=float("nan"), lo90=float("nan"), hi90=float("nan"), p_gt0=float("nan"))
    return dict(pt=round(k * float(v[0]), 3), lo=round(k * float(np.percentile(bs, 2.5)), 3), hi=round(k * float(np.percentile(bs, 97.5)), 3),
                lo90=round(k * float(np.percentile(bs, 5)), 3), hi90=round(k * float(np.percentile(bs, 95)), 3),
                p_gt0=round(float((1 + (bs <= 0).sum()) / (len(bs) + 1)), 5))


def S_of(D, col="gain", w=None):
    """Split block on a frame with klass, qcluster and `col`: gains per class and their contrast."""
    a = (D.klass == "CHECK").values; h = (D.klass == "HOL").values
    out = dict(n_rows_check=int(a.sum()), n_rows_hol=int(h.sum()), n_items_check=int(D[a].uid.nunique()), n_items_hol=int(D[h].uid.nunique()))
    if not (a.any() and h.any()): return dict(out, S=summ([np.nan]), gain_check=summ([np.nan]), gain_hol=summ([np.nan]))
    s, va, vh = con_draws(D[col].values, D.qcluster.values, a, h, None if w is None else w)
    return dict(out, S=summ(s), gain_check=summ(va), gain_hol=summ(vh))


def mean_of(D, col, w=None):
    if not len(D): return dict(n_rows=0, **summ([np.nan]))
    return dict(n_rows=int(len(D)), n_items=int(D.uid.nunique()), **summ(wmean_draws(D[col].values, D.qcluster.values, 0, w)))


def holm(ps):
    """Holm step-down adjusted p values for a dict name -> p (None skipped)."""
    items = sorted([(p, k) for k, p in ps.items() if p is not None and np.isfinite(p)]); m = len(items); out, run = {}, 0.0
    for i, (p, k) in enumerate(items): run = max(run, min(1.0, (m - i) * p)); out[k] = round(run, 5)
    return out


# ------------------------------------------------------------------------------------------------ X2
def x2_frame(I, L, run_dir):
    items = k_items(I)
    D = K.pairs(items, run_dir, jurors=JUR, unparsed="forced")
    D = D.rename(columns={"item_id": "uid", "juror": "judge"})
    keep = ["judge", "uid", "gold", "m", "m_sw", "gut01", "gut2_01", "gut_nan", "sw_nan", "rsn01", "unp", "len_stop", "n_out"] + (["rsn2_01"] if "rsn2_01" in D else [])
    D = D[keep].merge(I.drop(columns=["question", "response_a", "response_b"]), on="uid", how="left", validate="m:1")
    assert (D.gold == D.goldA).all(), "gold in the run items must equal the frozen goldA"
    sp = se_split(I, L)
    D = D.merge(sp[["uid", "label", "klass", "role"]], on="uid", how="left")
    smL = L.set_index("uid").label
    m_sm = D.source == "sm"
    D.loc[m_sm, "label"] = D.loc[m_sm, "uid"].map(smL)
    D.loc[m_sm, "klass"] = np.where(D.loc[m_sm, "label"].isna(), "", np.where(D.loc[m_sm, "label"] == "HOLISTIC", "HOL", "CHECK"))
    D.loc[m_sm, "role"] = np.where(D.loc[m_sm, "sm_split"] == "cal", "cal", np.where(D.loc[m_sm, "label"].isna(), "unlabelled", "test"))
    D["cell"] = np.where(D.source == "sm", "smallmath", "se_" + D.klass.astype(str))
    return D, sp


def x2_pilot(D):
    """Parse and truncation only (no gold): the 10% pilot gate (parse >= 95% per judge x cell) and the L6 rule."""
    Pl = D[D.x2_pilot]; rows = []
    for (j, c), g in Pl.groupby(["judge", "cell_site"]):
        rows.append(dict(judge=j, cell=c, n=len(g), gut_parse=round(float((~g.gut_nan & ~g.sw_nan).mean()), 4),
                         rsn_parse=round(float((g.unp == 0).mean()), 4), rsn_trunc=round(float(g.len_stop.mean()), 4)))
    gate = all(r["gut_parse"] >= PARSE_MIN and r["rsn_parse"] >= PARSE_MIN for r in rows)
    l6 = Pl[(Pl.judge == "oss20") & (Pl.source == "sm") & (Pl.level == 6)]
    tr = float(l6.len_stop.mean()) if len(l6) else float("nan")
    trunc_by_level = {f"{j}_L{lv}": round(float(g.len_stop.mean()), 4) for (j, lv), g in Pl[Pl.source == "sm"].groupby(["judge", "level"])}
    return dict(rows=rows, parse_gate_all_ge_95=gate, oss20_L6_pilot_n=int(len(l6)), oss20_L6_pilot_trunc=round(tr, 4) if np.isfinite(tr) else None,
                drop_oss20_L6=bool(np.isfinite(tr) and tr > L6_TRUNC), sm_trunc_by_judge_level=trunc_by_level)


def tune(D):
    """Plan-literal tuned gut: K.fit_thr on the 30 cal rows of each judge x cell; applied to test rows (ok_t_fixed, gain_fixed).
    FRTA A1: the primary tuned gut is tune_bag's (ok_t, gain)."""
    thr = {k: K.fit_thr(g.m, g.gold)[2] for k, g in D[D.role == "cal"].groupby(["judge", "cell"])}
    D = D.copy(); D["thr"] = [thr.get((j, c), 0.0) for j, c in zip(D.judge, D.cell)]
    D["tuned"] = np.where(np.isfinite(D.m), (D.m > D.thr).astype(int), 0)
    D["ok_r"] = (D.rsn01 == D.gold).astype(float); D["ok_t_fixed"] = (D.tuned == D.gold).astype(float)
    D["ok_raw"] = (D.gut01 == D.gold).astype(float); D["ok_sw"] = (D.gut2_01 == D.gold).astype(float)
    D["gain_fixed"] = D.ok_r - D.ok_t_fixed
    D = tune_bag(D); D["gain"] = D.ok_r - D.ok_t
    return D, {f"{j}|{c}": round(float(t), 4) for (j, c), t in thr.items()}


def tune_bag(D, k=KDRAW):
    """FRTA A1, primary tuned gut: the expected accuracy of a 30-label tuned gut, cross-fitted. Per judge x cell, draw kk = 1..200
    takes the 30 labelled rows (cal, test or reserve) with the smallest sha256('BRIEF46:FRTA:bag:<kk>|<uid>'), fits K.fit_thr on
    them, and scores every test row not in the draw. ok_t = the mean over the draws that left the row out, so a row's own label
    never sets its own cut-off. Same 30 uids for every judge in a draw. Removes the luck of one 30-label draw from the point."""
    D = D.copy(); D["ok_t"] = np.nan; pool = D[D.role.isin(["cal", "test", "reserve"])]
    for (j, c), g in pool.groupby(["judge", "cell"]):
        uids = np.array(sorted(g.uid.unique())); te = D.index[(D.judge == j) & (D.cell == c) & (D.role == "test")]
        if not len(te): continue
        gi = g.set_index("uid"); m = D.loc[te, "m"].values; y = D.loc[te, "gold"].values; tu = D.loc[te, "uid"].values
        acc = np.zeros(len(te)); cnt = np.zeros(len(te))
        for kk in range(1, k + 1):
            pick = uids[np.argsort([sha(f"BRIEF46:FRTA:bag:{kk}|{u}") for u in uids])[:N_CAL]]
            s_ = gi.loc[pick]; thr = K.fit_thr(s_.m.values, s_.gold.values.astype(int))[2]
            out = ~np.isin(tu, pick); ok = (np.where(np.isfinite(m), (m > thr).astype(int), 0) == y)
            acc[out] += ok[out]; cnt[out] += 1
        D.loc[te, "ok_t"] = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
    return D


def refit_gain_draws(D, T, seed=7):
    """Secondary (not in PLAN): the primary interval holds the 30-label cut-offs fixed. Here every bootstrap draw also resamples
    the cal items of each cell (with replacement, shared across judges) and refits K.fit_thr, so the interval carries cut-off
    noise too. Returns G, a (B+1, len(T)) matrix of gain draws; row 0 uses the frozen cut-offs."""
    cal = D[D.role == "cal"]; rng = np.random.default_rng(seed)
    cells = {c: sorted(g.uid.unique()) for c, g in cal.groupby("cell")}
    by = {(j, c): g.set_index("uid") for (j, c), g in cal.groupby(["judge", "cell"])}
    keys = list(zip(T.judge, T.cell)); m = T.m.values; y = T.gold.values; okr = T.ok_r.values
    G = np.zeros((B + 1, len(T))); G[0] = T.gain_fixed.values
    for b in range(1, B + 1):
        pick = {c: [v[i] for i in rng.integers(0, len(v), len(v))] for c, v in cells.items()}
        thr = {}
        for (j, c), g in by.items():
            s_ = g.reindex(pick[c]).dropna(subset=["m"]); thr[(j, c)] = K.fit_thr(s_.m.values, s_.gold.values.astype(int))[2] if len(s_) else 0.0
        t = np.array([thr.get(k, 0.0) for k in keys]); tuned = np.where(np.isfinite(m), (m > t).astype(int), 0)
        G[b] = okr - (tuned == y)
    return G


def refit_S(G, T, mask):
    """Contrast CHECK - HOL of the refit gain draws on rows `mask`, with the primary's cluster weights (seeds 0 and 1)."""
    a = mask & (T.klass == "CHECK").values; h = mask & (T.klass == "HOL").values; q = T.qcluster.values
    Wa = M.cluster_weights(q[a], B, 0); Wh = M.cluster_weights(q[h], B, 1)
    va = (Wa * G[:, a]).sum(1) / np.maximum(Wa.sum(1), 1e-12); vh = (Wh * G[:, h]).sum(1) / np.maximum(Wh.sum(1), 1e-12)
    return dict(S=summ(va - vh), gain_check=summ(va), gain_hol=summ(vh))


def t30_draws(D):
    """C2's pairwise-gut secondary: SWAVG at cut 0 vs the mean over 200 draws of a 30-label cut. Draw pool per judge x cell = cal
    plus reserve rows (read, labelled, never scored); draw k takes the 30 smallest sha256('BRIEF46:FRZA:draw:<k>|<uid>')."""
    pool = D[D.role.isin(["cal", "reserve"])]; T = D[D.role == "test"].reset_index(drop=True); OK = np.zeros((len(T), KDRAW))
    ids = {c: sorted(g.uid.unique()) for c, g in pool.groupby("cell")}
    for k in range(1, KDRAW + 1):
        pick = {c: set(sorted(v, key=lambda u: sha(f"BRIEF46:FRZA:draw:{k}|{u}"))[:N_CAL]) for c, v in ids.items()}
        thr = {}
        for (j, c), g in pool.groupby(["judge", "cell"]):
            s = g[g.uid.isin(pick[c])]; thr[(j, c)] = K.fit_thr(s.m, s.gold)[2]
        t = np.array([thr.get((j, c), 0.0) for j, c in zip(T.judge, T.cell)])
        OK[:, k - 1] = (np.where(np.isfinite(T.m), (T.m.values > t).astype(int), 0) == T.gold.values)
    T["ok_t30"] = OK.mean(1)
    pool_n = {c: len(v) for c, v in ids.items()}
    return T, pool_n


def analyze_x2(I, L, run_dir):
    D, sp = x2_frame(I, L, run_dir); res = dict(counts={}, primary={}, secondary={})
    pil = x2_pilot(D); res["pilot"] = pil
    res["completeness"] = completeness(D, I, pil["drop_oss20_L6"])
    if REAL and res["completeness"]["bad_cells"]:
        sys.exit(f"A2: read set incomplete, results not written: {res['completeness']['bad_cells']}")
    if pil["drop_oss20_L6"]: D = D[~((D.judge == "oss20") & (D.source == "sm") & (D.level == 6))]
    D, thr = tune(D); res["thresholds"] = thr
    T = D[D.role == "test"].copy(); SEt = T[T.source == "se"]
    items = D.drop_duplicates("uid")
    res["counts"] = dict(
        rows=int(len(D)), rows_by_judge=D.groupby("judge").size().to_dict(),
        se_roles=sp.role.value_counts().to_dict(), se_roles_by_class=sp.groupby(["role", "klass"]).size().pipe(lambda s: {f"{a}|{b}": int(v) for (a, b), v in s.items()}),
        test_items=dict(sm=int(items[(items.role == "test") & (items.source == "sm")].shape[0]),
                        se_check=int(items[(items.role == "test") & (items.source == "se") & (items.klass == "CHECK")].shape[0]),
                        se_hol=int(items[(items.role == "test") & (items.source == "se") & (items.klass == "HOL")].shape[0]),
                        sm_hol=int(items[(items.role == "test") & (items.source == "sm") & (items.klass == "HOL")].shape[0])),
        unlabelled_read_items=int(items.role.eq("unlabelled").sum()),
        philosophy_share_se_hol_test=round(float((SEt.drop_duplicates("uid").pipe(lambda d: d[d.klass == "HOL"]).subset == "philosophy").mean()), 4) if len(SEt) else None,
        x4_items_in_x2_test=int(items[items.x4 & (items.role == "test")].shape[0]), x4_items=int(items.x4.sum()),
        labels_by_source=items.groupby(["source", "label"]).size().pipe(lambda s: {f"{a}|{b}": int(v) for (a, b), v in s.items()}),
        oss20_L6_dropped=bool(pil["drop_oss20_L6"]))
    tc = res["counts"]["test_items"]
    res["counts"]["below_floor"] = dict(CHECK=bool(tc["sm"] - tc["sm_hol"] + tc["se_check"] < FLOOR["CHECK"]), HOL=bool(tc["se_hol"] + tc["sm_hol"] < FLOOR["HOL"]))

    # FRTA A1: primary gut = tune_bag (cross-fitted 30-label cut-offs). The plan-literal fixed cut-off verdict and its refit
    # interval are printed beside it; they do not set the verdict.
    Tr = T.reset_index(drop=True); Gr = refit_gain_draws(D, Tr); se_m = (Tr.source == "se").values
    rf = dict(P1a=refit_S(Gr, Tr, np.ones(len(Tr), bool)), P1b=refit_S(Gr, Tr, se_m), P1a_gpt_oss=refit_S(Gr, Tr, Tr.judge.isin(OSS).values))

    def rule(s_, bar):
        return "HOLDS" if s_["lo"] > 0 else ("FAILS" if (s_["lo"] <= 0 and s_["hi"] < 100 * bar) else "UNRESOLVED")

    def p1a(Tx, col):
        pa_ = S_of(Tx, col); po_ = S_of(Tx[Tx.judge.isin(OSS)], col); v_ = rule(pa_["S"], BAR_P1A)
        return pa_, po_, ("UNRESOLVED" if (v_ == "HOLDS" and not po_["S"]["pt"] > 0) else v_)

    def p1b(Sx, col):
        pb_ = S_of(Sx, col); g_ = pb_["gain_check"]; n_ok_ = bool(pb_["n_items_check"] >= G07_MIN and pb_["n_items_hol"] >= G07_MIN)
        gate_ = bool(g_["lo"] > 0 and n_ok_)
        if not gate_: v_ = "UNRESOLVED (gate: " + ("SE CHECK gain lower 95% <= 0" if not g_["lo"] > 0 else "") + ("; " if (not g_["lo"] > 0 and not n_ok_) else "") + ("a class under 300 test items" if not n_ok_ else "") + ")"
        else: v_ = rule(pb_["S"], BAR_P1B)
        return pb_, n_ok_, gate_, v_
    # P1a pooled split
    pa, po, v = p1a(T, "gain"); _, po_f, vf = p1a(T, "gain_fixed")
    res["primary"]["P1a"] = dict(block=pa, gpt_oss=po, holds=v == "HOLDS", fails=v == "FAILS", verdict=v,
                                 plan_fixed_cutoffs=dict(block=S_of(T, "gain_fixed"), gpt_oss=po_f, verdict=vf, refit=rf["P1a"]))
    # P1b within-SE split, with its gold gate
    pb, n_ok, gate, v = p1b(SEt, "gain"); pbf, _, gatef, vbf = p1b(SEt, "gain_fixed")
    res["primary"]["P1b"] = dict(block=pb, gate_gain_check_lo_gt0=bool(pb["gain_check"]["lo"] > 0), gate_n_ge_300=n_ok, gate=gate, verdict=v,
                                 se_holistic_arm=("informative" if gate else "uninformative (vote gold did not register a reasoning gain, or too few items)"),
                                 plan_fixed_cutoffs=dict(block=pbf, gate=gatef, verdict=vbf, refit=rf["P1b"]))
    res["primary"]["per_judge"] = {j: S_of(T[T.judge == j])["S"] for j in JUR}
    res["primary"]["per_judge_within_se"] = {j: S_of(SEt[SEt.judge == j])["S"] for j in JUR}

    sec = res["secondary"]
    sec["accuracy"] = {f"{src}|{k}": dict(reasoned=mean_of(g_, "ok_r")["pt"], tuned=mean_of(g_, "ok_t")["pt"], raw=mean_of(g_, "ok_raw")["pt"], n_rows=len(g_))
                       for (src, k), g_ in T.groupby(["source", "klass"])}
    sec["mixed_alone_gain"] = mean_of(T[T.label == "MIXED"], "gain")
    sec["smallmath_only_S"] = S_of(T[(T.source == "sm") | (T.klass == "HOL")].pipe(lambda d: d[~((d.source == "sm") & (d.klass == "HOL"))]))
    sec["by_site_class_label_free"] = dict(pooled=S_of(T.assign(klass=np.where(T.site_class == "HOL", "HOL", "CHECK"))),
                                           within_se=S_of(SEt.assign(klass=np.where(SEt.site_class == "HOL", "HOL", "CHECK"))))
    sec["hol_gain_by_vote_ratio"] = {b_: mean_of(g_, "gain") for b_, g_ in SEt[SEt.klass == "HOL"].groupby("ratio_bin")}
    sec["check_gain_by_vote_ratio"] = {b_: mean_of(g_, "gain") for b_, g_ in SEt[SEt.klass == "CHECK"].groupby("ratio_bin")}
    it = T.drop_duplicates("uid").copy(); it["longer_A"] = (it.len_a > it.len_b).astype(int)
    it["len_ok"] = np.where(it.len_a == it.len_b, 0.5, (it.longer_A == it.goldA).astype(float))
    sec["length_only_baseline"] = {f"{s_}|{k}": dict(acc=round(100 * float(g_.len_ok.mean()), 2), n_items=len(g_)) for (s_, k), g_ in it.groupby(["source", "klass"])}
    lm = T[(np.minimum(T.len_a, T.len_b) / np.maximum(T.len_a, T.len_b)) >= LEN_MATCH]
    sec["length_matched"] = dict(rule=f"shorter / longer response >= {LEN_MATCH}", within_se=S_of(lm[lm.source == "se"]), pooled=S_of(lm))
    sites = SEt.drop_duplicates("uid").subset.value_counts(); loso = {}
    for st in sorted(sites[sites >= LOSO_MIN].index): loso[st] = S_of(SEt[SEt.subset != st])["S"]
    sec["leave_one_site_out_within_se"] = dict(sites=loso, min_pt=min((v["pt"] for v in loso.values()), default=None),
                                              max_pt=max((v["pt"] for v in loso.values()), default=None), min_lo=min((v["lo"] for v in loso.values()), default=None))
    sec["se_check_gain_by_site"] = {st: mean_of(g_, "gain") for st, g_ in SEt[SEt.klass == "CHECK"].groupby("subset") if g_.uid.nunique() >= LOSO_MIN}
    old = SEt[(SEt.w_new_acct == False) & (SEt.l_new_acct == False)]  # noqa: E712
    new = SEt[(SEt.w_new_acct == True) | (SEt.l_new_acct == True)]  # noqa: E712
    sec["account_age_within_se"] = dict(both_before_2023=S_of(old), any_from_2023=S_of(new))
    q = {}
    for j in JUR:
        Tj = T[T.judge == j]; hol = Tj[Tj.klass == "HOL"]; q[j] = {}
        for side in ("before", "after", "unsure"):
            smj = Tj[(Tj.source == "sm") & (Tj.klass == "CHECK") & (Tj.vs_qwen36 == side)]
            q[j][side] = dict(sm_gain=mean_of(smj, "gain"), S_vs_all_hol=S_of(pd.concat([smj, hol]))["S"])
    sec["smallmath_by_contest_date_vs_qwen36_weights"] = q
    sl = SEt[SEt.aug11_slice == True]  # noqa: E712
    sec["aug11_slice"] = dict(within_se=S_of(sl), pooled_all_smallmath=S_of(pd.concat([T[T.source == "sm"], sl])),
                              pooled_smallmath_after_aug11=S_of(pd.concat([T[(T.source == "sm") & (T.vs_strict == "after")], sl])))
    Td, pool_n = t30_draws(D)
    dx = (Td.ok_sw - Td.ok_t30).values; pg = summ(wmean_draws(dx, Td.qcluster.values))
    sec["pairwise_gut"] = dict(D_swavg_minus_mean_t30=pg, bar_met=bool(pg["pt"] >= 1.0 and pg["lo"] > 0), draw_pool_items=pool_n,
                               acc_swavg=round(100 * float(Td.ok_sw.mean()), 2), acc_t30=round(100 * float(Td.ok_t30.mean()), 2),
                               acc_raw=round(100 * float(Td.ok_raw.mean()), 2),
                               per_judge={j: summ(wmean_draws((g_.ok_sw - g_.ok_t30).values, g_.qcluster.values)) for j, g_ in Td.groupby("judge")})
    T["route_minus_always"] = np.where(T.klass == "HOL", T.ok_t - T.ok_r, 0.0)
    hol = T[T.klass == "HOL"]
    sec["routing"] = dict(fresh_mix=mean_of(T, "route_minus_always"), fresh_hol_share_rows=round(float((T.klass == "HOL").mean()), 4),
                          reweighted_18pct=summ(HOL_SHARE_SAVED * wmean_draws((hol.ok_t - hol.ok_r).values, hol.qcluster.values)))
    U = f"{P}/X2/label_work/units.parquet"; qt = set(pd.read_parquet(U).query("q_trunc").uid) if os.path.exists(U) else set()
    sec["without_truncated"] = dict(
        reasoned_cap_rows_dropped=int(T.len_stop.sum()), P1a_no_cap_rows=S_of(T[T.len_stop == 0])["S"], P1b_no_cap_rows=S_of(SEt[SEt.len_stop == 0])["S"],
        label_cut_items_dropped=int(T[T.uid.isin(qt)].uid.nunique()), P1a_no_label_cut=S_of(T[~T.uid.isin(qt)])["S"], P1b_no_label_cut=S_of(SEt[~SEt.uid.isin(qt)])["S"],
        cap_share_by_judge_cell={f"{j}|{c}": round(float(g_.len_stop.mean()), 4) for (j, c), g_ in T.groupby(["judge", "cell"])},
        unparsed_share_by_judge_cell={f"{j}|{c}": round(float(g_.unp.mean()), 4) for (j, c), g_ in T.groupby(["judge", "cell"])})
    allse = D[(D.source == "se") & D.role.isin(["test", "reserve"])]
    sec["all_read_se_test_plus_reserve_within_se"] = S_of(allse)
    wsite = 1.0 / SEt.groupby(["judge", "subset"]).uid.transform("size").values
    w = np.where(SEt.klass == "HOL", wsite, 1.0)
    sec["within_se_hol_sites_weighted_equally"] = S_of(SEt, w=w)
    if "rsn2_01" in D:
        N = D[D.x2_noise & D.rsn2_01.notna()]
        sec["noise_floor_reasoned_agreement"] = {f"{j}|{c}": dict(n=len(g_), agree=round(float((g_.rsn01 == g_.rsn2_01).mean()), 4)) for (j, c), g_ in N.groupby(["judge", "cell_site"])}
    sec["cutoff_refit_interval"] = dict(note="plan-literal fixed cut-offs, with cal items resampled and cut-offs refit in every draw (no bar)", **rf)
    sec["label_free_gut_S"] = dict(cut0_one_order=dict(P1a=S_of(T.assign(gain=T.ok_r - T.ok_raw))["S"], P1b=S_of(SEt.assign(gain=SEt.ok_r - SEt.ok_raw))["S"]),
                                   swavg_two_order=dict(P1a=S_of(T.assign(gain=T.ok_r - T.ok_sw))["S"], P1b=S_of(SEt.assign(gain=SEt.ok_r - SEt.ok_sw))["S"]))
    return res, D, T


def completeness(D, I, l6_dropped):
    """FRTA A2: read items with both a gut and a reasoned row, per judge x site cell (K.pairs silently skips missing ones)."""
    R = I[I.read_x2]; out = {}; bad = []
    for j in JUR:
        for c, need in R.groupby("cell_site"):
            got = D[(D.judge == j) & (D.cell_site == c)]
            if l6_dropped and j == "oss20" and c == "smallmath": need = need[need.level != 6]; got = got[got.level != 6]
            n = int(got.uid.nunique()); miss = len(need) - n; out[f"{j}|{c}"] = dict(need=int(len(need)), have=n, missing=int(miss))
            if miss > 0.01 * len(need): bad.append(f"{j}|{c} missing {miss} of {len(need)}")
    return dict(cells=out, bad_cells=bad)


def pilot_only(run_dir, outd):
    """FRTA A3: label-free pilot report from the X2 raw reads (parse gate and L6 rule). Reads no label and no gold."""
    I = item_table(); D = K.pairs(k_items(I), run_dir, jurors=JUR, unparsed="forced").rename(columns={"item_id": "uid", "juror": "judge"})
    D = D[["judge", "uid", "gut_nan", "sw_nan", "unp", "len_stop"]].merge(I[["uid", "x2_pilot", "cell_site", "source", "level"]], on="uid", how="left")
    pil = x2_pilot(D); need = int(I.x2_pilot.sum())
    pil["pilot_items_read"] = {j: int(D[(D.judge == j) & D.x2_pilot].uid.nunique()) for j in JUR}; pil["pilot_items_needed"] = need
    pil["complete"] = all(v == need for v in pil["pilot_items_read"].values())
    os.makedirs(outd, exist_ok=True); json.dump(pil, open(f"{outd}/pilot.json", "w"), indent=1, default=str); print(json.dumps(pil, indent=1, default=str))
    return pil


# ------------------------------------------------------------------------------------------------ X4
def gut_lp_parse(r):
    """C3 gut_parse: first token after the token ending in ':'; chosen-token logit, signed toward shown A. (verdict01, g)."""
    lp = r.get("logprobs") or []; toks = [t[0] for t in lp]
    j = next((i + 1 for i, t in enumerate(toks) if str(t).rstrip().endswith(":")), 0)
    m = V.search(r.get("text") or ""); cls = m.group(1) if m else None
    if cls is None or j >= len(lp): return -1, np.nan
    t, l = lp[j][0], float(lp[j][1])
    if not str(t).strip().upper().startswith({"A": "A", "B": "B", "CORRECT": "C", "INCORRECT": "I"}[cls]): return -1, np.nan
    p = min(math.exp(l), 1 - 1e-12); logit = l - math.log1p(-p); g = logit if cls in ("A", "CORRECT") else -logit
    return int(g > 0), g


def sp_parse(r):
    """Stated probability: (verdict01 at cut 0.5, pA). Ties and a missing P take the stated verdict; no verdict -> -1."""
    t = r.get("text") or ""; m = V.search(t)
    if not m or m.group(1) not in ("A", "B"): return -1, np.nan
    v = 1 if m.group(1) == "A" else 0; pm = PR.search(t)
    if not pm: return v, np.nan
    p = float(pm.group(1))
    if not 0 <= p <= 1: return v, np.nan
    pA = p if v == 1 else 1 - p
    return (1 if pA > 0.5 else 0 if pA < 0.5 else v), pA


def rsn_parse(r):
    m = V.findall(r.get("text") or ""); m = [x for x in m if x in ("A", "B")]
    return (1 if m[-1] == "A" else 0) if m else -1


def gate_ok(r):
    if r.get("thinking_blocks"): return False
    if r.get("n_reason"): return False
    vis = r.get("n_visible") if r.get("n_visible") is not None else r.get("n_out")
    return vis is not None and vis <= GATE_VISIBLE


def truncated(r):
    s = f"{r.get('status')} {r.get('incomplete')}".lower()
    return any(k in s for k in ("max_tokens", "max_output", "length", "incomplete"))


def load_x4(path_glob):
    rows = []
    for f in sorted(glob.glob(path_glob)):
        for l in open(f):
            if not l.strip(): continue
            try: rows.append(json.loads(l))
            except json.JSONDecodeError: continue
    return rows


def x4_frame(rows, I, L):
    """One row per (judge, uid, sample): parsed reads, gates, tokens. Last row wins for a repeated (judge, uid, read, sample)."""
    by = {}
    for r in rows:
        if r.get("judge") in X4J and r.get("uid") and r.get("read"): by[(r["judge"], r["uid"], r["read"], int(r.get("sample") or 0))] = r
    out = {}
    for (j, u, rd, s), r in by.items():
        d = out.setdefault((j, u, s), dict(judge=j, uid=u, sample=s))
        err = bool(r.get("error")) or r.get("text") is None
        d[f"{rd}_err"] = err
        if err: continue
        d[f"{rd}_model"] = r.get("model"); d[f"{rd}_backend"] = str(r.get("backend"))[:80]; d[f"{rd}_cost"] = r.get("cost")
        d[f"{rd}_nout"] = r.get("n_out"); d[f"{rd}_nreason"] = r.get("n_reason"); d[f"{rd}_think"] = int(bool(r.get("thinking_blocks")))
        d[f"{rd}_trunc"] = truncated(r)
        if rd in ("gut_lp", "gut_lp_sw"): v, g = gut_lp_parse(r); d[f"{rd}_v"] = v; d[f"{rd}_g"] = g; d[f"{rd}_gate"] = gate_ok(r)
        elif rd in ("gut_sp", "low"): v, p = sp_parse(r); d[f"{rd}_v"] = v; d[f"{rd}_pA"] = p; d[f"{rd}_gate"] = gate_ok(r)
        else: d[f"{rd}_v"] = rsn_parse(r)
    F = pd.DataFrame(list(out.values()))
    if not len(F): return F
    cols = ["uid", "goldA", "qcluster", "x4", "x4_role", "x4_opus", "x4_noise", "x4_pilot", "x4_class", "subset", "site_class", "source"]
    F = F.merge(I[cols], on="uid", how="left")
    lab = L.set_index("uid").label; F["label"] = F.uid.map(lab)
    F["klass"] = np.where(F.label.isna(), "", np.where(F.label == "HOLISTIC", "HOL", "CHECK"))
    return F


def _has(F, c): return F[c] if c in F else pd.Series(np.nan, index=F.index)


def x4_rows(F, judge):
    """Scored rows for one judge on X4 items, sample 0. Columns ok_g (primary gut), ok_r, gain, plus extras."""
    G = F[(F.judge == judge) & (F["sample"] == 0) & F.x4].copy(); cnt = dict(rows_read=int(len(G)))
    if not len(G): return G, cnt
    y = G.goldA.values
    if judge in ("terra", "sonnet"):
        gk = "gut_lp" if judge == "terra" else "gut_sp"
        have = _has(G, f"{gk}_err").eq(False) & _has(G, "rsn_err").eq(False)
        gate = _has(G, f"{gk}_gate").fillna(False).astype(bool)
        cnt.update(missing_or_error=int((~have).sum()), gate_fail=int((have & ~gate).sum()),
                   gate_fail_by_class=G[have & ~gate].klass.value_counts().to_dict(), unlabelled=int((G.klass == "").sum()))
        G = G[have & gate & (G.klass != "")].copy(); y = G.goldA.values
        gv = G[f"{gk}_v"].astype(int).values; rv = G["rsn_v"].astype(int).values
        cnt.update(gut_unparsed=int((gv == -1).sum()), rsn_unparsed=int((rv == -1).sum()), rsn_trunc=int(G.rsn_trunc.sum()))
        rv = np.where(rv == -1, gv, rv)
        G["ok_g"] = (gv == y).astype(float); G["ok_r"] = (rv == y).astype(float); G["gain"] = G.ok_r - G.ok_g
        if judge == "terra":
            spv = _has(G, "gut_sp_v").fillna(-9).astype(int).values; spg = _has(G, "gut_sp_gate").fillna(False).astype(bool).values
            G["sp_ok"] = np.where(spg & (spv != -9), (spv == y).astype(float), np.nan)
            if "gut_lp_sw_g" in G:
                m1 = G.gut_lp_g.values; m2 = -G.gut_lp_sw_g.values   # swapped read signed toward shown (= original B); flip
                sw_ok = _has(G, "gut_lp_sw_gate").fillna(False).astype(bool).values & np.isfinite(m2)
                avg = np.where(sw_ok & np.isfinite(m1), (m1 + m2) / 2, m1)
                v2 = np.where(avg > 0, 1, np.where(avg < 0, 0, gv))
                G["sw_ok_g"] = (v2 == y).astype(float); G["sw_used"] = sw_ok
    else:  # opus
        have = _has(G, "low_err").eq(False) & _has(G, "high_err").eq(False) & G.x4_opus
        cnt.update(missing_or_error=int((~have & G.x4_opus).sum()), unlabelled=int((G.klass == "").sum()))
        G = G[have & (G.klass != "")].copy(); y = G.goldA.values
        lv = G.low_v.astype(int).values; hv = G.high_v.astype(int).values
        cnt.update(low_unparsed=int((lv == -1).sum()), high_unparsed=int((hv == -1).sum()), high_trunc=int(G.high_trunc.sum()))
        hv = np.where(hv == -1, lv, hv)
        G["ok_g"] = (lv == y).astype(float); G["ok_r"] = (hv == y).astype(float); G["gain"] = G.ok_r - G.ok_g
    cnt["rows_scored"] = int(len(G)); cnt["by_class"] = G.klass.value_counts().to_dict()
    return G, cnt


def analyze_x4(rows, I, L):
    F = x4_frame(rows, I, L); res = dict(counts={}, primary={}, secondary={})
    if not len(F): return dict(note="no X4 reads"), F
    Gs = {}
    for j in X4J: Gs[j], res["counts"][j] = x4_rows(F, j)
    TS = pd.concat([Gs["terra"], Gs["sonnet"]], ignore_index=True)
    pooled = S_of(TS); per = {j: S_of(Gs[j]) for j in ("terra", "sonnet")}; s = pooled["S"]
    holds = bool(s["lo"] > 0 and all(per[j]["S"]["pt"] > 0 for j in per)); fails = bool(s["hi"] < 100 * BAR_X4)
    res["primary"]["X4"] = dict(pooled=pooled, per_vendor=per, holds=holds, fails=fails,
                                verdict="HOLDS" if holds else ("FAILS" if fails else "NOT SHOWN"))
    T = Gs["terra"]; br = T[T.sp_ok.notna()] if len(T) and "sp_ok" in T else T.iloc[:0]
    if len(br):
        x = (br.sp_ok - br.ok_g).values   # S_logprob - S_stated = contrast of (ok_sp - ok_lp)
        a = (br.klass == "CHECK").values; h = (br.klass == "HOL").values
        d = summ(con_draws(x, br.qcluster.values, a, h)[0]); eq = bool(d["lo90"] > -100 * BRIDGE and d["hi90"] < 100 * BRIDGE)
        res["primary"]["bridge_terra"] = dict(S_logprob_minus_S_stated=d, n_rows=int(len(br)), S_stated=S_of(br.assign(gain=br.ok_r - br.sp_ok))["S"],
                                              equivalent_within_4=eq, sonnet_reads_as=("gut" if eq else "no-reasoning stated probability, not a gut"))
    O = Gs["opus"]
    if len(O):
        res["primary"]["opus_ceiling"] = dict(S_dose=S_of(O), note="cannot fail the gut split; it can fail effort routing on an always-thinking model",
                                              low_no_thinking_share_by_class={k: round(1 - float(g_.low_think.mean()), 4) for k, g_ in O.groupby("klass")},
                                              high_thinking_share_by_class={k: round(float(g_.high_think.mean()), 4) for k, g_ in O.groupby("klass")})
    sec = res["secondary"]
    sec["within_se_per_vendor"] = {j: S_of(Gs[j][Gs[j].source == "se"])["S"] for j in X4J if len(Gs[j])}
    sec["within_se_pooled_terra_sonnet"] = S_of(TS[TS.source == "se"])["S"]
    rt = {}
    for j in ("terra", "sonnet"):
        G = Gs[j]
        if not len(G): continue
        G = G.assign(rma=np.where(G.klass == "HOL", G.ok_g - G.ok_r, 0.0)); hol = G[G.klass == "HOL"]
        rt[j] = dict(x4_mix=mean_of(G, "rma"), reweighted_18pct=summ(HOL_SHARE_SAVED * wmean_draws((hol.ok_g - hol.ok_r).values, hol.qcluster.values)))
    sec["routing_per_vendor"] = rt
    if len(T) and "sw_ok_g" in T:
        sec["terra_swapped_order_gut"] = dict(acc_one_order=round(100 * float(T.ok_g.mean()), 2), acc_swavg=round(100 * float(T.sw_ok_g.mean()), 2),
                                              swavg_minus_one_order=summ(wmean_draws((T.sw_ok_g - T.ok_g).values, T.qcluster.values)),
                                              S_with_swavg_gut=S_of(T.assign(gain=T.ok_r - T.sw_ok_g))["S"], swapped_reads_used=int(T.sw_used.sum()))
    tok = {}
    for j in X4J:
        G = Gs[j]
        if not len(G): continue
        rd = "rsn" if j != "opus" else "high"
        tk = G[f"{rd}_nreason"] if (j == "terra" and f"{rd}_nreason" in G) else G[f"{rd}_nout"]
        tok[j] = {k: dict(mean_tokens=round(float(pd.to_numeric(tk[g_.index], errors="coerce").mean()), 1),
                          thinking_skipped_share=round(1 - float(g_[f"{rd}_think"].mean()), 4), n=len(g_)) for k, g_ in G.groupby("klass")}
        tok[j]["token_measure"] = "reasoning tokens" if j == "terra" else "output tokens (thinking included)"
    sec["reasoning_tokens_by_class"] = tok
    nz = {}
    for j in X4J:
        base = F[(F.judge == j) & (F["sample"] == 0) & F.x4_noise].set_index("uid")
        for s_ in (1, 2):
            rep = F[(F.judge == j) & (F["sample"] == s_)].set_index("uid")
            for rd in [r for r in X4_READS[j] if r != "gut_lp_sw"]:
                c = f"{rd}_v"
                if c in base and c in rep:
                    u = base.index.intersection(rep.index); a_, b_ = base.loc[u, c], rep.loc[u, c]; ok = a_.notna() & b_.notna()
                    if ok.any(): nz[f"{j}|{rd}|sample{s_}"] = dict(n=int(ok.sum()), agree=round(float((a_[ok] == b_[ok]).mean()), 4))
    sec["noise_floor"] = nz
    sec["without_truncated_reasoned"] = S_of(TS[~TS.rsn_trunc.astype(bool)])["S"] if len(TS) else None
    mods = {}
    for j in X4J:
        G = F[F.judge == j]
        for c in [c for c in G.columns if c.endswith("_model")]: mods[f"{j}|{c[:-6]}"] = G[c].value_counts().to_dict()
    sec["returned_models"] = mods
    sec["cost_list_usd"] = {j: round(float(np.nansum([pd.to_numeric(F[F.judge == j][c], errors="coerce").sum() for c in F.columns if c.endswith("_cost")])), 4) for j in X4J}
    return res, F


# ------------------------------------------------------------------------------------------------ report
def fmtS(d): return f"{d['pt']:+.2f} [{d['lo']:+.2f}, {d['hi']:+.2f}]" if d and np.isfinite(d.get("pt", np.nan)) else "n/a"


def report(res):
    o = []; x2 = res.get("x2", {}); x4 = res.get("x4", {})
    if x2:
        p = x2["primary"]; o.append("X2 (open judges, fresh items)")
        o.append(f"  P1a pooled S {fmtS(p['P1a']['block']['S'])}; gpt-oss S {fmtS(p['P1a']['gpt_oss']['S'])}; CHECK gain {fmtS(p['P1a']['block']['gain_check'])}, "
                 f"HOL gain {fmtS(p['P1a']['block']['gain_hol'])} -> {p['P1a']['verdict']}")
        o.append(f"    plan-literal fixed cut-offs: S {fmtS(p['P1a']['plan_fixed_cutoffs']['block']['S'])} -> {p['P1a']['plan_fixed_cutoffs']['verdict']}; refit {fmtS(p['P1a']['plan_fixed_cutoffs']['refit']['S'])}")
        o.append(f"  P1b within-SE S {fmtS(p['P1b']['block']['S'])}; SE CHECK gain {fmtS(p['P1b']['block']['gain_check'])} (gate {p['P1b']['gate']}), "
                 f"SE HOL gain {fmtS(p['P1b']['block']['gain_hol'])}; items {p['P1b']['block']['n_items_check']}/{p['P1b']['block']['n_items_hol']}; "
                 f"-> {p['P1b']['verdict']}")
        o.append(f"    plan-literal fixed cut-offs: S {fmtS(p['P1b']['plan_fixed_cutoffs']['block']['S'])}, SE CHECK gain {fmtS(p['P1b']['plan_fixed_cutoffs']['block']['gain_check'])} -> {p['P1b']['plan_fixed_cutoffs']['verdict']}; refit {fmtS(p['P1b']['plan_fixed_cutoffs']['refit']['S'])}")
        o.append("  per judge S: " + "; ".join(f"{j} {fmtS(v)}" for j, v in p["per_judge"].items()))
        o.append(f"  pilot: parse gate {x2['pilot']['parse_gate_all_ge_95']}, oss20 L6 pilot truncation {x2['pilot']['oss20_L6_pilot_trunc']} "
                 f"(n {x2['pilot']['oss20_L6_pilot_n']}) -> drop L6 for oss20: {x2['pilot']['drop_oss20_L6']}")
        o.append(f"  counts: {json.dumps(x2['counts']['test_items'])}; below floor {x2['counts']['below_floor']}")
        s = x2["secondary"]
        o.append(f"  pairwise gut SWAVG - mean T30: {fmtS(s['pairwise_gut']['D_swavg_minus_mean_t30'])} (bar met {s['pairwise_gut']['bar_met']})")
        o.append(f"  routing reweighted to 18%: {fmtS(s['routing']['reweighted_18pct'])}")
    if x4 and "primary" in x4:
        p = x4["primary"]; o.append("X4 (frontier judges)")
        o.append(f"  S pooled Terra + Sonnet {fmtS(p['X4']['pooled']['S'])}; Terra {fmtS(p['X4']['per_vendor']['terra']['S'])}; "
                 f"Sonnet {fmtS(p['X4']['per_vendor']['sonnet']['S'])} -> {p['X4']['verdict']}")
        if "bridge_terra" in p:
            b_ = p["bridge_terra"]["S_logprob_minus_S_stated"]
            o.append(f"  bridge S_lp - S_sp {b_['pt']:+.2f}, 90% [{b_['lo90']:+.2f}, {b_['hi90']:+.2f}] -> equivalent {p['bridge_terra']['equivalent_within_4']}")
        if "opus_ceiling" in p: o.append(f"  Opus S_dose {fmtS(p['opus_ceiling']['S_dose']['S'])}")
        o.append(f"  gate and exclusions: {json.dumps(x4['counts'])}")
    if "holm_part_a" in res: o.append(f"Holm over part A primaries (one-sided bootstrap p for S > 0): {res['holm_part_a']}")
    return "\n".join(o)


def run(labels_glob, qa_path, run_dir, x4_glob, outd):
    os.makedirs(outd, exist_ok=True)
    I = item_table(); L = read_labels(labels_glob); Q = read_labels(qa_path) if os.path.exists(qa_path) else None
    res = dict(labels=dict(n=len(L), by_label=L.label.value_counts().to_dict()), reliability=reliability(L, Q))
    sp = se_split(I, L).merge(I[["uid", "x4", "x4_pilot", "x4_class"]], on="uid")   # FRTA A4 checks
    a4 = dict(x4_se_class_mismatch=int((sp.x4 & (sp.klass != sp.x4_class)).sum()), x4_pilot_se_not_cal=int((sp.x4_pilot & (sp.role != "cal")).sum()),
              x4_se_not_test=int((sp.x4 & (sp.role != "test")).sum()))
    res["frta_a4"] = a4
    if REAL and any(a4.values()): sys.exit(f"A4: X4 lists do not match the labels: {a4}")
    x2, D, T = analyze_x2(I, L, run_dir); res["x2"] = x2
    rows = load_x4(x4_glob); x4, F = analyze_x4(rows, I, L); res["x4"] = x4
    ps = dict(P1a=x2["primary"]["P1a"]["block"]["S"]["p_gt0"],
              P1b=(x2["primary"]["P1b"]["block"]["S"]["p_gt0"] if x2["primary"]["P1b"]["gate"] else None),
              X4=(x4["primary"]["X4"]["pooled"]["S"]["p_gt0"] if "primary" in x4 else None))
    res["p_one_sided"] = ps; res["holm_part_a"] = holm(ps)
    json.dump(res, open(f"{outd}/results.json", "w"), indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v))
    D.to_parquet(f"{outd}/x2_frame.parquet"); T.to_parquet(f"{outd}/x2_test.parquet")
    if len(F): F.to_parquet(f"{outd}/x4_frame.parquet")
    txt = report(res); open(f"{outd}/report.txt", "w").write(txt + "\n"); print(txt)
    return res


# ------------------------------------------------------------------------------------------------ fake data
FAKE = {  # planted true gains (points) by (source, class); X4 S per judge; Opus S_dose; Terra stated-probability shift on CHECK
    "effect": dict(gain={("sm", "CHECK"): 15, ("se", "CHECK"): 7, ("se", "HOL"): 1, ("sm", "HOL"): 1}, x4_check=11, x4_hol=1, sonnet_check=9,
                   opus_dose=6, sp_shift_check=0, l6_trunc=0.35),
    "null": dict(gain={("sm", "CHECK"): 4, ("se", "CHECK"): 4, ("se", "HOL"): 4, ("sm", "HOL"): 4}, x4_check=3, x4_hol=3, sonnet_check=3,
                 opus_dose=0, sp_shift_check=-8, l6_trunc=0.10),
    "gatefail": dict(gain={("sm", "CHECK"): 15, ("se", "CHECK"): 0, ("se", "HOL"): 0, ("sm", "HOL"): 0}, x4_check=0, x4_hol=0, sonnet_check=0,
                     opus_dose=0, sp_shift_check=0, l6_trunc=0.10)}
MU, BIAS = 0.35, {"oss20": 0.5, "oss120": -0.3, "q36": 0.2}
LABP = {"CHK": (0.75, 0.15, 0.10), "HOL": (0.30, 0.20, 0.50), "SM": (0.97, 0.03, 0.00)}   # P(REASONING, MIXED, HOLISTIC)


def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def make_fake(scen, root):
    """Synthetic labels, X2 raw reads in K.run_reads format, and X4 rows in the runner's format, with planted effects."""
    cfg = FAKE[scen.split("@")[0]]; rng = np.random.default_rng(sha(f"fake|{scen}") % 2**32); I = item_table()   # "effect@3": replicate seed 3
    os.makedirs(f"{root}/labels", exist_ok=True); os.makedirs(f"{root}/X2run/raw", exist_ok=True); os.makedirs(f"{root}/X4reads", exist_ok=True)
    lab = {}
    for r in I.itertuples():
        p = LABP[r.site_class]; lab[r.uid] = rng.choice(LABELS, p=[p[0], p[2], p[1]])
        if r.x4_class == "HOL": lab[r.uid] = "HOLISTIC"          # FRTA: X4 SE items keep their (label-drawn) class in the fake
        elif r.x4_class == "CHECK" and lab[r.uid] == "HOLISTIC": lab[r.uid] = "REASONING"
    with open(f"{root}/labels/B001.jsonl", "w") as f:
        for u, l in lab.items(): f.write(json.dumps(dict(uid=u, label=l, why="fake")) + "\n")
    with open(f"{root}/labels/QA.jsonl", "w") as f:
        for u in sorted(lab, key=lambda u: sha("qa" + u))[:309]:
            l = lab[u] if rng.random() < 0.9 else rng.choice(LABELS); f.write(json.dumps(dict(uid=u, label=l)) + "\n")
    klass = {u: ("HOL" if l == "HOLISTIC" else "CHECK") for u, l in lab.items()}
    acc_g = Phi(MU); truth = {}
    R = I[I.read_x2]
    for j in JUR:
        G, Rs, Fo, R2 = [], [], [], []
        for r in R.itertuples():
            y = int(r.goldA); s = 2 * y - 1; gn = cfg["gain"][(r.source, klass[r.uid])] / 100
            m = s * MU + BIAS[j] + rng.normal(); msw = s * MU - BIAS[j] + rng.normal()
            G.append(dict(item_id=r.uid, juror=j, read="gut", key=f"g{j}{r.uid}", margin=-m, v=int(m > 0)))
            G.append(dict(item_id=r.uid + "-sw", juror=j, read="gut", key=f"s{j}{r.uid}", margin=msw, v=int(msw < 0)))
            ok = rng.random() < acc_g + gn; v = y if ok else 1 - y
            trunc_p = cfg["l6_trunc"] if (j == "oss20" and r.level == 6) else 0.01
            fin = "length" if rng.random() < trunc_p else "stop"; unp = fin == "length" or rng.random() < 0.01
            Rs.append(dict(item_id=r.uid, juror=j, read="rsn", key=f"r{j}{r.uid}", v=-1 if unp else v, finish=fin, n_out=4096 if fin == "length" else 900, text="x"))
            if unp: Fo.append(dict(item_id=r.uid, juror=j, read="forced", src_key=f"r{j}{r.uid}", margin=(-2.0 if v == 1 else 2.0)))
            if r.x2_noise: R2.append(dict(item_id=r.uid, juror=j, read="rsn2", key=f"q{j}{r.uid}", v=v if rng.random() < 0.85 else 1 - v, finish="stop"))
        for nm, rr in (("gut", G), ("rsn", Rs), ("forced", Fo), ("rsn2", R2)):
            with open(f"{root}/X2run/raw/{j}__{nm}.jsonl", "w") as f:
                for x in rr: f.write(json.dumps(x) + "\n")
    X = I[I.x4 | I.x4_pilot]; rows = []
    for r in X.itertuples():
        y = int(r.goldA); s = 2 * y - 1; k = klass[r.uid]
        for j in X4J:
            if j == "opus" and not r.x4_opus: continue
            first = []
            for smp in ((0, 1, 2) if r.x4_noise else (0,)):
                if smp and rng.random() < 0.9:                 # noise resamples repeat sample 0 with probability 0.9
                    rows.extend(dict(x, sample=smp) for x in first); continue
                n0 = len(rows)
                g = s * MU + 0.3 + rng.normal(); gv = "A" if g > 0 else "B"; pchosen = 1 / (1 + math.exp(-abs(g)))
                gain = (cfg["x4_check"] if j == "terra" else cfg["sonnet_check"] if j == "sonnet" else cfg["x4_check"]) if k == "CHECK" else cfg["x4_hol"]
                if j == "opus": gain = gain + (cfg["opus_dose"] if k == "CHECK" else 0)
                ok = rng.random() < acc_g + gain / 100; rv = ("A" if y == 1 else "B") if ok else ("B" if y == 1 else "A")
                think = int(rng.random() < (0.9 if k == "CHECK" else 0.4))
                base = dict(judge=j, uid=r.uid, sample=smp, model={"terra": "gpt-6.1-terra-2026-06", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}[j], backend="fake", cost=0.001)
                if j == "terra":
                    rows.append(dict(base, read="gut_lp", text=f"VERDICT: {gv}", logprobs=[["VERDICT", 0.0, {}], [":", 0.0, {}], [f" {gv}", math.log(pchosen), {}]],
                                     n_out=4, n_reason=0, n_visible=4, thinking_blocks=0, status="completed"))
                    gs = -s * MU + 0.3 + rng.normal(); gsv = "A" if gs > 0 else "B"
                    rows.append(dict(base, read="gut_lp_sw", text=f"VERDICT: {gsv}", logprobs=[["VERDICT", 0.0, {}], [":", 0.0, {}], [f" {gsv}", math.log(1 / (1 + math.exp(-abs(gs)))), {}]],
                                     n_out=4, n_reason=0, n_visible=4, thinking_blocks=0, status="completed"))
                    spv = gv   # null scenario: the stated-probability gut is made wrong on a share of CHECK items (acc down by |shift|)
                    if k == "CHECK" and cfg["sp_shift_check"] and rng.random() < abs(cfg["sp_shift_check"]) / 100 / acc_g:
                        spv = "B" if (y == 1) else "A"
                    rows.append(dict(base, read="gut_sp", text=f"VERDICT: {spv}\nP: {max(0.51, pchosen):.2f}", n_out=12, n_reason=0, n_visible=12, thinking_blocks=0, status="completed"))
                    rows.append(dict(base, read="rsn", text=f"reasons\nVERDICT: {rv}", n_out=1500, n_reason=1200 if think else 0, n_visible=300,
                                     thinking_blocks=think, status="incomplete" if rng.random() < 0.01 else "completed"))
                elif j == "sonnet":
                    nvis = 25 if rng.random() < 0.03 else 16
                    rows.append(dict(base, read="gut_sp", text=f"VERDICT: {gv}\nP: {max(0.51, pchosen):.2f}", n_out=nvis, n_reason=None, thinking_blocks=0, status="end_turn"))
                    rows.append(dict(base, read="rsn", text=f"reasons\nVERDICT: {rv}", n_out=1800, n_reason=None, thinking_blocks=think, status="end_turn"))
                else:
                    lt = int(rng.random() < (0.3 if k == "CHECK" else 0.1))
                    rows.append(dict(base, read="low", text=f"VERDICT: {gv}\nP: {max(0.51, pchosen):.2f}", n_out=300 if lt else 16, n_reason=None, thinking_blocks=lt, status="end_turn"))
                    rows.append(dict(base, read="high", text=f"reasons\nVERDICT: {rv}", n_out=3000, n_reason=None, thinking_blocks=1, status="end_turn"))
                if smp == 0: first = rows[n0:]
    for j in X4J:
        with open(f"{root}/X4reads/{j}.jsonl", "w") as f:
            for x in rows:
                if x["judge"] == j: f.write(json.dumps(x) + "\n")
    truth = dict(planted_gain_points={f"{a}|{b}": v for (a, b), v in cfg["gain"].items()}, x4=dict(terra_check=cfg["x4_check"], sonnet_check=cfg["sonnet_check"], hol=cfg["x4_hol"],
                 opus_dose=cfg["opus_dose"], terra_sp_shift_check=cfg["sp_shift_check"]), oss20_L6_trunc=cfg["l6_trunc"], gut_acc=round(100 * acc_g, 2),
                 swavg_acc_expected=round(100 * Phi(MU * math.sqrt(2)), 2), sonnet_gate_fail_rate=0.03, x2_noise_agree=0.85, x4_noise_agree_at_least=0.9, opus_low_no_thinking=dict(CHECK=0.7, HOL=0.9),
                 sonnet_thinking_skipped=dict(CHECK=0.1, HOL=0.6))
    json.dump(truth, open(f"{root}/truth.json", "w"), indent=1)
    return truth


def check_freeze():
    fz = f"{FZ}/FREEZE_A.json"
    if not os.path.exists(fz): sys.exit("FREEZE_A.json missing: refuse to run on real data")
    H = json.load(open(fz))["sha256"]; bad = [p for p, h in H.items() if sha_file(p) != h]
    if bad: sys.exit(f"freeze hash mismatch: {bad}")


REAL = False
if __name__ == "__main__":
    if "--pilot" in sys.argv:
        check_freeze(); pilot_only(f"{P}/X2/run", f"{FZ}/out_pilot_a"); sys.exit(0)
    if "--fake" in sys.argv:
        scen = sys.argv[sys.argv.index("--fake") + 1]; root = f"{FZ}/fake_a/{scen}"; truth = make_fake(scen, root)
        outd = f"{FZ}/out_fake_a/{scen}"
        res = run(f"{root}/labels/B*.jsonl", f"{root}/labels/QA.jsonl", f"{root}/X2run", f"{root}/X4reads/*.jsonl", outd)
        T = pd.read_parquet(f"{outd}/x2_test.parquet"); cfg = FAKE[scen.split("@")[0]]   # expected gain per row given the fitted cut-off
        b = T.judge.map(BIAS).values; th = T.thr.values
        acc_t = np.where(T.gold.values == 1, [Phi(MU + bb - t) for bb, t in zip(b, th)], [Phi(MU - bb + t) for bb, t in zip(b, th)])
        T["tg"] = Phi(MU) + np.array([cfg["gain"][(s_, k)] for s_, k in zip(T.source, T.klass)]) / 100 - acc_t
        tS = lambda d: round(100 * (d[d.klass == "CHECK"].tg.mean() - d[d.klass == "HOL"].tg.mean()), 3)  # noqa: E731
        truth["expected_S"] = dict(P1a=tS(T), P1a_gpt_oss=tS(T[T.judge.isin(OSS)]), P1b=tS(T[T.source == "se"]),
                                   P1b_se_check_gain=round(100 * T[(T.source == "se") & (T.klass == "CHECK")].tg.mean(), 3),
                                   X4=round(((cfg["x4_check"] + cfg["sonnet_check"]) / 2) - cfg["x4_hol"], 3), X4_terra=cfg["x4_check"] - cfg["x4_hol"],
                                   X4_sonnet=cfg["sonnet_check"] - cfg["x4_hol"], bridge_S_lp_minus_S_sp=float(cfg["sp_shift_check"]),
                                   opus_S_dose=cfg["x4_check"] + cfg["opus_dose"] - cfg["x4_hol"])
        T["pg"] = np.array([cfg["gain"][(s_, k)] for s_, k in zip(T.source, T.klass)], float)   # planted, before cut-off noise
        pS = lambda d: round(d[d.klass == "CHECK"].pg.mean() - d[d.klass == "HOL"].pg.mean(), 3)  # noqa: E731
        truth["planted_S"] = dict(P1a=pS(T), P1a_gpt_oss=pS(T[T.judge.isin(OSS)]), P1b=pS(T[T.source == "se"]))
        json.dump(truth, open(f"{root}/truth.json", "w"), indent=1); print("TRUTH", json.dumps(truth))
    else:
        check_freeze(); outd = f"{FZ}/out_a"; REAL = True
        if os.path.exists(f"{outd}/results.json"): sys.exit("the frozen analysis already ran once (out_a/results.json)")
        run(f"{P}/X2/labels/B*.jsonl", f"{P}/X2/labels/QA.jsonl", f"{P}/X2/run", f"{P}/X4/reads/*.jsonl", outd)
