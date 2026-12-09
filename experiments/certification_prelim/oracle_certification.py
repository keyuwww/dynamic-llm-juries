#!/usr/bin/env python3
"""
Preliminary, zero new calls: oracle certification (team baseline B4) on BFF-Bench.

Question: if only the judges that solved a question themselves vote on it, does the jury beat the best single
judge (B1)? How often is nobody certified, overall and on the items the best judge gets wrong?

Pure standard library (the repo .venv is broken on this machine; no numpy/pandas needed).

Data (all stored, nothing is called):
  - Verdicts: tinker_pool/bff_results_max4096_majority/judgments.jsonl, condition "none" (no reference),
    8 Tinker judges, 1 sample, T = 0.7. Verdict = vote_share > 0.5 (same rule as solve_then_judge/analyze.py).
    Gold = the row's "gold" field (VERDICTS expert label under the majority rule).
  - Item set: the 459 unanimous-consensus BFF responses. Reason: the only stored file that maps a response id
    ("{cid}-t{turn}") to its BFF question uid is judge_decisions/results/decisions.csv, and it covers exactly these
    459 responses. On unanimous items the majority-rule gold equals the unanimous label. The 2-of-3 set (808) would
    need the VERDICTS dataset loaded, which this machine's environment cannot do right now.
  - Solve labels: tinker_pool/bff_results/grades.jsonl. Each judge's own answer to the question turn, graded with
    the expert reference by gpt-oss-120b and DeepSeek-V3.1. Rule copied from solve_then_judge/analyze.py
    (solved_labels): both graders must agree, else "uncertain"; for the two gpt-oss judges DeepSeek's grade alone.
  Matching: response id -> (uid, turn) via decisions.csv -> solve label of (judge, uid, turn).

Policies (same responses):
  - B1 best single judge: (a) highest accuracy in-sample; (b) chosen in each training fold of a 5-fold split
    grouped by BFF question uid, scored on the held-out fold.
  - B2 static majority of all 8 judges (4-4 ties -> verdict of the in-sample best judge).
  - B4 oracle certification: certified = judges whose own answer was graded correct. Majority of certified
    judges' verdicts; ties -> B2; empty certified set -> B2 (full jury).
    Uncertain solve labels count as not certified (main) or as certified (sensitivity).

  python3 experiments/certification_prelim/oracle_certification.py
Writes experiments/certification_prelim/results.md and results.json.
"""
import csv, json, random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
TP = EXP / "tinker_pool"
JUDGES = ["gpt-oss-120b", "gpt-oss-20b", "deepseek-v3.1", "qwen3.6-35b-a3b", "qwen3.5-9b", "qwen3.5-4b",
          "nemotron3-super-120b", "nemotron3-nano-30b"]


def kappa(y, v):
    n = len(y)
    py, pv = sum(y) / n, sum(v) / n
    pe = py * pv + (1 - py) * (1 - pv)
    po = sum(a == b for a, b in zip(y, v)) / n
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def boot_ci(diff, groups, n=2000, seed=0):
    by = defaultdict(list)
    for d, g in zip(diff, groups):
        by[g].append(d)
    keys = list(by)
    s = [sum(by[k]) for k in keys]
    c = [len(by[k]) for k in keys]
    rng = random.Random(seed)
    ms = []
    for _ in range(n):
        idx = [rng.randrange(len(keys)) for _ in keys]
        ms.append(sum(s[i] for i in idx) / sum(c[i] for i in idx))
    ms.sort()
    return [ms[int(0.025 * n)], ms[int(0.975 * n) - 1]]


def main():
    # response id -> (uid, turn)
    to_q = {}
    for r in csv.DictReader(open(EXP / "judge_decisions/results/decisions.csv")):
        to_q[r["item_id"]] = (r["uid"], int(r["turn"]))

    verdict, gold = defaultdict(dict), {}
    for line in open(TP / "bff_results_max4096_majority/judgments.jsonl"):
        r = json.loads(line)
        if r["condition"] != "none" or r["item_id"] not in to_q:
            continue
        verdict[r["item_id"]][r["judge"]] = int((r.get("vote_share") or 0) > 0.5)  # last row wins
        gold[r["item_id"]] = int(r["gold"])
    items = sorted(i for i in verdict if all(j in verdict[i] for j in JUDGES))

    # solve labels
    gr = defaultdict(dict)
    for line in open(TP / "bff_results/grades.jsonl"):
        r = json.loads(line)
        if r.get("correct") is not None:  # unparsed grades stay missing -> "uncertain"
            gr[(r["model"], r["item"], int(r["turn"]))][r["grader"]] = int(r["correct"])

    def solved(j, uid, turn):
        g = gr.get((j, uid, turn), {})
        if j.startswith("gpt-oss"):
            return g.get("deepseek-v3.1")
        a, b = g.get("gpt-oss-120b"), g.get("deepseek-v3.1")
        return a if (a is not None and a == b) else None

    y = [gold[i] for i in items]
    V = [[verdict[i][j] for j in JUDGES] for i in items]
    uid = [to_q[i][0] for i in items]
    S = [[solved(j, *to_q[i]) for j in JUDGES] for i in items]
    n, nj = len(items), len(JUDGES)
    n_unc = sum(s is None for row in S for s in row)

    acc = [sum(V[t][k] == y[t] for t in range(n)) / n for k in range(nj)]
    best = max(range(nj), key=lambda k: acc[k])
    best_name = JUDGES[best]
    maj = []
    for t in range(n):
        p = sum(V[t])
        maj.append(1 if 2 * p > nj else 0 if 2 * p < nj else V[t][best])

    def b4(cert_rule):
        pred, ks = [], []
        for t in range(n):
            c = [k for k in range(nj) if cert_rule(S[t][k])]
            ks.append(len(c))
            if not c:
                pred.append(maj[t]); continue
            p = sum(V[t][k] for k in c)
            pred.append(1 if 2 * p > len(c) else 0 if 2 * p < len(c) else maj[t])
        return pred, ks

    pred_main, k_main = b4(lambda s: s == 1)
    pred_sens, k_sens = b4(lambda s: s != 0)

    # best judge chosen in-fold
    uq = sorted(set(uid))
    rng = random.Random(0)
    perm = uq[:]
    rng.shuffle(perm)
    fold_of = {u: i % 5 for i, u in enumerate(perm)}
    f = [fold_of[u] for u in uid]
    b1_cv, picks = [None] * n, []
    for fk in range(5):
        tr = [t for t in range(n) if f[t] != fk]
        jb = max(range(nj), key=lambda k: sum(V[t][k] == y[t] for t in tr))
        picks.append(JUDGES[jb])
        for t in range(n):
            if f[t] == fk:
                b1_cv[t] = V[t][jb]

    def row(name, pred):
        return dict(policy=name, acc=sum(a == b for a, b in zip(pred, y)) / n, kappa=kappa(y, pred))

    b1 = [V[t][best] for t in range(n)]
    best_wrong = [b1[t] != y[t] for t in range(n)]
    nbw = sum(best_wrong)
    d_is = [(pred_main[t] == y[t]) - (b1[t] == y[t]) for t in range(n)]
    d_cv = [(pred_main[t] == y[t]) - (b1_cv[t] == y[t]) for t in range(n)]
    res = dict(n=n, n_questions=len(uq), best_in_sample=best_name, best_in_fold_picks=picks,
               solve_cells_uncertain=n_unc, solve_cells_total=n * nj,
               per_judge_acc=dict(zip(JUDGES, acc)),
               rows=[row(f"B1 best single, in-sample ({best_name})", b1),
                     row("B1 best single, chosen in-fold", b1_cv),
                     row("B2 majority of 8", maj),
                     row("B4 oracle certification (uncertain = not certified)", pred_main),
                     row("B4 sensitivity (uncertain = certified)", pred_sens)],
               b4_minus_b1_in_sample=sum(d_is) / n, b4_minus_b1_in_sample_ci=boot_ci(d_is, uid),
               b4_minus_b1_in_fold=sum(d_cv) / n, b4_minus_b1_in_fold_ci=boot_ci(d_cv, uid),
               n_best_errors=nbw,
               empty_overall=sum(k == 0 for k in k_main) / n,
               empty_on_best_errors=sum(k_main[t] == 0 for t in range(n) if best_wrong[t]) / nbw,
               empty_overall_sens=sum(k == 0 for k in k_sens) / n,
               empty_on_best_errors_sens=sum(k_sens[t] == 0 for t in range(n) if best_wrong[t]) / nbw,
               best_certified_on_own_errors=sum(S[t][best] == 1 for t in range(n) if best_wrong[t]) / nbw,
               k_dist={k: sum(x == k for x in k_main) for k in range(nj + 1)},
               k_dist_best_errors={k: sum(k_main[t] == k for t in range(n) if best_wrong[t]) for k in range(nj + 1)})
    strata = []
    for lo, hi, lab in [(0, 0, "0"), (1, 1, "1"), (2, 2, "2"), (3, nj, "3+")]:
        ts = [t for t in range(n) if lo <= k_main[t] <= hi]
        if ts:
            strata.append(dict(stratum=lab, n=len(ts), best_acc=sum(b1[t] == y[t] for t in ts) / len(ts),
                               b4_acc=sum(pred_main[t] == y[t] for t in ts) / len(ts),
                               maj_acc=sum(maj[t] == y[t] for t in ts) / len(ts)))
    res["strata"] = strata
    (HERE / "results.json").write_text(json.dumps(res, indent=2))

    pct = lambda x: f"{100 * x:.1f}"
    L = ["# Oracle certification on BFF-Bench (preliminary, zero new calls)", "",
         f"Script: `experiments/certification_prelim/oracle_certification.py`. {n} unanimous-consensus BFF responses "
         f"on {len(uq)} question uids, each with a no-reference verdict from all 8 Tinker judges (1 sample, T = 0.7; "
         "condition `none` in `tinker_pool/bff_results_max4096_majority/judgments.jsonl`). Solve labels: each "
         "judge's own answer (`tinker_pool/bff_results/answers.jsonl`) graded with the expert reference by "
         "gpt-oss-120b and DeepSeek-V3.1 (`grades.jsonl`); both must agree, DeepSeek alone for the gpt-oss judges "
         f"(the solve-then-judge rule). Uncertain solve cells: {n_unc} of {n * nj}.", "",
         "Matching: response id `{cid}-t{turn}` -> BFF question uid via `judge_decisions/results/decisions.csv` "
         "(the only stored map; it covers exactly the 459 unanimous responses) -> solve label of (judge, uid, turn).", "",
         "## Policies", "", "| Policy | Accuracy (%) | κ |", "|---|---|---|"]
    for r in res["rows"]:
        L.append(f"| {r['policy']} | {pct(r['acc'])} | {r['kappa']:.3f} |")
    ci1, ci2 = res["b4_minus_b1_in_sample_ci"], res["b4_minus_b1_in_fold_ci"]
    L += ["", f"B4 − B1 (in-sample best): {100 * res['b4_minus_b1_in_sample']:+.1f} points, 95% CI "
          f"[{100 * ci1[0]:+.1f}, {100 * ci1[1]:+.1f}] (bootstrap over question uids).",
          f"B4 − B1 (best chosen in-fold): {100 * res['b4_minus_b1_in_fold']:+.1f} points, 95% CI "
          f"[{100 * ci2[0]:+.1f}, {100 * ci2[1]:+.1f}]. In-fold picks: {', '.join(picks)}.", "",
          "## How often is nobody certified?", "",
          f"- Overall: {pct(res['empty_overall'])}% of responses have zero certified judges "
          f"({pct(res['empty_overall_sens'])}% if uncertain solve labels count as certified).",
          f"- On the {nbw} responses the best judge ({best_name}) gets wrong: {pct(res['empty_on_best_errors'])}% "
          f"have zero certified judges ({pct(res['empty_on_best_errors_sens'])}% under the sensitivity rule).",
          f"- The best judge is itself certified on {pct(res['best_certified_on_own_errors'])}% of its own errors.", "",
          "Certified judges per response: " + ", ".join(f"{k}: {v}" for k, v in res["k_dist"].items()) + ".", "",
          "Same, on the best judge's errors: " + ", ".join(f"{k}: {v}" for k, v in res["k_dist_best_errors"].items()) + ".",
          "", "## Accuracy by number of certified judges", "",
          "| Certified judges | n | Best judge (%) | Majority of 8 (%) | B4 (%) |", "|---|---|---|---|---|"]
    for s in strata:
        L.append(f"| {s['stratum']} | {s['n']} | {pct(s['best_acc'])} | {pct(s['maj_acc'])} | {pct(s['b4_acc'])} |")
    L += ["", "## Caveats", "",
          "- Unanimous items only (459), the easiest consensus set; the 2-of-3 set (808) is not covered here.",
          "- Solve labels are per question turn, not per response: a judge certified on a question turn is certified "
          "for every examinee response to it.",
          "- Solve labels are LLM-graded with the expert reference, not human-graded. K = 1 everywhere.",
          "- B4 uses gold-derived solve labels, so it is an upper bound, not a deployable method.",
          "- The in-sample B1 is optimistic (best judge picked on the test items), which makes B4 − B1 conservative.",
          "- Per-judge accuracy (%): " + ", ".join(f"{j} {pct(a)}" for j, a in res["per_judge_acc"].items()) + "."]
    (HERE / "results.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
