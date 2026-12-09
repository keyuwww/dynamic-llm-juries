"""Every number in this folder, computed from the saved judge reads in runs/reads.csv. Never calls a model.

Inputs, all in this folder:
  runs/reads.csv                            one row per judge read of one answer: the gut confidence and verdict, the reasoned
                                            verdict and the label. in_tables=False marks Nemotron's reads of the Nov 9 subsets,
                                            a later sensitivity run that the tables leave out.
  runs/gut_check/answers.csv, reads.csv    only for overturns(): Gut Check's per-answer labels and reads, copied unchanged from
                                            share/gut_check/results/per_answer/ (Oct 24, 2026)
  runs/skip_reasoning/acc_cells.csv         only for skip_cells(): S1's test accuracy per judge and subset on fresh RewardBench 2
                                            answers, copied unchanged from interp_oct17/overturn/route/S1/acc_cells.csv (Nov 9, 2026)

Methods, ported line for line from the scripts that made the shared tables:
  bits added      interp_oct17/overturn/present/xbench_saved.py (and next/XB/analyze.py, the same code as a function)
  flips           interp_oct17/overturn/present/flips.py
  accuracy gain   interp_oct17/overturn/present/acc_gain.py

    from lib import reasoning as R
    T = R.tables()          # one row per subset, the 15 rows of results/by_subset.csv, cached in .cache/
    R.check()               # asserts T matches results/by_subset.csv to 1e-9
    O = R.overturns()       # Gut Check: how often reasoning flips each juror's gut verdict, results/overturns_by_judge.csv
    C = R.skip_cells()      # S1: can a judge skip reasoning on holistic questions? results/skip_reasoning_by_cell.csv

tables() caches its result in .cache/reasoning.json, keyed by the size and time of runs/reads.csv and of this file.
Delete .cache/ to rebuild. A rebuild takes about a minute (2,000 bootstrap draws per number).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
RESULTS = ROOT / "results"
CACHE = ROOT / ".cache"
GUT_CHECK = RUNS / "gut_check"   # Gut Check's per_answer files, for results/overturns_by_judge.csv
SKIP = RUNS / "skip_reasoning"  # S1's accuracy per judge and subset, copied unchanged from overturn/route/S1/acc_cells.csv
B = 2000          # bootstrap draws over questions
SEED = 0          # every bootstrap uses np.random.default_rng(0), as the original scripts do

# subset id: (benchmark, subset, kind of question), as NAME in next/XB/analyze.py
NAME = {"fin_conc": ("BFF finance", "conceptual", "conceptual"), "fin_mixed": ("BFF finance", "mixed", "mixed"),
        "fin_comp": ("BFF finance", "computational", "math"), "cmt": ("MT-Bench", "math", "math"),
        "jb_compute": ("JudgeBench", "math and reasoning", "math"), "jb_knowledge": ("JudgeBench", "knowledge", "conceptual"),
        "rb2_Math": ("RewardBench 2", "Math", "math"), "rb2_Factuality": ("RewardBench 2", "Factuality", "conceptual"),
        "rb2_Focus": ("RewardBench 2", "Focus", "conceptual"), "rb2_PreciseIF": ("RewardBench 2", "Precise IF", "instructions"),
        "bbeh": ("BBEH", "all 23 tasks", "reasoning"), "rb2_Safety": ("RewardBench 2", "Safety", "safety"),
        "rb2_Ties": ("RewardBench 2", "Ties", "facts"), "jb_coding": ("JudgeBench", "coding", "code"),
        "jb_reasoning": ("JudgeBench", "reasoning", "reasoning")}
# kind of question to type, set before the data. Ties are one-step facts (checkable in kind), Safety is a policy call (holistic).
TYPE = {"conceptual": "holistic", "safety": "holistic", "mixed": "mixed", "math": "checkable", "instructions": "checkable",
        "code": "checkable", "reasoning": "checkable", "facts": "checkable"}
TYPE_ORDER = ["holistic", "mixed", "checkable"]
SHORT = {"BFF finance": "BFF-Bench finance", "RewardBench 2": "RewardBench 2", "MT-Bench": "MT-Bench", "JudgeBench": "JudgeBench",
         "BBEH": "BBEH"}
JURORS = {"oss20": "gpt-oss-20b", "oss120": "gpt-oss-120b", "q36": "Qwen3.6-35B", "nemoS": "Nemotron-3-Super"}
GUT_CHECK_JURORS = ["gpt-oss-20b", "gpt-oss-120b", "qwen3.6-35b", "nemotron-3-super"]

# The only typed numbers. Each comes from a study report outside this folder, named on the line above it.
FACTS = {
    # overturn/final/RESULTS.md section 1, "of 90 disagreeing traces that reach a value, 8 (9%) end at its value" (OV01)
    "cand_value": (8, 90),
    # overturn/wild/confirm/WC04/REPORT.md Numbers table, FIN_CONC I(R4 | margin)
    "wc04_fin": (-0.013, -0.030, 0.000),
    # overturn/wild/confirm/WC04/REPORT.md per-juror table, FIN_CONC column (min and max over 3 jurors)
    "wc04_jurors": (-0.020, -0.007),
    # overturn/wild/final/MENU.md card 1, "Holds after WC02 gold fixes (-0.005, A)"
    "wc04_goldfix": -0.005,
    # overturn/wild/confirm/WC04/REPORT.md Numbers table, RB2 Math (control) I(R4 | margin)
    "wc04_math": (0.272, 0.156, 0.383),
    # overturn/wild/confirm/WC04/REPORT.md Replication, Qwen3.6 I(R2 | margin) +0.010 [-0.011, +0.030]
    "wc04_qwen": (0.010, -0.011, 0.030),
    # overturn/wild/confirm/WC04/REPORT.md Numbers, FIN_CONC pairs (questions)
    "wc04_n": (891, 47),
    # overturn/wild/confirm/WC04/REPORT.md overturn table, FIN_CONC gut acc 0.773 and R4 majority acc 0.721
    "wc04_acc": (0.773, 0.721),
    # overturn/next/XB/STATUS.md "Pre-registered predictions (written before any juror call)": the call per new subset, and the
    # bars: checkable means bits > 0.10, holistic means bits < 0.05
    "xb_pred": {"rb2_Ties": "holistic", "rb2_Safety": "holistic", "bbeh": "checkable", "jb_coding": "checkable", "jb_reasoning": "checkable"},
    "xb_bars": (0.10, 0.05),
    # overturn/next/XB/explore_bbeh.txt l.2, "juror solved the question in bbeh_solve (Oct 2): 0.303 of pairs" (exploratory)
    "bbeh_solved": 0.303,
    # overturn/v2/final/RESULTS.md Path C table, "P1 gut - reasoned accuracy -0.006 [-0.032, +0.019]" on 545 new CFA-style answers
    "pathc_conc": (-0.006, -0.032, 0.019),
    "pathc_n": 545,
    # S1, the domain rule on fresh RewardBench 2 answers (Nov 9, 2026). Every S1 number is audited: overturn/route/S1/AUDIT.md
    # recomputed each one from the raw reads with its own code, and overturn/route/final/VERIFY.md did so again.
    # overturn/route/S1/PLAN.md section 3 table and STATUS.md: 867 prompts with 2 answers each, 1,734 answers per judge, 30 calibration
    # answers per judge and subset, 1,584 test answers per judge (analysis.txt "test pairs 4752" over 3 judges)
    "s1_n": (867, 1734, 1584),
    # overturn/route/S1/STATUS.md log: items, run and analysis all on Nov 9, 2026
    "s1_date": "Nov 9, 2026",
    # overturn/route/S1/PLAN.md section 3 table and AUDIT.md "Checkable pools are small": 53 Math and 79 Precise IF prompts
    "s1_checkable_prompts": (53, 79),
    # overturn/route/S1/PLAN.md section 11: it passes if the lower 95% bound of rule minus always reasoning is at least -1.0 point and
    # it skips at least 40% of the reasoning on holistic answers
    "s1_margin": -1.0,
    "s1_skip_bar": 0.40,
    # overturn/route/S1/analysis.txt "accuracy by policy", all test answers, in points: always +77.42 [+75.84, +79.00],
    # dom +79.10 [+77.61, +80.51], domraw +75.84 [+74.37, +77.27]. The points are also recomputed from runs/skip_reasoning/ below.
    "s1_acc": {"always": (77.42, 75.84, 79.00), "domain": (79.10, 77.61, 80.51), "domain_raw": (75.84, 74.37, 77.27)},
    # overturn/route/S1/analysis.txt (1) "pooled +1.68 [+0.50, +2.80]", AUDIT.md headline row grade A
    "s1_gain": (1.68, 0.50, 2.80),
    # overturn/route/S1/analysis.txt "DOMAIN-RAW - ALWAYS ... pooled -1.58 [-2.76, -0.48]", AUDIT.md grade A
    "s1_raw_gain": (-1.58, -2.76, -0.48),
    # overturn/route/S1/analysis.txt (1) per juror pooled: oss20 +1.89, oss120 +0.82, q36 +2.34 (AUDIT.md: every point estimate reproduces)
    "s1_gain_juror": {"oss20": 1.89, "oss120": 0.82, "q36": 2.34},
    # overturn/route/S1/analysis.txt "kappa": always +0.548 [+0.517, +0.580], dom +0.582 [+0.552, +0.610],
    # "delta kappa DOMAIN - ALWAYS +0.034 [+0.010, +0.056]" (AUDIT.md grade A)
    "s1_kappa": {"always": (0.548, 0.517, 0.580), "domain": (0.582, 0.552, 0.610), "delta": (0.034, 0.010, 0.056)},
    # overturn/route/S1/analysis.txt "kappa", per juror, always then dom: oss20 0.509, 0.547; oss120 0.569, 0.586; q36 0.567, 0.614
    "s1_kappa_juror": {"oss20": (0.509, 0.547), "oss120": (0.569, 0.586), "q36": (0.567, 0.614)},
    # overturn/route/S1/analysis.txt (2): "calls skipped 87.1% (holistic 100%) | reasoning tokens skipped 79.1%", per juror tokens
    # 77.4%, 72.9%, 80.8% (AUDIT.md (2) grade A)
    "s1_skip": {"holistic_calls": 1.0, "test_calls": 0.871, "tokens": 0.791, "tokens_juror": {"oss20": 0.774, "oss120": 0.729, "q36": 0.808}},
    # overturn/route/S1/analysis.txt M6 "pooled -15.52 [-20.00, -11.24]": tuned gut minus always reasoning on checkable test answers (AUDIT.md A)
    "s1_checkable": (-15.52, -20.00, -11.24),
    # overturn/route/S1/AUDIT.md "Caveats": 500 calibration redraws average +1.14 points (SD 0.42, report +1.16), and the procedure
    # interval, with the cut-off refit inside each resample, is about [-0.85, +2.28] (graded B, the report's -0.76 corrected)
    "s1_redraw_mean": 1.14,
    "s1_proc_ci": (-0.85, 2.28),
    # overturn/next/K1/REPORT.md and overturn/route/BRIEF13.md: tuned cut-off on about 30 labelled answers per judge and subset
    "calib_labels": 30,
    # interp_oct17/overturn/scale/OX02/pairs.csv and next/XB/pairs_new.csv, arm A: reasoned reads with no verdict (rsn = -1), which
    # runs/reads.csv stores as reasoned_verdict 0, a reject. 99 of 6,148 saved reads and 234 of 1,794 new reads in the tables. Of the 234, 151 are on BBEH.
    "unparsed": (99, 6148, 234, 1794),
    "unparsed_bbeh": (151, 621),
}

# The worked example in "How do we measure what reasoning adds?": one wrong answer, gut g = +0.5, reasoning says INCORRECT (r = 0).
# Illustrative coefficients, not fitted: Model 1 a1 = 0.3, b1 = 0.4. Model 2 on a math-like subset a2 = -0.7, b2 = 0.4, c = 2.0,
# and on a holistic subset a2 = 0.25, b2 = 0.4, c = 0.1.
EXAMPLE = {"g": 0.5, "r": 0, "model1": (0.3, 0.4), "math_like": (-0.7, 0.4, 2.0), "holistic": (0.25, 0.4, 0.1)}


def example() -> pd.DataFrame:
    """The worked example: P(wrong), surprise in bits, and bits saved by the reasoned verdict, for Model 1 and two Model 2 fits."""
    sig = lambda x: 1 / (1 + math.exp(-x))  # noqa: E731
    g, r = EXAMPLE["g"], EXAMPLE["r"]
    a1, b1 = EXAMPLE["model1"]
    rows = [("Model 1: gut only", 1 - sig(a1 + b1 * g))]
    for name, key in (("Model 2, math-like (c = 2.0)", "math_like"), ("Model 2, holistic (c = 0.1)", "holistic")):
        a2, b2, c = EXAMPLE[key]
        rows.append((name, 1 - sig(a2 + b2 * g + c * r)))
    s1 = -math.log2(rows[0][1])
    return pd.DataFrame([dict(model=n, p_wrong=p, surprise=-math.log2(p), saved=(np.nan if i == 0 else s1 + math.log2(p)))
                         for i, (n, p) in enumerate(rows)])


# ------------------------------------------------------------------------------------------------ inputs
def reads(tables_only: bool = True) -> pd.DataFrame:
    """runs/reads.csv. tables_only drops the in_tables=False rows (Nemotron on the Nov 9 subsets)."""
    R = pd.read_csv(RUNS / "reads.csv")
    return R[R.in_tables].reset_index(drop=True) if tables_only else R


def pairs(tables_only: bool = True) -> pd.DataFrame:
    """reads() in the column names of the original scripts: cls, qid, gold, gut, rsn01, m (= gut confidence), source."""
    R = reads(tables_only)
    P = R.rename(columns={"subset_id": "cls", "question_id": "qid", "label_correct": "gold", "gut_verdict": "gut",
                          "reasoned_verdict": "rsn01", "gut_confidence": "m", "run": "source"})
    P["g_ok"] = (P.gut == P.gold).astype(int); P["r_ok"] = (P.rsn01 == P.gold).astype(int)
    P["harm"] = ((P.g_ok == 1) & (P.r_ok == 0)).astype(int); P["help"] = ((P.g_ok == 0) & (P.r_ok == 1)).astype(int)
    P["net"] = P.r_ok - P.g_ok
    P["g_bad"] = 1 - P.g_ok
    return P


# ------------------------------------------------------------------------------------------------ methods
def _ll(y, q):
    """Surprise in bits: -log2 P(true label), with P clipped to [1e-6, 1 - 1e-6]."""
    q = np.clip(q, 1e-6, 1 - 1e-6)
    return -(y * np.log2(q) + (1 - y) * np.log2(1 - q))


def _folds(s: pd.DataFrame):
    """GroupKFold by question, 5 folds or one per question if fewer, within one subset and juror."""
    return GroupKFold(min(5, s.qid.nunique())).split(s, s.gold, s.qid)


def add_bits(P: pd.DataFrame) -> pd.DataFrame:
    """xbench_saved.py: per subset and juror, held-out surprise of Model 1 (gut confidence) minus Model 2 (plus the reasoned
    verdict). A fold whose training rows hold one label scores 0 for both."""
    P = P.reset_index(drop=True).copy(); L0 = np.zeros(len(P)); L1 = np.zeros(len(P))
    for _, s in P.groupby(["cls", "juror"]):
        for tr, te in _folds(s):
            a, b = s.iloc[tr], s.iloc[te]
            if a.gold.nunique() < 2:
                continue
            L0[b.index] = _ll(b.gold.values, LogisticRegression().fit(a[["m"]], a.gold).predict_proba(b[["m"]])[:, 1])
            L1[b.index] = _ll(b.gold.values, LogisticRegression().fit(a[["m", "rsn01"]], a.gold).predict_proba(b[["m", "rsn01"]])[:, 1])
    P["bits"] = L0 - L1
    return P


def add_tuned(P: pd.DataFrame) -> pd.DataFrame:
    """acc_gain.py: per subset and juror, on the same folds, the tuned gut (Model 1 accepts when P > 0.5) and the gut plus
    reasoning (Model 2 accepts when P > 0.5). A fold whose training rows hold one label predicts that label."""
    P = P.reset_index(drop=True).copy()
    P["raw"] = (P.gut == P.gold).astype(float); P["rsn"] = (P.rsn01 == P.gold).astype(float)
    P["tuned"] = np.nan; P["comb"] = np.nan; P["tuned_acc_pred"] = np.nan
    for _, s in P.groupby(["cls", "juror"]):
        for tr, te in _folds(s):
            a, b = s.iloc[tr], s.iloc[te]
            if a.gold.nunique() < 2:
                P.loc[b.index, ["tuned", "comb"]] = (b.gold == a.gold.iloc[0]).astype(float).values[:, None]
                P.loc[b.index, "tuned_acc_pred"] = a.gold.iloc[0]; continue
            t = LogisticRegression().fit(a[["m"]], a.gold).predict(b[["m"]]); P.loc[b.index, "tuned_acc_pred"] = t
            c = LogisticRegression().fit(a[["m", "rsn01"]], a.gold).predict(b[["m", "rsn01"]])
            P.loc[b.index, "tuned"] = (t == b.gold.values).astype(float); P.loc[b.index, "comb"] = (c == b.gold.values).astype(float)
    P["rsn_vs_raw"] = P.rsn - P.raw; P["comb_vs_tuned"] = P.comb - P.tuned
    return P


def boot(s: pd.DataFrame, num: str, den: str | None = None, b: int = B):
    """Point and 95% interval of sum(num) / sum(den), or the mean of num, resampling questions with replacement (seed 0)."""
    rng = np.random.default_rng(SEED); g = s.groupby("qid")
    x = g[num].sum().values; n = (g[den].sum() if den else g.size()).values.astype(float)
    pt = x.sum() / n.sum(); dr = []
    for _ in range(b):
        i = rng.integers(0, len(x), len(x)); dr.append(x[i].sum() / max(n[i].sum(), 1))
    return float(pt), float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))


# ------------------------------------------------------------------------------------------------ the table
def _by_subset(P: pd.DataFrame) -> pd.DataFrame:
    P = add_tuned(add_bits(P))
    rows = []
    for c, s in P.groupby("cls"):
        bits, net, harm, hlp = boot(s, "bits"), boot(s, "net"), boot(s, "harm"), boot(s, "help")
        gain = boot(s, "comb_vs_tuned")
        rows.append(dict(subset_id=c, bench=NAME[c][0], subset=NAME[c][1], kind_detail=NAME[c][2], run=s.source.iloc[0],
                         answers=s.item_id.nunique(), jurors=s.juror.nunique(), gut_acc=s.g_ok.mean(), reasoned_acc=s.r_ok.mean(),
                         bits=bits[0], bits_lo=bits[1], bits_hi=bits[2], net=net[0], net_lo=net[1], net_hi=net[2],
                         broken=harm[0], broken_lo=harm[1], broken_hi=harm[2], fixed=hlp[0], fixed_lo=hlp[1], fixed_hi=hlp[2],
                         broken_share_of_gut_right=boot(s, "harm", "g_ok")[0], fixed_share_of_gut_wrong=boot(s, "help", "g_bad")[0],
                         tuned_gut_acc=s.tuned.mean(), gut_plus_reasoning_acc=s.comb.mean(), gain_beyond_tuned=gain[0],
                         gain_lo=gain[1], gain_hi=gain[2], base_rate=s.gold.mean(), tuned_accepts=s.tuned_acc_pred.mean(),
                         type=TYPE[NAME[c][2]]))
    T = pd.DataFrame(rows)
    T["_t"] = T.type.map(TYPE_ORDER.index)
    return T.sort_values(["_t", "bits"]).drop(columns="_t").reset_index(drop=True)


def _key() -> str:
    return "|".join(f"{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}" for p in (RUNS / "reads.csv", Path(__file__)))


def tables(refresh: bool = False) -> pd.DataFrame:
    """The 15 subset rows of results/by_subset.csv, recomputed from runs/reads.csv, cached in .cache/reasoning.json."""
    p = CACHE / "reasoning.json"
    if p.exists() and not refresh:
        d = json.loads(p.read_text())
        if d.get("_key") == _key():
            return pd.DataFrame(d["by_subset"])
    T = _by_subset(pairs())
    CACHE.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"_key": _key(), "by_subset": T.to_dict("records")}, default=float))
    return T


def check(T: pd.DataFrame | None = None, tol: float = 1e-9) -> pd.DataFrame:
    """Assert that tables() reproduces results/by_subset.csv: same rows in the same order, text equal, numbers within tol."""
    T = tables() if T is None else T
    S = pd.read_csv(RESULTS / "by_subset.csv")
    assert list(T.columns) == list(S.columns), (list(T.columns), list(S.columns))
    assert list(T.subset_id) == list(S.subset_id), (list(T.subset_id), list(S.subset_id))
    num = S.select_dtypes("number").columns
    gap = (T[num].astype(float) - S[num].astype(float)).abs().max()
    assert (gap < tol).all(), gap[gap >= tol]
    txt = [c for c in S.columns if c not in num]
    assert (T[txt].astype(str).values == S[txt].astype(str).values).all()
    return gap


# ------------------------------------------------------------------------------------------------ Gut Check overturns
def overturns(source: Path | None = None) -> pd.DataFrame:
    """Gut Check (share/gut_check, Oct 24, 2026): per juror and answer set, gut and reasoned accuracy and how often reasoning
    flips the gut verdict. No reference. A reasoned read with no verdict (-1) counts as a reject. Shares are of all answers."""
    src = Path(source) if source else GUT_CHECK
    A = pd.read_csv(src / "answers.csv"); Rd = pd.read_csv(src / "reads.csv")
    D = Rd[Rd.juror.isin(GUT_CHECK_JURORS)].merge(A[["item_id", "answer_set", "label_correct"]], on="item_id")
    D["gut_ok"] = (D.gut_verdict == 1).astype(int) == D.label_correct
    D["rsn_ok"] = (D.reasoned_verdict == 1).astype(int) == D.label_correct
    D["harm"] = D.gut_ok & ~D.rsn_ok; D["help"] = ~D.gut_ok & D.rsn_ok; D["flip"] = D.harm | D["help"]
    T = D.groupby(["answer_set", "juror"]).agg(answers=("item_id", "nunique"), gut_acc=("gut_ok", "mean"), reasoned_acc=("rsn_ok", "mean"),
                                                 flipped=("flip", "mean"), broken=("harm", "mean"), fixed=("help", "mean")).reset_index()
    T["broken_share_of_flips"] = T.broken / T.flipped
    T["_s"] = T.answer_set.map(["finance", "mt_bench"].index); T["_o"] = T.juror.map(GUT_CHECK_JURORS.index)
    T["answer_set"] = T.answer_set.map({"finance": "finance", "mt_bench": "MT-Bench math"})
    return T.sort_values(["_s", "_o"]).drop(columns=["_s", "_o"]).reset_index(drop=True)


def check_overturns(O: pd.DataFrame | None = None, tol: float = 1e-9) -> None:
    """Assert that overturns() matches results/overturns_by_judge.csv."""
    O = overturns() if O is None else O
    S = pd.read_csv(RESULTS / "overturns_by_judge.csv")
    assert list(O.columns) == list(S.columns) and (O[["answer_set", "juror"]].values == S[["answer_set", "juror"]].values).all()
    num = S.select_dtypes("number").columns
    assert ((O[num].astype(float) - S[num].astype(float)).abs().max() < tol).all()


# ------------------------------------------------------------------------------------------------ numbers for the write-up
def summary(T: pd.DataFrame | None = None) -> dict:
    """The derived numbers the write-up quotes, each from the subset table and FACTS."""
    T = tables() if T is None else T
    r = T.set_index("subset_id")
    chk = T[T.type == "checkable"]
    low = ["bbeh", "rb2_Ties"]                                  # the two checkable subsets near 0 bits
    chk_hi = chk[~chk.subset_id.isin(low)]
    assert (chk_hi.bits_lo > 0).all() and (chk_hi.bits > FACTS["xb_bars"][0]).all()
    lo_bar, hi_bar = FACTS["xb_bars"]
    hit = {c: (r.loc[c, "bits"] > lo_bar) if p == "checkable" else (r.loc[c, "bits"] < hi_bar) for c, p in FACTS["xb_pred"].items()}
    skew = T[(T.tuned_accepts > 0.9) | (T.tuned_accepts < 0.1)]
    assert set(skew.subset_id) == {"fin_conc", "bbeh"}
    g_chk = T[(T.type == "checkable") & ~T.subset_id.isin(skew.subset_id) & (T.subset_id != "rb2_Ties")]
    g_hol = T[(T.type == "holistic") & (T.subset_id != "jb_knowledge")]
    assert (g_chk.gain_lo > 0).all() and (g_hol.gain_lo < 0).all()
    rb2 = T[T.subset_id.isin(["rb2_Focus", "rb2_Factuality", "rb2_Safety"])]
    nz = T[T.broken > 0]
    fx = chk[chk.broken > 0]
    assert list(T.loc[T.fixed < T.broken, "subset_id"]) == ["fin_conc"] and list(T.loc[T.broken == 0, "subset_id"]) == ["rb2_Ties"]
    R = reads(False)
    return dict(
        n_subsets=len(T), n_benchmarks=T.bench.nunique(), n_reads=int(len(reads())), n_reads_all=int(len(R)),
        n_answers=int(T.answers.sum()), n_judges=int(R.juror.nunique()), n_judges_tables=int(reads().juror.nunique()),
        bits_chk=(chk_hi.bits.min(), chk_hi.bits.max()), n_chk=len(chk), n_chk_hi=len(chk_hi), bits_bff=r.loc["fin_conc", "bits"],
        bits_jk=r.loc["jb_knowledge", "bits"], ties_gut=r.loc["rb2_Ties", "gut_acc"], hits=int(sum(hit.values())), calls=len(hit),
        misses=[c for c, h in hit.items() if not h],
        gain_chk=(g_chk.gain_beyond_tuned.min(), g_chk.gain_beyond_tuned.max()), n_gain_chk=len(g_chk),
        gain_hol=(g_hol.gain_beyond_tuned.min(), g_hol.gain_beyond_tuned.max()), ties_tuned=r.loc["rb2_Ties", "tuned_gut_acc"],
        corr=float(T.bits.corr(T.gain_beyond_tuned)), rb2_raw=(rb2.net.min(), rb2.net.max()),
        rb2_gain=(rb2.gain_beyond_tuned.min(), rb2.gain_beyond_tuned.max()),
        jk_gain=tuple(r.loc["jb_knowledge", ["gain_beyond_tuned", "gain_lo", "gain_hi"]]),
        broken_range=(nz.broken.min(), T.broken.max()), fix_ratio=((fx.fixed / fx.broken).min(), (fx.fixed / fx.broken).max()),
        broken_by_type={t: T.loc[T.type == t, "broken"].mean() for t in TYPE_ORDER},
        fixed_by_type={t: T.loc[T.type == t, "fixed"].mean() for t in TYPE_ORDER},
    )


# ------------------------------------------------------------------------------------------------ S1: can a judge skip reasoning?
# S1 (overturn/route/S1, Nov 9, 2026) read fresh RewardBench 2 answers with gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B. Its reads are
# not in this folder. runs/skip_reasoning/acc_cells.csv is its per judge and subset test accuracy, in points: `always` reasons on
# every answer, `raw_acc` is the gut at its default cut-off, `tuned` the gut with a cut-off fit on 30 labelled answers, and
# `d_tuned` is tuned minus always with its 95% question-cluster interval, as text.
S1_SUBSETS = {"rb2_Focus": ("Focus", "holistic"), "rb2_Factuality": ("Factuality", "holistic"), "rb2_Safety": ("Safety", "holistic"),
              "rb2_Math": ("Math", "checkable"), "rb2_PreciseIF": ("Precise IF", "checkable")}


def skip_cells() -> pd.DataFrame:
    """results/skip_reasoning_by_cell.csv: S1's accuracy per judge and subset as fractions, holistic subsets first."""
    C = pd.read_csv(SKIP / "acc_cells.csv")
    iv = C.d_tuned.str.extract(r"^([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]$").astype(float)
    assert iv.notna().all().all() and ((C.tuned - C.always) - iv[0]).abs().max() < 0.006   # the text interval belongs to tuned - always
    T = pd.DataFrame({"subset_id": C["sub"], "subset": C["sub"].map(lambda s: S1_SUBSETS[s][0]), "type": C["sub"].map(lambda s: S1_SUBSETS[s][1]),
                      "juror": C.juror.map(JURORS), "answers": C.n, "always_reason_acc": C.always / 100, "untuned_gut_acc": C.raw_acc / 100,
                      "tuned_gut_acc": C.tuned / 100, "tuned_minus_always": (C.tuned - C.always) / 100,
                      "tuned_minus_always_lo": iv[1] / 100, "tuned_minus_always_hi": iv[2] / 100, "length_stops": C.len_stop})
    T["_s"] = T.subset_id.map(list(S1_SUBSETS).index); T["_j"] = C.juror.map(list(JURORS).index)
    return T.sort_values(["_s", "_j"]).drop(columns=["_s", "_j"]).reset_index(drop=True)


def check_skip(C: pd.DataFrame | None = None, tol: float = 1e-9) -> None:
    """Assert that skip_cells() matches results/skip_reasoning_by_cell.csv."""
    C = skip_cells() if C is None else C
    S = pd.read_csv(RESULTS / "skip_reasoning_by_cell.csv")
    assert list(C.columns) == list(S.columns) and (C[["subset_id", "juror"]].values == S[["subset_id", "juror"]].values).all()
    num = S.select_dtypes("number").columns
    assert ((C[num].astype(float) - S[num].astype(float)).abs().max() < tol).all()


def skip_summary(C: pd.DataFrame | None = None) -> dict:
    """The S1 numbers results.md and the page quote. Pooled accuracies are recomputed from the cells (answer-weighted) and asserted
    against the audited FACTS. Intervals and kappa come from FACTS, as the cells cannot give them."""
    C = skip_cells() if C is None else C
    hol = C.type == "holistic"
    C = C.assign(domain=C.tuned_gut_acc.where(hol, C.always_reason_acc), domain_raw=C.untuned_gut_acc.where(hol, C.always_reason_acc))
    w = lambda s, col: float((s[col] * s.answers).sum() / s.answers.sum())  # noqa: E731
    acc = {k: w(C, col) for k, col in (("always", "always_reason_acc"), ("domain", "domain"), ("domain_raw", "domain_raw"))}
    for k, v in acc.items():
        assert round(100 * v, 2) == FACTS["s1_acc"][k][0], (k, v)
    gain = 100 * (acc["domain"] - acc["always"]); raw = 100 * (acc["domain_raw"] - acc["always"])
    assert round(gain, 2) == FACTS["s1_gain"][0] and round(raw, 2) == FACTS["s1_raw_gain"][0]
    by_juror = {}
    for j, name in JURORS.items():
        s = C[C.juror == name]
        if len(s):
            by_juror[j] = 100 * (w(s, "domain") - w(s, "always_reason_acc"))
            assert round(by_juror[j], 2) == FACTS["s1_gain_juror"][j], (j, by_juror[j])
    chk = C[~hol]
    cells_hol = C[hol]
    return dict(acc=acc, gain=gain, raw_gain=raw, by_juror=by_juror, n_cells=len(C), n_judges=C.juror.nunique(),
                test_answers=int(C.groupby("juror").answers.sum().iloc[0]), holistic_share=float(cells_hol.answers.sum() / C.answers.sum()),
                chk_range=(float(chk.tuned_minus_always.max()), float(chk.tuned_minus_always.min())),
                hol_shown_worse=int((cells_hol.tuned_minus_always_hi < 0).sum()), hol_lowest_hi=float(cells_hol.tuned_minus_always_hi.min()))
