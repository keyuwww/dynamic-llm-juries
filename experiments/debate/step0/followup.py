"""Step 0 follow-up (CPU only): stricter voting baselines, competence-backed headroom,
parse-failure audit, JudgeBench checks.  Run from the experiment root:

    python debate_experiment/step0/followup.py

Reuses the loaders in headroom.py.  Unparsed verdicts are abstentions (main policy).
Rules (all computed per item from the judge set's parsed votes; 1 = CORRECT / "A"):
  majority          : strict majority of parsed votes; tie / no parsed votes -> INCORRECT (0)
  always_incorrect  : 0 for every item
  any_incorrect     : 0 if any parsed vote is 0 (or no parsed votes), else 1
  threshold_cv      : 1 iff share of parsed votes == 1 is >= t, t chosen on the training folds
                      (5-fold CV grouped by question; reported out-of-fold)
Remaining headroom for a rule = share of items where the rule is wrong but >=1 judge was right.
Competence-backed (BBEH) = ... and >=1 of the right judges solved the question (1 sample, >=1 of 1).
"""
import csv
import itertools
import json
import os
import re
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headroom import JUDGES, GPU_FIT, BENCHES, load_verdicts, load_solve, kappa, write_csv  # noqa: E402

OUT = os.path.join(os.getcwd(), "debate_experiment", "step0")
RNG = np.random.default_rng(0)
N_BOOT = 2000
GPU3 = ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"]


def vote_stats(V, idx):
    sub = V[:, idx]
    parsed = ~np.isnan(sub)
    ones = np.nansum(sub, 1)
    n = parsed.sum(1)
    share = np.where(n > 0, ones / np.maximum(n, 1), np.nan)
    return sub, ones, n, share


def rule_preds(V, idx, g, clusters, k_folds=5):
    sub, ones, n, share = vote_stats(V, idx)
    zeros = n - ones
    out = {
        "majority": (ones > zeros).astype(int),
        "always_incorrect": np.zeros(len(g), int),
        "any_incorrect": ((n > 0) & (zeros == 0)).astype(int),
    }
    # grouped CV threshold; candidate thresholds = achievable shares (plus >1 = never CORRECT)
    cands = np.unique(np.concatenate([share[~np.isnan(share)], [1.01]]))
    uq = np.unique(clusters)
    perm = RNG.permutation(len(uq))
    fold_of_q = {q: i % k_folds for i, q in zip(range(len(uq)), uq[perm])}
    fold = np.array([fold_of_q[c] for c in clusters])
    pred = np.zeros(len(g), int)
    chosen = []
    s = np.nan_to_num(share, nan=-1.0)
    for f in range(k_folds):
        tr, te = fold != f, fold == f
        accs = [np.mean((s[tr] >= t).astype(int) == g[tr]) for t in cands]
        t = cands[int(np.argmax(accs))]
        chosen.append(round(float(t), 3))
        pred[te] = (s[te] >= t).astype(int)
    out["threshold_cv"] = pred
    return out, chosen


def boot_ci(vals, clusters):
    uc, inv = np.unique(clusters, return_inverse=True)
    s = np.bincount(inv, weights=vals.astype(float))
    n = np.bincount(inv)
    d = RNG.integers(0, len(uc), size=(N_BOOT, len(uc)))
    est = s[d].sum(1) / n[d].sum(1)
    lo, hi = np.percentile(est, [2.5, 97.5])
    return f"[{100*lo:.1f}, {100*hi:.1f}]"


def certified_right(V, idx, g, clusters, solve, judges):
    right = V[:, idx] == g[:, None]
    cert = np.array([[solve[(clusters[i], j)][0] >= 1 for j in judges] for i in range(len(g))])
    return right, (right & cert).any(1)


def main():
    data = {b: load_verdicts(p) for b, p in BENCHES.items()}
    solve = load_solve()

    # Pick the best triple on BBEH by minority-correct share (from headroom_triples.csv) and by
    # competence-backed headroom (computed here).
    items, g, V, cl = data["BBEH"]
    trip_rows = []
    for js in itertools.combinations(JUDGES, 3):
        idx = [JUDGES.index(j) for j in js]
        preds, _ = rule_preds(V, idx, g, cl)
        right, cr = certified_right(V, idx, g, cl, solve, list(js))
        mwrong = preds["majority"] != g
        trip_rows.append({"judges": "+".join(js), "all_judges_fit_24gb": all(j in GPU_FIT for j in js),
                          "pct_majority_wrong_some_right": round(100 * np.mean(mwrong & right.any(1)), 2),
                          "pct_competence_backed": round(100 * np.mean(mwrong & cr), 2),
                          "majority_acc": round(100 * np.mean(~mwrong), 2)})
    trip_rows.sort(key=lambda r: -r["pct_competence_backed"])
    for k, r in enumerate(trip_rows, 1):
        r["rank"] = k
    write_csv(os.path.join(OUT, "bbeh_triples_competence_backed.csv"), trip_rows)
    best_cb = trip_rows[0]["judges"].split("+")
    best_mc = ["qwen3.5-4b", "qwen3.5-9b", "nemotron3-nano-30b"]  # top of headroom_triples.csv (BBEH)

    sets = {"all8": JUDGES, "gpu3": GPU3, "best_triple_minority": best_mc, "best_triple_competence": best_cb}
    rows = []
    for b, (items, g, V, cl) in data.items():
        for name, js in sets.items():
            if b != "BBEH" and name.startswith("best_triple"):
                continue
            idx = [JUDGES.index(j) for j in js]
            preds, chosen = rule_preds(V, idx, g, cl)
            right = V[:, idx] == g[:, None]
            anyr = right.any(1)
            cr = certified_right(V, idx, g, cl, solve, js)[1] if b == "BBEH" else None
            for rule, p in preds.items():
                wrong = p != g
                r = {"benchmark": b, "judge_set": name, "judges": "+".join(js), "rule": rule,
                     "acc": round(100 * np.mean(~wrong), 2), "acc_ci95": boot_ci(~wrong, cl),
                     "kappa": round(kappa(p, g), 3),
                     "pct_left_some_right": round(100 * np.mean(wrong & anyr), 2),
                     "left_some_right_ci95": boot_ci(wrong & anyr, cl)}
                if cr is not None:
                    r["pct_left_competence_backed"] = round(100 * np.mean(wrong & cr), 2)
                    r["left_competence_backed_ci95"] = boot_ci(wrong & cr, cl)
                else:
                    r["pct_left_competence_backed"] = ""
                    r["left_competence_backed_ci95"] = ""
                r["thresholds_per_fold"] = str(chosen) if rule == "threshold_cv" else ""
                rows.append(r)
    write_csv(os.path.join(OUT, "baselines_and_remaining_headroom.csv"), rows)

    # Parse-failure audit.
    pat = re.compile(r"VERDICT\s*[:\-]?\s*\**\s*(CORRECT|INCORRECT|A|B)\b", re.I)
    prow = []
    for b, path in BENCHES.items():
        c = defaultdict(Counter)
        for line in open(path):
            r = json.loads(line)
            if r["votes"][0] is not None:
                continue
            raw = (r["raw"][0] if isinstance(r["raw"], list) else r["raw"]) or ""
            c[r["judge"]]["unparsed"] += 1
            c[r["judge"]]["hit_8192_cap" if int(r["n_out"]) >= 8000 else "under_cap"] += 1
            c[r["judge"]]["lenient_regex_recovers"] += int(bool(pat.search(raw)))
        for j in JUDGES:
            prow.append({"benchmark": b, "judge": j, **{k: c[j][k] for k in
                         ["unparsed", "hit_8192_cap", "under_cap", "lenient_regex_recovers"]}})
    write_csv(os.path.join(OUT, "parse_failures.csv"), prow)

    # JudgeBench: label balance and objectively gradable sources; token lengths for GPU judges.
    csv.field_size_limit(10 ** 9)
    jb = list(csv.DictReader(open("data/JudgeBench/jev_items.csv")))
    fam = lambda s: "mmlu-pro" if s.startswith("mmlu-pro") else s  # noqa: E731
    jrow = []
    for f in sorted({fam(r["source"]) for r in jb}):
        sub = [r for r in jb if fam(r["source"]) == f]
        jrow.append({"source": f, "n_pairs": len(sub), "n_unique_questions": len({r["question"] for r in sub}),
                     "pct_gold_A": round(100 * np.mean([r["gold"] == "1" for r in sub]), 1),
                     "answer_format": {"mmlu-pro": "letter (repeated 5x)", "livebench-math": "number / boxed / letter",
                                       "livebench-reasoning": "bold list of words", "livecodebench": "code (needs test cases)"}[f]})
    jrow.append({"source": "ALL", "n_pairs": len(jb), "n_unique_questions": len({r["question"] for r in jb}),
                 "pct_gold_A": round(100 * np.mean([r["gold"] == "1" for r in jb]), 1), "answer_format": ""})
    write_csv(os.path.join(OUT, "judgebench_sources.csv"), jrow)
    tok = defaultdict(list)
    for line in open(BENCHES["JudgeBench"]):
        r = json.loads(line)
        if r["judge"] in GPU3:
            tok[r["judge"]].append(int(r["n_out"]))
    with open(os.path.join(OUT, "judgebench_gpu3_output_tokens.txt"), "w") as f:
        for j, t in tok.items():
            t = np.array(t)
            f.write(f"{j}: median {np.median(t):.0f}, p90 {np.percentile(t, 90):.0f}, mean {t.mean():.0f}, "
                    f"share >=512 {np.mean(t >= 512):.2f}, total {t.sum()}\n")
    print(open(os.path.join(OUT, "judgebench_gpu3_output_tokens.txt")).read())
    print("wrote", OUT)


if __name__ == "__main__":
    main()
