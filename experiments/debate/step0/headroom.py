"""Step 0 headroom check (CPU only).

Reads the team's saved verdicts (read-only) and writes headroom tables to
debate_experiment/step0/.  Run from the experiment root:

    python debate_experiment/step0/headroom.py

Definitions (per item, for a judge set S):
  right_j      = judge j's parsed verdict equals the gold label
  majority     = majority of the *parsed* verdicts in S (policy "parsed");
                 sensitivity policy "unparsed_as_incorrect" counts an unparsed
                 verdict as VERDICT: INCORRECT (vote 0) instead of abstaining.
  categories   = unanimous_correct : every judge in S right
                 majority_correct  : majority verdict == gold, not unanimous
                 minority_correct  : majority verdict != gold, >=1 judge right
                 tie_some_right    : no majority (tie / all unparsed), >=1 right
                 all_wrong         : no judge right
Certification (BBEH only): judge j is certified on a question if at least k of
its n sampled answers are correct.  The saved answers contain n=1 sample per
(judge, question), so thresholds with k > n are reported as not computable.
"""
import csv
import itertools
import json
import os
from collections import defaultdict

import numpy as np

ROOT = os.getcwd()
OUT = os.path.join(ROOT, "debate_experiment", "step0")
JUDGES = ["qwen3.5-4b", "qwen3.5-9b", "qwen3.6-35b-a3b", "gpt-oss-20b",
          "gpt-oss-120b", "nemotron3-nano-30b", "nemotron3-super-120b", "deepseek-v3.1"]
GPU_FIT = {"qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"}  # per user: fit a 24 GB GPU
BENCHES = {"BBEH": "data/BBEH/judgments.jsonl",
           "JudgeBench": "data/JudgeBench/judgments.jsonl",
           "RewardBench2-Safety": "data/RewardBench2/judgments.jsonl"}
CATS = ["unanimous_correct", "majority_correct", "minority_correct", "tie_some_right", "all_wrong"]
CERT_K = [1, 2, 3]
N_BOOT = 2000
RNG = np.random.default_rng(0)


def _parse(v):
    return json.loads(v) if isinstance(v, str) else v


def load_verdicts(path):
    """Return items (sorted), gold array, votes matrix (items x judges; nan=unparsed), cluster ids."""
    votes, gold = defaultdict(dict), {}
    for line in open(path):
        r = json.loads(line)
        v = _parse(r["votes"])
        assert len(v) == 1, "expected one vote per judgment"
        votes[r["item_id"]][r["judge"]] = np.nan if v[0] is None else float(v[0])
        gold[r["item_id"]] = int(r["gold"])
    items = sorted(votes)
    V = np.array([[votes[i].get(j, np.nan) for j in JUDGES] for i in items])
    assert all(len(votes[i]) == len(JUDGES) for i in items), "missing judge for some item"
    g = np.array([gold[i] for i in items])
    clusters = np.array([i.split("|")[0] for i in items])  # BBEH: question id; else item id
    return items, g, V, clusters


def load_solve(path="data/BBEH/answers.jsonl"):
    """Return {(question, judge): (n_correct, n_samples)}."""
    out = {}
    for line in open(path):
        r = json.loads(line)
        ca = _parse(r["correct_all"])
        out[(r["item"], r["model"])] = (int(sum(int(x) for x in ca)), len(ca))
    return out


def categorize(V, g, idx, policy="parsed"):
    sub = V[:, idx].copy()
    if policy == "unparsed_as_incorrect":
        sub = np.where(np.isnan(sub), 0.0, sub)
    right = (sub == g[:, None])  # nan never equals
    n_right = right.sum(1)
    ones = np.nansum(sub, 1)
    n_parsed = (~np.isnan(sub)).sum(1)
    zeros = n_parsed - ones
    maj = np.where(ones > zeros, 1, np.where(zeros > ones, 0, -1))  # -1 = tie
    cat = np.empty(len(g), dtype=object)
    k = len(idx)
    cat[:] = "all_wrong"
    some = n_right >= 1
    cat[some & (maj == -1)] = "tie_some_right"
    cat[some & (maj != -1) & (maj != g)] = "minority_correct"
    cat[(maj == g) & (n_right < k)] = "majority_correct"
    cat[n_right == k] = "unanimous_correct"
    return cat, right, maj


def cluster_boot_ci(mask, clusters):
    """95% CI for mean(mask), resampling clusters (questions) with replacement."""
    uc, inv = np.unique(clusters, return_inverse=True)
    s = np.bincount(inv, weights=mask.astype(float))
    n = np.bincount(inv)
    draws = RNG.integers(0, len(uc), size=(N_BOOT, len(uc)))
    est = s[draws].sum(1) / n[draws].sum(1)
    return np.percentile(est, [2.5, 97.5])


def kappa(pred, g):
    po = np.mean(pred == g)
    pe = np.mean(pred == 1) * np.mean(g == 1) + np.mean(pred == 0) * np.mean(g == 0)
    return (po - pe) / (1 - pe) if pe < 1 else np.nan


def headroom_row(bench, setname, judges, V, g, clusters, policy, ci=True):
    idx = [JUDGES.index(j) for j in judges]
    cat, right, maj = categorize(V, g, idx, policy)
    n = len(g)
    row = {"benchmark": bench, "judge_set": setname, "judges": "+".join(judges),
           "policy": policy, "n_items": n,
           "all_judges_fit_24gb": all(j in GPU_FIT for j in judges)}
    for c in CATS:
        row[f"n_{c}"] = int((cat == c).sum())
        row[f"pct_{c}"] = round(100 * (cat == c).mean(), 2)
    if ci:
        lo, hi = cluster_boot_ci(cat == "minority_correct", clusters)
        row["pct_minority_ci95"] = f"[{100*lo:.1f}, {100*hi:.1f}]"
    mv = np.where(maj == -1, 1 - g, maj)  # ties scored as wrong
    row["majority_vote_acc"] = round(100 * np.mean(mv == g), 2)
    row["majority_vote_kappa"] = round(kappa(mv, g), 3)
    accs = right.mean(0)
    row["best_single_judge"] = judges[int(np.argmax(accs))]
    row["best_single_acc"] = round(100 * accs.max(), 2)
    row["any_judge_right_ceiling"] = round(100 * (right.sum(1) >= 1).mean(), 2)
    return row, cat, right


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    solve = load_solve()
    n_samples = sorted({n for (_, n) in solve.values()})
    data = {b: load_verdicts(p) for b, p in BENCHES.items()}

    # Per-judge sanity table.
    jrows = []
    for b, (items, g, V, cl) in data.items():
        for k, j in enumerate(JUDGES):
            col = V[:, k]
            r = {"benchmark": b, "judge": j, "n_items": len(g),
                 "pct_unparsed": round(100 * np.isnan(col).mean(), 2),
                 "acc_unparsed_wrong": round(100 * np.mean(col == g), 2),
                 "acc_unparsed_as_incorrect": round(100 * np.mean(np.where(np.isnan(col), 0, col) == g), 2)}
            if b == "BBEH":
                qs = sorted(set(cl))
                r["solve_rate_1sample"] = round(100 * np.mean([solve[(q, j)][0] >= 1 for q in qs]), 2)
            jrows.append(r)
    write_csv(os.path.join(OUT, "per_judge_summary.csv"), jrows)

    named = {"all8": JUDGES, "gpu3": ["qwen3.5-4b", "qwen3.5-9b", "gpt-oss-20b"]}
    main_rows, combo_rows, solve_rows = [], [], []
    for b, (items, g, V, cl) in data.items():
        for policy in ["parsed", "unparsed_as_incorrect"]:
            for name, js in named.items():
                row, cat, right = headroom_row(b, name, js, V, g, cl, policy)
                main_rows.append(row)
                if b == "BBEH":
                    solve_rows += solve_breakdown(b, name, js, cat, right, cl, solve, n_samples, policy)
            for js in itertools.combinations(JUDGES, 3):
                row, cat, right = headroom_row(b, "triple", list(js), V, g, cl, policy, ci=True)
                combo_rows.append(row)

    write_csv(os.path.join(OUT, "headroom_main.csv"), main_rows)
    combo_rows.sort(key=lambda r: (r["benchmark"], r["policy"], -r["pct_minority_correct"]))
    for (b, p), grp in itertools.groupby(combo_rows, key=lambda r: (r["benchmark"], r["policy"])):
        for rank, r in enumerate(grp, 1):
            r["rank_by_minority"] = rank
    write_csv(os.path.join(OUT, "headroom_triples.csv"), combo_rows)
    write_csv(os.path.join(OUT, "bbeh_minority_solve_breakdown.csv"), solve_rows)

    # Per-item categories for the two named sets (useful for later item selection).
    with open(os.path.join(OUT, "item_categories.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["benchmark", "item_id", "gold", "cat_all8", "cat_gpu3"])
        for b, (items, g, V, cl) in data.items():
            c8 = categorize(V, g, [JUDGES.index(j) for j in named["all8"]])[0]
            c3 = categorize(V, g, [JUDGES.index(j) for j in named["gpu3"]])[0]
            for i, it in enumerate(items):
                w.writerow([b, it, g[i], c8[i], c3[i]])
    print("wrote", OUT)


def solve_breakdown(b, name, js, cat, right, cl, solve, n_samples, policy):
    """For minority-correct items: were the right judges certified on the question?"""
    rows = []
    mc = np.where(cat == "minority_correct")[0]
    nmax = max(n_samples)
    for k in CERT_K:
        r = {"benchmark": b, "judge_set": name, "policy": policy,
             "cert_rule": f">={k} of {nmax} samples", "n_minority_correct": len(mc)}
        if k > nmax:
            r.update({"computable": False, "note": f"only {nmax} sample(s) per judge-question saved"})
            rows.append(r)
            continue
        cert = np.array([[solve[(cl[i], j)][0] >= k for j in js] for i in range(len(cl))])
        counts = {"all_right_certified": 0, "some_right_certified": 0, "no_right_certified": 0,
                  "any_wrong_judge_certified": 0}
        for i in mc:
            rc = cert[i][right[i]]
            wc = cert[i][~right[i]]
            if rc.all():
                counts["all_right_certified"] += 1
            elif rc.any():
                counts["some_right_certified"] += 1
            else:
                counts["no_right_certified"] += 1
            counts["any_wrong_judge_certified"] += int(wc.any())
        r["computable"] = True
        r.update(counts)
        for kk in list(counts):
            r[f"pct_{kk}"] = round(100 * counts[kk] / len(mc), 1) if len(mc) else np.nan
        r["note"] = ""
        rows.append(r)
    return rows


if __name__ == "__main__":
    main()
