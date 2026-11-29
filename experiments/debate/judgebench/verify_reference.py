#!/usr/bin/env python
"""Check JudgeBench gold labels against the source datasets' official answer keys.

Inputs (public downloads, in debate_experiment/external/judgebench_sources/):
  judgebench_{gpt,claude}.jsonl (ScalerLab/JudgeBench), mmlu_pro_test.parquet (TIGER-Lab/MMLU-Pro),
  livebench_{math,reasoning}.parquet (livebench/*; matched to JudgeBench by question text).
Outputs (debate_experiment/judgebench/):
  answer_key.jsonl         one line per question (qid): official answer + its source
  reference_check.csv      per pair: our gold vs JudgeBench label; preferred / other response answers vs key
  spotcheck_20.md          20 random pairs, human-readable, for a manual look
"""
import csv
import json
import os
import random
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jb_common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(C.ROOT, "debate_experiment", "external", "judgebench_sources")


def key_norm(ans, question, source):
    """Normalise an official answer the same way extracted answers are normalised."""
    fam = C.family(source)
    if C.wants_letter5(question):
        return str(ans).strip().upper()[:1]
    if fam == "livebench-reasoning":
        return C.norm_words(str(ans))
    return C.norm_math(str(ans))


def main():
    jb = {}
    for s in ["gpt", "claude"]:
        for line in open(os.path.join(SRC, f"judgebench_{s}.jsonl")):
            r = json.loads(line)
            jb[f"judgebench-{s}-{r['pair_id']}"] = r
    mm = pd.read_parquet(os.path.join(SRC, "mmlu_pro_test.parquet")).set_index("question_id")
    lb = pd.concat([pd.read_parquet(os.path.join(SRC, f"livebench_{n}.parquet")) for n in ["math", "reasoning"]])
    lbmap = dict(zip(lb.turns.map(lambda t: t[0].strip()), lb.ground_truth))

    pairs, questions = C.load_items()
    keys, rows = {}, []
    for p in pairs:
        r = jb[p["pair_id"]]
        assert r["question"].strip() == p["question"].strip(), p["pair_id"]
        if p["source"].startswith("mmlu-pro"):
            raw = mm.loc[int(r["original_id"]), "answer"]
            ksrc = "MMLU-Pro answer"
        else:
            raw = lbmap[p["question"].strip()]
            ksrc = "LiveBench ground_truth"
        key = key_norm(raw, p["question"], p["source"])
        keys[p["qid"]] = dict(qid=p["qid"], source=p["source"], key=key, key_raw=str(raw), key_source=ksrc)
        jb_gold = 1 if r["label"] == "A>B" else 0 if r["label"] == "B>A" else None
        pref, oth = C.reference_answer(p), C.other_answer(p)
        rows.append(dict(pair_id=p["pair_id"], qid=p["qid"], source=p["source"], gold=p["gold"], judgebench_label=r["label"],
                         gold_matches_judgebench=int(jb_gold == p["gold"]), key=key, preferred_answer=pref, other_answer=oth,
                         preferred_matches_key=int(pref == key), other_matches_key=int(oth == key),
                         symbolic_key=int(C.family(p["source"]) == "livebench-math" and not C.wants_letter5(p["question"])
                                          and not key.lstrip("-").replace(".", "").isdigit())))
    with open(os.path.join(HERE, "answer_key.jsonl"), "w") as f:
        for k in keys.values():
            f.write(json.dumps(k) + "\n")
    with open(os.path.join(HERE, "reference_check.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    df = pd.DataFrame(rows)
    df["fam"] = df.source.map(C.family)
    print("our gold == JudgeBench label:", df.gold_matches_judgebench.mean())
    print(df.groupby("fam")[["preferred_matches_key", "other_matches_key", "symbolic_key"]].agg(["mean", "sum"]).round(3).to_string())

    # 20-pair spot-check (random, seed 0), shown for a manual look.
    rng = random.Random(0)
    pick = rng.sample(range(len(pairs)), 20)
    with open(os.path.join(HERE, "spotcheck_20.md"), "w") as f:
        f.write("# 20-pair spot-check: gold-preferred response vs official key\n\n")
        f.write("| # | source | official key | preferred resp. answer | other resp. answer | preferred = key? |\n|---|---|---|---|---|---|\n")
        for n, i in enumerate(pick, 1):
            p, r = pairs[i], rows[i]
            f.write(f"| {n} | {p['source']} | `{keys[p['qid']]['key_raw'][:40]}` | `{r['preferred_answer']}` | `{r['other_answer']}` | "
                    f"{'yes' if r['preferred_matches_key'] else 'NO'} |\n")
        sc = [rows[i] for i in pick]
        f.write(f"\nPreferred answer matches the official key in {sum(r['preferred_matches_key'] for r in sc)}/20; "
                f"our gold label matches JudgeBench's label in {sum(r['gold_matches_judgebench'] for r in sc)}/20.\n")
    print(open(os.path.join(HERE, "spotcheck_20.md")).read())


if __name__ == "__main__":
    main()
