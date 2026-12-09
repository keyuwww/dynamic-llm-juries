"""Offline paper figures: saved confidence transfer and own-verdict calibration.

Run with Python, numpy and matplotlib. No model calls; rebin cached calibration calls.
The visual style follows belief_staircase.pdf and fig_budget.pdf in the paper.
"""
import csv
import hashlib
import json
from pathlib import Path
import zipfile
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "output/pdf/janys-confidence-figures"
SOURCES = {
    "transfer": HERE / "results/confidence_panel/summary.json",
    "calibration": HERE / "results/own_confidence_calibration/summary.json",
}
OBSERVATIONS = HERE / "results/own_confidence_calibration/observations.csv"
BLUE, ORANGE, GREEN = "#2A78D6", "#EB6834", "#1BAF7A"
INK, AXIS, GRID = "#1F2328", "#5B6470", "#E3E6EA"
COLORS = {
    "qwen3.5-4b": BLUE,
    "qwen3.5-9b": "#0D366B",
    "gpt-oss-20b": "#934BA8",
    "gpt-oss-120b": ORANGE,
    "nemotron3-nano-30b": "#6250D6",
    "nemotron3-super-120b": GREEN,
    "qwen3.6-35b-a3b": "#59899E",
    "deepseek-v3.1": "#E87BA4",
}
BENCHMARKS = [
    ("bffpair", "BFF Finance"),
    ("judgebench", "JudgeBench"),
    ("alpacafarm", "AlpacaFarm"),
    ("mtbhuman", "MT-Bench Human"),
    ("rb2", "RewardBench 2"),
]
METHODS = [
    ("qwen3.5-4b", "Qwen3.5-4B", BLUE),
    ("gpt-oss-20b", "GPT-OSS-20B", COLORS["gpt-oss-20b"]),
    ("pool_rank", "7-judge pool", GREEN),
    ("target_own", "Strong judge (own)", ORANGE),
]


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 7,
        "axes.labelsize": 7.4, "axes.titlesize": 7.4,
        "xtick.labelsize": 6.4, "ytick.labelsize": 6.4,
        "legend.fontsize": 6.6, "text.color": INK,
        "axes.labelcolor": INK, "axes.edgecolor": AXIS,
        "xtick.color": AXIS, "ytick.color": AXIS,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .7, "grid.color": GRID,
        "grid.linewidth": .55, "axes.axisbelow": True,
        "lines.linewidth": 1.3, "lines.markersize": 3.4,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "xtick.major.width": .65, "ytick.major.width": .65,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "savefig.facecolor": "white", "figure.facecolor": "white",
    })


def save(fig, name):
    # Keep a fixed full-text-width canvas so the two exports have matching fonts.
    fig.canvas.draw()
    for ext in ("pdf", "svg", "png"):
        kw = {"dpi": 300} if ext == "png" else {}
        fig.savefig(OUT / f"{name}.{ext}", **kw)
    plt.close(fig)


def write_csv(name, rows):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def transfer_figure(data):
    results = {r["bench"]: r for r in data["results"]}
    fig, ax = plt.subplots(figsize=(6.3, 2.65))
    fig.subplots_adjust(left=.087, right=.992, bottom=.23, top=.81)
    x = np.arange(len(BENCHMARKS))
    width = .18
    rows = []
    for j, (key, label, color) in enumerate(METHODS):
        values = [results[b]["signals"][key] for b, _ in BENCHMARKS]
        means = np.array([v["auc"] for v in values])
        lo = np.array([v["ci"][0] for v in values])
        hi = np.array([v["ci"][1] for v in values])
        assert np.all((0 <= lo) & (lo <= means) & (means <= hi) & (hi <= 1))
        at = x + (j - 1.5) * width
        ax.bar(at, means, width=width*.83, color=color, label=label, zorder=2)
        ax.errorbar(at, means, yerr=np.array([means-lo, hi-means]),
                    fmt="none", ecolor=INK, elinewidth=.7, capsize=1.8,
                    capthick=.8, zorder=3)
        for px, val, upper in zip(at, means, hi):
            ax.text(px, upper+.018, f"{val:.2f}", ha="center", va="bottom", fontsize=5.8)
        for (bench, name), val, lower, upper in zip(BENCHMARKS, means, lo, hi):
            r = results[bench]
            rows.append(dict(benchmark=name, benchmark_id=bench, target=r["target"],
                items=r["n"], source_groups=r["groups"], target_errors=r["errors"],
                signal=key, auroc=float(val), ci_lower=float(lower), ci_upper=float(upper)))
    ax.set_ylim(0, 1.02)
    ax.set_yticks([0, .25, .5, .75, 1], ["0", "0.25", "0.50", "0.75", "1.00"])
    ax.set_ylabel("Strong-judge error AUROC")
    ax.set_xlim(-.55, 4.55)
    ax.set_xticks(x, [f"{name}\n$n$ = {results[b]['n']:,}" for b, name in BENCHMARKS])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.grid(axis="y")
    ax.axhline(.5, color=AXIS, lw=.85, ls=(0, (3, 2)), zorder=4)
    handles, labels = ax.get_legend_handles_labels()
    handles.append(Line2D([], [], color=AXIS, lw=.85, ls=(0, (3, 2))))
    labels.append("Chance (0.50)")
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.54, .995),
               ncol=3, frameon=False, columnspacing=1.7, handlelength=1.6,
               handletextpad=.6, labelspacing=.5)
    save(fig, "confidence_transfer")
    write_csv("confidence_transfer.csv", rows)


def confidence_bins(rows):
    """Shared one-point buckets for the calibration points and frequency bars."""
    groups = defaultdict(list)
    for r in rows:
        confidence = float(r["confidence"])
        assert 0 <= confidence <= 100 and confidence == int(confidence)
        groups[int(confidence)].append(r)
    bins = []
    for score, values in sorted(groups.items()):
        bins.append(dict(bin_lower=score-.5, bin_upper=score+.5,
                         bin_label=f"[{score-.5:g},{score+.5:g})",
                         n=len(values),
                         confidence=float(score),
                         correctness=100*float(np.mean([int(r["correct"]) for r in values]))))
    assert sum(b["n"] for b in bins) == len(rows)
    return bins


def calibration_figure(data, observations):
    fig = plt.figure(figsize=(6.3, 4.8))
    outer = fig.add_gridspec(2, 4, left=.082, right=.974, top=.855, bottom=.135,
                            wspace=.30, hspace=.69)
    exported = []
    histogram_rows = []
    for i, result in enumerate(data["results"]):
        row, col = divmod(i, 4)
        inner = outer[row, col].subgridspec(2, 1, height_ratios=[3.6, 1], hspace=.13)
        ax = fig.add_subplot(inner[0])
        hist = fig.add_subplot(inner[1], sharex=ax)
        color = COLORS[result["judge"]]
        bins = confidence_bins(observations[result["judge"]])
        assert sum(b["n"] for b in bins) == result["n"] == 3722
        mean_c = sum(b["n"] * b["confidence"] for b in bins) / result["n"]
        mean_a = sum(b["n"] * b["correctness"] for b in bins) / result["n"]
        assert abs(mean_c-result["confidence"]) < 1e-8
        assert abs(mean_a-result["accuracy"]) < 1e-8
        assert result["confidence"] > result["accuracy"]
        supported = [b for b in bins if b["n"] >= 20]
        sparse = [b for b in bins if b["n"] < 20]
        ax.plot([0,100], [0,100], color=AXIS, lw=.75, ls=(0,(3,2)), alpha=.8)
        ax.plot([b["confidence"] for b in supported], [b["correctness"] for b in supported],
                "o-", color=color, lw=1.05, markersize=2.7, clip_on=False)
        if sparse:
            ax.plot([b["confidence"] for b in sparse], [b["correctness"] for b in sparse],
                    "o", color=color, markerfacecolor="white", markeredgewidth=.65,
                    markersize=2.7, clip_on=False, zorder=4)
        title = result["name"]
        ax.set_title(f"({chr(97+i)}) {title}", loc="left", pad=29, fontsize=6.6)
        def roc_auc_score(y, scores):
            pos = np.array(scores)[np.array(y)==1]
            neg = np.array(scores)[np.array(y)==0]
            return float(np.mean((pos[:,None]>neg[None,:]) + .5*(pos[:,None]==neg[None,:])))
        judge_rows = observations[result["judge"]]
        benches = sorted({r["bench"] for r in judge_rows})
        auc = np.mean([roc_auc_score([int(r["correct"]) for r in judge_rows if r["bench"]==b], [float(r["confidence"]) for r in judge_rows if r["bench"]==b]) for b in benches])
        subtitle = f"Conf. {mean_c:.1f}% / acc. {mean_a:.1f}%\nOwn-correctness AUROC {auc:.3f}"
        ax.text(0, 1.055, subtitle,
                transform=ax.transAxes, fontsize=5.7, color=AXIS)
        ax.set_xlim(-1, 101)  # Padding keeps endpoint markers and bars visible.
        ax.set_ylim(0, 103)
        ax.set_yticks([0, 50, 100])
        ax.grid(axis="y")
        ax.tick_params(axis="x", bottom=False, labelbottom=False)
        if col != 0:
            ax.tick_params(axis="y", labelleft=False)
        # Reuse the curve's exact buckets: every occupied bar has one point above.
        centers = np.arange(101)
        counts = np.zeros(101, dtype=int)
        for b in bins:
            counts[int(b["confidence"])] = b["n"]
        assert counts.sum() == result["n"]
        frequencies = 100*counts/result["n"]
        assert frequencies.max() <= 60
        hist.bar(centers, frequencies, width=.72, color=color, alpha=.65)
        hist.set_ylim(0, 65)
        hist.set_yticks([0,60])
        hist.set_xticks([0,50,100])
        hist.tick_params(labelsize=5.5, pad=1.5, length=2)
        if col != 0:
            hist.tick_params(axis="y", labelleft=False)
        hist.text(84, 63, f"{counts.max():,}", ha="right", va="top", fontsize=5.4, color=AXIS)
        for center, count, frequency in zip(centers, counts, frequencies):
            histogram_rows.append(dict(judge=result["judge"], model=result["name"],
                                       confidence=int(center), n=int(count),
                                       fraction_percent=float(frequency)))
        for b in bins:
            exported.append(dict(judge=result["judge"], model=result["name"], **b,
                                 fraction_percent=100*b["n"]/result["n"]))
    handles = [
        Line2D([], [], color=AXIS, lw=.85, ls=(0,(3,2)), label="Perfect calibration"),
        Line2D([], [], color=AXIS, marker="o", ls="none", markerfacecolor="white",
               markersize=3.5, label="Fewer than 20 calls"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.54, 1.0),
               ncol=2, frameon=False, columnspacing=2.0, handlelength=2.0)
    fig.text(.015, .55, "Observed correctness (%)", rotation=90, ha="center", va="center", fontsize=7.4)
    fig.text(.54, .025, "Stated confidence (%)", ha="center", fontsize=7.4)
    fig.text(.54, .078, "Shared 1-point bins: each accuracy point matches the bar directly below",
             ha="center", fontsize=5.7, color=AXIS)
    fig.text(.54, .055, "Bars: uniform 1-point buckets; height = share of calls (%); labels = largest count",
             ha="center", fontsize=5.7, color=AXIS)
    name = "confidence_calibration"
    save(fig, name)
    write_csv(name+"_bins.csv", exported)
    write_csv(name+"_histogram.csv", histogram_rows)


LATEX = r"""% Upload the two PDFs into the project's figures/ folder.
% Both are designed for full text width in the ACL two-column layout.
\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{figures/confidence_transfer.pdf}
  \caption{\textbf{Weak-judge confidence predicts strong-judge errors.}
  AUROC of stated uncertainty from two individual observers, the seven-observer
  pool, and the strong judge itself, on the same all-eight-valid cohort.
  Pool scores average within-observer uncertainty percentile ranks; no classifier
  is fitted. Bars show point estimates (labels rounded to two decimals); whiskers
  are pointwise 95\% source-group bootstrap intervals (2,000 replicates).
  The dashed line marks chance. The target is GPT-OSS-120B on BFF Finance,
  MT-Bench Human and RewardBench~2, Qwen3.6-35B-A3B on JudgeBench, and
  DeepSeek-V3.1 on AlpacaFarm. Pairwise items are counted as errors if the target
  is wrong in either presentation order, with uncertainty averaged across orders;
  RewardBench~2 uses single-answer errors. $n$ denotes items, not independent
  source questions. These whole-cohort estimates do not use a 20\% review cutoff
  and are distinct from the grouped cross-validated combination study.}
  \label{fig:confidence-transfer}
\end{figure*}

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{figures/confidence_calibration.pdf}
  \caption{\textbf{Stated confidence overstates each judge's own correctness.}
  Each panel pools 3,722 calls, weighting calls equally. Both presentation orders count separately. Accuracy points and frequency bars use identical one-point buckets across 0--100\%; hollow points have fewer than 20 calls, empty buckets have no accuracy estimate, and lines join supported bins. Lower strips show call percentages on a common scale; labels give the largest bucket's count. Subtitles show mean confidence, accuracy, and own-correctness AUROC averaged equally across five benchmarks (chance: 0.5). AUROC describes ranking, not probability calibration. Pooling can hide benchmark differences.}
  \label{fig:confidence-calibration}
\end{figure*}

"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    style()
    data = {k:json.loads(p.read_text()) for k,p in SOURCES.items()}
    assert sum(r["n"] for r in data["transfer"]["results"]) == 2328
    assert sum(data["calibration"]["benchmark_calls_per_judge"].values()) == 3722
    for r in data["transfer"]["results"]:
        assert data["calibration"]["benchmark_items"][r["bench"]] == r["n"]
    transfer_figure(data["transfer"])
    observations = defaultdict(list)
    with OBSERVATIONS.open() as f:
        for row in csv.DictReader(f):
            observations[row["judge"]].append(row)
    fixture = [dict(confidence=c, correct=1) for c in [0,50,55,90,90,99,100]]
    assert [(b["confidence"],b["n"]) for b in confidence_bins(fixture)] == [(0,1),(50,1),(55,1),(90,2),(99,1),(100,1)]
    calibration_figure(data["calibration"], observations)
    (OUT / "figures.tex").write_text(LATEX)
    manifest = {
        "new_model_calls": 0,
        "source_sha256": {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in [*SOURCES.values(), OBSERVATIONS]},
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "style_reference": ["Overleaf figures/belief_staircase.pdf", "Overleaf figures/fig_budget.pdf"],
        "font": "DejaVu Sans (embedded TrueType in PDF)",
        "matplotlib": matplotlib.__version__,
        "notes": ["Saved model calls; calibration bins recomputed from cached records; no new calls.",
                  "AUROC: whole-cohort, source-group bootstrap, no fitted classifier.",
                  "Calibration: own same-call correctness, equal weight per call, descriptive.",
                  "Shared one-point buckets centered on integer scores 0-100 for points and bars.",
                  "Full linear 0-100 confidence range; frequency bars show percent of all calls.",
                  "Histogram: uniform one-point buckets centered on integer scores 0-100; common y scale."]}
    (OUT / "provenance.json").write_text(json.dumps(manifest, indent=2)+"\n")
    (OUT / "README.txt").write_text(
        "Paper confidence figures\n\n"
        "Upload confidence_transfer.pdf and confidence_calibration.pdf into Overleaf's figures/ folder.\n"
        "Paste the corresponding figure* blocks from figures.tex into sections 6.1 and 6.3.\n"
        "Calibration retains the full linear 0-100% confidence range with shared one-point bins.\n"
        "PDFs contain vector graphics and embedded fonts; PNGs are 300-dpi previews; SVGs remain editable.\n"
        "Style matches the paper's existing sans-serif figures, gridlines and blue/orange/green palette.\n"
        "The colors of Qwen3.5-4B and GPT-OSS-20B match across both new figures.\n"
        "In the transfer plot orange denotes the target's own signal (target varies by benchmark).\n\n"
        "No model calls. No modification to historical results or the Overleaf project.\n"
        "CSV files contain exact plotted values; provenance.json records input hashes.\n"
        "Calibration bins with fewer than 20 calls are hollow and excluded from connecting lines.\n"
        "Both calibration points and frequency bars use the same one-point buckets centered at scores 0-100.\n"
        "Empty bins are omitted. Identical scores are never divided into arbitrary groups.\n"
        "Each accuracy point uses exactly the observations counted in its aligned frequency bar.\n"
        "Bars show % of all 3,722 calls on a common scale for every judge; labels give the largest-bucket count.\n"
        "Whole-cohort AUROCs must not be silently mixed with the separate five-fold fitted-model results.\n\n"
        "Rebuild from repository root: python experiments/cross_benchmark/build_paper_confidence_figures.py\n"
        "Requires numpy and matplotlib.\n")
    with zipfile.ZipFile(OUT / "overleaf-confidence-figures.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(OUT.iterdir()):
            if p.is_file() and p.suffix != ".zip" and not p.name.startswith("confidence_calibration_high_confidence"):
                z.write(p, p.name)
        z.write(Path(__file__), "build_paper_confidence_figures.py")
    print(OUT)


if __name__ == "__main__":
    main()
