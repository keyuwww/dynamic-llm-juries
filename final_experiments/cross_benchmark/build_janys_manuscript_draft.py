"""Build a color-marked manuscript proposal from the downloaded Overleaf source."""
from pathlib import Path
import csv
import difflib
import hashlib
import html
import json
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path('/private/tmp/janys-overleaf-current')
OUT = ROOT / 'output/paper/janys-overleaf-draft'
OUT.mkdir(parents=True, exist_ok=True)
BASE = (SOURCE/'main.tex').read_text()
paper = BASE
changes = []


def record(key, action, location, anchor, prose, evidence, line=None):
    changes.append(dict(id=key, action=action, location=location, anchor=anchor,
                        source_line=line, latex=prose, evidence=evidence))


def apply(key, action, location, old, new, evidence, display=None):
    global paper
    assert paper.count(old) == 1, (key, paper.count(old), old[:80])
    line = BASE[:BASE.index(old)].count('\n')+1 if old in BASE else None
    paper = paper.replace(old, new, 1)
    record(key, action, location, old[:350], display or new, evidence, line)


def marked(key, action, text):
    macro = 'Jadd' if action == 'INSERT' else 'Jreplace'
    # Floats reset surrounding color; label their new contents explicitly.
    text = re.sub(r'(\\begin\{(?:table\*?|figure\*?)\}(?:\[[^\]]*\])?)',
                  lambda m: m.group(0)+'\n\\ifJanysMarkup\\color{JBlue}\\fi', text)
    text = text.replace('\\caption{', '\\caption{\\ifJanysMarkup\\textcolor{JBlue}{\\textbf{[Janys '+key+': INSERT]}} \\fi ')
    return f'% JANY S {key} {action} BEGIN\n\\{macro}{{{key}}}{{\n{text.strip()}\n}}\n% JANY S {key} END\n'


def replace_between(key, location, start, end, content, evidence):
    old = paper[paper.index(start)+len(start):paper.index(end, paper.index(start)+len(start))]
    assert old.strip()
    apply(key, 'REPLACE', location, old, '\n'+marked(key,'REPLACE',content)+'\n', evidence, content)


MACROS = r'''
% JANY S J00 REVIEW COLORS BEGIN -- set false after accepting the edits.
\newif\ifJanysMarkup
\JanysMarkuptrue
\definecolor{JBlue}{HTML}{1559AD}
\definecolor{JOrange}{HTML}{A64B00}
\definecolor{JRed}{HTML}{B42318}
\newcommand{\Jadd}[2]{\par\begingroup\ifJanysMarkup\color{JBlue}\noindent\textbf{[Janys #1: INSERT]}\par\fi #2\par\endgroup}
\newcommand{\Jreplace}[2]{\par\begingroup\ifJanysMarkup\color{JOrange}\noindent\textbf{[Janys #1: REPLACE]}\par\fi #2\par\endgroup}
\newcommand{\Jcheck}[2]{\ifJanysMarkup\par\begingroup\color{JRed}\small\noindent\textbf{[Janys #1: VERIFY]} #2\par\endgroup\fi}
\newcommand{\Jinline}[2]{\ifJanysMarkup\textcolor{JOrange}{#2}\else #2\fi}
\newcommand{\Jcheckinline}[1]{\ifJanysMarkup\textcolor{JRed}{\textbf{[VERIFY: #1]}}\fi}
\ifJanysMarkup
  \renewcommand{\note}[1]{\textcolor{gray!75!black}{#1}}
\fi
% JANY S J00 REVIEW COLORS END
'''
apply('J00','INSERT','Preamble','\\begin{document}',MACROS+'\n\\begin{document}',
      ['Editorial markup only; original draft notes appear gray.'])
legend = r'''
\ifJanysMarkup
\begin{tcolorbox}[colback=white,colframe=black!25,boxrule=.5pt,arc=1pt,left=4pt,right=4pt,top=3pt,bottom=3pt]
\small\textbf{Janys review draft.}
\textcolor{JBlue}{Blue: insertions.}
\textcolor{JOrange}{Orange: replacements.}
\textcolor{JRed}{Red: checks still required.}
Gray text is the previous draft. Search the source for each J-number; the edit guide gives exact anchors.
\end{tcolorbox}
\fi
'''
paper = paper.replace('\\maketitle','\\maketitle\n'+legend,1)

abstract = r'''Across five benchmarks, stated uncertainty from weaker judges predicts errors by the historically strongest judge, but adding weak-confidence features to a predictor already using strong-judge signals and disagreement raises mean AUROC only from 0.8275 to 0.8345 and does not establish additional error capture at a 20\% review budget.'''
apply('J01','INSERT','Abstract: confidence contribution','\\end{abstract}',
      marked('J01','INSERT',abstract)+'\\end{abstract}',
      ['experiments/cross_benchmark/results/confidence_overview/summary.json'],abstract)

intro = r'''\paragraph{Confidence as an external warning signal.}
A weaker judge need not replace the strongest judge to be useful: its uncertainty may identify items on which the stronger judge is unreliable. We test this distinction using independently elicited verdicts and stated confidence on five benchmarks. Confidence transfers across judges, including individual weak observers, but its incremental value beyond the strong judge's own uncertainty and verdict disagreement is limited. We separately measure calibration, finding that every judge is overconfident on average. Exploratory prompt and workflow optimization experiments further distinguish local repairs from improvements that transfer to held-out questions (Appendix~\ref{app:janys-evolution}).'''
apply('J02','INSERT','Introduction: contribution paragraph','\\section{Related Work}',
      marked('J02','INSERT',intro)+'\n\\section{Related Work}',
      ['reports/weak-judge-confidence-findings.html','reports/evolution-taxonomy.html'],intro)

related = r'''Previous studies distinguish confidence calibration from error prediction. \citet{kadavath2022language} investigate whether models can assess the correctness of their own answers and predict whether they know an answer. \citet{xiong2024can} evaluate verbalized confidence, consistency across sampled responses, and their aggregation for both calibration and failure prediction. They find frequent overconfidence and substantial variation across tasks, with no method consistently outperforming the others. For LLM judges, \citet{jung2024trust} introduce selective evaluation with guarantees on human agreement, a confidence estimator based on simulated annotators, and a cascade that escalates uncertain judgments to stronger models. These approaches motivate a complementary question: whether a weaker judge's uncertainty can flag errors in an already-selected stronger judge, and whether it adds information beyond that judge's own confidence.'''
apply('J03','INSERT','Related Work: after Judge confidence and calibration',
      '\\paragraph{Reading the judge\'s hidden state.}',
      marked('J03','INSERT',related)+'\n\\paragraph{Reading the judge\'s hidden state.}',
      ['experiments/cross_benchmark/analyze_confidence_panel.py','experiments/cross_benchmark/analyze_weighted_disagreement.py'],related)

old = 'Reasoning (``thinking\'\') is off unless a section states otherwise.'
new = r'''\Jinline{J04}{Reasoning settings are study-specific. In Sections~\ref{sec:flag-conf}--\ref{sec:flag-over}, all judges are prompted to reason briefly before their verdict and confidence. Thinking is disabled where supported by the renderer; GPT-OSS uses a renderer with reasoning enabled and no explicitly set reasoning-effort level. These runs should not be described as uniformly reasoning-off.}'''
apply('J04','REPLACE','Setup / Judges: reasoning settings',old,new,
      ['experiments/cross_benchmark/run_confidence.py','Cached tinker_cookbook gpt_oss_no_sysprompt renderer audit'])
old = r'\todo{Janys, Ingrid: confirm}'
apply('J04b','VERIFY','Setup: judge-pool table',old,
      r'\Jcheckinline{J04b: Ingrid/Keyu to confirm the exact pool for the nine-benchmark overlap analysis}',
      ['Current manuscript claim; not established by the confidence-study cohort'])

bff = r'''For Sections~\ref{sec:flag-conf}--\ref{sec:flag-over}, BFF uses the released \texttt{bffbench} rows and winner labels from \texttt{kensho/VERDICTSPairwise}; judges receive no expert reference answer. This pairwise cohort is distinct from the 459-answer single-answer unanimous-label cohort in Section~\ref{sec:belief}. No additional unanimous-versus-majority filtering is applied by our pairwise loader.'''
old = '\\todo{Janys: confirm which BFF set \\S\\ref{sec:flag}\nuses.}'
apply('J05','REPLACE','Setup / Benchmarks: BFF label-source TODO',old,
      '\n'+marked('J05','REPLACE',bff),
      ['experiments/tinker_pool/data.py:load_pairwise_items','https://huggingface.co/datasets/kensho/VERDICTSPairwise'],bff)
old = 'BFF-Bench \\citep{krumdick2026nofreelabels} & single, finance & experts'
apply('J05b','REPLACE','Setup: BFF benchmark-format cell',old,
      'BFF-Bench \\citep{krumdick2026nofreelabels} & \\Jinline{J05b}{single/pairwise, finance} & experts',
      ['experiments/cross_benchmark/run_confidence.py'])

cohort = r'''\paragraph{Matched cohort for confidence analyses.}
Sections~\ref{sec:flag-conf}--\ref{sec:flag-over} retain items with a valid verdict and stated confidence from all eight judges in every required order. Table~\ref{tab:janys-cohort} distinguishes benchmark items, independent source groups and model calls. A pairwise item is evaluated in both answer orders; a RewardBench~2 item is a single candidate answer. Thus 2,328 items produce 3,722 calls per judge (29,776 calls in total). Items sharing a source question are kept together in folds and bootstrap resamples. Counts do not describe the full sizes of the source benchmarks.
\begin{table*}[t]
\centering\small
\begin{tabular}{lrrrl}
\toprule
Benchmark & Items & Source groups & Calls/judge & Historically selected target judge \\
\midrule
BFF Finance & 380 & 59 & 760 & GPT-OSS-120B \\
JudgeBench & 220 & 220 & 440 & Qwen3.6-35B-A3B \\
AlpacaFarm & 489 & 489 & 978 & DeepSeek-V3.1 \\
MT-Bench Human & 305 & 77 & 610 & GPT-OSS-120B \\
RewardBench 2 & 934 & 240 & 934 & GPT-OSS-120B \\
\midrule
Total & 2,328 & 1,085 & 3,722 & \\
\bottomrule
\end{tabular}
\caption{Matched cohort for confidence transfer and own-verdict calibration. The target is fixed from historical benchmark performance; ``weak'' refers to an observer's role relative to that target, not necessarily its parameter count. Source-group counts are summed within benchmarks.}
\label{tab:janys-cohort}
\end{table*}'''
old = '\\S\\ref{sec:flag}\npools 2,328 items over five benchmarks \\todo{Janys: per-benchmark counts}.'
apply('J06a','REPLACE','Setup: confidence sample-size TODO',old,
      r'Sections~\ref{sec:flag-conf}--\ref{sec:flag-over} use the matched cohort in Table~\ref{tab:janys-cohort}.',
      ['experiments/cross_benchmark/results/confidence_panel/summary.json'])
apply('J06','INSERT','Setup: before Metrics','\\paragraph{Metrics.}',
      marked('J06','INSERT',cohort)+'\n\\paragraph{Metrics.}',
      ['experiments/cross_benchmark/results/confidence_panel/summary.json','experiments/cross_benchmark/results/own_confidence_calibration/summary.json'],cohort)

overlap = r'''As shown in Figure~\ref{fig:error-overlap}, high-confidence mistakes were accompanied by more peers selecting the incorrect answer consistently across both presentation orders. This difference largely disappeared when counting peers that were wrong in either order. The association therefore concerns shared, order-consistent mistakes rather than a greater number of judges making any mistake.
\begin{figure}[t]
\centering
\includegraphics[width=\columnwidth]{janys_error_overlap.pdf}
\caption{Shared errors across four pairwise benchmarks. Among focal judges wrong in both presentation orders, points show the mean number of other judges wrong in both orders or at least one order. Bars are source-group bootstrap 95\% intervals. Low, middle and high confidence use within-judge, within-benchmark 33rd and 67th percentiles, keeping ties together.}
\label{fig:error-overlap}
\end{figure}'''
replace_between('J07','Section 4 / Errors overlap','\\paragraph{Errors overlap.}',
                '\\paragraph{So combining judges rarely beats the best one.}',overlap,
                ['experiments/cross_benchmark/results/confident_errors/summary.md','experiments/cross_benchmark/confident_errors.py'])
lead = r'''Shared mistakes make an additional vote an unreliable corrective, but another judge may still provide a useful warning signal. We therefore separate three questions: whether confidence predicts errors across models, whether it adds information to an existing error detector, and whether its numerical value matches observed correctness. Section~\ref{sec:flag-belief} considers a distinct behavioral signal: disagreement between a judge's verdict and its independently generated answer.'''
start = '\\owner{Janys (\\S\\ref{sec:flag-conf}--\\ref{sec:flag-over}), Minh (\\S\\ref{sec:flag-belief})}'
replace_between('J08a','Section 6: opening transition',start,
                '\\subsection{A weak judge\'s confidence flags a strong judge\'s errors}',lead,
                ['Narrative synthesis; distinctions follow the verified analysis protocols'])

figtext = (ROOT/'output/pdf/janys-confidence-figures/figures.tex').read_text()
figures = re.findall(r'\\begin\{figure\*\}.*?\\end\{figure\*\}',figtext,re.S)
assert len(figures)==2
figures = [s.replace('figures/confidence_', 'janys_confidence_') for s in figures]

confidence = r'''Each judge independently grades the same item, gives a brief rationale, and states its confidence (0--100\%) that its own verdict is correct. We define uncertainty as $u=1-c$, where $c$ is confidence divided by 100. These are \emph{stated} probabilities, not token probabilities or hidden-state probes. Judges do not see gold labels or one another's outputs.

For each benchmark, we monitor the historically best-performing judge listed in Table~\ref{tab:janys-cohort}; the other seven serve as observers. On pairwise items, uncertainty is averaged across the two presentation orders and the target error is being wrong in \emph{at least one} order. RewardBench~2 uses a single-answer error. The seven-observer pool averages within-observer uncertainty percentile ranks, preventing different confidence scales from dominating the pool. This first comparison fits no classifier. AUROC measures ranking over all thresholds; it is not accuracy after escalating a fixed fraction of items.

Figure~\ref{fig:confidence-transfer} shows that uncertainty transfers across judges. Both Qwen3.5-4B and GPT-OSS-20B individually achieve above-chance AUROC on all five benchmarks, with pointwise 95\% source-group bootstrap intervals excluding 0.5. Pooling improves the point estimate over these two individual observers on every benchmark, but the target's own confidence is stronger on four of five. This is not a claim that the pool outperforms every individual observer.

An exploratory stratification using each observer's available matched items finds mean observer AUROC of 0.618--0.791 when that observer is correct, versus 0.444--0.539 when it is wrong. For pairwise items, correct means correct in both orders; wrong means wrong in at least one. This makes weak-judge incorrectness alone an incomplete explanation of the association. However, these conditional analyses use different subsets and do not control latent question difficulty or establish that a weak judge understands problems beyond its capability. Weak judges' confidence predicts stronger judges' errors, but we do not yet know why.'''
replace_between('J08','Section 6.1: full replacement','\\label{sec:flag-conf}',
                '\\subsection{Combining signals}',confidence+'\n\n'+figures[0],
                ['experiments/cross_benchmark/results/confidence_panel/summary.json','experiments/cross_benchmark/results/confidence_correctness/summary.json','output/pdf/janys-confidence-figures/confidence_transfer.pdf'])

combination = r'''Prediction alone does not establish added operational value. We compare a fixed three-feature logistic error predictor with a five-feature extension on the same matched cohort. The baseline uses target uncertainty, whether the target reverses its canonical choice after swapping answer order, and mean observer--target verdict disagreement. The extension adds mean observer uncertainty and confidence-weighted disagreement. For observer confidence $c$ and same-order disagreement indicator $d$, the latter score is
\[
  w=d\,c+(1-d)(1-c),
\]
averaged across observers and, for pairwise items, both orders. Thus a confident disagreement or uncertain agreement raises suspicion. These are inference-available features; gold labels are required to fit and evaluate the predictor, not to compute its features.

Within each benchmark, one source-grouped five-fold partition supplies out-of-fold predictions. Standardization and logistic fitting use training folds only, with a fixed $L_2$ penalty of 1. AUROC is computed within held-out folds and aggregated by the number of error--correct pairs; benchmark means weight the five benchmarks equally. These estimates differ from the whole-cohort AUROCs in Figure~\ref{fig:confidence-transfer}.

\begin{table}[t]
\centering\small
\begin{tabular}{lr}
\toprule
Error-risk signal & Mean AUROC \\
\midrule
Target confidence alone & 0.7487 \\
Mean verdict disagreement & 0.7875 \\
Confidence-weighted disagreement & 0.8011 \\
Fitted baseline (three features) & 0.8275 \\
Fitted extension (five features) & 0.8345 \\
\bottomrule
\end{tabular}
\caption{Matched five-fold comparison. The last two rows fit predictors; the first three use fixed scores. All rows use the same within-fold AUROC estimator.}
\label{tab:janys-combination}
\end{table}

Adding weak-confidence features slightly improves mean AUROC (Table~\ref{tab:janys-combination}). At a 20\% review budget, we rank items by predicted risk and measure the fraction of target errors captured in the highest-risk fifth, with fractional allocation of boundary ties. The extension's recall gains over the fitted baseline have paired 95\% intervals spanning zero on every benchmark (Appendix~\ref{app:janys-confidence}). Weak-judge confidence predicts strong-judge errors, but adding it did not clearly catch more errors at the same review budget.'''
replace_between('J09','Section 6.2: full replacement','\\label{sec:flag-combine}',
                '\\subsection{Judges are overconfident}',combination,
                ['experiments/cross_benchmark/results/weighted_disagreement/summary.json','experiments/cross_benchmark/results/confidence_overview/summary.json'])

calibration = r'''A useful ranking signal need not be a calibrated probability. We compare each judge's stated confidence with its \emph{own same-call verdict correctness}, using all 3,722 matched calls per judge. Both orders of a pair count separately here; this differs from the target any-order error event in Section~\ref{sec:flag-conf}.

Although the judges overstate their accuracy, higher confidence generally accompanies more accurate judgments. Figure~\ref{fig:confidence-calibration} shows this distinction: confidence is poorly calibrated as a probability but still provides useful information for ranking judgments by reliability. The strength of this relationship varies across models and is weak for Nemotron Nano. Each panel also reports own-correctness AUROC, averaged equally across benchmarks; this measures ranking within a benchmark rather than differences between benchmarks.'''
replace_between('J10','Section 6.3: full replacement','\\label{sec:flag-over}',
                '\\subsection{Escalating when the judge contradicts its own answer}',calibration+'\n\n'+figures[1],
                ['experiments/cross_benchmark/results/own_confidence_calibration/summary.json','output/pdf/janys-confidence-figures/confidence_calibration_bins.csv'])

old = paper[paper.index('\\begin{takeaway}[Takeaway 3]'):paper.index('\\end{takeaway}',paper.index('\\begin{takeaway}[Takeaway 3]'))+len('\\end{takeaway}')]
take = r'''\begin{takeaway}[Takeaway 3]
\Jreplace{J11}{A weaker judge can help identify a stronger judge's errors, even without producing better verdicts. This suggests a role for cheap judges as error detectors. Although adding their confidence did not clearly improve error capture at the tested review budget, future work could explore when to consult a cheap judge and when to escalate to a stronger model or human, aiming to maintain reliability at lower cost.}
\end{takeaway}'''
apply('J11','REPLACE','Move Takeaway 3 after Section 6.3, before Section 6.4',old,
      r'\Jcheck{J11}{Awaiting Minh: reconcile the claims of gains on all five benchmarks versus no gain on Safety or JudgeBench; verify matched targets, cohorts and review costs.}',
      ['Saved confidence results; Section 6.4 comparison awaits its owner'],take)
anchor = r'\subsection{Escalating when the judge contradicts its own answer}'
paper = paper.replace(anchor,take+'\n\n'+anchor,1)

discussion = r'''\paragraph{Separate replacing a judge from monitoring it.}
Our original jury question has two distinct answers: an observer may fail to improve the final verdict yet still supply information about the target's error risk. However, neither above-chance AUROC nor a larger pool alone establishes a useful deployment policy. The relevant comparison is the added error capture over the target's own signals at the same review budget, including the cost of obtaining observer judgments. Here the five-feature predictor's AUROC gain over the three-feature baseline is small, with no established additional recall at 20\% review. Calibration must also be checked separately: confident predictions can be systematically wrong.'''
apply('J12','INSERT','Discussion: before Replications and flaws','\\paragraph{Replications and flaws we found.}',
      marked('J12','INSERT',discussion)+'\n\\paragraph{Replications and flaws we found.}',
      ['experiments/cross_benchmark/results/weighted_disagreement/summary.json'],discussion)

limitations = r'''\paragraph{Confidence-study limitations.}
Three limitations matter most. First, targets were selected using historical performance, so results need confirmation on fresh data. Second, excluding missing or malformed outputs may favor easier questions. Third, the fitted analysis uses one five-fold partition, and its confidence intervals do not capture variation from retraining. Repeated splits and new benchmarks would provide a stronger test of generalization.'''
apply('J12b','INSERT','Limitations: before Threat Model','\\section*{Threat Model, Privacy and Security}',
      marked('J12b','INSERT',limitations)+'\n\\section*{Threat Model, Privacy and Security}',
      ['Analysis plans and cached protocols for confidence_panel and weighted_disagreement'],limitations)

threat = r'''The principal deployment risk is accepting a plausible but incorrect answer with high confidence, particularly when multiple judges share the same error. Candidate answers are untrusted inputs and may contain instructions intended to manipulate the evaluator. A production system should separate instructions from evaluated text, test prompt-injection resistance, retain an audit sample of accepted decisions, and monitor calibration after model or domain changes. These are proposed safeguards, not protections validated by the present experiments.

Our confidence and evolution analyses reuse cached outputs from public benchmarks. Reuse reduces repeated transmission and compute costs, but cached prompts and outputs still require appropriate access controls. Any extension to non-public financial or personal information would require data minimization and approved provider arrangements; public benchmark performance does not authorize such use. Escalation also shifts work to human reviewers and may create workload or over-reliance risks. Neither high coverage nor a low escalation rate is a safety guarantee: coverage must be reported alongside errors among accepted items and the assumptions under which references are available.
\Jcheck{J13}{Awaiting the Jev analysis owner: confirm or correct the earlier coverage claim. In saved Jev-1.13.0 outputs, at $2|p-0.5|\geq0.75$, coverage is 356/456 with reference and 195/459 without; accuracy among accepted reference-assisted judgments is 96.6\%. The earlier 97\% appears to describe accuracy, not coverage.}'''
start = '\\section*{Threat Model, Privacy and Security}\n\\owner{Janys}'
replace_between('J13','Threat Model, Privacy and Security',start,
                '\\section*{Stakeholders and Ethical Considerations}',threat,
                ['docs/threat_model.md','experiments/jev_bff/jev_bff_results/summary.md'])

contribution = r'''\item \textbf{Janys Li}: cross-model confidence transfer, signal-combination and calibration studies (\S\ref{sec:flag-conf}--\ref{sec:flag-over}); prompt and workflow evolution experiments (Appendix~\ref{app:janys-evolution}); corresponding analyses and figures; threat-model synthesis.'''
old = '\\item \\textbf{Janys Li}: confidence and error-flagging studies (\\S\\ref{sec:flag-conf}--\\ref{sec:flag-over}); threat model.'
apply('J14','REPLACE','Author Contributions: Janys entry',old,
      '% JANY S J14 REPLACE\n{\\ifJanysMarkup\\color{JOrange}\\fi\n'+contribution+'\n}',
      ['Contribution scope in this project'],contribution)

detail = r'''\section{Confidence-study protocol and supporting results}
\label{app:janys-confidence}
\paragraph{Elicitation and provenance.}
The pairwise prompt ends: ``Reason briefly, then end with exactly two lines: VERDICT: A or VERDICT: B, and then CONFIDENCE: a number from 0 to 100, your probability in percent that your verdict picks the better answer.'' Single-answer grading substitutes CORRECT/INCORRECT and confidence that the verdict is right. Cached verdicts and confidence come from the same call; the analysis uses the first stored sample for each required order. The runner documents defaults of temperature 0.7 and a 4,096-token output cap.
\Jcheck{J15}{Awaiting the confidence-run owner: original launch logs are needed to confirm temperature and output cap for all cached calls. The code specifies no GPT-OSS reasoning-effort level; its effective provider setting cannot be recovered from these records.}

\paragraph{Signals and evaluation.}
Confidence-only transfer uses $1-c$ and a mean-rank seven-observer pool, without learning from labels. Pairwise candidate identities are canonicalized before measuring answer-order inconsistency or cross-judge disagreement. In the fitted study, the order-flip feature is zero for single-answer RewardBench~2. Feature standardization is fitted on each training fold; the $L_2$-regularized logistic model uses an unpenalized intercept and no held-out hyperparameter selection. A ``20\% review budget'' means selecting the most suspicious fifth within each held-out fold. Fractional allocation of tied scores gives expected random tie-breaking, without using labels to resolve ties.

\begin{table*}[t]
\centering\small
\begin{tabular}{lrrr}
\toprule
Benchmark & Base AUROC & Extended AUROC & Change in error recall at 20\% review (pp) \\
\midrule
BFF Finance & 0.7812 & 0.8116 & +3.39 [$-$4.69, +10.22] \\
JudgeBench & 0.9096 & 0.9122 & $-$1.29 [$-$10.00, +7.45] \\
AlpacaFarm & 0.8602 & 0.8567 & +0.22 [$-$1.46, +1.51] \\
MT-Bench Human & 0.8662 & 0.8596 & 0.00 [$-$9.52, +4.59] \\
RewardBench 2 & 0.7203 & 0.7325 & +2.02 [$-$1.07, +6.71] \\
\bottomrule
\end{tabular}
\caption{Adding weak-confidence features to the fitted three-feature baseline. Recall differences use paired, pointwise 95\% source-group bootstrap intervals; all include zero. The saved analysis also reports wider simultaneous intervals. These intervals condition on the frozen fitted predictions.}
\label{tab:janys-review}
\end{table*}

\paragraph{Interpretation of uncertainty.}
The 2,000-replicate intervals in the confidence-transfer plot are pointwise, not corrected across all observer--benchmark comparisons. The signal-combination study resamples source groups within the frozen folds and also reports simultaneous intervals for its predefined primary review-budget contrasts. Its AUROCs average within-fold concordance, weighted by error--correct pair counts; they must not be substituted for whole-cohort values. Seven-judge rank-pool scores are relative ranks, not probabilities, and are therefore not included in the own-confidence calibration plots. Counts in calibration plots are calls, not independent source questions.'''
apply('J15','INSERT','Appendix: after existing negative-results appendix, before final evolution section',
      '\\end{document}',marked('J15','INSERT',detail)+'\n\\end{document}',
      ['experiments/cross_benchmark/run_confidence.py','experiments/cross_benchmark/analyze_weighted_disagreement.py','experiments/cross_benchmark/results/weighted_disagreement/summary.json'],detail)

evolution = r'''\section{Prompt and workflow evolution: exploratory studies}
\label{app:janys-evolution}
We explored whether a smaller judge could become more reliable by changing its instructions, feedback examples or evaluation procedure, without updating its weights. These experiments are separate from the fixed-judge confidence analyses and from the preceding team's rubric ablation. They include method-inspired adaptations of AutoCalibrate's draft--select--refine approach \citep{janys_autocalibrate2023}, GEPA-style reflection and candidate selection \citep{janys_gepa2025}, and grammar-inspired prompt editing \citep{janys_grammar2025}. G-Eval-inspired procedural judging served as a comparator in some pilots \citep{janys_geval2023}; it is not itself an evolutionary search. Different models, budgets, datasets and scoring protocols prevent claims of exact replication or direct superiority over published scores.

\begin{table*}[t]
\centering\footnotesize
\setlength{\tabcolsep}{4.5pt}
\begin{tabular}{p{.19\textwidth}p{.35\textwidth}p{.39\textwidth}}
\toprule
Strategy / experiment IDs & Question and benchmarks & Main observation \\
\midrule
Rubric and workflow search (E1--E4) & Whole-rubric edits, one- versus multi-call workflows, search schedules and initialization; BFF, AlpacaFarm, corrected MT-Bench and earlier RewardBench math/code tasks. & Validation gains did not reliably establish the intended $+2$ percentage-point held-out gain on both correctness benchmarks. Earlier RewardBench experiments are distinct from RewardBench~2 in the confidence study. \\
Targeted repair (E5.1, E7--E9) & Domain, cluster or representative-error feedback; synthetic branch-sensitive Python, RewardBench Python, JudgeBench, CodeContests and QAGS. & A synthetic Python pilot improved accuracy from 90.6\% to 96.3\%, while transfer to RewardBench Python fell from 89.3\% to 86.8\%. Narrow repair did not establish broad transfer. \\
Lesson retention (E5.1 follow-up, E11--E14) & Append lessons instead of rewriting; group recurring errors and protect earlier fixes; Python, NewsRoom, SummEval and USR dialogue tasks. & Some edits retained earlier corrections better, but effects varied by benchmark and did not establish a consistent winner over rewriting or simpler controls. \\
Calibration and constrained review (E5.2--E5.3, E15--E19) & Draft/refine criteria; optimize tie-breaking or relative review; SummEval, dialogue, WebNLG, BFF and RewardBench. & On 18 held-out SummEval articles, mean coherence correlation was 0.632 (empty rubric), 0.712 (AutoCalibrate adaptation) and 0.733 (guided search). The guided-minus-AutoCalibrate interval was $[-0.061,+0.106]$. Fixed relative-review procedures sometimes helped without a consistent extra benefit from evolved wording. \\
Smaller-model finance search (E29) & Grammar-inspired versus error-guided search with Llama-3.2-3B; BFF correctness and a ConvFinQA positive-control attempt. & BFF balanced accuracy rose from 47.2\% to 57.9--63.6\% across four searches. All nominal paired intervals excluded zero, but the two seeds shared one split; format recovery explained a substantial part of the gain. ConvFinQA did not confirm replication. \\
\bottomrule
\end{tabular}
\caption{High-level summary of our prompt and workflow optimization experiments. IDs identify the internal experiment series, not a common evaluation protocol. Synthetic data, different benchmarks, single-split pilots and different metrics must not be pooled into one improvement estimate.}
\label{tab:janys-evolution}
\end{table*}

The progression was diagnostic: weak held-out gains from broad search motivated narrower error feedback; imperfect transfer motivated memory-preserving lesson lists and stronger controls; task and model sensitivity motivated qualitative-evaluation and smaller-model finance pilots. Positive cases do not identify a generally superior evolution strategy. In E29, corrections to readable verdicts and recovery from invalid outputs both contributed. Fresh grouped splits and fixed-format controls are needed to distinguish these effects. Compare a learned rubric with its original prompt and a fixed procedure under the same output format, inference budget and test split; test transfer separately from local repair.'''
apply('J16','INSERT','Very last manuscript section: after confidence protocol appendix',
      '\\end{document}',marked('J16','INSERT',evolution)+'\n\\end{document}',
      ['reports/evolution-taxonomy.html','reports/e29-llama-finance-evolution.html','reports/summeval-search-methods.html',
       'https://arxiv.org/abs/2309.13308','https://arxiv.org/abs/2507.19457','https://aclanthology.org/2023.emnlp-main.153/','https://arxiv.org/abs/2507.10326'],evolution)

NEW_BIB = r'''@misc{janys_autocalibrate2023,
  title={Calibrating LLM-Based Evaluator},
  author={Liu, Yuxuan and Yang, Tianchi and Huang, Shaohan and Zhang, Zihan and Huang, Haizhen and Wei, Furu and Deng, Weiwei and Sun, Feng and Zhang, Qi},
  year={2023}, eprint={2309.13308}, archivePrefix={arXiv},
  url={https://arxiv.org/abs/2309.13308}
}
@misc{janys_gepa2025,
  title={{GEPA}: Reflective Prompt Evolution Can Outperform Reinforcement Learning},
  author={Agrawal, Lakshya A and Tan, Shangyin and Soylu, Dilara and Ziems, Noah and Khare, Rishi and Opsahl-Ong, Krista and Singhvi, Arnav and Shandilya, Herumb and Ryan, Michael J and Jiang, Meng and Potts, Christopher and Sen, Koushik and Dimakis, Alexandros G. and Stoica, Ion and Klein, Dan and Zaharia, Matei and Khattab, Omar},
  year={2025}, eprint={2507.19457}, archivePrefix={arXiv},
  url={https://arxiv.org/abs/2507.19457}
}
@inproceedings{janys_geval2023,
  title={{G}-Eval: {NLG} Evaluation using {GPT}-4 with Better Human Alignment},
  author={Liu, Yang and Iter, Dan and Xu, Yichong and Wang, Shuohang and Xu, Ruochen and Zhu, Chenguang},
  booktitle={Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing},
  year={2023}, pages={2511--2522}, publisher={Association for Computational Linguistics},
  doi={10.18653/v1/2023.emnlp-main.153}, url={https://aclanthology.org/2023.emnlp-main.153/}
}
@misc{janys_grammar2025,
  title={Grammar-Guided Evolutionary Search for Discrete Prompt Optimisation},
  author={Hazman, Muzhaffar and Pham, Minh-Khoi and Soundararajan, Shweta and Mordido, Goncalo and Custode, Leonardo and Lynch, David and Cruciata, Giorgio and Shi, Yucheng and Song, Hongmeng and Chao, Wang and Yue, Pan and Milenovic, Aleksandar and Agapitos, Alexandros},
  year={2025}, eprint={2507.10326}, archivePrefix={arXiv},
  url={https://arxiv.org/abs/2507.10326}, note={Accepted at ECAI 2025}
}
'''
apply('J17','REPLACE','Bibliography: add the four method references','\\bibliography{refs}',
      '\\bibliography{janys_base_refs,janys_refs}',
      ['Primary paper metadata verified on arXiv and ACL Anthology'],NEW_BIB)
(OUT/'janys_refs.bib').write_text(NEW_BIB)
paper = paper.replace(r'\todo{cite}', r'\todo{Keyu: verify the Granite-3.3-8B model citation}')
paper = paper.replace(r'\owner{\todo{owner}}', r'\owner{\todo{Team: assign the stakeholder-section owner}}')
(OUT/'janys_draft.tex').write_text(paper)
(OUT/'main_original.tex').write_text(BASE)
(OUT/'janys_changes.diff').write_text(''.join(difflib.unified_diff(
    BASE.splitlines(keepends=True),paper.splitlines(keepends=True),
    fromfile='main.tex (downloaded original)',tofile='janys_draft.tex (proposal)')))

original_bib = (SOURCE/'refs.bib').read_text()
duplicates = list(re.finditer(r'@inproceedings\{goel2025great,.*?^\}', original_bib, re.S | re.M))
assert len(duplicates) == 2
duplicate = duplicates[1]
(OUT/'janys_base_refs.bib').write_text(original_bib[:duplicate.start()] + original_bib[duplicate.end():])
record('J17b','REPLACE','refs.bib: remove the second duplicate citation key',
       duplicate.group(),
       '% Delete this second goel2025great entry. Keep the more complete first entry at original refs.bib line 177.\n'
       '% The review draft uses janys_base_refs.bib (a corrected copy), so the original refs.bib can remain unchanged during review.',
       ['Downloaded Overleaf refs.bib: duplicate goel2025great at lines 177 and 518'],
       original_bib[:duplicate.start()].count('\n')+1)

for name in ['refs.bib','acl.sty','acl_natbib.bst']:
    shutil.copy2(SOURCE/name, OUT/name)
shutil.copytree(SOURCE/'figures', OUT/'figures', dirs_exist_ok=True)
for name in ['confidence_transfer','confidence_calibration','error_overlap']:
    for ext in ['pdf','png','svg']:
        shutil.copy2(ROOT/f'output/pdf/janys-confidence-figures/{name}.{ext}',OUT/f'janys_{name}.{ext}')

manifest = dict(source_sha256=hashlib.sha256(BASE.encode()).hexdigest(),
                source_project='https://www.overleaf.com/project/6b0509ff28f1eb01a537a714',
                manuscript_changes=changes, new_model_calls=0,
                source_inputs=['experiments/cross_benchmark/results/confidence_panel/summary.json',
                               'experiments/cross_benchmark/results/weighted_disagreement/summary.json',
                               'experiments/cross_benchmark/results/own_confidence_calibration/summary.json'])
(OUT/'edit_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')

fragments = [f"% {c['id']} {c['action']} | {c['location']}\n% FIND: {c['anchor'].replace(chr(10),' ')}\n{c['latex']}\n" for c in changes]
(OUT/'janys_edit_blocks.tex').write_text('% Copy individual blocks into main.tex at the stated anchors.\n\n'+'\n\n'.join(fragments))

groups = [
    ('1. Narrative and setup',['J00','J01','J02','J03','J04','J04b','J05','J05b','J06a','J06']),
    ('2. Shared-error checks',['J07']),
    ('3. Main results and figures',['J08a','J08','J09','J10','J11']),
    ('4. Discussion and responsibilities',['J12','J12b','J13','J14']),
    ('5. Appendices and citations',['J15','J16','J17','J17b']),
]
cards=[]
for heading, ids in groups:
    parts=[f'<section><h2>{html.escape(heading)}</h2>']
    for c in changes:
        if c['id'] not in ids:continue
        cls=c['action'].lower()
        source_name = 'refs.bib' if c['id']=='J17b' else 'main.tex'
        source_line=f"Original {source_name} line {c['source_line']}" if c['source_line'] else 'Anchor in the marked draft'
        ev=[]
        for e in c['evidence']:
            href=e if e.startswith('http') else str(ROOT/e)
            ev.append(f'<a href="{html.escape(href,quote=True)}">{html.escape(e)}</a>')
        parts.append(f'''<article class="{cls}"><div class="tag">{c['id']} · {c['action']}</div>
<h3>{html.escape(c['location'])}</h3><p class="where">{source_line}</p>
<details><summary>Exact location / text to find</summary><pre>{html.escape(c['anchor'])}</pre></details>
<details><summary>Complete draft text / LaTeX to insert</summary><pre>{html.escape(c['latex'])}</pre></details>
<details><summary>Evidence</summary><ul>{''.join('<li>'+s+'</li>' for s in ev)}</ul></details></article>''')
    parts.append('</section>');cards.extend(parts)
guide='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Janys · Overleaf edit guide</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f7fa;color:#202733;font:16px/1.55 system-ui,sans-serif}main{max-width:1060px;margin:auto;padding:32px 24px}h1{font-size:34px;line-height:1.1}h2{margin-top:38px;font-size:24px}h3{font-size:19px;margin:8px 0}.lead{font-size:19px;max-width:900px}.legend{display:flex;gap:10px;flex-wrap:wrap;margin:20px 0}.legend span,.tag{font-size:13px;font-weight:750;border-radius:4px;padding:5px 9px}.blue{background:#eaf2ff;color:#1559ad}.orange{background:#fff0e3;color:#a64b00}.red{background:#feeceb;color:#b42318}.where{font-size:13px;color:#667080}a{color:#1559ad}article{background:white;border:1px solid #dbe1e8;border-left:5px solid #1559ad;padding:18px 21px;margin:12px 0;border-radius:7px}article.replace{border-left-color:#a64b00}article.verify{border-left-color:#b42318}.insert .tag{color:#1559ad}.replace .tag{color:#a64b00}.verify .tag{color:#b42318}summary{cursor:pointer;font-weight:600;padding:7px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.6 ui-monospace,monospace;background:#f6f8fa;padding:14px;border-radius:5px}figure{background:white;padding:14px;margin:20px 0}img{width:100%;height:auto}.notice{padding:18px;background:#fff1e6;border-left:4px solid #a64b00}.links a{display:inline-block;margin-right:18px;font-weight:650}.checks{background:#fff3f2;border:1px solid #efc8c6;padding:16px 22px}li{margin:7px 0}@media print{details{display:block}main{max-width:none}article{break-inside:avoid}}
</style><main><h1>Janys edits: manuscript draft</h1>
<p class="lead">Read the marked manuscript PDF for the full prose in context. Use the J-numbers below to locate each insertion, replacement and unresolved check in the source.</p>
<div class="legend"><span class="blue">BLUE · Insert</span><span class="orange">ORANGE · Replace</span><span class="red">RED · Verify before submission</span></div>
<p class="links"><a href="janys_draft.pdf">Read the marked manuscript</a><a href="janys_draft.tex">Annotated source</a><a href="janys_edit_blocks.tex">Individual edit blocks</a><a href="janys-overleaf-draft.zip">Complete package</a></p>
<div class="notice"><strong>Three claims stay separate.</strong> Weak confidence predicts strong errors. Adding it to an existing detector has a small average AUROC gain and no established extra recall at 20% review. All judges remain overconfident on average.</div>
<div class="checks"><strong>Checks still open</strong><ul><li>J04b: confirm the jointly owned overlap-analysis judge pool.</li><li>J11: reconcile Section 6.4's scope and compare signals at matched targets, budgets and costs.</li><li>J13: saved Jev outputs contradict 97% coverage; owner to reconcile original claim (see verification audit).</li><li>J15: recover per-run sampling settings; defaults are not verified launch parameters.</li></ul></div>
<figure><img src="janys_confidence_transfer.svg" alt="Confidence transfer AUROC"><figcaption>Insert in §6.1. Confidence-only, whole-cohort AUROC; not the fitted five-fold estimator.</figcaption></figure>
<figure><img src="janys_confidence_calibration.svg" alt="Matched one-point calibration and frequency bins"><figcaption>Insert in §6.3. Top and bottom share identical one-point buckets across 0–100%.</figcaption></figure>
'''+''.join(cards)+'''<p>These are proposed edits to the named portions of the paper, not a verification of every result in the original manuscript. New model calls: 0.</p></main></html>'''
(OUT/'edit-guide.html').write_text(guide)
(OUT/'README.txt').write_text('Janys manuscript review draft\n\nOpen edit-guide.html or janys_draft.pdf.\nBlue=insert; orange=replace; red=verification still needed.\nThe original main.tex is not overwritten. Compile janys_draft.tex to view the proposed edits in context.\nCopy accepted blocks at the documented anchors; add janys_refs.bib to the bibliography.\nUpload janys_draft.tex, janys_base_refs.bib, janys_refs.bib and the two janys_confidence_*.pdf figures to the existing project root.\nThe corrected janys_base_refs.bib removes the duplicate goel2025great entry from a copy of refs.bib. Original files remain unchanged.\nThe standalone package includes the ACL style files and original figure assets for local compilation.\nSet JanysMarkupfalse only after resolving red checks; inherited coauthor draft notes remain.\n')
print(f'{len(changes)} marked changes written to {OUT}')
