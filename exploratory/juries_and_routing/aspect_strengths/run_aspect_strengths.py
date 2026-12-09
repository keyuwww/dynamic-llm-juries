#!/usr/bin/env python3
"""
Do some models do better than others on particular qualitative aspects of BFF/VERDICTS questions?

"Harder questions are harder for everyone" is not the question. We test model x aspect INTERACTION:
does a model's performance *relative to the other models on the same question* change with the aspect?

  relative score r[q, m] = y[q, m] - mean over models m' with a known label on q of y[q, m']

Each question is its own control, so question difficulty cancels. For each aspect (5 demand scores,
difficulty band, domain, each task tag, turn) we report:
  - per model x level: mean relative score (percentage points vs the question's average model)
  - an omnibus interaction test: is relative performance independent of the aspect for every model?
  - per model: does its relative score trend with an ordinal aspect (or differ by a binary/nominal one)?
p-values come from permuting the aspect labels across CONVERSATIONS (both turns move together), and
per-model tests are Benjamini-Hochberg corrected.

  --source candidates   the six VERDICTS answering models; y = unanimous/majority human Correct (known labels only)
  --source judges       Tinker judges only; y = verdict agrees with human

  uv run --no-project --with pandas --with pyarrow --with tabulate \
      python experiments/aspect_strengths/run_aspect_strengths.py --source candidates
"""
import argparse, json
from pathlib import Path

import numpy as np
import pandas as pd

EXP = Path(__file__).resolve().parents[1]
TABLES = EXP / "bff_annotation/final/tables"
DEMAND = ["knowledge_0_3", "numerical_execution_0_3", "rule_application_0_3",
          "information_integration_0_3", "conversation_dependence_0_3"]
ORDINAL = DEMAND + ["overall_difficulty_1_5"]


# ----------------------------------------------------------------------------- data
def load_candidates():
    r = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    r = r[r.comparable_to_question_annotation & r.human_correct_binary.notna()].copy()
    r["y"] = r.human_correct_binary.astype(int)
    return r[["question_key", "model", "y"]].rename(columns={"question_key": "unit"}), "question_key"


def load_judges():
    import sys
    sys.path.insert(0, str(EXP / "judge_router"))
    sys.path.insert(0, str(EXP / "tinker_pool"))
    from run_judge_router import agree_matrix, load_features, load_judges as lj, tune_thresholds
    from common import POOL_BY_KEY
    wide, judges = lj("noref", list(POOL_BY_KEY))
    assert not set(judges) & {"jev", "jeff", "laya", "clm", "clm-8b"}
    d = load_features(wide)
    A = agree_matrix(d, judges, tune_thresholds(d, judges, np.arange(len(d))))  # descriptive: tuned on all
    long = pd.DataFrame(A, columns=judges).assign(unit=d.id.values + ":" + d.examinee.values,
                                                  question_key=d.question_key.values)
    long = long.melt(id_vars=["unit", "question_key"], var_name="model", value_name="y")
    return long, "question_key"


def aspects(q):
    """Question-level aspect columns: name -> (Series indexed by question_key, kind)."""
    q = q.set_index("question_key")
    out = {c: (q[c], "ordinal") for c in ORDINAL}
    out["turn"] = (q.turn, "binary")
    out["primary_domain"] = (q.primary_domain, "nominal")
    for tag in sorted({t for ts in q.task_tags for t in ts}):
        out[f"task:{tag}"] = (q.task_tags.apply(lambda ts, t=tag: int(t in ts)), "binary")
    out["has_quality_flag"] = (q.quality_flags.apply(lambda f: int(len(f) > 0)), "binary")
    return out


# ----------------------------------------------------------------------------- statistics
def relative_scores(long, min_models):
    g = long.groupby("unit").y
    long = long.assign(n_known=g.transform("size"), r=long.y - g.transform("mean"))
    return long[long.n_known >= min_models].reset_index(drop=True)


def per_model_stats(r, lvl, models):
    """Mean relative score per (model, level) and the interaction statistic."""
    df = pd.DataFrame({"model": r.model.values, "lvl": lvl, "r": r.r.values})
    cell = df.groupby(["model", "lvl"]).r.agg(["mean", "size"])
    mm = df.groupby("model").r.mean()
    dev = cell["mean"] - mm.reindex(cell.index.get_level_values(0)).values
    omnibus = float((cell["size"] * dev ** 2).sum())  # interaction sum of squares
    per_model = (cell["size"] * dev ** 2).groupby(level=0).sum().reindex(models).fillna(0).values
    return cell, omnibus, per_model


def trend(r, lvl, models):
    """Per model: slope of relative score on the ordinal level (pp per level)."""
    out = np.zeros(len(models))
    for i, m in enumerate(models):
        k = r.model.values == m
        x = lvl[k].astype(float)
        out[i] = np.polyfit(x, r.r.values[k], 1)[0] if x.std() > 0 else 0.0
    return out


def bh(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    q = p[o] * len(p) / (np.arange(len(p)) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty_like(q)
    out[o] = np.minimum(q, 1)
    return out


def block_perms(r, conv_of, n_perm, seed=0):
    """Donor row indices: each conversation takes another conversation's aspect values, turn for turn,
    so both turns move together. Shared across aspects so every aspect sees the same permutations."""
    rng = np.random.default_rng(seed)
    keys = list(conv_of.index)
    pos = {k: i for i, k in enumerate(keys)}
    by = {}
    for k, c in conv_of.items():
        by.setdefault(c, {})[int(k.split(":")[1])] = k
    convs = sorted(by)
    rows = np.array([pos[k] for k in r.question_key.values])
    out = []
    for _ in range(n_perm):
        donor = np.arange(len(keys))
        for src, dst in zip(convs, rng.permutation(convs)):
            for t, k in by[src].items():
                donor[pos[k]] = pos[by[dst].get(t, k)]
        out.append(donor[rows])
    return keys, out


def turn_swaps(r, conv_of, n_perm, seed=1):
    """Null for `turn` itself: within each conversation, randomly swap which question is turn 1 vs 2."""
    rng = np.random.default_rng(seed)
    keys = list(conv_of.index)
    pos = {k: i for i, k in enumerate(keys)}
    pairs = [(pos[f"{c}:1"], pos[f"{c}:2"]) for c in set(k.split(":")[0] for k in keys)
             if f"{c}:1" in pos and f"{c}:2" in pos]
    rows = np.array([pos[k] for k in r.question_key.values])
    out = []
    for _ in range(n_perm):
        donor = np.arange(len(keys))
        for (i, j), s in zip(pairs, rng.random(len(pairs)) < 0.5):
            if s:
                donor[i], donor[j] = j, i
        out.append(donor[rows])
    return out


def analyse(r, series, kind, models, keys, perms):
    vals = series.reindex(keys).values
    lvl = series.reindex(r.question_key.values).values
    _, omni, pm = per_model_stats(r, lvl, models)
    tr = trend(r, lvl, models) if kind == "ordinal" else None
    ge_omni, ge_pm, ge_tr = 0, np.zeros(len(models)), np.zeros(len(models))
    n_perm = len(perms)
    for donor in perms:
        pl = vals[donor]
        _, o2, pm2 = per_model_stats(r, pl, models)
        ge_omni += o2 >= omni
        ge_pm += pm2 >= pm
        if tr is not None:
            ge_tr += np.abs(trend(r, pl, models)) >= np.abs(tr)
    p_omni = (ge_omni + 1) / (n_perm + 1)
    p_model = ((ge_tr if tr is not None else ge_pm) + 1) / (n_perm + 1)
    return lvl, p_omni, p_model, tr


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="candidates", choices=["candidates", "judges"])
    ap.add_argument("--perm", type=int, default=2000)
    ap.add_argument("--min-models", type=int, default=3, help="drop questions with fewer known labels")
    ap.add_argument("--min-cell", type=int, default=8, help="hide cells with fewer responses")
    ap.add_argument("--drop", default="", help="comma list of models/judges to exclude")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
    a = ap.parse_args()
    out = Path(a.out) / a.source
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)

    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    long, _ = load_candidates() if a.source == "candidates" else load_judges()
    if a.source == "candidates":
        long["question_key"] = long.unit
    long = long[~long.model.isin([m for m in a.drop.split(",") if m])]
    r = relative_scores(long, a.min_models)
    models = sorted(r.model.unique())
    conv_of = q.set_index("question_key").uid
    conv_of = conv_of[conv_of.index.isin(r.question_key.unique())]
    asp = aspects(q[q.question_key.isin(conv_of.index)])
    keys, perms = block_perms(r, conv_of, a.perm)
    swaps = turn_swaps(r, conv_of, a.perm)

    rows, cells = [], []
    for name, (series, kind) in asp.items():
        lvl, p_omni, p_model, tr = analyse(r, series, kind, models, keys, swaps if name == "turn" else perms)
        df = pd.DataFrame({"model": r.model.values, "lvl": lvl, "r": r.r.values, "y": r.y.values})
        c = df.groupby(["model", "lvl"]).agg(rel=("r", "mean"), acc=("y", "mean"), n=("r", "size")).reset_index()
        c["aspect"] = name
        cells.append(c)
        for i, m in enumerate(models):
            rows.append(dict(aspect=name, kind=kind, model=m, p_omnibus=p_omni, p_model=p_model[i],
                             slope_pp_per_level=(100 * tr[i]) if tr is not None else np.nan))
    res = pd.DataFrame(rows)
    res["q_model_bh"] = bh(res.p_model.values)
    omni = res.drop_duplicates("aspect")[["aspect", "kind", "p_omnibus"]].copy()
    omni["q_omnibus_bh"] = bh(omni.p_omnibus.values)
    cells = pd.concat(cells)
    cells.to_csv(out / "model_aspect_cells.csv", index=False)
    res.to_csv(out / "model_aspect_tests.csv", index=False)

    # best model per level, on relative score (rank reversals are what routing can exploit)
    def heat(name):
        c = cells[cells.aspect == name].copy()
        c["cell"] = np.where(c.n >= a.min_cell, (100 * c.rel).round(1).astype(str) + f" (" + c.n.astype(str) + ")", "—")
        t = c.pivot(index="model", columns="lvl", values="cell")
        ok = c[c.n >= a.min_cell]
        best = ok.loc[ok.groupby("lvl").rel.idxmax()].set_index("lvl").model
        t.loc["**best**"] = best.reindex(t.columns).fillna("—")
        return t

    what = "answering correctly (human label)" if a.source == "candidates" else "agreeing with the human label"
    L = [f"# Model × qualitative-aspect strengths — {a.source}", "",
         f"Outcome: {what}. {r.unit.nunique()} units, {r.question_key.nunique()} questions, "
         f"{conv_of.nunique()} conversations, models: {', '.join(models)}.", "",
         "**Relative score** = model's outcome minus the mean of all models on the same question/response, in "
         "percentage points. Positive = better than its peers on those questions; difficulty cancels out. "
         f"Cells show `relative pp (n)`; cells with n < {a.min_cell} hidden. p-values: {a.perm} conversation-block "
         "permutations of the aspect labels; q = Benjamini–Hochberg.", "",
         "## 1. Which aspects change the model ranking? (omnibus interaction test)", "",
         omni.sort_values("p_omnibus").to_markdown(index=False, floatfmt=".4f"), "",
         "## 2. Which model has an aspect-specific strength or weakness?", "",
         "Ordinal aspects: slope of relative score per level (pp). Others: between-level spread. Sorted by p.", "",
         res.sort_values("p_model").head(15)[["aspect", "model", "slope_pp_per_level", "p_model", "q_model_bh"]]
         .to_markdown(index=False, floatfmt=".3f"), "",
         "## 3. Relative score by level (pp vs. peers on the same items)", ""]
    for name in asp:
        L += [f"### `{name}`  (omnibus p = {omni.set_index('aspect').p_omnibus[name]:.3f})", "",
              heat(name).to_markdown(), ""]
    (out / "summary.md").write_text("\n".join(L))
    json.dump(dict(omnibus=omni.to_dict("records"),
                   top=res.sort_values("p_model").head(15).to_dict("records")),
              (out / "metrics.json").open("w"), indent=2, default=float)
    print("\n".join(L[:30]))


if __name__ == "__main__":
    main()
