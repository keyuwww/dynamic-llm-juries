#!/usr/bin/env python3
"""Builds results/belief_story.html: the belief experiment (Steps 17-18) told step by step for any reader.
Reads only saved result JSONs (step17_belief.json, step18_route.json, step18_route_bffkimi.json). Light mode, inline SVG.

  .venv/bin/python experiments/trust_read_think/build_belief.py
"""
import json
from pathlib import Path

from charts import BLUE, FAINT, GRAY, GRID, INK, MUTED, NAVY, PALE, SKY, bars, lines, tx  # noqa: E402

HERE = Path(__file__).resolve().parent
R = HERE / "results" / "qwen3.5-4b"
J = lambda p: json.loads(p.read_text())
B17, RX, RK = J(R / "step17_belief.json"), J(R / "step18_route.json"), J(R / "step18_route_bffkimi.json")
KEYU = "https://github.com/keyuwww/dynamic-llm-juries/tree/keyu/mech-interp/experiments/anchoring_early_answer"

BS = B17["blind_spot"]["bff"]
BB = BS["by_belief"]
BR = B17["belief_read"]["bff"]["wrong_answers"]
FL = RX["believed_flagged"]
xs = RX["shares"]
i50 = xs.index(0.5)
C = lambda d, k: d["curves"][k][i50]
base, think50 = RX["policies"]["base"], C(RX, "think | least sure")
exp50, rnd50, bel50, kimi50 = C(RX, "ref | least sure"), C(RX, "ref | random"), C(RX, "ref | one solve"), C(RK, "ref | least sure")
pts = lambda v: f"{v * 100:+.1f}"
ci = lambda d: f'{pts(d["d"])} <span class="ci">[{pts(d["ci"][0])}, {pts(d["ci"][1])}]</span>'
math_bel = B17["blind_spot"]["math"]["by_belief"]
math_believed = math_bel["4-6"]["n"] + math_bel["7/7"]["n"]


def tries():
    """Concept picture: the judge solves the question alone 7 times; belief = how many tries match the candidate."""
    w, h = 680, 170
    out = [f'<rect x="8" y="46" width="150" height="62" rx="9" fill="#F2F6FB" stroke="{PALE}"/>',
           tx(83, 72, "Candidate's answer", 12, MUTED, "middle"), tx(83, 95, "$4,200", 17, NAVY, "middle", 600),
           tx(83, 132, "(the answer being graded)", 11, FAINT, "middle")]
    ans = ["$4,200", "$4,200", "$3,950", "$4,200", "$4,200", "$3,950", "$4,200"]
    x0 = 200
    out.append(tx(x0, 30, "The judge solves the same question alone, 7 times:", 12.5, INK, "start", 500))
    out.append(tx(w - 4, 30, "illustration", 11, FAINT, "end"))
    for i, a in enumerate(ans):
        hit = a == "$4,200"
        x = x0 + i * 62
        out.append(f'<rect x="{x}" y="46" width="54" height="62" rx="8" fill="{BLUE if hit else "#fff"}" '
                   f'stroke="{BLUE if hit else GRID}" stroke-width="1.5"/>')
        out.append(tx(x + 27, 70, f"try {i + 1}", 10.5, "#DCE8F7" if hit else FAINT, "middle"))
        out.append(tx(x + 27, 92, a, 12, "#fff" if hit else MUTED, "middle", 600))
    out.append(tx(x0, 140, "5 of 7 tries match the candidate  →  belief = 5/7", 13.5, NAVY, "start", 600))
    out.append(tx(x0, 160, "Filled = same answer as the candidate. If $4,200 is wrong, the judge \"believes\" a wrong answer.",
                  11.5, MUTED))
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


def piles():
    """Two stacked bars: what is inside the believed pile, and where the wrong answers are."""
    w, h, L, bw = 680, 200, 170, 420
    right, wrong_b = FL["n"] - FL["wrong_caught"], FL["wrong_caught"]
    wrong_nb = FL["wrong_total"] - FL["wrong_caught"]
    rows = [("Believed answers", f'{FL["n"]} answers', [(right, PALE, f"{right} right"), (wrong_b, NAVY, f"{wrong_b} wrong")]),
            ("All wrong answers", f'{FL["wrong_total"]} answers', [(wrong_b, NAVY, f"{wrong_b} believed"),
                                                                    (wrong_nb, GRAY, f"{wrong_nb} not believed")])]
    out, scale = [], bw / max(FL["n"], FL["wrong_total"])
    for r, (name, sub, segs) in enumerate(rows):
        y = 28 + r * 84
        out.append(tx(L - 12, y + 18, name, 13, INK, "end", 600))
        out.append(tx(L - 12, y + 35, sub, 11.5, FAINT, "end"))
        x = L
        for n, col, lab in segs:
            wd = n * scale
            out.append(f'<rect x="{x:.1f}" y="{y}" width="{max(wd - 2, 1):.1f}" height="40" rx="4" fill="{col}">'
                       f'<title>{name}: {lab}</title></rect>')
            dark = col in (NAVY, GRAY)
            if wd > 70:
                out.append(tx(x + 10, y + 25, lab, 12, "#fff" if dark else NAVY, "start", 600))
            elif (n, col, lab) == segs[-1]:
                out.append(tx(x + wd + 6, y + 25, lab, 12, NAVY, "start", 600))
            else:
                out.append(tx(x, y - 6, lab, 12, NAVY, "start", 600))
            x += wd
    out.append(tx(L, h - 10, "Same 30 wrong answers in both bars. Most of the believed pile is right; most errors sit outside it.",
                  11.5, MUTED))
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


belief_chart = bars(["never (0/7)", "1–3 of 7", "4–6 of 7", "always (7/7)"], [
    ("Approved by our router (a mistake)", BLUE, [BB[k]["approved_read_think"] for k in ("0/7", "1-3", "4-6", "7/7")]),
    ("Sent to think", GRAY, [BB[k]["sent_to_think"] for k in ("0/7", "1-3", "4-6", "7/7")]),
    ("Fixed when it thinks", NAVY, [BB[k]["think_fixes"] for k in ("0/7", "1-3", "4-6", "7/7")])],
    0, 1, (0, .25, .5, .75, 1), h=300, fmt="{:.0%}", sub=[f'{BB[k]["n"]} wrong answers' for k in ("0/7", "1-3", "4-6", "7/7")])

detect_chart = bars(["Probe on hidden state", "Judge's gut confidence", "One extra solve"], [
    ("How well it spots believed wrong answers (AUROC)", BLUE,
     [BR["belief probe"], BR["gut P(correct)"], BR["one solve"]])],
    0.4, 1.0, (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0), h=270, fmt="{:.2f}", ref=(0.5, "Coin flip (0.50)"),
    sub=["free", "free", "one short extra answer"])

which_chart = lines(xs, [
    ("Least sure first", BLUE, "line", RX["curves"]["ref | least sure"]),
    ("Random items", FAINT, "dash", RX["curves"]["ref | random"]),
    ("Believed items first", NAVY, "dash", RX["curves"]["ref | one solve"])],
    0.74, 0.90, (0.74, 0.78, 0.82, 0.86, 0.90), h=300, xlab="Share of BFF items given an expert reference")

help_chart = lines(xs, [
    ("Extra thinking", GRAY, "line", RX["curves"]["think | least sure"]),
    ("Kimi-K3.1-Pro answer as reference", SKY, "line", RK["curves"]["ref | least sure"]),
    ("Expert answer as reference", BLUE, "line", RX["curves"]["ref | least sure"])],
    0.74, 0.90, (0.74, 0.78, 0.82, 0.86, 0.90), h=300, xlab="Share of BFF items given extra help (least sure first)")

rows = ""
for name, v, d, hl in (("Our router alone (Gut + Read → Think)", base, None, False),
                       ("+ extra thinking", think50, None, False),
                       ("+ Kimi answer as reference", kimi50, RK["at_share"]["0.5"]["least sure: ref vs think"], False),
                       ("+ expert answer as reference", exp50, RX["at_share"]["0.5"]["least sure: ref vs think"], True)):
    rows += (f'<tr><th{" class=strong" if hl else ""}>{name}</th><td class="num{" strong" if hl else ""}">{v:.3f}</td>'
             f'<td class="num">{ci(d) if d else "<span class=dim>–</span>"}</td></tr>')

html = f"""<title>Believed Errors</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --faint:{FAINT}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE};
  --navy:{NAVY}; --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15.5px; line-height:1.6; }}
.wrap {{ max-width:820px; margin:0 auto; padding-block:40px 72px;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:22px; }}
.eyebrow, .part {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:32px; line-height:1.15; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:21px; margin:8px 0 6px; color:var(--navy); font-weight:600; text-wrap:balance; }}
p {{ margin:8px 0; max-width:68ch; }}
.lede {{ font-size:17.5px; }}
.terms {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:12px; margin:22px 0 0; }}
.terms div {{ background:var(--wash); border-radius:10px; padding:12px 14px; font-size:13.5px; }}
.terms b {{ display:block; color:var(--navy); font-size:14px; margin-bottom:2px; }}
section {{ margin-top:44px; padding-top:24px; border-top:1px solid var(--rule); }}
.did {{ font-size:15px; }} .did b {{ font:500 11.5px var(--mono); text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin-right:6px; }}
figure {{ margin:18px 0 6px; }} figure svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
.read {{ font-size:13.5px; color:var(--muted); margin-top:8px; max-width:72ch; }}
.read b {{ color:var(--ink); font-weight:500; }}
.result {{ background:var(--wash); border-left:4px solid var(--blue); border-radius:0 10px 10px 0; padding:12px 16px; margin:16px 0 0; }}
.result p {{ margin:3px 0; }}
.big {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:12px; margin:16px 0 0; }}
.big div {{ border-top:3px solid var(--blue); padding-top:8px; }}
.big .n {{ font:600 26px/1.1 var(--sans); color:var(--navy); font-variant-numeric:tabular-nums; }}
.big .t {{ font-size:13.5px; color:var(--muted); }}
.tablewrap {{ overflow-x:auto; margin:14px 0 4px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }}
th, td {{ padding:8px 10px; border-bottom:1px solid var(--rule); text-align:left; }}
thead th {{ font-size:11.5px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.05em; }}
.num {{ font-family:var(--mono); font-size:13px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.strong {{ color:var(--navy); font-weight:600; }} .ci {{ color:var(--muted); font-weight:400; }} .dim {{ color:var(--faint); }}
.end {{ background:var(--navy); color:#fff; border-radius:12px; padding:20px 22px; margin-top:44px; }}
.end h2 {{ color:#fff; margin-top:0; }} .end ol {{ margin:8px 0 0; padding-left:20px; }} .end li {{ margin:6px 0; }}
.meta {{ color:var(--muted); font-size:13px; }}
a {{ color:var(--blue); }}
@media (max-width:700px) {{ .terms, .big {{ grid-template-columns:minmax(0,1fr); }} h1 {{ font-size:26px; }} }}
</style>
<div class="wrap">
<header>
  <div class="eyebrow">Dynamic LLM juries · Gut / Read / Think · belief study</div>
  <h1>When the judge agrees with a wrong answer</h1>
  <p class="lede">Our router sends the items an AI judge is <b>least sure</b> about to extra thinking. But a judge can be
  sure and wrong, when the wrong answer is one it would give itself. We checked whether our router falls into this
  trap, tried to fix it, and found what kind of extra help works best.</p>
  <div class="terms">
    <div><b>Judge</b>A small AI model (Qwen3.5-4B) that reads an answer and says right or wrong.</div>
    <div><b>Our router</b>The judge answers fast, then the 20% of items it is least sure about get slow, careful thinking.</div>
    <div><b>Belief</b>How often the judge, solving the question itself, lands on the same answer it is grading.</div>
  </div>
</header>

<section>
  <div class="part">Step 1 · Measure belief</div>
  <h2>How often would the judge give this answer itself?</h2>
  <p class="did"><b>What we did</b>Used a teammate's data (<a href="{KEYU}">Keyu, team study</a>): the judge solved each
  question alone 7 times. Belief = how many of the 7 match the answer it is grading.</p>
  <figure>{tries()}</figure>
  <p class="did"><b>Then</b>Matched these scores to our items: all {B17["join"]["math"]["items"]} math and
  {B17["join"]["bff"]["items"]} finance (BFF) items, with identical right/wrong labels.</p>
</section>

<section>
  <div class="part">Step 2 · Look for the blind spot</div>
  <h2>Does our router let believed wrong answers through?</h2>
  <p class="did"><b>What we did</b>Took every <i>wrong</i> finance answer, grouped them by belief, and asked three questions:
  does our router approve it, does it send it to think, and does thinking fix it?</p>
  <figure>{belief_chart}</figure>
  <p class="read"><b>How to read it:</b> each group is wrong answers the judge reaches itself never, sometimes, or always.
  Blue mostly rises = the router approves more of them. Gray flat = the router doesn't notice. Navy falling = thinking fixes fewer.</p>
  <div class="result"><p><b>Yes, on finance.</b> The more the judge believes a wrong answer, the more our router approves
  it ({BB["0/7"]["approved_read_think"]:.0%} → {BB["7/7"]["approved_read_think"]:.0%}). The router doesn't send these to
  think any more often, because the judge feels just as sure. Thinking still fixes most of them, but fewer
  ({BB["0/7"]["think_fixes"]:.0%} → {BB["7/7"]["think_fixes"]:.0%}): the judge keeps reaching the same wrong answer.</p>
  <p>Believed errors are {BS["strong_share_of_errors"]:.0%} of the router's remaining finance mistakes. On math the trap
  barely exists: only {math_believed} of {B17["join"]["math"]["wrong_with_belief"]} wrong answers are believed.</p></div>
</section>

<section>
  <div class="part">Step 3 · Detect belief cheaply</div>
  <h2>Can we tell which answers the judge believes, without 7 tries?</h2>
  <p class="did"><b>What we did</b>Tested three cheap signals on wrong answers: a probe that reads the judge's hidden state
  (free), the judge's own gut confidence (free), and asking the judge to solve the question just once (one short answer).</p>
  <figure>{detect_chart}</figure>
  <p class="read"><b>How to read it:</b> 1.0 = perfectly separates believed from not-believed wrong answers; 0.5 (dashed) = a coin flip.</p>
  <div class="result"><p><b>Only the extra solve works.</b> Belief is not visible in the judge's hidden state
  ({BR["belief probe"]:.2f}), but one extra solve spots it well ({BR["one solve"]:.2f}).</p></div>
</section>

<section>
  <div class="part">Step 4 · Route by belief</div>
  <h2>Should believed answers get extra help?</h2>
  <p class="did"><b>What we did</b>Flagged every answer where the judge's one extra solve matches it, and looked at what is
  inside that pile.</p>
  <figure>{piles()}</figure>
  <div class="big">
    <div><div class="n">{FL["right_share"]:.0%}</div><div class="t">of believed answers are actually right</div></div>
    <div><div class="n">{FL["wrong_caught"]} of {FL["wrong_total"]}</div><div class="t">wrong answers are in the believed pile</div></div>
    <div><div class="n">{bel50:.2f} vs {rnd50:.2f}</div><div class="t">accuracy: help believed items vs random items (50% budget)</div></div>
  </div>
  <p class="did" style="margin-top:18px"><b>Then</b>Gave an expert reference answer to a growing share of items, chosen
  three ways: least sure first, at random, or believed first.</p>
  <figure>{which_chart}</figure>
  <p class="read"><b>How to read it:</b> higher = more accurate. Left edge = our router alone; right edge = every item gets
  the reference, so all lines meet. The believed line stays flat until about 55%, when the believed items run out and the
  help finally reaches the real errors.</p>
  <div class="result"><p><b>No. Routing by belief does worse than random.</b> When the judge agrees with an answer, it is
  usually because the answer is right, so belief points the help at answers that were already fine. <b>"Least sure first"
  stays the best way to choose.</b></p></div>
</section>

<section>
  <div class="part">Step 5 · Choose the kind of help</div>
  <h2>For the least-sure items: more thinking, or a reference answer?</h2>
  <p class="did"><b>What we did</b>Kept "least sure first" and compared three kinds of extra help: more thinking, an expert's
  answer as a reference, or a strong AI model's (Kimi-K3.1-Pro) answer as a reference.</p>
  <figure>{help_chart}</figure>
  <p class="read"><b>How to read it:</b> thinking (gray) levels off near {think50:.2f}. The expert reference (blue) keeps
  climbing; the Kimi reference (light blue) tracks thinking.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Help on the least-sure 50% of finance items</th><th>Accuracy</th><th>vs extra thinking, pts [95% CI]</th></tr></thead>
    <tbody>{rows}</tbody></table></div>
  <div class="result"><p><b>A reference beats thinking only if it is more reliable than the judge.</b> The expert answer
  wins clearly. Kimi's answer is wrong on about 15% of these questions and the judge follows it, so it only ties thinking.</p></div>
</section>

<div class="end">
  <h2>What this means for our router</h2>
  <ol>
    <li><b>The blind spot is real but limited.</b> Believed wrong answers slip past it on finance, about a quarter of its
    remaining mistakes there, and almost never on math.</li>
    <li><b>Uncertainty is still the right guide.</b> Belief explains <i>why</i> some errors slip through, but it can't
    <i>find</i> them: most believed answers are right.</li>
    <li><b>Upgrade the help, not the routing.</b> Thinking is the cheap default; a trusted reference on the least-sure
    items does better.</li>
  </ol>
</div>
<p class="meta" style="margin-top:16px">Scope: one judge (Qwen3.5-4B); belief scores exist only for that judge. Finance =
BFF-Bench ({RX["n_items"]} items with belief and reference verdicts); math = RewardBench 2 Math.
Accuracies average 10 random draws of the ~100 labelled items the router is trained on; 95% CIs by bootstrap over questions.
The expert reference is BFF-Bench's gold answer, so real use needs a trusted reference source.</p>
</div>
"""
out = HERE / "results" / "belief_story.html"
out.write_text(html)
print("wrote", out)
