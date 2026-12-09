#!/usr/bin/env python3
"""
Every judge's verdict on every pairwise BFF-Bench comparison, in the same layout as decisions.parquet.

Source: kensho/VERDICTSPairwise (BFF half): 442 pairs of answers to the same question turn, the human's pick, and the
expert reference. Each pair was judged in BOTH presentation orders (run_judges.py --bench bffpair), so one row here is
one (presentation, judge, condition):
  human   = 1 if the answer shown FIRST is the one the human preferred   (balanced: exactly 50% by construction)
  verdict = 1 if the judge preferred the first-shown answer (VERDICT: A); no parseable verdict counts as B
  agree   = verdict == human
That keeps every single-answer method usable unchanged: "Correct" there reads "first-shown answer is better" here.
Pair-level columns (pair_id, order, model_first, model_second, winner) allow consistency analyses across orders.

  uv run python experiments/judge_decisions/build_pairwise_decisions.py
"""
import argparse, json, sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
TABLES = EXP / "bff_annotation/final/tables"
DEMAND = ["knowledge_0_3", "numerical_execution_0_3", "rule_application_0_3",
          "information_integration_0_3", "conversation_dependence_0_3"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judgments", default=str(EXP / "tinker_pool/bffpair_results_max4096/judgments.jsonl"))
    ap.add_argument("--out", default=str(HERE / "results_pairwise"))
    a = ap.parse_args()
    sys.path.insert(0, str(EXP / "tinker_pool"))
    from common import POOL_BY_KEY
    from data import load_pairwise_items

    items = pd.DataFrame(load_pairwise_items()).drop(columns=["conv_a", "conv_b", "ref", "examinee", "gold"]).set_index("id")
    rows = [json.loads(l) for l in open(a.judgments) if l.strip()]
    j = pd.DataFrame(rows)
    j = j[j.condition.isin(["none", "human"]) & j.item_id.isin(items.index)]
    d = j.join(items, on="item_id")
    d = pd.DataFrame(dict(
        item_id=d.item_id, pair_id=d.pair_id, order=d.order, uid=d.uid, turn=d.turn,
        model_first=d.model_first, model_second=d.model_second, winner=d.winner, examinee=d.examinee,
        judge=d.judge, judge_source="tinker", tier=d.judge.map(lambda k: POOL_BY_KEY[k]["tier"]), condition=d.condition,
        human=d.gold.astype(int), verdict=(d.vote_share.fillna(0) > 0.5).astype(int), score=d.vote_share,
        parsed=d.n_parsed > 0, n_in=d.n_in, n_out=d.n_out, cost=d.cost))
    d["agree"] = (d.verdict == d.human).astype(int)
    d["question_key"] = d.uid + ":" + d.turn.astype(str)
    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    q["task_tags"] = q.task_tags.map(lambda t: ";".join(t))
    d = d.merge(q[["question_key", "primary_domain", "subtopic", "task_tags", "overall_difficulty_1_5"] + DEMAND],
                on="question_key", how="left")
    assert d.primary_domain.notna().all(), "some pairs did not join to the question annotations"
    resp = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    bad = set(resp[~resp.comparable_to_question_annotation].question_key)  # question 18's source mismatch
    d["comparable_to_question_annotation"] = ~d.question_key.isin(bad)
    d["response_key"] = d.item_id

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    d = d.sort_values(["condition", "judge", "item_id"]).reset_index(drop=True)
    d.to_csv(out / "decisions.csv", index=False)
    d.to_parquet(out / "decisions.parquet", index=False)
    n_j = d.judge.nunique()
    print(f"{d.item_id.nunique()} presentations of {d.pair_id.nunique()} pairs, {n_j} judges, {len(d):,} decisions; "
          f"unparsed {int((~d.parsed).sum())}; first-shown preferred by humans {d.drop_duplicates('item_id').human.mean():.3f}")


if __name__ == "__main__":
    main()
