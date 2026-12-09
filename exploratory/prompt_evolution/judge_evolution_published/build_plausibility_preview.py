"""Render the approved planning documents and figures locally, without model calls."""
import base64
import hashlib
import html
import json
from pathlib import Path
import re
from study_inspirations import BLURB, TABLE
from search_visuals import render as search_diagrams
from prompt_annotation import render as annotated_prompt
from split_visual import render as split_diagram
from method_palette import COLORS

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLANS = HERE / "plans"
FIGURES = PLANS / "figures"
PLAN = json.loads((PLANS / "plausibility_pilot.json").read_text())
METHODS = {"Original 9B": COLORS['original'], "Greedy": COLORS['greedy'], "Beam": COLORS['beam'],
           "GEPA-style": COLORS['pareto'], "Original 120B": COLORS['expert']}
DOMAINS = ["BFF-Bench", "Corrected MT-Bench"]
figures = {}
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": "#354b62", "font.size": 9})


def save(fig, name, caption):
    fig.savefig(FIGURES / (name + ".png"), dpi=145, bbox_inches="tight")
    fig.savefig(FIGURES / (name + ".svg"), bbox_inches="tight")
    plt.close(fig)
    png = (FIGURES / (name + ".png")).read_bytes()
    figures[name] = (base64.b64encode(png).decode(), caption)


def template(name, titles, ylabel, xlabel, caption, categorical=False):
    fig, axes = plt.subplots(1, len(titles), figsize=(11, 3.1), layout="constrained")
    for ax, title in zip(axes, titles):
        ax.set_title(title, weight="bold")
        ax.set_ylabel(ylabel)
        ax.set_xlabel(xlabel)
        ax.grid(axis="y", alpha=.14)
        ax.text(.5, .48, "Awaiting pilot measurements", transform=ax.transAxes,
                ha="center", va="center", color="#63788a", backgroundcolor="white")
        if categorical:
            ax.set_xticks(range(5), METHODS, rotation=32, ha="right")
            ax.set_xlim(-.6, 4.6)
            for tick, color in zip(ax.get_xticklabels(), METHODS.values()):
                tick.set_color(color)
        if name == "learning-template":
            ax.set_xlim(0, 1536)
        if name == "paired-effects-template":
            ax.set_ylim(-10, 10)
            ax.axhline(0, ls="--", color="#bbb", zorder=0)
            ax.set_xticks(range(3), list(METHODS)[1:4])
            ax.set_xlim(-.5, 2.5)
        else:
            ax.set_ylim(0, 100)
    save(fig, name, caption)


for name, metric in [("baseline-searched-template", "Balanced accuracy (%)"),
                     ("ordinary-accuracy-template", "Accuracy (%)")]:
    template(name, [*DOMAINS, "Equal-weight domain mean"], metric, "",
             "Planned bars show the original controls and median searched scores. Points show the three search seeds. All five conditions await matched test measurements.", True)
template("learning-template", DOMAINS, "Best validation balanced accuracy (%)",
         "Candidate judge calls", "Trace each strategy at matched evaluation budgets.")
template("paired-effects-template", DOMAINS, "Change from original 9B (pp)", "",
         "Plot seed-level test changes and paired conversation bootstrap intervals. Zero marks the comparison reference.")
template("cost-quality-template", DOMAINS, "Test balanced accuracy (%)",
         "Inference dollars per 1,000 answers", "Plot frozen winners and both paper-prompt controls.")
template("error-profile", ["False acceptance", "False rejection", "Invalid verdict"],
         "Rate (%)", "", "Report each domain separately with class denominators and raw counts.", True)

fig, ax = plt.subplots(figsize=(10, 2.2), layout="constrained")
ax.axis("off")
for i, (heading, body) in enumerate([
        ("Little change", "Validation and test stay near baseline."),
        ("Useful revision", "Validation and frozen test improve."),
        ("Selection overfit", "Validation rises while test stalls.")]):
    ax.text((i+.5)/3, .67, heading, ha="center", fontsize=13, weight="bold")
    ax.text((i+.5)/3, .42, body, ha="center")
save(fig, "possible-outcomes", "Hypotheses for interpretation after the pilot.")
ledger = PLAN["call_ceilings"]
calls = [v for k, v in ledger.items() if k != "total"]
assert sum(calls) == ledger["total"]
fig, ax = plt.subplots(figsize=(9, 3), layout="constrained")
bars = ax.barh(["Search", "Validation", "Frozen test", "Reflection", "9B control", "120B control"],
               calls, color="#278aa5")
ax.bar_label(bars, fmt="%d", padding=4)
ax.set_xlim(0, max(calls)*1.13)
ax.invert_yaxis()
ax.set_xlabel("Planned calls before cache reuse")
save(fig, "planned-call-budget", "29,264 gross calls at the proposed sample sizes.")


def inline(text):
    text = html.escape(text)
    text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)
    return re.sub(r'\[([^\]]+)\]\((https://[^)]+)\)', r'<a href="\2">\1</a>', text)


def chart(name):
    image, caption = figures[name]
    return f'<figure><img alt="{html.escape(caption)}" src="data:image/png;base64,{image}"><figcaption>{caption}</figcaption></figure>'


def paper_prompts():
    source = (HERE / "sources/bff.html").read_text()
    parts = []
    for turn, section in enumerate([3, 4], 1):
        body = source.split(f'<section id="A11.SS{section}"', 1)[1].split("</section>", 1)[0]
        system = re.search(fr'<p id="A11.SS{section}.p2.1"[^>]*>(.*?)</p>', body, re.S)[1]
        prompt = re.search(r'data:text/plain;base64,([^"]+)', body)[1]
        full = html.unescape(re.sub("<[^>]+>", "", system)) + "\n\n" + base64.b64decode(prompt).decode()
        parts.append(f"<details><summary>Original paper prompt · turn {turn}</summary><pre>{html.escape(full)}</pre></details>")
    return "".join(parts)


style = """body{margin:0;background:#f0f4f8;color:#203449;font:16px/1.6 system-ui,sans-serif}
main{max-width:1060px;margin:auto;padding:32px 18px}header,section{background:white;border-radius:14px;padding:24px;margin:16px 0}
h1,h2{line-height:1.2}h1{font-size:clamp(28px,5vw,44px)}h2{color:#194e68}figure{margin:16px 0;padding:12px;border:1px solid #dae4eb;border-radius:8px}
img{width:100%}figcaption,small{color:#53687c}a{color:#166a87}li{margin:.6em 0}summary{cursor:pointer;color:#176781;font-weight:650}pre{white-space:pre-wrap}
.flow{padding:14px;background:#e7f3f4;border-radius:8px;font-weight:650}"""
sections = PLAN["notion_content"].strip().split("\n## ")
parts = [f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Judge evolution · correctness pilot</title><style>{style}</style><main><header><small>AC297r ideas · Proposed experiment</small><h1>Can prompt evolution improve a small correctness judge?</h1>{BLURB}{TABLE}<p>{inline(sections[0])}</p></header>']
for section in sections[1:]:
    heading, body = section.split("\n", 1)
    collapsed = heading in {"What the judge sees", "Data and controls", "Search procedure", "Outcomes and decision"}
    if collapsed:
        parts.append(f'<section><details><summary><h2 style="display:inline">{inline(heading)}</h2></summary>')
    else:
        parts.append(f"<section><h2>{inline(heading)}</h2>")
    for paragraph in ([] if heading == "Search procedure" else body.strip().split("\n\n")):
        lines = paragraph.splitlines()
        if lines[0].startswith("- ") or re.match(r"\d+\. ", lines[0]):
            tag = "ul" if lines[0].startswith("- ") else "ol"
            parts.append(f"<{tag}>")
            for line in lines:
                parts.append("<li>" + inline(re.sub(r"^(- |\d+\. )", "", line)) + "</li>")
            parts.append(f"</{tag}>")
        else:
            parts.append(f"<p>{inline(paragraph)}</p>")
    if heading == "What the judge sees":
        parts.append(paper_prompts())
    if heading == "Search procedure":
        parts.append(search_diagrams())
        parts.append(split_diagram(json.loads((ROOT/PLAN['manifest']).read_text())))
        parts.append(annotated_prompt(json.loads((ROOT/PLAN['manifest']).read_text())))
    if heading == "Proposed figures":
        for name in figures:
            if name != "planned-call-budget":
                parts.append(chart(name))
    if heading == "Calls and cost":
        parts.append(chart("planned-call-budget"))
    parts.append("</details></section>" if collapsed else "</section>")
parts.append(f'<footer><a href="{PLAN["notion_page_url"]}">Notion plan</a> · <a href="../docs/judge_evolution_plausibility_pilot.md">Local protocol</a> · <a href="judge-evolution-baseline.html">Historical pairwise results</a></footer></main></html>')
output = "".join(parts)
for suffix in ["plan", "three-strategy-preview"]:
    (ROOT / "reports" / f"judge-evolution-plausibility-{suffix}.html").write_text(output)
metadata = {"status": "Draft", "matched_baselines": "pending", "figures": list(figures),
            "benchmarks": PLAN["benchmarks"], "methods": PLAN["methods"]}
(PLANS / "preview_metadata.json").write_text(json.dumps(metadata, indent=2)+"\n")
verification = {"status": "Draft", "core_calls": sum(calls), "estimated_cost": PLAN["estimated_cost"],
                "embedded_figures": output.count("<figure>"), "html_sha256": hashlib.sha256(output.encode()).hexdigest()}
(PLANS / "preview_verification.json").write_text(json.dumps(verification, indent=2)+"\n")
