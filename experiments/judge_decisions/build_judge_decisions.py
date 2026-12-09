#!/usr/bin/env python3
"""
Every judge's verdict on every unanimous-label BFF-Bench response, in one analysis-ready table.

Scope: the 459 VERDICTS responses whose three annotators agree (Correct or Incorrect), as in Exp 1 and the
Tinker pool. One row per (response, judge, condition), joined to the question annotations (domain, subtopic,
task tags, five demand scores, difficulty band, split). No raw reasoning text, so the table can be committed.

Inputs (no API calls):
  - Tinker pool:   experiments/tinker_pool/bff_results/judgments.jsonl  (8 judges; written by run_judges.py,
                   git-ignored; the team copy is tinker_pool_8models_judgments.jsonl on the Drive)
  - System One:    experiments/jev_bff/{jev,jeff,laya,clm}_bff_results/items.csv
Verdict rules: Tinker = majority of the judge's votes, unparseable -> INCORRECT (as in judges_summary.md);
System One = p >= 0.5 (as in the Exp 1 summaries). Conditions: none = no reference, human = expert reference.

Outputs in experiments/judge_decisions/results/:
  decisions.csv / decisions.parquet   one row per (response, judge, condition)
  summary.md                          agreement with humans overall, by domain, by turn and by difficulty band

  uv run python experiments/judge_decisions/build_judge_decisions.py [--judgments PATH]
"""
import argparse, json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
TABLES = EXP / "bff_annotation/final/tables"
SYSTEM_ONE = ["jev", "jeff", "laya", "clm"]
DEMAND = ["knowledge_0_3", "numerical_execution_0_3", "rule_application_0_3",
          "information_integration_0_3", "conversation_dependence_0_3"]


def kappa(y, v):
    y, v = np.asarray(y), np.asarray(v)
    po = (y == v).mean()
    pe = y.mean() * v.mean() + (1 - y.mean()) * (1 - v.mean())
    return (po - pe) / (1 - pe) if pe < 1 else np.nan


def load_tinker(path):
    import sys
    sys.path.insert(0, str(EXP / "tinker_pool"))
    from common import POOL_BY_KEY
    rows = [json.loads(l) for l in Path(path).open() if l.strip()]
    d = pd.DataFrame(rows)
    d = d[d.condition.isin(["none", "human"])]
    return pd.DataFrame(dict(
        item_id=d.item_id, examinee=d.examinee, judge=d.judge, judge_source="tinker",
        tier=d.judge.map(lambda j: POOL_BY_KEY.get(j, {}).get("tier")), condition=d.condition, human=d.gold,
        score=d.vote_share, parsed=d.n_parsed > 0, votes=d.votes.map(lambda v: ",".join("NA" if x is None else str(x) for x in v)),
        verdict=(d.vote_share.fillna(0) > 0.5).astype(int), n_in=d.n_in, n_out=d.n_out, cost=d.cost))


def load_system_one():
    out = []
    for j in SYSTEM_ONE:
        f = EXP / f"jev_bff/{j}_bff_results/items.csv"
        if not f.exists():
            continue
        d = pd.read_csv(f).drop_duplicates(["id", "cond"])
        out.append(pd.DataFrame(dict(
            item_id=d.id, examinee=d.examinee, judge=j, judge_source="system_one", tier="system_one",
            condition=d.cond.map({"noref": "none", "ref": "human"}), human=d.human, score=d.p, parsed=True, votes="",
            verdict=(d.p >= 0.5).astype(int), n_in=d.in_tok, n_out=np.nan, cost=np.nan)))
    return pd.concat(out) if out else pd.DataFrame()


def attach_features(dec):
    r = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    r["item_id"] = r.cid + "-t" + r.turn.astype(str)
    f = r[["item_id", "model", "response_key", "question_key", "uid", "turn", "proposed_split", "primary_domain",
           "subtopic", "comparable_to_question_annotation", "human_correct_binary"]].merge(
        q[["question_key", "task_tags", "overall_difficulty_1_5"] + DEMAND], on="question_key")
    f["task_tags"] = f.task_tags.map(lambda t: ";".join(t))
    d = dec.merge(f, left_on=["item_id", "examinee"], right_on=["item_id", "model"], how="left").drop(columns="model")
    missing = d.question_key.isna().sum()
    mismatch = (d.human_correct_binary.notna() & (d.human_correct_binary.astype(float) != d.human)).sum()
    assert missing == 0, f"{missing} decisions did not join to the annotation tables"
    assert mismatch == 0, f"{mismatch} decisions disagree with the release's human label"
    return d.drop(columns="human_correct_binary")


def agreement_table(d, col, judges):
    """Rows = judges, columns = levels of `col`: agreement with the human label (share of responses)."""
    t = d.pivot_table(index="judge", columns=col, values="agree", aggfunc="mean").reindex(judges)
    n = d.drop_duplicates(["item_id", col]).groupby(col).size()
    t.columns = [f"{c} (n={n[c]})" for c in t.columns]
    return t.round(3)


def jury_row(d, col, judges, label):
    """Majority vote of the given judges (ties -> INCORRECT) per response, then agreement per level."""
    v = d[d.judge.isin(judges)].groupby(["item_id", col, "human"]).verdict.mean().reset_index()
    v["agree"] = ((v.verdict > 0.5).astype(int) == v.human).astype(int)
    s = v.groupby(col).agree.mean().round(3)
    s.name = label
    return s


def main():
    ap = argparse.ArgumentParser()
    # default: the 4096-token rerun when present (the original 1024-token run cut many judges off mid-reasoning)
    new = EXP / "tinker_pool/bff_results_max4096/judgments.jsonl"
    ap.add_argument("--judgments", default=str(new if new.exists() else EXP / "tinker_pool/bff_results/judgments.jsonl"))
    ap.add_argument("--out", default=str(HERE / "results"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    parts = [load_system_one()]
    if Path(a.judgments).exists():
        parts.append(load_tinker(a.judgments))
    else:
        print(f"[warn] {a.judgments} not found: Tinker judges left out (System One judges only)")
    dec = pd.concat([p for p in parts if len(p)], ignore_index=True)
    dec = attach_features(dec)
    dec["agree"] = (dec.verdict == dec.human).astype(int)
    cols = ["item_id", "response_key", "question_key", "uid", "turn", "examinee", "proposed_split", "primary_domain",
            "subtopic", "task_tags", "overall_difficulty_1_5"] + DEMAND + [
            "comparable_to_question_annotation", "human", "judge", "judge_source", "tier", "condition",
            "verdict", "agree", "score", "parsed", "votes", "n_in", "n_out", "cost"]
    dec = dec[cols].sort_values(["condition", "judge", "item_id"]).reset_index(drop=True)
    dec.to_csv(out / "decisions.csv", index=False)
    dec.to_parquet(out / "decisions.parquet", index=False)

    tinker = sorted(dec[dec.judge_source == "tinker"].judge.unique(),
                    key=lambda j: -dec[(dec.judge == j) & (dec.condition == "none")].agree.mean())
    s1 = [j for j in SYSTEM_ONE if j in set(dec.judge)]
    # Preserve every raw decision, but exclude System One models from strength analyses.
    judges = tinker
    n_resp = dec.item_id.nunique()

    L = ["# Judge decisions on BFF-Bench: agreement with the unanimous human label", "",
         f"{n_resp} responses (all three annotators agree), {len(judges)} analysed judges, {len(dec):,} stored decisions "
         f"(`decisions.csv`). Human base rate (Correct): {dec.drop_duplicates('item_id').human.mean():.3f}.", "",
         "Agreement = share of responses where the judge's verdict equals the human label. "
         "Tinker verdict = majority of its votes (unparseable → INCORRECT); System One verdict = p ≥ 0.5. "
         "`none` = no reference answer, `human` = expert reference shown to the judge.", "",
         "Strength analyses exclude Jev, Jeff, Laya and CLM-8B; their raw decisions remain stored.", "",
         "## 1. Overall", "", "| Judge | Source | Tier | Condition | n | Parse rate | Agreement | Cohen's κ |",
         "|---|---|---|---|---|---|---|---|"]
    for c in ["none", "human"]:
        for j in judges:
            g = dec[(dec.judge == j) & (dec.condition == c)]
            if len(g):
                L.append(f"| {j} | {g.judge_source.iat[0]} | {g.tier.iat[0]} | {c} | {len(g)} | {g.parsed.mean():.3f} | "
                         f"{g.agree.mean():.3f} | {kappa(g.human, g.verdict):.3f} |")
    for c in ["none", "human"]:
        dc = dec[dec.condition == c]
        L += ["", f"## 2. By domain — condition `{c}`", ""]
        t = agreement_table(dc, "primary_domain", judges)
        if tinker:
            jr = jury_row(dc, "primary_domain", tinker, "jury: majority of 8 Tinker judges")
            jr.index = t.columns
            t.loc[jr.name] = jr.values
        best = agreement_table(dc, "primary_domain", judges).idxmax()
        t.loc["**best single judge**"] = best.values
        L += [t.to_markdown(), ""]
        for col, title in [("turn", "turn"), ("overall_difficulty_1_5", "difficulty band")]:
            L += [f"### By {title} — `{c}`", "", agreement_table(dc, col, judges).to_markdown(), ""]
    L += ["## Column guide for `decisions.csv`", "",
          "- `human`: unanimous human label (1 = Correct). `verdict`: judge's verdict (1 = Correct). `agree` = verdict == human.",
          "- `score`: Tinker vote share or System One probability. `votes`: Tinker's individual votes (NA = unparseable).",
          "- `comparable_to_question_annotation` = False marks question 18 (source-history mismatch); filter it for "
          "aspect analyses.", "- Join key to other release tables: `response_key` / `question_key`."]
    (out / "summary.md").write_text("\n".join(L))
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
