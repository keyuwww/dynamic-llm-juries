#!/usr/bin/env python3
"""
GPT-4o vs oracle headroom on BFF-Bench, broken down by primary domain and turn (the deck's headroom slide,
per domain), plus what GPT-4o's label was on each rescue and which models do the rescuing.

Counting rule matches the headroom chart: a response is correct iff the human majority label is Correct;
Not sure / no majority count as not correct; all 160 released turns (q18 included, flagged in `q18_in`).
Oracle = any of the six VERDICTS models correct. Rescue = GPT-4o not correct and another model correct.

  uv run --no-project --with pandas --with pyarrow --with tabulate \
      python experiments/domain_headroom/run_domain_headroom.py
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TABLES = HERE.parent / "bff_annotation/final/tables"


def main():
    r = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    r["c"] = (r.human_majority_label == "Correct").astype(int)
    lab = r.pivot(index="question_key", columns="model", values="human_majority_label")
    C = r.pivot(index="question_key", columns="model", values="c")
    meta = r.drop_duplicates("question_key").set_index("question_key")
    q18 = set(r[~r.comparable_to_question_annotation].question_key)
    others = [m for m in C.columns if m != "gpt-4o"]

    rows, who = [], []
    for d in sorted(meta.primary_domain.unique()) + ["ALL"]:
        keys = meta.index if d == "ALL" else meta.index[meta.primary_domain == d]
        for t in ["both", 1, 2]:
            k = [x for x in keys if t == "both" or meta.turn[x] == t]
            g, o, n = int(C.loc[k, "gpt-4o"].sum()), int(C.loc[k].max(axis=1).sum()), len(k)
            resc = [x for x in k if C.loc[x, "gpt-4o"] == 0 and C.loc[x, others].max() == 1]
            comp = lab.loc[resc, "gpt-4o"].value_counts()
            rows.append(dict(domain=d, turn=t, n=n, gpt4o=g, gpt4o_pct=round(100 * g / n, 1), oracle=o,
                             oracle_pct=round(100 * o / n, 1), gap=o - g, gap_pp=round(100 * (o - g) / n, 1),
                             rescue_gpt4o_incorrect=int(comp.get("Incorrect", 0)),
                             rescue_gpt4o_not_sure=int(comp.get("Not sure", 0)),
                             rescue_gpt4o_no_majority=int(comp.get("No majority", 0)),
                             q18_in=sum(x in q18 for x in k)))
            if t == "both" and d != "ALL":
                who.append(dict(domain=d, rescues=len(resc), **{m: int(C.loc[resc, m].sum()) for m in others},
                                single_rescuer=int((C.loc[resc, others].sum(axis=1) == 1).sum())))

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    t, w = pd.DataFrame(rows), pd.DataFrame(who)
    t.to_csv(out / "domain_headroom.csv", index=False)
    w.to_csv(out / "domain_rescuers.csv", index=False)
    md = ["# GPT-4o vs oracle by BFF domain and turn", "", t.to_markdown(index=False), "",
          "## Which models rescue GPT-4o, by domain (both turns; rescues overlap)", "", w.to_markdown(index=False)]
    (out / "summary.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
