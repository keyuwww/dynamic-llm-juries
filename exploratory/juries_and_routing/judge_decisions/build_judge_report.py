#!/usr/bin/env python3
"""
Local HTML report: judge-human agreement on BFF-Bench, broken down by question category and difficulty.
The judge counterpart of bff_annotation/"LLM Jury Analytics — BFF-Bench" (which analyses the six answer
models); the best-agreement judge takes GPT-4o's place in the error and headroom sections.

Reads results/decisions.parquet (build_judge_decisions.py) and writes one self-contained file,
results/judge_report.html (no network, no external libraries). Toggle: no reference / expert reference.

  uv run --with scikit-learn python experiments/judge_decisions/build_judge_report.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"

# Routing pool = the 8 Tinker judges. Jev is a router itself (the "Jev for juries" certifier), and Jeff, Laya and CLM
# give near-constant verdicts that act as a difficulty prior rather than judging. None of the four is part of any
# model-strength analyses, including single-judge bars and domain/aspect heatmaps.
NOT_ROUTED = ["jev", "jeff", "laya", "clm", "clm-8b"]

LABEL = {"gpt-oss-120b": "gpt-oss-120b", "gpt-oss-20b": "gpt-oss-20b", "deepseek-v3.1": "DeepSeek-V3.1",
         "qwen3.6-35b-a3b": "Qwen3.6-35B-A3B", "qwen3.5-4b": "Qwen3.5-4B", "qwen3.5-9b": "Qwen3.5-9B",
         "nemotron3-super-120b": "Nemotron-3-Super-120B", "nemotron3-nano-30b": "Nemotron-3-Nano-30B",
         "jev": "Jev", "jeff": "Jeff", "laya": "Laya", "clm": "CLM-8B"}


# Total parameter count per judge (tinker_pool/common.py POOL; MoE models list total, not active, size)
SIZE = {"gpt-oss-120b": "117B", "gpt-oss-20b": "21B", "deepseek-v3.1": "671B", "qwen3.6-35b-a3b": "35B",
        "qwen3.5-4b": "4B", "qwen3.5-9b": "9B", "nemotron3-super-120b": "120B", "nemotron3-nano-30b": "30B"}


def cost_label(model, mean_cost):
    """Display name with model size and observed mean judge-call cost in the active report condition."""
    size = f"{SIZE[model]} · " if model in SIZE else ""
    return f"{LABEL.get(model, model)} ({size}≈${mean_cost:.4f}/q)"


def cost_labels(d):
    return {j: cost_label(j, g.cost.mean()) for j, g in d.groupby("judge")}


DOMAIN = {"accounting_reporting": "Accounting / reporting", "banking_insurance": "Banking / insurance",
          "corporate_finance": "Corporate finance", "investments_valuation": "Investments / valuation",
          "taxation": "Taxation"}
DIMS = [  # (column, title, level labels, question-18 rows excluded?)
    ("primary_domain", "Domain", DOMAIN, False),
    ("overall_difficulty_1_5", "Difficulty band (1–5)", {i: f"Band {i}" for i in range(1, 6)}, True),
    ("turn", "Turn", {1: "Turn 1", 2: "Turn 2"}, False),
    ("knowledge_0_3", "Specialist knowledge", None, True),
    ("numerical_execution_0_3", "Numerical execution", None, True),
    ("rule_application_0_3", "Rule application", None, True),
    ("information_integration_0_3", "Information integration", None, True),
    ("conversation_dependence_0_3", "Conversation dependence", None, True),
]
LEVEL03 = {0: "0 none", 1: "1 low", 2: "2 moderate", 3: "3 high"}


def kappa(y, v):
    y, v = np.asarray(y, float), np.asarray(v, float)
    pe = y.mean() * v.mean() + (1 - y.mean()) * (1 - v.mean())
    return float(((y == v).mean() - pe) / (1 - pe)) if pe < 1 else None


def payload(d, tinker):
    judges = d.groupby("judge").agree.mean().sort_values(ascending=False).index.tolist()
    meta = d.drop_duplicates("judge").set_index("judge")
    judge_labels = cost_labels(d)
    overall = {j: dict(label=judge_labels[j], source=meta.judge_source[j], tier=meta.tier[j],
                       k=int(d[d.judge == j].agree.sum()), n=int((d.judge == j).sum()),
                       cost=float(d[d.judge == j].cost.mean()),
                       kappa=kappa(d[d.judge == j].human, d[d.judge == j].verdict),
                       parse=float(d[d.judge == j].parsed.mean()),
                       says_correct=float(d[d.judge == j].verdict.mean())) for j in judges}
    best = judges[0]
    # per response: jury (majority of the 8 Tinker judges, ties -> INCORRECT) and oracle (any Tinker judge agrees)
    tk = d[d.judge.isin(tinker)]
    resp = tk.groupby("item_id").agg(jury=("verdict", "mean"), oracle=("agree", "max"), human=("human", "first"))
    resp["jury_agree"] = ((resp.jury > 0.5).astype(int) == resp.human).astype(int)
    wide = d.pivot_table(index="item_id", columns="judge", values="agree")
    info = d.drop_duplicates("item_id").set_index("item_id")
    info = info.join(resp[["jury_agree", "oracle"]]).join(wide)

    dims = []
    for col, title, labels, drop_q18 in DIMS:
        sub = info[info.comparable_to_question_annotation] if drop_q18 else info
        levels = []
        for lv, g in sub.groupby(col):
            lab = (labels or LEVEL03).get(lv, str(lv))
            levels.append(dict(level=lab, n=len(g), base=float(g.human.mean()),
                               cells={j: int(g[j].sum()) for j in judges}, jury=int(g.jury_agree.sum())))
        dims.append(dict(key=col, title=title, q18_dropped=drop_q18, levels=levels))

    # "undetermined": the best judge gave no parseable verdict, which the verdict rule scores as Incorrect
    info = info.join((~d[d.judge == best].set_index("item_id").parsed.astype(bool)).rename("best_undet"))
    err = info[info[best] == 0]
    errors = dict(n=len(err), fp=int((err.human == 0).sum()), fn=int((err.human == 1).sum()),
                  by_domain=[dict(domain=DOMAIN[k], n=int(v)) for k, v in err.primary_domain.value_counts().items()],
                  others=[dict(judge=j, label=judge_labels[j], right=int(err[j].sum()), n=len(err))
                          for j in judges if j != best and j not in NOT_ROUTED],
                  any_tinker=int(err.oracle.sum()), undet=int(err.best_undet.sum()),
                  # rescues: for each domain, how many of the best judge's misses each other judge gets right
                  grid=[dict(domain=DOMAIN[k], n=len(g), right={j: int(g[j].sum()) for j in judges if j != best and j not in NOT_ROUTED},
                             any=int(g.oracle.sum()))
                        for k, g in err.groupby("primary_domain")])

    def head(g, label, group):
        return dict(label=label, group=group, n=len(g), best=int(g[best].sum()), oracle=int(g.oracle.sum()),
                    jury=int(g.jury_agree.sum()), undet_right=int((g.best_undet & (g[best] == 1)).sum()),
                    undet_wrong=int((g.best_undet & (g[best] == 0)).sum()))
    headroom = [head(info, "Both turns", "Overall"), head(info[info.turn == 1], "Turn 1", "Overall"),
                head(info[info.turn == 2], "Turn 2", "Overall")]
    for k, lab in DOMAIN.items():
        headroom.append(head(info[info.primary_domain == k], lab, "By domain"))

    profile = dict(domain=[dict(level=DOMAIN[k], n=int(v)) for k, v in info.primary_domain.value_counts().items()],
                   band=[dict(level=f"Band {k}", n=int(v)) for k, v in info.overall_difficulty_1_5.value_counts().sort_index().items()],
                   n=len(info), base=float(info.human.mean()))
    return dict(judges=judges, overall=overall, best=best, dims=dims, errors=errors, headroom=headroom,
                profile=profile, tinker=tinker)


METHOD_GUIDE = [  # key matches a leaderboard row's `cv` key; "judge" / "majority" cover the fixed rules
    ("judge", "Single judge", "One judge grades every response.",
     "Nothing is learned. Each blue bar is one judge's verdict on all responses, scored against the unanimous human label.",
     "The verdict rule is fixed: a Tinker judge's majority vote (unparseable counts as incorrect)."),
    ("majority", "Majority vote of 8 Tinker judges", "Every Tinker judge votes once; the majority wins.",
     "Nothing is learned. Ties (4–4) count as incorrect.",
     "Equal votes let six weaker judges outvote the two strong ones, which is why it trails gpt-oss-120b without a reference."),
    ("dom1", "Best judge per domain (cross-validated)", "A separate best judge for each of the five domains.",
     "Per fold and domain, the judge with the highest training agreement in that domain grades that domain's held-out responses.",
     "Small domains (taxation: 30 responses) make the pick unstable from fold to fold."),
    ("all", "Best combination of judges (cross-validated)", "Search every odd-sized subset of judges graded by majority vote.",
     "Per fold, the subset with the highest training agreement is chosen; ties go to fewer judges, then stronger members.",
     "Thousands of candidates on a few hundred responses: the search can fit noise in the training folds."),
    ("domall", "Best combination per domain (cross-validated)", "The subset search, run separately in each domain.",
     "Per fold and domain, the best-agreeing subset on that domain's training responses is used for its held-out responses.",
     "Most prone to overfitting: the largest search on the smallest samples."),
    ("w_global", "Weighted vote, one weight per judge", "Every judge votes; better judges count more.",
     "Weight = log(a / (1 − a)), with a = the judge's training accuracy (the optimal weight for independent voters). A judge below 50% gets a negative weight, so its vote is flipped.",
     "Assumes judges err independently; correlated judges (three Qwen, two gpt-oss) are over-counted."),
    ("w_domain", "Weighted vote, weights per domain", "Like the weighted vote, but each judge has one weight per domain.",
     "a = the judge's training accuracy in the response's domain, shrunk towards its overall accuracy: a = (k + 20·a_all) / (n + 20).",
     "Shrinkage keeps small domains from producing extreme weights; with 30–163 responses per domain the weights barely move."),
    ("ds_domain", "Domain error profile (Dawid–Skene)", "Per domain, how often each judge spots correct answers and how often it spots wrong ones.",
     "For each judge and domain: sensitivity P(says Correct | Correct) and specificity P(says Incorrect | Incorrect), plus the domain's share of correct answers, all shrunk towards overall rates. The verdict is Correct when the summed log-likelihood ratios plus the prior log-odds are above 0.",
     "Captures judges that are lenient or strict, not just accurate; the domain base rate acts as a prior."),
    ("stack", "Stacked logistic regression", "A logistic model on all judges' verdicts plus domain indicators.",
     "Fitted on the training responses; it learns one coefficient per judge and per domain.",
     "A generic learned combiner, included as a reference point for the hand-built weighting rules."),
    ("A_vote", "Aspect-score weighted vote", "Weights depend on the question's demand mix (your option: aspect score × competence).",
     "Competence c_ja = Σ s_qa · agree_jq / Σ s_qa over training questions (questions that demand more of aspect a count more). For a test question, S_jq = Σ_a s_qa · c_ja / Σ_a s_qa, and every judge votes with weight log(S_jq / (1 − S_jq)).",
     "A judge's competence barely differs across aspects, so this collapses to the one-weight-per-judge vote. Question 18 falls back to that vote."),
    ("B_select", "Aspect-score judge selection", "Only the judge with the highest S_jq for this question decides.",
     "Same S_jq as the aspect-score vote, but the single top judge's verdict is used.",
     "Picks gpt-oss-120b on almost every question without a reference, so it matches the best single judge."),
]

# Short x-axis labels for the comparison chart, and judge calls each method needs per question
CHART_LABEL = {"majority": "Majority of 8", "one": "Best single judge (CV)", "dom1": "Best judge / domain (CV)",
               "all": "Best combination (CV)", "domall": "Best combination / domain (CV)",
               "w_global": "Weighted vote", "w_domain": "Weighted vote / domain", "ds_domain": "Dawid–Skene / domain",
               "stack": "Stacked logistic", "A_vote": "Aspect-score vote", "B_select": "Aspect-score selection",
               "oracle": "Oracle"}
CALLS = {"majority": "8", "one": "1", "dom1": "1", "all": "subset", "domall": "subset",
         "w_global": "8", "w_domain": "8", "ds_domain": "8", "stack": "8", "A_vote": "8",
         "B_select": "1 (chosen from the question's demand scores)"}

# Section 2: how questions are characterised (from bff_annotation/methods/RUBRIC.md)
DOMAIN_DEF = {"Accounting / reporting": "recognition, measurement, statement presentation, accounting standards",
              "Banking / insurance": "loans and mortgages, securitisation, retirement and insurance products",
              "Corporate finance": "capital budgeting, funding, cost of capital, working capital",
              "Investments / valuation": "securities, portfolio risk and return, valuation, derivatives",
              "Taxation": "current and deferred tax, personal deductions and credits"}
ASPECT_DEF = [("knowledge_0_3", "Specialist knowledge", "none beyond the facts given", "niche rules and exceptions"),
              ("numerical_execution_0_3", "Numerical execution", "no arithmetic", "root-solving, multi-period schedules"),
              ("rule_application_0_3", "Rule application", "recall only", "exceptions and interacting rules"),
              ("information_integration_0_3", "Information integration", "self-contained", "long scenarios, many quantities"),
              ("conversation_dependence_0_3", "Conversation dependence", "self-contained turn", "needs earlier numerical results")]

ASPECT_DETAIL = """
<h4>The idea in plain words</h4>
<ol>
<li>Every question has an AI-graded <b>demand profile</b>: five 0–3 scores (how much specialist knowledge, arithmetic, rule application, information juggling and earlier-turn context it needs).</li>
<li>On the training conversations, measure <b>how well each judge does on questions with each kind of profile</b> — its “skill profile”.</li>
<li>For a new question, read off each judge's <b>expected agreement on this particular profile</b>, then either let every judge vote with that much weight (<i>vote</i>) or let only the judge with the highest expectation decide (<i>selection</i>).</li>
</ol>
<table class="mt" style="max-width:900px">
<thead><tr><th>Method</th><th>Skill profile</th><th>How it is used</th><th>Judges called</th></tr></thead>
<tbody>
<tr><td class="n">Aspect-score weighted vote</td><td class="d">one competence number per aspect</td><td class="d">all 8 Tinker judges vote, weighted</td><td>8</td></tr>
<tr><td class="n">Aspect-score judge selection</td><td class="d">same as above</td><td class="d">only the top judge decides</td><td>1</td></tr>
</tbody></table>

<h4>Shared setup</h4>
<ul>
<li>Each question q has five demand scores <i>s<sub>qa</sub></i> ∈ {0,1,2,3}: knowledge, numerical execution, rule application, information integration, conversation dependence.</li>
<li>Everything below is learned on the <b>training conversations of a fold</b> only and applied to its held-out conversations (20× 5-fold, grouped by conversation). Question 18 is excluded: its scores do not describe the conversation that was judged.</li>
<li><i>agree<sub>jq</sub></i> = 1 if judge j's verdict on q matches the human label, else 0. <i>a<sub>j</sub></i> = judge j's overall training accuracy.</li>
<li>Weights use log-odds: <code>logit(p) = log(p / (1 − p))</code>. 50% → 0 (coin flip), 85% → 1.7, 95% → 2.9; below 50% the weight is negative, so the vote is flipped.</li>
<li>Weighted vote: each judge adds +w for “Correct”, −w for “Incorrect”; the verdict is Correct when the total is above 0.</li>
</ul>

<h4>The calculation — aspect score × competence</h4>
<ol>
<li><b>Competence per aspect</b> (training):
<pre>c_ja = Σ_q s_qa · agree_jq  /  Σ_q s_qa</pre>
The judge's agreement rate where each question counts in proportion to how much it demands of aspect a (a question scored 3 counts three times a question scored 1; scored 0 does not count).</li>
<li><b>Expected agreement on a new question</b>:
<pre>S_jq = Σ_a s_qa · c_ja  /  Σ_a s_qa</pre>
The judge's competences mixed by this question's demand profile. A question scored 0 on every aspect falls back to <i>a<sub>j</sub></i>.</li>
<li><b>Aspect-score weighted vote</b>: every judge votes with weight <code>logit(S_jq)</code>, so weights change from question to question.<br>
<b>Aspect-score judge selection</b>: only the judge with the highest <i>S<sub>jq</sub></i> decides — one judge call, chosen from the scores before any judge runs.</li>
</ol>
<p class="ex-note">Illustrative example (made-up numbers): a question scored numerical 3, rules 1, everything else 0. Judge X has c<sub>numerical</sub> = 0.80, c<sub>rules</sub> = 0.90 → S = (3·0.80 + 1·0.90) / 4 = 0.825, weight logit(0.825) = 1.55. Judge Y has 0.70 and 0.95 → S = 0.7625, weight 1.17. X counts more on this question.</p>
<p class="ex-note">Limitation: a judge's competence hardly differs between aspects (most questions involve several), so the vote behaves like a plain accuracy-weighted vote and the selection picks the same strong judge almost every time.</p>

<p class="ex-note">Both methods use the 8 Tinker judges.</p>

<h4>Worked example with real numbers</h4>
<div id="aspect-example"></div>
"""

SCORING_DETAIL = """
<ul>
<li><b>Data</b>: the 459 BFF responses whose three human annotators agree; target = the human label (Correct / Incorrect). Each judge's verdict on each response is already stored, so methods only decide how to <i>use</i> verdicts — no new model calls.</li>
<li><b>Cross-validation</b>: the 80 conversations are split into 5 folds (both turns of a conversation stay together). A method is fitted on 4 folds (“training”) and scored on the 5th (“held-out”); repeated for every fold and for 20 random splits (100 fits). Nothing a method learns ever sees the responses it is scored on.</li>
<li><b>Accuracy</b> = share of held-out responses where the method's verdict matches the human label, averaged over the 20 splits. <b>κ</b> = the same agreement corrected for chance.</li>
<li><b>Δ vs best single judge</b>: compared with the one Tinker judge that agrees most with humans on all responses (gpt-oss-120b without a reference, Nemotron-3-Super-120B with it), on exactly the same held-out responses. That judge is picked with hindsight, so the comparison slightly favours the baseline. The <b>95% interval</b> resamples whole conversations 2,000 times; if it lies entirely above 0 the gain is unlikely to be luck.</li>
<li><b>Judge calls</b> = how many judges must be run on a new question for the method to decide (cost).</li>
</ul>
"""

SCORING_DETAIL_PAIR = """
<ul>
<li><b>Data</b>: 442 pairs of answers to the same BFF question turn (kensho/VERDICTSPairwise), each with the human's pick. Every pair was shown to every judge <b>twice, once in each order</b> (884 presentations), so a judge that always prefers the first (or second) answer cannot score above chance.</li>
<li><b>What a verdict means here</b>: 1 = “the first-shown answer is better”, 0 = “the second is better”; the human label is 1 when the human preferred the first-shown answer (exactly 50% by construction). Every method below is the single-answer method unchanged, with “Correct” read as “the first-shown answer is better”. A judge with no parseable verdict counts as preferring the second answer.</li>
<li><b>Cross-validation</b>: the 60 conversations are split into 5 folds; all pairs and both presentation orders of a conversation stay in the same fold. Fitted on 4 folds, scored on the 5th; 20 random splits (100 fits).</li>
<li><b>Accuracy</b> = share of held-out presentations where the method picks the answer the human preferred (50% = chance). <b>κ</b> = the same agreement corrected for chance.</li>
<li><b>Δ vs best single judge</b> and the <b>95% interval</b>: as in the single-answer report (paired on the same folds; conversations resampled 2,000 times). <b>Judge calls</b> are per presentation.</li>
</ul>
"""

PICK_DETAIL = """
<ol>
<li><b>Training agreement</b>: for every judge j, compute its agreement with the human label on the training responses: <code>a_j = (training responses where j matches the human) / (training responses)</code>.</li>
<li><b>Best judge per domain</b>: repeat step 1 separately inside each of the five domains (<code>a_j(domain)</code> on that domain's training responses only) and grade each held-out response with the winner of its domain. Ties go to the judge with the higher overall training agreement.</li>
<li>The pick is re-made in every fold, so it can change from fold to fold.</li>
</ol>
<p class="ex-note">Why per-domain can lose: a domain contributes only 24–130 training responses, so a judge can lead there by luck; when the lead does not hold on held-out conversations, that domain gets a worse judge than the overall best. Per-domain is only guaranteed to be at least as good <i>on the data used to choose it</i>.</p>
"""

PANEL_DETAIL = """
<ol>
<li><b>Candidate panels</b>: every subset of the 8 Tinker judges with an odd number of members — 1, 3, 5 or 7 judges — 128 candidates. Odd sizes mean the majority vote can never tie. Size 1 is a single judge, so “best single judge” is one of the candidates.</li>
<li><b>Panel verdict</b>: one vote per member, Correct if more than half the members say Correct. All members count equally.</li>
<li><b>Choose a panel</b> (training data only): the panel whose majority verdict matches the human label most often on the training responses. Ties → the panel with fewer judges; then the one whose members have the higher summed training accuracy.</li>
<li><b>Best panel overall</b>: one panel for every held-out response. <b>Best panel per domain</b>: step 3 run separately on each domain's training responses, so each domain can get a different panel (and a different size).</li>
<li><b>Not fixed</b>: the panel — members and size — is re-chosen in each of the 100 folds. The panel size is decided by the data, not set in advance.</li>
</ol>
<div id="panel-picks"></div>
<p class="ex-note">Why it can overfit: 128 candidates are compared on a few hundred training responses (24–130 per domain), so some panel will look best by chance. That is why the per-domain version, the biggest search on the smallest samples, does worst.</p>
"""

WEIGHT_DETAIL = """
<p>All three let every judge vote, but give reliable judges more say. A judge's vote is +1 for Correct and −1 for Incorrect, times its weight; the verdict is Correct when the weighted sum is above 0.</p>
<ol>
<li><b>Weighted vote, one weight per judge</b>: <code>w_j = logit(a_j) = log(a_j / (1 − a_j))</code>, with <i>a<sub>j</sub></i> = the judge's overall training accuracy. This is the optimal weight if judges make independent errors (Nitzan–Paroush). 50% → 0, 75% → 1.1, 85% → 1.7, 95% → 2.9; a judge below 50% gets a negative weight, i.e. its vote is flipped.</li>
<li><b>Weighted vote, weights per domain</b>: the same, but <i>a<sub>j</sub></i> is the judge's accuracy in the response's domain, shrunk towards its overall accuracy with 20 pseudo-responses so small domains cannot produce extreme weights:
<pre>a_j(domain) = (training responses in the domain where j matches + 20 · a_j)  /  (training responses in the domain + 20)</pre></li>
<li><b>Domain error profile (Dawid–Skene)</b>: separates the two ways a judge can be wrong. Per judge and domain (shrunk the same way):
<pre>sensitivity  = P(judge says Correct   | human says Correct)
specificity  = P(judge says Incorrect | human says Incorrect)
base rate    = share of training answers in the domain that humans marked Correct</pre>
For a held-out response, each judge's verdict adds evidence:
<pre>says Correct   → + log( sensitivity / (1 − specificity) )
says Incorrect → + log( (1 − sensitivity) / specificity )
verdict = Correct  if  logit(base rate) + Σ_j evidence_j  > 0</pre>
This rewards a lenient judge's “Incorrect” (rare, so informative) more than its “Correct”, and the domain's base rate acts as a prior.</li>
</ol>
<p class="ex-note">Illustrative example (made-up numbers): judges at 85%, 75%, 75% accuracy have weights 1.7, 1.1, 1.1. If the first says Correct and the other two say Incorrect, the sum is 1.7 − 1.1 − 1.1 = −0.5 → Incorrect: two decent judges outvote one strong one. Correlated judges (three Qwen, two gpt-oss) can outvote this way even when they share the same mistake.</p>
"""

STACK_DETAIL = """
<ol>
<li><b>Features</b> for each response: the 8 Tinker judges' verdicts (1 = Correct, 0 = Incorrect) and 5 domain indicators (1 for the response's domain, else 0).</li>
<li><b>Model</b>: logistic regression, <code>P(human says Correct) = 1 / (1 + exp(−(b + Σ_j β_j · verdict_j + Σ_d γ_d · domain_d)))</code>, fitted on the training responses with standard L2 regularisation (C = 1).</li>
<li><b>Verdict</b>: Correct when the predicted probability is above 0.5.</li>
<li>It learns one coefficient per judge (how much its “Correct” should move the decision; can be negative) and one per domain (a base-rate shift), re-fitted in every fold.</li>
</ol>
<p class="ex-note">A generic learned combiner, included as a reference point: if hand-built weighting cannot beat it, the extra structure is not buying anything.</p>
"""

MAJ_DETAIL = """
<ol>
<li>Each of the 8 Tinker judges gives one vote (Correct or Incorrect).</li>
<li>Correct if 5 or more of the 8 say Correct; a 4–4 tie counts as Incorrect.</li>
<li>Nothing is learned, so its verdicts are the same in every fold. It is still scored on the same 20× 5-fold held-out conversations as the other methods, so its Δ and interval are paired with the cross-validated best single judge.</li>
</ol>
<p class="ex-note">Equal votes let the six weaker judges outvote the two strong ones (gpt-oss-120b and DeepSeek-V3.1), which is why it trails the best single judge without a reference.</p>
"""

# Section 3: one collapsible panel per strategy (members are METHOD_GUIDE keys)
STRATEGIES = [
    ("Weight or pick judges by the question's aspect scores", ["A_vote", "B_select"],
     "Uses the AI-graded demand scores. From the training conversations, each judge gets one competence number per aspect: its agreement with humans, with each question weighted by how much it demands of that aspect. For a new question, its five scores blend those competences into an expected agreement, which either weights that judge's vote (“vote”) or picks the single judge that decides (“selection”).",
     "Uses the 8 Tinker judges.",
     ASPECT_DETAIL),
    ("Pick the judge that agrees most in each domain", ["dom1"],
     "Measure each judge's agreement with humans on the training conversations of each domain, and let that domain's best judge grade its held-out responses. Only one judge is called per question.",
     "Small domains make the per-domain pick unstable.", PICK_DETAIL),
    ("Pick the best panel of judges, overall or per domain", ["all", "domall"],
     "A panel is a group of judges that decides by simple majority. Every odd-sized group of the 8 Tinker judges (1–7 members, 128 candidates) is tried on the training conversations, and the group that matches humans most often is used on the held-out ones — one panel for everything, or a separate panel per domain. Members and size are re-chosen in every fold.",
     "Thousands of candidates on a few hundred responses: the per-domain search overfits.", PANEL_DETAIL),
    ("Weight every judge by its past accuracy", ["w_global", "w_domain", "ds_domain"],
     "All 8 Tinker judges vote, but each vote counts by how reliable the judge was on the training conversations: by its overall accuracy, by its accuracy in the question's domain, or (Dawid–Skene) by how well it spots correct answers and how well it spots wrong ones in that domain.",
     "Assumes judges err independently; the three Qwen and two gpt-oss judges are correlated.", WEIGHT_DETAIL),
    ("Learn a combiner from the verdicts", ["stack"],
     "A logistic regression takes the 8 Tinker judges' verdicts plus the question's domain and learns, from the training conversations, how much each judge's verdict should move the final decision; it then predicts Correct or Incorrect for held-out responses.",
     "Generic reference point for the hand-built rules.", STACK_DETAIL),
    ("Majority vote", ["majority"], "The 8 Tinker judges vote once each and the majority wins (a 4–4 tie counts as Incorrect). Nothing is learned, so its verdicts are the same in every fold; it is scored on the same 20× 5-fold held-out conversations as the other methods, so its Δ and interval are paired with the cross-validated best single judge.",
     "Six weaker judges can outvote the two strong ones.", MAJ_DETAIL),
]

TAX_EXAMPLE = "3a430001-t1"  # turn-1 deferred-tax question; humans: Correct; best judge says Incorrect; judges split 5-7
TABLES = HERE.parent / "bff_annotation/final/tables"


def excerpt(text, n):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: text.rfind(" ", 0, n)] + " …"


def examples(q):
    """One turn-1, high-confidence question per domain (the taxation card is the worked example's question)."""
    out = []
    for dom, label in DOMAIN.items():
        g = q[(q.primary_domain == dom) & (q.turn == 1) & (q.annotation_confidence == "high")].copy()
        if dom == "taxation":
            g = q[q.question_key == "1e4e1cae:1"]
        else:
            g["len"] = g.question.str.len()
            g = g[g.len > 120].sort_values("len")
        r = g.iloc[0]
        out.append(dict(domain=label, key=r.question_key, subtopic=r.subtopic.replace("_", " "),
                        tasks=[t.replace("_", " ") for t in r.task_tags], band=int(r.overall_difficulty_1_5),
                        scores={k: int(r[c]) for k, c in [("Knowledge", "knowledge_0_3"),
                                ("Numerical", "numerical_execution_0_3"), ("Rules", "rule_application_0_3"),
                                ("Integration", "information_integration_0_3"),
                                ("Conversation", "conversation_dependence_0_3")]},
                        question=excerpt(r.question, 420), note=excerpt(r.demand_note, 220)))
    return out


AGREE_CATS = ["All 3 agree", "2–1 majority", "Majority Not sure", "No majority"]


def human_agreement(resp):
    """All 960 BFF responses by how much the three annotators agree (the judges were scored on 'All 3 agree' only)."""
    c, i, n = resp.human_votes_correct, resp.human_votes_incorrect, resp.human_votes_not_sure
    cat = pd.Series("No majority", index=resp.index)
    cat[(c >= 2) | (i >= 2)] = "2–1 majority"
    cat[n >= 2] = "Majority Not sure"
    cat[(c == 3) | (i == 3)] = "All 3 agree"
    r = resp.assign(cat=cat)

    def row(g, label, group):
        k = g.cat.value_counts()
        return dict(label=label, group=group, n=len(g), counts={x: int(k.get(x, 0)) for x in AGREE_CATS})
    rows = [row(r, "Both turns", "Overall"), row(r[r.turn == 1], "Turn 1", "Overall"), row(r[r.turn == 2], "Turn 2", "Overall")]
    rows += [row(r[r.primary_domain == k], lab, "By domain") for k, lab in DOMAIN.items()]
    return dict(cats=AGREE_CATS, rows=rows)


def tax_example(dec, q, resp):
    d = dec[dec.item_id == TAX_EXAMPLE]
    r = resp[(resp.cid + "-t" + resp.turn.astype(str)) == TAX_EXAMPLE].iloc[0]
    qq = q[q.question_key == r.question_key].iloc[0]
    labels = {c: cost_labels(dec[dec.condition == c]) for c in dec.condition.unique()}
    verdicts = {c: [dict(judge=labels[c][j], verdict=int(v), agree=int(a), parsed=bool(p))
                    for j, v, a, p in g.sort_values("judge")[["judge", "verdict", "agree", "parsed"]].itertuples(index=False)]
                for c, g in d.groupby("condition")}
    return dict(examinee=LABEL.get(r.model, r.model), question=excerpt(qq.question, 600), reference=excerpt(qq.expert_reference, 520),
                response=excerpt(r.response, 700), human="Correct" if d.human.iat[0] == 1 else "Incorrect",
                votes=f"{int(r.human_votes_correct)} Correct · {int(r.human_votes_incorrect)} Incorrect · "
                      f"{int(r.human_votes_not_sure)} Not sure", subtopic=qq.subtopic.replace("_", " "),
                band=int(qq.overall_difficulty_1_5), verdicts=verdicts)


import sys
sys.path.insert(0, str(HERE.parent / "judge_weighting"))
from run_weighted_jury import Fold, stacked  # noqa: E402
from run_aspect_weighting import ASPECTS, fit_predict, logit, vote  # noqa: E402

# Weighted-vote methods added to the cross-validated comparison: (key, name, pool, how to predict)
WEIGHTING = [
    ("w_global", "Weighted vote, one weight per judge", "all"),
    ("w_domain", "Weighted vote, weights per domain", "all"),
    ("ds_domain", "Domain error profile (Dawid–Skene)", "all"),
    ("stack", "Stacked logistic regression", "all"),
    ("A_vote", "Aspect-score weighted vote", "all"),
    ("B_select", "Aspect-score judge selection", "all"),
]


def weighting_predictions(V, y, S, ok, dom, tr, te, m=20):
    """Predictions of the WEIGHTING methods for one fold. Aspect methods train and predict on responses whose
    demand scores describe the judged conversation (ok); question 18's responses (not ok) fall back to the
    one-weight-per-judge vote."""
    F = Fold(V, y, dom, tr)
    out = dict(w_global=F.weighted(te), w_domain=F.weighted(te, m), ds_domain=F.profile(te, m),
               stack=stacked(V, dom, y, tr, te))
    tra, tea = tr[ok[tr]], te[ok[te]]
    asp, _, _ = fit_predict(V, y, S, tra, tea, m)
    pos = {r: i for i, r in enumerate(tea)}
    for key, src in [("A_vote", "A_aspect_vote"), ("B_select", "B_aspect_select")]:
        out[key] = np.array([asp[src][pos[r]] if r in pos else out["w_global"][i] for i, r in enumerate(te)])
    return out


def hypothesis_tests(A, y, rows_of, boots, jv, res, METHODS, wres, ref="gpt-oss-120b", n_perm=10000):
    """Every combined method against one fixed judge (gpt-oss-120b), paired on the same responses.

    d_i = method hit on response i (cross-validated methods: share of the 20 repeats it was right) minus the
    reference judge's hit (0/1). H0: no difference in agreement with humans.
      - primary: two-sided sign-flip permutation test on conversation sums of d (both turns of a conversation move
        together, so the dependence between them is respected); n_perm random sign patterns
      - secondary: McNemar exact test on wins / losses (responses where exactly one of the two matches the human);
        ignores the clustering, shown because it is the textbook paired test
      - Holm correction of the primary p-values across all methods in this condition
    Also the 95% conversation-bootstrap interval of the accuracy difference."""
    from scipy.stats import binomtest
    g = A[ref].values.astype(float)
    cand = [("majority", "Majority vote of 8 Tinker judges", "fixed", (jv == y).astype(float))]
    cand += [(m, f"{name} (cross-validated)", "select", res[m]["hit"]) for m, name, *_ in METHODS]
    cand += [(k, name, "weight", wres[k]["hit"]) for k, name, _ in WEIGHTING]
    signs = np.random.default_rng(1).choice([-1.0, 1.0], size=(n_perm, len(rows_of)))
    out = []
    for key, name, fam, h in cand:
        dv = h - g
        D = np.array([dv[r].sum() for r in rows_of])
        T = D.sum()
        p_perm = (np.sum(np.abs(signs @ D) >= abs(T) - 1e-9) + 1) / (n_perm + 1) if abs(T) > 1e-9 else 1.0
        wins, losses = float(np.clip(dv, 0, None).sum()), float(np.clip(-dv, 0, None).sum())
        w, l = int(round(wins)), int(round(losses))
        p_mc = binomtest(w, w + l, 0.5).pvalue if w + l else 1.0
        boot = [dv[np.concatenate([rows_of[i] for i in bi])].mean() for bi in boots]
        out.append(dict(key=key, name=name, family=fam, acc=float(h.mean()), diff=float(dv.mean()),
                        ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                        wins=wins, losses=losses, p_perm=float(p_perm), p_mcnemar=float(p_mc)))
    order = np.argsort([r["p_perm"] for r in out])          # Holm step-down
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(out) - rank) * out[i]["p_perm"]))
        out[i]["p_holm"] = running
    for r in out:
        r["verdict"] = ("better" if r["diff"] > 0 else "worse") if r["p_holm"] < 0.05 else "n.s."
    return dict(ref=LABEL.get(ref, ref), ref_acc=float(g.mean()), n=len(y), n_conv=len(rows_of), n_perm=n_perm,
                rows=sorted(out, key=lambda r: -r["diff"]))


def aspect_example(d, item=None, m=20):
    """The aspect methods (A vote, B selection, C vote, C selection) on one held-out question, with every
    intermediate number, using the same formulas as judge_weighting/run_aspect_weighting.py. Training = every
    other conversation (question 18 excluded); the result is checked against fit_predict."""
    item = item or TAX_EXAMPLE
    d = d[~d.judge.isin(NOT_ROUTED)]                                             # same routing pool as the methods
    labels = cost_labels(d)
    V = d.pivot_table(index="item_id", columns="judge", values="verdict")
    judges = list(V.columns)
    info = d.drop_duplicates("item_id").set_index("item_id").loc[V.index]
    y = info.human.values.astype(int)
    Vm = V.values.astype(int)
    S = info[ASPECTS].values.astype(float)
    ok = info.comparable_to_question_annotation.values.astype(bool)
    i = list(V.index).index(item)
    tr = np.where(ok & (info.uid.values != info.uid.values[i]))[0]
    A = (Vm == y[:, None]).astype(float)
    a_all = A[tr].mean(0)
    s = S[i]
    c = (S[tr].T @ A[tr]) / np.maximum(S[tr].sum(0)[:, None], 1e-3)          # competence per aspect x judge
    Sjq = (s @ c) / s.sum() if s.sum() > 0 else a_all
    sign = 2 * Vm[i] - 1
    wa = logit(Sjq)
    out, _, _ = fit_predict(Vm, y, S, tr, np.array([i]), m)                  # cross-check with the experiment code
    res = dict(A_vote=int((wa * sign).sum() > 0), B_select=int(Vm[i, Sjq.argmax()]))
    for k_, src in [("A_vote", "A_aspect_vote"), ("B_select", "B_aspect_select")]:
        assert res[k_] == int(out[src][0]), f"worked example disagrees with fit_predict on {k_}"
    rows = sorted([dict(judge=labels[j], verdict=int(Vm[i, n]), a=float(a_all[n]), S=float(Sjq[n]), wA=float(wa[n])) for n, j in enumerate(judges)], key=lambda r: -r["S"])
    return dict(item=item, human=int(y[i]), scores=[int(v) for v in s], n_train=int(len(tr)), rows=rows,
                sumA=float((wa * sign).sum()), pickB=labels[judges[int(Sjq.argmax())]], res=res)


def leaderboard(d, repeats=20, folds=5):
    """Accuracy and κ for every judge and the 8-judge majority vote (fixed rules, nothing fitted), plus four
    cross-validated selectors (best single judge / judge per domain / judge combination / combination per domain),
    each picked on training conversations only (grouped K-fold, repeated) and scored on held-out conversations.
    A combination is an odd-sized subset of judges graded by its majority vote."""
    labels = cost_labels(d)
    A = d.pivot_table(index="item_id", columns="judge", values="agree")
    V = d.pivot_table(index="item_id", columns="judge", values="verdict")
    info = d.drop_duplicates("item_id").set_index("item_id").loc[A.index]
    y, dom, conv = info.human.values, info.primary_domain.values, info.uid.values
    judges = list(A.columns)
    rows = [dict(name=labels[j], kind="judge", key=j, acc=float(A[j].mean()), kappa=kappa(y, V[j])) for j in judges]
    tk = [j for j in judges if d[d.judge == j].judge_source.iat[0] == "tinker"]
    jv = (V[tk].mean(axis=1) > 0.5).astype(int).values
    rows.append(dict(name="Majority vote of 8 Tinker judges", kind="combo", acc=float((jv == y).mean()), kappa=kappa(y, jv)))
    ov = np.where(A[tk].max(axis=1).values == 1, y, 1 - y)  # oracle: the human label whenever any Tinker judge has it
    rows.append(dict(name="Oracle (any of 8 Tinker judges)", kind="oracle", group="oracle", acc=float((ov == y).mean()),
                     kappa=kappa(y, ov)))

    # ---- routing pool: every method below uses the 8 Tinker judges (Jev, Jeff, Laya, CLM excluded)
    d = d[~d.judge.isin(NOT_ROUTED)]
    A = d.pivot_table(index="item_id", columns="judge", values="agree").loc[info.index]
    V = d.pivot_table(index="item_id", columns="judge", values="verdict").loc[info.index]
    judges = list(A.columns)

    # Candidate rules: every odd-sized subset of judges, graded by its majority vote (odd sizes cannot tie;
    # size 1 = a single judge). P[:, s] = subset s's verdict on every response.
    from itertools import combinations
    Vm = V[judges].values.astype(int)
    subsets = [c for r in range(1, len(judges) + 1, 2) for c in combinations(range(len(judges)), r)]
    S = np.zeros((len(subsets), len(judges)), int)
    for i, c in enumerate(subsets):
        S[i, list(c)] = 1
    size = S.sum(1)
    P = ((Vm @ S.T) * 2 > size).astype(int)          # responses x subsets
    H = (P == y[:, None]).astype(float)               # 1 = subset's vote matches the human
    singles = np.where(size == 1)[0]

    def best_subset(rows_, allowed, member_acc):
        """Highest training agreement; ties -> fewer judges, then stronger members (training accuracy)."""
        acc = H[rows_][:, allowed].mean(0)
        strength = S[allowed] @ member_acc
        order = np.lexsort((-strength, size[allowed], -acc))
        return allowed[order[0]]

    # Baseline for every Δ: the single routing judge with the highest agreement on all responses (picked with
    # hindsight, so it is a slightly flattering baseline and the comparisons are conservative).
    base_j = A.mean().idxmax()
    base_hit = A[base_j].values.astype(float)
    g_acc = float(base_hit.mean())

    every = np.arange(len(subsets))
    METHODS = [("one", "Best single judge", singles, False), ("dom1", "Best judge per domain", singles, True),
               ("all", "Best combination of judges", every, False), ("domall", "Best combination per domain", every, True)]
    allidx, convs, doms = np.arange(len(A)), np.unique(conv), np.unique(dom)
    res = {m: dict(acc=[], kap=[], hit=np.zeros(len(A))) for m, *_ in METHODS}
    picks = {m: {g: {} for g in doms} for m, *_ in METHODS}
    for rep_ in range(repeats):
        rng = np.random.default_rng(rep_)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % folds))
        f = np.array([fold[c] for c in conv])
        pred = {m: np.zeros(len(A), int) for m, *_ in METHODS}
        for k in range(folds):
            tr, te = allidx[f != k], allidx[f == k]
            member_acc = (Vm[tr] == y[tr, None]).mean(0)
            for m, _, allowed, per_domain in METHODS:
                glob = best_subset(tr, allowed, member_acc)
                for g in doms:
                    trg, teg = tr[dom[tr] == g], te[dom[te] == g]
                    sub = best_subset(trg, allowed, member_acc) if per_domain and len(trg) else glob
                    pred[m][teg] = P[teg, sub]
                    picks[m][g][sub] = picks[m][g].get(sub, 0) + 1
        for m in res:
            hit = (pred[m] == y).astype(float)
            res[m]["acc"].append(hit.mean())
            res[m]["kap"].append(kappa(y, pred[m]))
            res[m]["hit"] += hit / repeats

    name_of = lambda i: " + ".join(labels[judges[j]] for j in subsets[i])
    rows_of = [np.where(conv == c)[0] for c in convs]
    boots = np.random.default_rng(0).integers(0, len(convs), (2000, len(convs)))
    methods = []
    for m, name, *_ in METHODS:
        diff = res[m]["hit"] - base_hit
        boot = [diff[np.concatenate([rows_of[i] for i in bi])].mean() for bi in boots]
        methods.append(dict(key=m, name=name, acc=float(np.mean(res[m]["acc"])), sd=float(np.std(res[m]["acc"])),
                            kappa=float(np.mean(res[m]["kap"])), diff=float(diff.mean()),
                            ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                            beats=float(np.mean(np.array(res[m]["acc"]) > g_acc))))
        rows.append(dict(name=f"{name} (cross-validated)", kind="combo", acc=methods[-1]["acc"], acc_sd=methods[-1]["sd"],
                         kappa=methods[-1]["kappa"], cv=m))
    per_dom = []
    for g in doms:
        msk = dom == g
        top = {}
        for m, *_ in METHODS:
            cnt = picks[m][g]
            tot = sum(cnt.values())
            top[m] = [dict(label=name_of(i), size=int(size[i]), share=c / tot)
                      for i, c in sorted(cnt.items(), key=lambda kv: -kv[1])[:2]]
        per_dom.append(dict(domain=DOMAIN[g], n=int(msk.sum()),
                            acc={m: float(res[m]["hit"][msk].mean()) for m, *_ in METHODS}, picks=top))
    # ---- weighted votes, on the very same folds (same seeds) so every Δ stays paired with "Best single judge"
    Sasp = info[ASPECTS].values.astype(float)
    ok = info.comparable_to_question_annotation.values.astype(bool)
    wres = {k: dict(acc=[], kap=[], hit=np.zeros(len(A))) for k, *_ in WEIGHTING}
    for rep_ in range(repeats):
        rng = np.random.default_rng(rep_)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % folds))
        f = np.array([fold[c] for c in conv])
        pred = {k: np.zeros(len(A), int) for k, *_ in WEIGHTING}
        for k in range(folds):
            tr, te = allidx[f != k], allidx[f == k]
            o12 = weighting_predictions(Vm, y, Sasp, ok, dom, tr, te)
            for key, _, pool in WEIGHTING:
                pred[key][te] = o12[key]
        for key in wres:
            hit = (pred[key] == y).astype(float)
            wres[key]["acc"].append(hit.mean())
            wres[key]["kap"].append(kappa(y, pred[key]))
            wres[key]["hit"] += hit / repeats
    one_acc = g_acc
    for key, name, pool in WEIGHTING:
        diff = wres[key]["hit"] - base_hit
        boot = [diff[np.concatenate([rows_of[i] for i in bi])].mean() for bi in boots]
        methods.append(dict(key=key, name=name, acc=float(np.mean(wres[key]["acc"])), sd=float(np.std(wres[key]["acc"])),
                            kappa=float(np.mean(wres[key]["kap"])), diff=float(diff.mean()),
                            ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                            beats=float(np.mean(np.array(wres[key]["acc"]) > one_acc)), family="weight"))
        rows.append(dict(name=name, kind="weight", group="weight", acc=methods[-1]["acc"], acc_sd=methods[-1]["sd"],
                         kappa=methods[-1]["kappa"], cv=key))
        for r_ in per_dom:
            msk = dom == next(g for g in doms if DOMAIN[g] == r_["domain"])
            r_["acc"][key] = float(wres[key]["hit"][msk].mean())
    # ---- majority vote of the 8 Tinker judges, scored on the very same held-out folds. It fits nothing, so its
    # verdicts do not depend on the training data; running it through the folds gives it the same paired Δ,
    # interval and "repeats beating" as every other method instead of a bare difference.
    mres = dict(acc=[], kap=[], hit=np.zeros(len(A)))
    for rep_ in range(repeats):
        rng = np.random.default_rng(rep_)
        fold = dict(zip(rng.permutation(convs), np.arange(len(convs)) % folds))
        f = np.array([fold[c] for c in conv])
        pred = np.zeros(len(A), int)
        for k in range(folds):
            te = allidx[f == k]
            pred[te] = jv[te]
        hit = (pred == y).astype(float)
        mres["acc"].append(hit.mean())
        mres["kap"].append(kappa(y, pred))
        mres["hit"] += hit / repeats
    diff = mres["hit"] - base_hit
    boot = [diff[np.concatenate([rows_of[i] for i in bi])].mean() for bi in boots]
    methods.insert(0, dict(key="majority", name="Majority vote of 8 Tinker judges (cross-validated)", family="fixed",
                           acc=float(np.mean(mres["acc"])), sd=float(np.std(mres["acc"])), kappa=float(np.mean(mres["kap"])),
                           diff=float(diff.mean()), ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                           beats=float(np.mean(np.array(mres["acc"]) > one_acc))))
    for r_ in rows:
        if r_["name"] == "Majority vote of 8 Tinker judges":
            r_.update(cv="majority", group="fixed", acc_sd=methods[0]["sd"])
    for r_ in per_dom:
        msk = dom == next(g for g in doms if DOMAIN[g] == r_["domain"])
        r_["acc"]["majority"] = float(mres["hit"][msk].mean())
    for r_ in rows:
        r_.setdefault("group", "judge" if r_["kind"] == "judge" else ("select" if r_.get("cv") else "fixed"))
    for m_ in methods:
        m_.setdefault("family", "select")
    chosen = {m: [int(size[i]) for g in picks[m] for i in picks[m][g]] for m, *_ in METHODS}
    tests = hypothesis_tests(A, y, rows_of, boots, jv, res, [mm for mm in METHODS if mm[0] != "one"], wres,
                             ref=base_j)
    tests["ref"] = labels[base_j]
    methods = [m_ for m_ in methods if m_["key"] != "one"]
    rows = [r_ for r_ in rows if r_.get("cv") != "one"]
    cv = dict(baseline=dict(key=base_j, name=labels[base_j], acc=g_acc, kappa=kappa(y, V[base_j])),
              repeats=repeats, folds=folds, n_subsets=len(subsets), n_judges=len(judges), methods=methods, per_domain=per_dom,
              sizes={m: [min(v), max(v)] for m, v in chosen.items()}, tests=tests)
    return sorted(rows, key=lambda r: -r["acc"]), cv


def consistency(d):
    """Pairwise only: per judge, does it pick the same ANSWER in both presentation orders, and how often does it
    pick whichever answer is shown first (position bias)?"""
    labels = cost_labels(d)
    out = []
    for j, g in d.groupby("judge"):
        w = g.pivot_table(index="pair_id", columns="order", values="verdict").dropna()
        a = g.pivot_table(index="pair_id", columns="order", values="agree").dropna()
        out.append(dict(judge=j, label=labels[j], n=len(w),
                        consistent=float((w["ab"] != w["ba"]).mean()),          # same answer chosen in both orders
                        both_right=float(((a["ab"] == 1) & (a["ba"] == 1)).mean()),
                        first=float(g.verdict.mean())))                         # share of presentations: picked first
    return sorted(out, key=lambda r: -r["consistent"])


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairwise", action="store_true", help="build the pairwise report from results_pairwise/")
    a = ap.parse_args()
    src = HERE / ("results_pairwise" if a.pairwise else "results")
    dec = pd.read_parquet(src / "decisions.parquet")
    dec = dec[~dec.judge.str.lower().isin(NOT_ROUTED)].copy()
    assert not set(dec.judge.str.lower()) & set(NOT_ROUTED)
    q = pd.read_parquet(TABLES / "questions_annotated.parquet")
    resp = pd.read_parquet(TABLES / "responses_with_human_outcomes.parquet")
    tinker = sorted(dec[dec.judge_source == "tinker"].judge.unique())
    data = {c: payload(dec[dec.condition == c], tinker) for c in ["none", "human"]}
    for c in data:
        data[c]["leaderboard"], data[c]["cv"] = leaderboard(dec[dec.condition == c])
    data["guide"] = [dict(key=k, name=n, short=a, how=b, caveat=c, calls=CALLS.get(k, "1")) for k, n, a, b, c in METHOD_GUIDE]
    data["chart_label"] = CHART_LABEL
    data["domain_def"] = DOMAIN_DEF
    data["aspects"] = [dict(key=k, name=n, low=lo, high=hi) for k, n, lo, hi in ASPECT_DEF]
    data["strategies"] = [dict(title=st[0], members=st[1], how=st[2], caveat=st[3], detail=st[4] if len(st) > 4 else "")
                          for st in STRATEGIES]
    data["examples"] = examples(q)
    data["pairwise"] = a.pairwise
    data["tax"] = None if a.pairwise else tax_example(dec, q, resp)
    if not a.pairwise:
        for c in ["none", "human"]:
            data[c]["aspect_example"] = aspect_example(dec[dec.condition == c])
    data["agreement"] = None if a.pairwise else human_agreement(resp)
    if a.pairwise:
        for c in ["none", "human"]:
            data[c]["consistency"] = consistency(dec[dec.condition == c])
    tk = dec[dec.judge_source == "tinker"]
    data["unparsed"] = dict(n=int((~tk.parsed.astype(bool)).sum()), total=len(tk))
    html = TEMPLATE.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    html = html.replace("__SCORING__", SCORING_DETAIL_PAIR if a.pairwise else SCORING_DETAIL)
    name = "pairwise_report.html" if a.pairwise else "judge_report.html"
    if a.pairwise:
        html = (html.replace("LLM Judge Analytics — BFF-Bench</", "LLM Judge Analytics — BFF-Bench pairwise</")
                .replace("All responses in the group", "All presentations in the group")
                .replace('<div class="val" style="color:var(--ink-3)">responses</div>', '<div class="val" style="color:var(--ink-3)">presentations</div>')
                .replace("Data: kensho/VERDICTS + kensho/BFFBench; decisions in experiments/judge_decisions/results/decisions.csv.",
                         "Data: kensho/VERDICTSPairwise (BFF half) + kensho/BFFBench; decisions in experiments/judge_decisions/results_pairwise/decisions.csv."))
    (src / name).write_text(html)
    print(f"wrote {src / name} ({len(html) / 1024:.0f} KB); best judge: "
          f"none = {data['none']['best']}, human = {data['human']['best']}")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LLM Judge Analytics — BFF-Bench</title>
<style>
:root {
  color-scheme: light;
  --surface: #fcfcfb; --surface-2: #f3f5f8; --border: #dfe4ea;
  --ink: #172b45; --ink-2: #52606f; --ink-3: #6b7785;
  --c-sel: #2a78d6; --c-fixed: #eb6834; --c-weight: #1baf7a; --judge: #8f8e88; --oracle-bar: #4a4946; --track: #e8edf3;
  --h0: #eef4fc; --h1: #cde2fb; --h2: #9ec5f4; --h3: #6da7ec; --h4: #3987e5; --h5: #256abf; --h6: #184f95; --h7: #0d366b;
  --cell-dark-ink: #ffffff; --cell-light-ink: #172b45;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --surface: #1a1a19; --surface-2: #232322; --border: #3a3a38;
    --ink: #f2f2f0; --ink-2: #c3c2b7; --ink-3: #a3a29a;
    --c-sel: #3987e5; --c-fixed: #d95926; --c-weight: #199e70; --judge: #74736d; --oracle-bar: #c9c8c0; --track: #2e2e2c;
    --h0: #1f2733; --h1: #1b3352; --h2: #1c4677; --h3: #20599a; --h4: #2a6fc0; --h5: #4a8ddf; --h6: #79aceb; --h7: #b3d1f6;
    --cell-dark-ink: #10161f; --cell-light-ink: #f2f2f0;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --surface: #1a1a19; --surface-2: #232322; --border: #3a3a38;
  --ink: #f2f2f0; --ink-2: #c3c2b7; --ink-3: #a3a29a;
  --c-sel: #3987e5; --c-fixed: #d95926; --c-weight: #199e70; --judge: #74736d; --oracle-bar: #c9c8c0; --track: #2e2e2c;
  --h0: #1f2733; --h1: #1b3352; --h2: #1c4677; --h3: #20599a; --h4: #2a6fc0; --h5: #4a8ddf; --h6: #79aceb; --h7: #b3d1f6;
  --cell-dark-ink: #10161f; --cell-light-ink: #f2f2f0;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface); color: var(--ink); font: 15px/1.45 Arial, Helvetica, sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 32px 16px 64px; }
header { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-end; justify-content: space-between; }
.kicker { font-size: 12px; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; color: var(--ink-3); margin: 0 0 6px; }
h1 { font-size: 30px; margin: 0; line-height: 1.15; }
h2 { font-size: 21px; margin: 0 0 4px; }
h3 { font-size: 15px; margin: 0 0 8px; }
.sub { color: var(--ink-2); margin: 4px 0 0; max-width: 820px; }
section { margin-top: 32px; }
.note { color: var(--ink-3); font-size: 13px; margin: 8px 0 0; max-width: 900px; }
.seg { display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.seg button { font: inherit; font-size: 14px; padding: 8px 14px; border: 0; background: transparent; color: var(--ink-2); cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--ink); color: var(--surface); }
.seg.small button { font-size: 13px; padding: 5px 11px; }

/* top-level collapsible sections */
details.top { margin-top: 36px; border-top: 2px solid var(--ink); }
details.top > summary { list-style: none; cursor: pointer; display: flex; align-items: baseline; gap: 12px; padding: 14px 0 6px; }
details.top > summary::-webkit-details-marker { display: none; }
details.top > summary::before { content: "▸"; font-size: 18px; color: var(--ink-3); transition: transform .15s; display: inline-block; }
details.top[open] > summary::before { transform: rotate(90deg); }
details.top > summary h2 { font-size: 24px; margin: 0; }
details.top > summary .hint { color: var(--ink-3); font-size: 13px; }
details.top > .body > section:first-child { margin-top: 12px; }
details.more { margin-top: 18px; border: 1px solid var(--border); border-radius: 8px; padding: 0 14px; }
details.more > summary { cursor: pointer; padding: 10px 0; font-weight: 700; font-size: 14px; }

.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin-top: 12px; }
.tile { background: var(--surface-2); border-radius: 10px; padding: 14px 16px; }
.tile .v { font-size: 28px; font-weight: 700; }
.tile .l { color: var(--ink-2); font-size: 13px; }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 540px), 1fr)); gap: 24px; margin-top: 16px; }
.card { min-width: 0; }
.scroll { overflow-x: auto; }
table.hm { border-collapse: separate; border-spacing: 2px; font-size: 13px; width: 100%; }
table.hm th { font-weight: 600; color: var(--ink-2); text-align: center; padding: 4px 6px; vertical-align: bottom; }
table.hm th.rowh { text-align: left; white-space: nowrap; color: var(--ink); font-weight: 400; padding-right: 10px; }
table.hm td { text-align: center; padding: 7px 4px; border-radius: 4px; min-width: 62px; font-variant-numeric: tabular-nums; cursor: default; }
table.hm tr.jury th.rowh { font-style: italic; }
table.hm tr.gap td, table.hm tr.gap th { padding: 0; height: 6px; }
.best-tag { display: inline-block; font-size: 11px; font-weight: 700; color: var(--ink); margin-left: 6px; letter-spacing: .5px; }
.legend { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--ink-3); margin-top: 8px; flex-wrap: wrap; }
.ramp { display: inline-flex; border-radius: 3px; overflow: hidden; }
.ramp span { width: 22px; height: 10px; }
.bars { display: grid; grid-template-columns: max-content 1fr max-content; gap: 6px 10px; align-items: center; font-size: 13px; }
.bar { height: 14px; background: var(--track); border-radius: 0 4px 4px 0; position: relative; }
.bar > i { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 0 4px 4px 0; background: var(--judge); }
.hr { display: grid; grid-template-columns: minmax(150px, max-content) 1fr; gap: 4px 14px; align-items: center; font-size: 13px; }
.hr .lab small { display: block; color: var(--ink-3); }
.hr .grp { grid-column: 1 / -1; font-weight: 700; margin-top: 14px; }
.pair { display: grid; gap: 2px; }
.pair .row { display: flex; align-items: center; gap: 8px; }
.pair .track { flex: 1; height: 13px; background: var(--track); border-radius: 0 4px 4px 0; position: relative; }
.pair .track > i { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 0 4px 4px 0; }
.pair .val { width: 150px; font-variant-numeric: tabular-nums; color: var(--ink-2); font-size: 12px; }
.key { display: flex; flex-wrap: wrap; gap: 8px 18px; font-size: 13px; color: var(--ink-2); margin-top: 8px; }
.key span::before { content: ""; display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; background: var(--c); }
.key span.dash::before { background: var(--c); outline: 1.5px dashed var(--ink-3); outline-offset: 1px; }
#tip { position: fixed; pointer-events: none; background: var(--ink); color: var(--surface); padding: 8px 10px; border-radius: 6px; font-size: 12px; max-width: 300px; display: none; z-index: 10; }
.ex { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 14px; margin-top: 16px; }
.excard { background: var(--surface-2); border-radius: 10px; padding: 14px 16px; font-size: 13px; }
.excard.tax { outline: 2px solid var(--ink-3); }
.excard .dom { font-weight: 700; font-size: 14px; }
.excard .meta { color: var(--ink-3); margin: 2px 0 8px; }
.excard blockquote { margin: 0 0 8px; color: var(--ink); }
.chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
.chip { font-size: 11px; padding: 2px 7px; border-radius: 10px; background: var(--surface); border: 1px solid var(--border); color: var(--ink-2); }
.chip.ok { border: 1.5px solid var(--ink); color: var(--ink); font-weight: 700; }
.chip.bad { border: 1.5px dashed var(--ink-3); color: var(--ink-3); }
.worked { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 14px; margin-top: 14px; }
.worked .box { background: var(--surface-2); border-radius: 10px; padding: 12px 14px; font-size: 13px; }
.worked .box h3 { font-size: 13px; text-transform: uppercase; letter-spacing: 1px; color: var(--ink-3); }
.callout { border-left: 3px solid var(--ink-3); padding: 8px 12px; background: var(--surface-2); border-radius: 0 6px 6px 0; margin-top: 12px; font-size: 13px; color: var(--ink-2); max-width: 900px; }

/* comparison chart (vertical bars) */
.vc-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-top: 10px; }
.vc-wrap { overflow-x: auto; margin-top: 8px; background: var(--surface-2); border-radius: 12px; padding: 16px 12px 0; }
.vc { position: relative; height: 470px; }
.vc .plot { position: absolute; left: 44px; right: 8px; top: 26px; height: 290px; }
.vc .gl { position: absolute; left: 0; right: 0; border-top: 1px solid var(--border); }
.vc .gl span { position: absolute; left: -42px; top: -8px; font-size: 11px; color: var(--ink-3); width: 36px; text-align: right; font-variant-numeric: tabular-nums; }
.vc .cols { position: absolute; inset: 0; display: flex; align-items: flex-end; gap: 4px; }
.vc .col { flex: 1; position: relative; height: 100%; cursor: pointer; }
.vc .col .b { position: absolute; left: 0; right: 0; bottom: 0; border-radius: 4px 4px 0 0; }
.vc .col .b.oracle { border: 1.5px dashed var(--ink-3); border-bottom: 0; }
.vc .col .v { position: absolute; left: -6px; right: -6px; text-align: center; font-size: 11px; font-variant-numeric: tabular-nums; color: var(--ink); }
.vc .col .x { position: absolute; top: calc(100% + 8px); right: 50%; white-space: nowrap; transform: rotate(-42deg); transform-origin: right top; font-size: 12px; color: var(--ink-2); }
.vc .col .x.m { color: var(--ink); font-weight: 700; }
.vc .col:hover .b { filter: brightness(1.08); }

/* method cards */
.mfam { margin-top: 18px; }
.mfam > h3 { display: flex; align-items: center; gap: 8px; }
.mfam > h3::before { content: ""; width: 12px; height: 12px; border-radius: 3px; background: var(--c); }
.mcards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 330px), 1fr)); gap: 12px; }
.mcard { background: var(--surface-2); border-radius: 10px; padding: 12px 14px; border-top: 4px solid var(--c); font-size: 13px; scroll-margin-top: 20px; }
.mcard.flash { outline: 2px solid var(--c); }
.mcard .nm { font-weight: 700; font-size: 14px; color: var(--ink); }
.mcard .res { font-variant-numeric: tabular-nums; color: var(--ink); margin: 6px 0; }
.mcard .res b { font-size: 16px; }
.mcard .meta { color: var(--ink-3); font-size: 12px; }
.mcard p { margin: 4px 0; color: var(--ink-2); }
.mcard details summary { cursor: pointer; color: var(--ink-3); font-size: 12px; margin-top: 6px; }
.mcard .delta.pos { color: var(--ink); font-weight: 700; }

.concl { font-size: 18px; line-height: 1.4; font-weight: 700; color: var(--ink); margin: 6px 0 4px; max-width: 900px; }
.ov { display: grid; grid-template-columns: minmax(160px, max-content) 1fr 190px; gap: 6px 14px; align-items: center; font-size: 13px; margin-top: 14px; }
.ov .grp { grid-column: 1 / -1; font-weight: 700; margin-top: 10px; color: var(--ink-2); font-size: 12px; text-transform: uppercase; letter-spacing: 1px; }
.ov .lab small { color: var(--ink-3); margin-left: 6px; }
.ov .lab.max { font-weight: 700; }
.ov .track { position: relative; height: 22px; }
.ov .track i.n { background: var(--track); }
.ov .track i.u { background: repeating-linear-gradient(135deg, var(--judge) 0 4px, var(--surface) 4px 7px); }
.key span.hatch::before { background: repeating-linear-gradient(135deg, var(--judge) 0 3px, var(--surface) 3px 5px); }
.ov .axis { position: relative; height: 22px; border-top: 1px solid var(--border); }
.ov .axis span { position: absolute; top: 4px; transform: translateX(-50%); font-size: 11px; color: var(--ink-3); font-variant-numeric: tabular-nums; }
.ov .axis span::before { content: ""; position: absolute; left: 50%; top: -8px; height: 4px; border-left: 1px solid var(--border); }
.ov .track i { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 0 4px 4px 0; }
.ov .track i.o { background: var(--oracle-bar); }
.ov .track i.b { background: var(--judge); }
.ov .track b { position: absolute; top: 3px; font-size: 12px; color: var(--ink); font-weight: 700; white-space: nowrap; }
.ov .val { font-variant-numeric: tabular-nums; color: var(--ink-2); font-size: 12px; }
.ov .val strong { color: var(--ink); }
.dgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); gap: 10px; margin-top: 12px; }
.dcard { background: var(--surface-2); border-radius: 10px; padding: 10px 12px; font-size: 13px; }
.dcard b { display: block; font-size: 14px; }
.dcard span { color: var(--ink-2); }
.dcard .n { color: var(--ink-3); font-size: 12px; margin-top: 4px; }
.acard .lv { display: flex; justify-content: space-between; gap: 8px; color: var(--ink-3); font-size: 12px; margin-top: 4px; }
details.subsec { margin-top: 22px; border-top: 1px solid var(--border); }
details.subsec > summary { list-style: none; cursor: pointer; display: flex; align-items: baseline; gap: 8px; padding: 12px 0 4px; }
details.subsec > summary::-webkit-details-marker { display: none; }
details.subsec > summary::before { content: "▸"; color: var(--ink-3); transition: transform .15s; display: inline-block; }
details.subsec[open] > summary::before { transform: rotate(90deg); }
details.subsec > summary h3 { font-size: 17px; margin: 0; }
details.strat { margin-top: 10px; border: 1px solid var(--border); border-radius: 10px; padding: 0 14px; border-left: 4px solid var(--c); }
details.strat > summary { cursor: pointer; padding: 11px 0; list-style: none; display: flex; flex-wrap: wrap; gap: 4px 12px; align-items: baseline; }
details.strat > summary::-webkit-details-marker { display: none; }
details.strat > summary::before { content: "▸"; color: var(--ink-3); transition: transform .15s; display: inline-block; }
details.strat[open] > summary::before { transform: rotate(90deg); }
details.strat > summary .t { font-weight: 700; font-size: 15px; }
details.strat > summary .r { color: var(--ink-2); font-size: 13px; font-variant-numeric: tabular-nums; }
details.strat .how { font-size: 13px; color: var(--ink-2); margin: 0 0 8px; max-width: 900px; }
details.calc { margin: 0 0 12px; background: var(--surface-2); border-radius: 8px; padding: 0 14px; font-size: 13px; color: var(--ink-2); max-width: 980px; }
details.calc > summary { cursor: pointer; padding: 9px 0; font-weight: 700; color: var(--ink); }
details.calc h4 { font-size: 14px; color: var(--ink); margin: 14px 0 4px; }
details.calc ul, details.calc ol { margin: 4px 0 8px; padding-left: 20px; }
details.calc li { margin: 4px 0; }
details.calc pre { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 7px 10px; margin: 6px 0; font-size: 12.5px; color: var(--ink); white-space: pre-wrap; overflow-x: auto; }
details.calc code { background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 0 4px; font-size: 12.5px; color: var(--ink); }
details.calc .ex-note { margin: 6px 0 10px; padding: 6px 10px; border-left: 3px solid var(--ink-3); background: var(--surface); }
table.mt { border-collapse: collapse; font-size: 13px; width: 100%; margin-bottom: 12px; }
table.mt th { text-align: left; font-weight: 600; color: var(--ink-3); font-size: 12px; padding: 4px 8px; border-bottom: 1px solid var(--border); }
table.mt td { padding: 6px 8px; border-bottom: 1px solid var(--border); vertical-align: top; font-variant-numeric: tabular-nums; }
table.mt td.n { font-weight: 700; color: var(--ink); white-space: nowrap; }
table.mt td.d { color: var(--ink-2); }
table.mt tr.flash td { background: var(--surface-2); }
.pos { font-weight: 700; color: var(--ink); }
</style>
</head>
<body>
<main>
<header>
  <div>
    <p class="kicker">Dynamic LLM Juries · AC297r capstone</p>
    <h1>LLM Judge Analytics — BFF-Bench</h1>
    <p class="sub" id="scope"></p>
  </div>
  <div class="seg" role="group" aria-label="Judging condition">
    <button data-cond="none">No reference answer</button>
    <button data-cond="human">Expert reference shown</button>
  </div>
</header>

<details class="top" open>
  <summary><h2>1 · Little room above the best judge</h2></summary>
  <div class="body">
    <p class="concl" id="c1"></p>
    <details class="subsec" open>
      <summary><h3 id="s1a-title">Best judge vs. oracle</h3></summary>
      <div class="key"><span style="--c:var(--judge)" id="k1"></span><span style="--c:var(--oracle-bar)">Oracle: any of the 8 Tinker judges matches the human (gap labelled)</span><span style="--c:var(--track)">All responses in the group</span></div>
      <div class="ov" id="overlay"></div>
    </details>
    <details class="subsec" open id="s1-consist" hidden>
      <summary><h3>Position consistency: same answer in both orders?</h3></summary>
      <p class="concl" style="font-size:16px" id="c1c"></p>
      <div class="scroll"><table class="hm" id="consist"></table></div>
    </details>
    <details class="subsec" open id="s1-agree">
      <summary><h3>When humans agree, and when they don't</h3></summary>
      <p class="concl" style="font-size:16px" id="c1a"></p>
      <div class="key" id="k1a"></div>
      <div class="ov" id="agreement"></div>
    </details>
    <details class="subsec" open>
      <summary><h3 id="e-title"></h3></summary>
      <p class="concl" style="font-size:16px" id="c1b"></p>
      <div class="grid2" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))">
        <div class="card"><h3>Its misses by domain</h3><div class="bars" id="err-domain"></div></div>
        <div class="card" style="grid-column:span 2;min-width:0"><h3>Other judges: how many of those misses they get right</h3><div class="scroll" id="err-grid"></div><p class="note">Shade: 0% (lightest) to 100% of the misses got right.</p></div>
      </div>
    </details>
  </div>
</details>

<details class="top" open>
  <summary><h2>2 · Qualitative analysis of the questions</h2></summary>
  <div class="body">
    <p class="concl" id="c2"></p>
    <details class="subsec" open>
      <summary><h3>Method 1 · Five domains</h3></summary>
      <p class="sub">Each conversation gets one primary domain.</p>
      <div class="dgrid" id="domains"></div>
      <div class="scroll" style="margin-top:14px" id="hm-primary_domain"></div>
      <div class="legend" id="legend1"></div>
      <details class="more"><summary>Example question per domain</summary><div class="ex" id="examples"></div><p class="note">&nbsp;</p></details>
      <details class="more" id="tax-block"><summary>Worked example: a taxation answer the judges split on</summary>
        <p class="sub" id="tax-sub"></p><div class="worked" id="tax"></div>
        <h3 style="margin-top:14px" id="tax-vh"></h3><div class="chips" id="tax-verdicts"></div><p class="note">&nbsp;</p></details>
    </details>
    <details class="subsec" open>
      <summary><h3>Method 2 · Five aspect scores (0–3)</h3></summary>
      <p class="sub">Each question turn is scored 0–3 on five demands by an AI annotator (not expert-validated).</p>
      <div class="dgrid" id="aspects"></div>
      <div class="vc-head"><span class="note" style="margin:0">Agreement with the human label by score level:</span><div class="seg small" role="group" aria-label="Aspect" id="aspect-seg"></div></div>
      <div class="scroll" style="margin-top:10px" id="hm-aspect"></div>
    </details>
  </div>
</details>

<details class="top" open>
  <summary><h2>3 · Every judge and every routing method</h2></summary>
  <div class="body">
    <p class="concl" id="c3"></p>
    <details class="subsec" open>
      <summary><h3>All judges and methods compared</h3></summary>
      <div class="vc-head">
        <div class="key">
          <span style="--c:var(--oracle-bar)">Oracle</span>
          <span style="--c:var(--judge)">Single judge</span>
          <span style="--c:var(--c-fixed)">Fixed vote</span>
          <span style="--c:var(--c-sel)">Selector (CV)</span>
          <span style="--c:var(--c-weight)">Weighted vote / learned (CV)</span>
        </div>
        <div class="seg small" role="group" aria-label="Metric">
          <button data-metric="kappa">Cohen's κ</button>
          <button data-metric="acc">Accuracy</button>
        </div>
      </div>
      <div class="vc-wrap"><div class="vc" id="vc"></div></div>
      <p class="note" id="vc-note"></p>
    </details>
    <details class="subsec" open>
      <summary><h3>Does any combination beat gpt-oss-120b? Hypothesis tests</h3></summary>
      <p class="sub" id="ht-sub"></p>
      <details class="calc"><summary>How the tests work</summary>
        <p>Each method is compared with gpt-oss-120b on the same responses. For response <i>i</i>, d<sub>i</sub> = the method's hit minus gpt-oss-120b's hit (1 = matches the human). A cross-validated method's hit is the share of the 20 repeats in which it was right, so d<sub>i</sub> can be fractional. H<sub>0</sub>: the method and gpt-oss-120b agree with humans equally often.</p>
        <ul>
          <li><b>Primary: conversation sign-flip permutation test</b> (two-sided). d is summed per conversation, and under H<sub>0</sub> each conversation's sum is equally likely to be positive or negative; 10,000 random sign patterns give the null distribution. Both turns of a conversation move together, so their dependence is respected.</li>
          <li><b>Holm correction</b> of the primary p-values across every method in this condition, so the chance of any false "better" stays at 5%.</li>
          <li><b>Secondary: McNemar exact test</b> on wins (only the method matches the human) vs losses (only gpt-oss-120b does). It treats responses as independent, so it is shown for reference only.</li>
          <li><b>Interval</b>: 95% conversation-bootstrap interval of the accuracy difference.</li>
        </ul>
        <p>Verdict: <b>better</b> / <b>worse</b> when the Holm-adjusted p &lt; 0.05, otherwise no significant difference (n.s.). A method can beat the cross-validated "best single judge" yet not beat gpt-oss-120b, because the cross-validated pick is sometimes a weaker judge.</p>
      </details>
      <div class="scroll"><table class="hm" id="htest"></table></div>
    </details>
    <details class="subsec" open>
      <summary><h3>Strategies</h3></summary>
      <details class="calc"><summary>How every method is trained and scored</summary>__SCORING__</details>
      <div id="strats"></div>
    </details>
  </div>
</details>

<p class="note" style="margin-top:36px">Data: kensho/VERDICTS + kensho/BFFBench; decisions in experiments/judge_decisions/results/decisions.csv. CV = 20× 5-fold cross-validation grouped by conversation; Δ is paired against the best single Tinker judge on all responses, with a 95% conversation-bootstrap interval. <span id="unparsed-note"></span></p>
</main>
<div id="tip" role="tooltip"></div>
<script>
const DATA = /*__DATA__*/null;
const LOW = 0.5, STEPS = 8;
const pct = x => (100 * x).toFixed(1) + "%";
const pp = x => (x >= 0 ? "+" : "−") + Math.abs(100 * x).toFixed(1) + " pp";
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const store = { get(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
const PW = !!DATA.pairwise, UNIT = PW ? "presentations" : "responses";
let cond = store.get("judge-report-cond", "none"), metric = store.get("judge-report-metric", "kappa"), aspect = store.get("judge-report-aspect", "numerical_execution_0_3");
if (!DATA[cond]) cond = "none";
const FAM = { oracle: ["var(--oracle-bar)", "Oracle"], judge: ["var(--judge)", "Single judge"], fixed: ["var(--c-fixed)", "Fixed vote"],
              select: ["var(--c-sel)", "Selector (cross-validated)"], weight: ["var(--c-weight)", "Weighted vote / learned combiner (cross-validated)"] };
const GUIDE = Object.fromEntries(DATA.guide.map(g => [g.key, g]));

function step(x, low = LOW) { return Math.max(0, Math.min(STEPS - 1, Math.floor((x - low) / (1 - low) * STEPS))); }
function cellStyle(x, low = LOW) { const s = step(x, low); return `background:var(--h${s});color:var(${s >= 4 ? "--cell-dark-ink" : "--cell-light-ink"})`; }
const tip = document.getElementById("tip");
document.addEventListener("mousemove", e => {
  const t = e.target.closest("[data-tip]");
  if (!t) { tip.style.display = "none"; return; }
  tip.innerHTML = t.dataset.tip; tip.style.display = "block";
  tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + "px";
  tip.style.top = Math.min(e.clientY + 14, innerHeight - tip.offsetHeight - 8) + "px";
});

function heatmap(D, dim, onlyTop) {
  const lv = dim.levels, js = onlyTop ? D.judges.slice(0, onlyTop) : D.judges;
  let h = `<table class="hm"><thead><tr><th></th>` + lv.map(l => `<th>${esc(l.level)}${l.n < 20 ? "*" : ""}<br><span style="font-weight:400;color:var(--ink-3)">n=${l.n}</span></th>`).join("") + `</tr></thead><tbody>`;
  const row = (name, getK, cls, tag) => `<tr class="${cls}"><th class="rowh">${esc(name)}${tag ? `<span class="best-tag">${tag}</span>` : ""}</th>` + lv.map(l => {
    const k = getK(l), x = k / l.n;
    return `<td style="${cellStyle(x)}" data-tip="<b>${esc(name)}</b><br>${esc(dim.title)}: ${esc(l.level)}<br>${k}/${l.n} match the human (${pct(x)})<br>${PW ? "Human preferred the first-shown answer" : "Labelled Correct"} here: ${pct(l.base)}">${Math.round(100 * x)}%</td>`;
  }).join("") + `</tr>`;
  js.forEach(j => { h += row(D.overall[j].label, l => l.cells[j], "", j === D.best ? "BEST" : ""); });
  return h + `</tbody></table>`;
}

function bars(el, items, max, fmt) {
  el.innerHTML = items.map(it => `<span>${esc(it.label)}</span><div class="bar" data-tip="${esc(it.tip)}"><i style="width:${100 * it.v / max}%"></i></div><span style="color:var(--ink-2);font-variant-numeric:tabular-nums">${fmt(it)}</span>`).join("");
}

const methodKey = r => r.cv || (r.group === "fixed" ? "majority" : r.group === "oracle" ? "oracle" : null);
const cvM = D => Object.fromEntries(D.cv.methods.map(m => [m.key, m]));
const famOf = D => { const f = { majority: "fixed" }; D.leaderboard.forEach(r => { if (r.cv) f[r.cv] = r.group; }); return f; };

function section1(D) {
  // domain rows ranked by frequency (most responses first)
  const B = D.overall[D.best],
    H = [...D.headroom.filter(r => r.group !== "By domain"), ...D.headroom.filter(r => r.group === "By domain").sort((a, b) => b.n - a.n)], all = H[0], doms = H.filter(r => r.group === "By domain");
  const maxd = doms.reduce((a, b) => (b.oracle - b.best > a.oracle - a.best ? b : a));
  const und = all.undet_right + all.undet_wrong;
  document.getElementById("c1").textContent = `${B.label} already matches humans on ${all.best} of ${all.n} ${UNIT}. A perfect router could add only ${all.oracle - all.best}; the largest gap in any domain is ${maxd.oracle - maxd.best} ${UNIT} (${maxd.label}) — too few to learn a router from without overfitting.`;
  document.getElementById("k1").textContent = `${B.label} (best single judge)`;
  // one shared axis in responses, so bar lengths compare the number of questions across groups
  const maxN = Math.max(...H.map(r => r.n)), W = x => `${90 * x / maxN}%`;  // 10% right margin for gap labels
  let g = "", out = "";
  H.forEach(r => {
    if (r.group !== g) { out += `<div class="grp">${r.group}</div>`; g = r.group; }
    const bx = r.best / r.n, ox = r.oracle / r.n, gap = r.oracle - r.best;
    out += `<div class="lab ${r === maxd ? "max" : ""}">${esc(r.label)}</div>
      <div class="track" data-tip="<b>${esc(r.label)}</b> (${r.n} responses)<br>${esc(B.label)}: ${r.best} right (${pct(bx)})<br>Oracle: ${r.oracle} right (${pct(ox)})<br>Gap: ${gap} responses">
        <i class="n" style="width:${W(r.n)}"></i><i class="o" style="width:${W(r.oracle)}"></i><i class="b" style="width:${W(r.best)}"></i>${gap ? `<b style="left:calc(${W(r.n)} + 6px)">+${gap}</b>` : ""}</div>
      <div class="val"><strong>+${gap}</strong> · ${r.best} → ${r.oracle} of ${r.n}</div>`;
  });
  const step_ = maxN > 300 ? 100 : 50;
  out += `<div></div><div class="axis">${Array.from({length: Math.floor(maxN / step_) + 1}, (_, i) => `<span style="left:${W(i * step_)}">${i * step_}</span>`).join("")}</div><div class="val" style="color:var(--ink-3)">responses</div>`;
  document.getElementById("overlay").innerHTML = out;

  document.getElementById("s1-agree").hidden = PW;
  document.getElementById("s1-consist").hidden = !PW;
  if (PW) {
    const CS = D.consistency, lo = CS[CS.length - 1], hi = CS[0];
    document.getElementById("c1c").textContent = `Judges pick the same answer in both orders on ${Math.round(100 * lo.consistent)}–${Math.round(100 * hi.consistent)}% of pairs (${lo.label} to ${hi.label}). Every inconsistent pair is one presentation wrong for sure, so position bias alone caps a judge's accuracy.`;
    document.getElementById("consist").innerHTML = `<thead><tr><th class="rowh">Judge</th><th>Same answer in both orders</th><th>Right in both orders</th><th>Picks the first-shown answer</th><th>Pairs</th></tr></thead><tbody>` +
      CS.map(r => `<tr><th class="rowh">${esc(r.label)}${r.judge === D.best ? '<span class="best-tag">BEST</span>' : ""}</th><td style="${cellStyle(r.consistent)}">${pct(r.consistent)}</td><td style="${cellStyle(r.both_right)}">${pct(r.both_right)}</td><td>${pct(r.first)}</td><td>${r.n}</td></tr>`).join("") + `</tbody>`;
  }
  if (PW) { /* human-agreement chart only exists for single answers */ } else {
  const AG = DATA.agreement, AC = ["var(--h6)", "var(--h4)", "var(--h2)", "var(--h1)"];
  const share = r => r.counts["All 3 agree"] / r.n, aAll = AG.rows[0];
  const aDoms = AG.rows.filter(r => r.group === "By domain"), lowD = aDoms.reduce((a, b) => (share(b) < share(a) ? b : a));
  document.getElementById("c1a").textContent = `The three annotators agree on only ${aAll.counts["All 3 agree"]} of ${aAll.n} responses (${Math.round(100 * share(aAll))}%), and every judge result above uses just those. The other ${aAll.n - aAll.counts["All 3 agree"]} were never judged; agreement is lowest in ${lowD.label} (${Math.round(100 * share(lowD))}%).`;
  document.getElementById("k1a").innerHTML = AG.cats.map((c, i) => `<span style="--c:${AC[i]}">${esc(c)}${i === 0 ? " (judged)" : " (not judged)"}</span>`).join("");
  const aMax = Math.max(...AG.rows.map(r => r.n)), AW = x => `${90 * x / aMax}%`;
  let ga = "", ao = "";
  AG.rows.forEach(r => {
    if (r.group !== ga) { ao += `<div class="grp">${r.group}</div>`; ga = r.group; }
    let left = 0;
    const segs = AG.cats.map((c, i) => { const k = r.counts[c], seg = `<i style="left:${AW(left)};width:${AW(k)};background:${AC[i]}"></i>`; left += k; return seg; }).join("");
    const tipA = `<b>${esc(r.label)}</b> (${r.n} responses)<br>` + AG.cats.map(c => `${esc(c)}: ${r.counts[c]}`).join("<br>");
    ao += `<div class="lab">${esc(r.label)}</div><div class="track" data-tip="${tipA}">${segs}</div>
      <div class="val"><strong>${r.counts["All 3 agree"]}</strong> of ${r.n} agree (${Math.round(100 * share(r))}%)</div>`;
  });
  const st = aMax > 600 ? 200 : 100;
  ao += `<div></div><div class="axis">${Array.from({length: Math.floor(aMax / st) + 1}, (_, i) => `<span style="left:${AW(i * st)}">${i * st}</span>`).join("")}</div><div class="val" style="color:var(--ink-3)">responses</div>`;
  document.getElementById("agreement").innerHTML = ao;
  }

  const E = D.errors, G = E.grid.slice().sort((a, b) => b.n - a.n);
  const others = E.others.slice().sort((a, b) => b.right - a.right), topDom = G[0];
  const top = others[0];
  document.getElementById("e-title").textContent = `Where ${B.label} is wrong`;
  document.getElementById("c1b").textContent = `${B.label} misses ${E.n} ${UNIT} (${PW ? `${E.fp} it preferred the first-shown answer, ${E.fn} the second, against the human` : `${E.fp} it called correct, ${E.fn} it called incorrect`}), most in ${topDom.domain} (${topDom.n}). No other judge fixes them reliably: the best other Tinker judge, ${top.label}, gets ${top.right} of ${E.n} right (${Math.round(100 * top.right / E.n)}%), and ${E.any_tinker} have at least one Tinker judge right.`;
  bars(document.getElementById("err-domain"), G.map(x => ({label: x.domain, v: x.n, tip: `${x.n} misses; ${x.any} have at least one Tinker judge right`})), G[0].n, it => it.v);
  let t = `<table class="hm"><thead><tr><th></th>` + G.map(g => `<th>${esc(g.domain)}<br><span style="font-weight:400;color:var(--ink-3)">${g.n} misses</span></th>`).join("") + `<th>All<br><span style="font-weight:400;color:var(--ink-3)">${E.n} misses</span></th></tr></thead><tbody>`;
  others.forEach(o => {
    t += `<tr><th class="rowh">${esc(o.label)}</th>` + G.map(g => { const k = g.right[o.judge], x = k / g.n;
      return `<td style="${cellStyle(x, 0)}" data-tip="<b>${esc(o.label)}</b><br>${esc(g.domain)}: right on ${k} of ${B.label}'s ${g.n} misses">${k}/${g.n}</td>`; }).join("") +
      `<td style="${cellStyle(o.right / E.n, 0)}" data-tip="<b>${esc(o.label)}</b><br>Right on ${o.right} of ${E.n} misses">${o.right}/${E.n}</td></tr>`;
  });
  document.getElementById("err-grid").innerHTML = t + `</tbody></table>`;
}

function section2(D) {
  const dom = D.dims.find(d => d.key === "primary_domain");
  const bestIn = l => D.judges.reduce((a, j) => (l.cells[j] > l.cells[a] ? j : a), D.judges[0]);
  const winners = dom.levels.map(l => `${l.level.split(" /")[0]} → ${D.overall[bestIn(l)].label}`);
  const asp = D.dims.find(d => d.key === aspect);
  document.getElementById("c2").textContent = `Judges are strong in different places: the top judge changes by domain (${winners.join(", ")}), and agreement shifts with each aspect score. Section 3 tests whether these signals can choose the judge.`;
  document.getElementById("domains").innerHTML = dom.levels.map(l => `<div class="dcard"><b>${esc(l.level)}</b><span>${esc(DATA.domain_def[l.level] || "")}</span><div class="n">${PW ? `${l.n / 2} pairs (${l.n} presentations)` : `${l.n} responses · ${pct(l.base)} labelled Correct`}</div></div>`).join("");
  document.getElementById("hm-primary_domain").innerHTML = heatmap(D, dom);
  document.getElementById("legend1").innerHTML = `<span>≤50%</span><span class="ramp">${Array.from({length: STEPS}, (_, i) => `<span style="background:var(--h${i})"></span>`).join("")}</span><span>100% match the human</span>`;
  document.getElementById("aspects").innerHTML = DATA.aspects.map(a => `<div class="dcard acard"><b>${esc(a.name)}</b><div class="lv"><span>0 · ${esc(a.low)}</span></div><div class="lv"><span>3 · ${esc(a.high)}</span></div></div>`).join("");
  document.getElementById("aspect-seg").innerHTML = DATA.aspects.map(a => `<button data-aspect="${a.key}" aria-pressed="${a.key === aspect}">${esc(a.name.split(" ")[0])}</button>`).join("");
  document.getElementById("hm-aspect").innerHTML = heatmap(D, asp);
  document.getElementById("examples").innerHTML = DATA.examples.map(e => `<div class="excard">
    <div class="dom">${esc(e.domain)}</div><div class="meta">${esc(e.subtopic)}</div>
    <blockquote>“${esc(e.question)}”</blockquote>
    <div class="chips">${Object.entries(e.scores).map(([k, v]) => `<span class="chip">${k} ${v}</span>`).join("")}</div></div>`).join("");
  const T = DATA.tax;
  if (T) {
  const TV = T.verdicts[cond] || [];
  document.getElementById("tax-sub").textContent = `${T.subtopic} · answer by ${T.examinee} · humans: ${T.votes} → ${T.human}.`;
  document.getElementById("tax").innerHTML = [["Question", T.question], ["Expert reference", T.reference], ["Answer judged", T.response]].map(([h, t]) => `<div class="box"><h3>${esc(h)}</h3>${esc(t)}</div>`).join("");
  document.getElementById("tax-vh").textContent = `${TV.filter(v => v.agree).length} of ${TV.length} judges match the human label`;
  document.getElementById("tax-verdicts").innerHTML = TV.map(v => `<span class="chip ${v.agree ? "ok" : "bad"}">${v.agree ? "✓" : "✗"} ${esc(v.judge)}: ${v.verdict ? "Correct" : "Incorrect"}</span>`).join("");
  }
}

function renderAspectExample(D) {
  const el = document.getElementById("aspect-example"), X = D.aspect_example;
  if (!el || !X) return;
  const T = DATA.tax, lab = v => v ? "Correct" : "Incorrect", ok = v => v === X.human ? "✓ matches the human" : "✗ does not match";
  const names = ["Knowledge", "Numerical", "Rules", "Integration", "Conversation"];
  const bestS = Math.max(...X.rows.map(r => r.S));
  el.innerHTML = `<p>The taxation question from section 2 (${esc(T.subtopic)}, answer by ${esc(T.examinee)}). Human label: <b>${lab(X.human)}</b>.
    Demand scores: ${names.map((n, k) => `${n} <b>${X.scores[k]}</b>`).join(" · ")}.
    Everything is learned from the other ${X.n_train} responses — this question's conversation is held out, exactly as in cross-validation.</p>
    <div class="scroll"><table class="mt" style="max-width:980px"><thead><tr><th>Judge</th><th>Its verdict</th><th>Training accuracy a<sub>j</sub></th>
      <th>Expected agreement S<sub>jq</sub></th><th>Vote weight = logit S</th></tr></thead><tbody>` +
    X.rows.map(r => `<tr><td class="n">${esc(r.judge)}</td><td>${lab(r.verdict)}</td><td>${pct(r.a)}</td>
      <td>${r.S === bestS ? "<b>" : ""}${pct(r.S)}${r.S === bestS ? "</b> ← highest" : ""}</td><td>${r.wA.toFixed(2)}</td></tr>`).join("") +
    `</tbody></table></div>
    <ol>
      <li><b>Aspect-score weighted vote</b>: add +weight for every “Correct”, −weight for every “Incorrect” → total ${X.sumA >= 0 ? "+" : ""}${X.sumA.toFixed(2)} → <b>${lab(X.res.A_vote)}</b> (${ok(X.res.A_vote)}).</li>
      <li><b>Aspect-score judge selection</b>: highest S<sub>jq</sub> is ${esc(X.pickB)} → its verdict <b>${lab(X.res.B_select)}</b> (${ok(X.res.B_select)}).</li>
    </ol>
    <p class="ex-note">Read the S column as “how often we expect this judge to agree with humans on a question with this demand profile”. A weight near 0 means the judge is treated as a coin flip on this question; a negative weight flips its vote. These numbers come from the same code as the cross-validated results (checked against it when the report is built).</p>`;
}

function section3(D) {
  const M = cvM(D), F = famOf(D), one = D.cv.baseline;
  const val = r => metric === "kappa" ? (r.kappa ?? 0) : r.acc;
  const rows = D.leaderboard.slice().sort((a, b) => (a.group === "oracle" ? -1 : b.group === "oracle" ? 1 : val(b) - val(a)));
  const ms = D.cv.methods.filter(m => m.key !== "one");
  const sig = ms.filter(m => m.ci[0] > 0).sort((a, b) => b.diff - a.diff);
  const top = ms.slice().sort((a, b) => b.acc - a.acc)[0];
  document.getElementById("c3").textContent = sig.length
    ? `${sig.length} of ${ms.length} routing methods beat the best single judge (${esc(one.name)}, ${pct(one.acc)}) with a 95% interval above zero; the largest gain is ${sig[0].name.replace(" (cross-validated)", "")} at ${pp(sig[0].diff)} (${pct(sig[0].acc)} vs ${pct(one.acc)}).`
    : Math.abs(top.diff) < 0.0005
      ? `No routing method beats the best single judge (${pct(one.acc)}): the best, ${top.name.replace(" (cross-validated)", "")}, only ties it.`
      : `No routing method reliably beats the best single judge (${esc(one.name)}, ${pct(one.acc)}): the best, ${top.name.replace(" (cross-validated)", "")}, adds ${pp(top.diff)} with a 95% interval of ${pp(top.ci[0])} to ${pp(top.ci[1])}.`;
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  let h = `<div class="plot">` + ticks.map(t => `<div class="gl" style="bottom:${100 * t}%"><span>${metric === "kappa" ? t.toFixed(2) : Math.round(100 * t) + "%"}</span></div>`).join("") + `<div class="cols">`;
  rows.forEach(r => {
    const v = val(r), hgt = Math.max(0, Math.min(1, v)) * 100, key = methodKey(r), fam = FAM[r.group] || FAM.judge, m = r.cv ? M[r.cv] : null;
    const label = key && DATA.chart_label[key] ? DATA.chart_label[key] : r.name;
    const tipT = `<b>${esc(r.name)}</b><br>${fam[1]}<br>Accuracy ${pct(r.acc)} · κ ${(r.kappa ?? 0).toFixed(3)}` + (m && r.cv !== "one" ? `<br>${pp(m.diff)} vs best single judge (95% ${pp(m.ci[0])} to ${pp(m.ci[1])})` : "");
    h += `<div class="col" ${key && key !== "oracle" ? `data-card="${key}"` : ""} data-tip="${esc(tipT)}"><div class="b" style="height:${hgt}%;background:${fam[0]}"></div>` +
      `<div class="v" style="bottom:calc(${hgt}% + 4px)">${metric === "kappa" ? (r.kappa ?? 0).toFixed(2) : Math.round(100 * r.acc)}</div><div class="x ${r.group !== "judge" ? "m" : ""}">${esc(label)}${r.key === D.best ? " ★" : ""}</div></div>`;
  });
  const vc = document.getElementById("vc");
  vc.style.minWidth = Math.max(rows.length * 34 + 60, 760) + "px";
  vc.innerHTML = h + `</div></div>`;
  document.querySelectorAll("[data-metric]").forEach(b => b.setAttribute("aria-pressed", b.dataset.metric === metric));
  document.getElementById("vc-note").textContent = `★ best single judge. Click a coloured bar for its strategy.`;

  document.getElementById("strats").innerHTML = DATA.strategies.map((s, i) => {
    const mem = s.members.filter(k => k === "majority" || M[k]);
    const fam = F[mem[0]] || "weight";
    const scored = mem.filter(k => M[k] && k !== "one");
    const best = scored.map(k => M[k]).sort((a, b) => b.diff - a.diff)[0];
    const maj = D.leaderboard.find(r => r.group === "fixed");
    const summ = best ? `${scored.length > 1 ? "best: " : ""}${esc(best.name.replace(" (cross-validated)", ""))} ${pct(best.acc)}, <span class="${best.ci[0] > 0 ? "pos" : ""}">${pp(best.diff)}</span> (95% ${pp(best.ci[0])} to ${pp(best.ci[1])})`
      : `${pct(one.acc)} (the baseline)`;
    const rowsT = mem.map(k => {
      const g = GUIDE[k], m = M[k];
      const r = m;
      const calls = g.calls === "subset" && D.cv.sizes && D.cv.sizes[k] ? `${D.cv.sizes[k][0]}–${D.cv.sizes[k][1]}` : g.calls.split(" (")[0];
      const dl = k === "one" ? "baseline" : `<span class="${m.ci[0] > 0 ? "pos" : ""}">${pp(m.diff)}</span> <span style="color:var(--ink-3)">(${pp(m.ci[0])} to ${pp(m.ci[1])})</span>`;
      return `<tr id="row-${k}"><td class="n">${esc(g.name.replace(" (cross-validated)", ""))}</td><td class="d">${esc(g.short)}</td><td>${pct(r.acc)}</td><td>${(r.kappa ?? 0).toFixed(3)}</td><td>${dl}</td><td>${calls}</td></tr>`;
    }).join("");
    return `<details class="strat"${i === 0 ? " open" : ""} id="strat-${i}" data-members="${mem.join(",")}" style="--c:${FAM[fam][0]}"><summary><span class="t">${esc(s.title)}</span><span class="r">${summ}</span></summary>
      <p class="how">${esc(s.how)} <i>${esc(s.caveat)}</i></p>
      ${s.detail ? `<details class="calc"${i === 0 ? " open" : ""}><summary>How the calculation works, step by step</summary>${s.detail}</details>` : ""}
      <div class="scroll"><table class="mt"><thead><tr><th>Method</th><th>What it does</th><th>Accuracy</th><th>κ</th><th>Δ vs best single judge</th><th>Judge calls</th></tr></thead><tbody>${rowsT}</tbody></table></div></details>`;
  }).join("");
  renderAspectExample(D);
  // panel strategy: what was actually chosen in this condition
  const pp_ = document.getElementById("panel-picks"), C = D.cv;
  if (pp_ && C.sizes) {
    const glob = C.per_domain[0].picks.all;
    pp_.innerHTML = `<div class="ex-note"><b>In this condition</b> (${C.repeats * C.folds} folds): the overall panel had ${C.sizes.all[0]}–${C.sizes.all[1]} judges; the per-domain panels ${C.sizes.domall[0]}–${C.sizes.domall[1]}. Most-picked overall panels: ` +
      glob.map(p => `${esc(p.label)} (${p.size} judges, ${Math.round(100 * p.share)}% of folds)`).join("; ") + `.<br>Most-picked panel per domain: ` +
      C.per_domain.map(r => `${esc(r.domain)} → ${esc(r.picks.domall[0].label)} (${r.picks.domall[0].size}, ${Math.round(100 * r.picks.domall[0].share)}%)`).join("; ") + `.</div>`;
  }
}

function htests(D) {
  const T = D.cv.tests;
  const nb = T.rows.filter(r => r.verdict === "better").length, nw = T.rows.filter(r => r.verdict === "worse").length;
  document.getElementById("ht-sub").textContent = `Reference: ${T.ref} as a fixed judge, ${pct(T.ref_acc)} agreement on ${T.n} ${UNIT} (${T.n_conv} conversations). ${nb} of ${T.rows.length} combined methods are significantly better after Holm correction, ${nw} significantly worse, ${T.rows.length - nb - nw} not significantly different.`;
  const fmtp = p => p < 0.001 ? "<0.001" : p.toFixed(3);
  const badge = v => v === "better" ? "<b>▲ better</b>" : v === "worse" ? "<b>▼ worse</b>" : "– n.s.";
  document.getElementById("htest").innerHTML = `<thead><tr><th class="rowh">Method</th><th>Accuracy</th><th>Δ vs ${esc(T.ref)}</th><th>95% interval of Δ</th><th>Wins / losses</th><th>p (permutation)</th><th>p (Holm)</th><th>p (McNemar)</th><th>Verdict</th></tr></thead><tbody>` +
    T.rows.map(r => `<tr><th class="rowh">${esc(r.name)}</th><td>${pct(r.acc)}</td><td>${pp(r.diff)}</td><td>${pp(r.ci[0])} to ${pp(r.ci[1])}</td><td>${r.wins.toFixed(1)} / ${r.losses.toFixed(1)}</td><td>${fmtp(r.p_perm)}</td><td>${fmtp(r.p_holm)}</td><td>${fmtp(r.p_mcnemar)}</td><td style="text-align:left">${badge(r.verdict)}</td></tr>`).join("") + `</tbody>`;
}

function render() {
  const D = DATA[cond];
  document.querySelectorAll("[data-cond]").forEach(b => b.setAttribute("aria-pressed", b.dataset.cond === cond));
  document.getElementById("tax-block").hidden = !DATA.tax;
  document.getElementById("scope").textContent = PW
    ? `${D.profile.n / 2} pairs of BFF answers (${D.profile.n} presentations: each pair shown in both orders) with the human's preferred answer, compared by ${D.judges.length} judges ${cond === "none" ? "without a reference answer" : "with the expert reference shown"}.`
    : `${D.profile.n} BFF responses where all three human annotators agree (${pct(D.profile.base)} Correct), graded by ${D.judges.length} judges ${cond === "none" ? "without a reference answer" : "with the expert reference shown"}.`;
  section1(D); section2(D); section3(D); htests(D);
  const U = DATA.unparsed;
  document.getElementById("unparsed-note").textContent = `Tinker judges could write up to 4,096 tokens; ${U.n} of ${U.total.toLocaleString()} judgments still end without a verdict and count as ${PW ? "preferring the second answer" : "Incorrect"}.`;
}
document.addEventListener("click", e => {
  const a = e.target.closest("[data-aspect]");
  if (a) { aspect = a.dataset.aspect; store.set("judge-report-aspect", aspect); section2(DATA[cond]); return; }
  const c = e.target.closest("[data-card]");
  if (!c) return;
  const det = [...document.querySelectorAll("details.strat")].find(d => d.dataset.members.split(",").includes(c.dataset.card));
  if (!det) return;
  for (let el = det; el; el = el.parentElement && el.parentElement.closest("details")) el.open = true;  // open every collapsed ancestor
  const row = document.getElementById("row-" + c.dataset.card);
  (row || det).scrollIntoView({behavior: "smooth", block: "center"});
  if (row) { row.classList.add("flash"); setTimeout(() => row.classList.remove("flash"), 1600); }
});
document.querySelectorAll("[data-cond]").forEach(b => b.addEventListener("click", () => { cond = b.dataset.cond; store.set("judge-report-cond", cond); render(); }));
document.querySelectorAll("[data-metric]").forEach(b => b.addEventListener("click", () => { metric = b.dataset.metric; store.set("judge-report-metric", metric); section3(DATA[cond]); }));
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
