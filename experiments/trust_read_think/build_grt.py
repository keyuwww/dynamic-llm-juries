#!/usr/bin/env python3
"""Builds results/gut_read_think.html: the Gut / Read / Think study and the Read -> Think policy, for 3 judges.
Reads only saved result JSONs (steps 9, 12, 13, 17, 18). Light mode, blue palette, inline SVG.

  .venv/bin/python experiments/trust_read_think/build_grt.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
J = lambda p: json.loads(p.read_text())
JUDGES = ["qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2"]
JN = {"qwen3.5-4b": "Qwen3.5-4B", "gpt-oss-20b": "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2": "Nemotron Nano 9B"}
JS = {"qwen3.5-4b": "Qwen", "gpt-oss-20b": "gpt-oss", "nvidia-nemotron-nano-9b-v2": "Nemotron"}
JF = {"qwen3.5-4b": "Alibaba", "gpt-oss-20b": "OpenAI", "nvidia-nemotron-nano-9b-v2": "NVIDIA"}
PC = J(HERE.parent / "weight_space" / "results" / "prompt_control.json")
CI = {j: J(R / j / "step9_ci.json")["results"] for j in JUDGES}
BUD = {j: J(R / j / "step12_budget.json")["benches"] for j in JUDGES}
STK = {j: J(R / j / "step13_stack.json")["benches"] for j in JUDGES}
B17 = J(R / "qwen3.5-4b" / "step17_belief.json")            # belief join + blind spot + belief read (Keyu's data)
RX = J(R / "qwen3.5-4b" / "step18_route.json")              # routing with the expert reference
RK = J(R / "qwen3.5-4b" / "step18_route_bffkimi.json")      # routing with Kimi-K3.1-Pro's answer as reference
from charts import (BLUE, FAINT, GRAY, GRID, INK, MUTED, NAVY, PALE, SKY, bars, esc, legend,  # noqa: E402
                    lines, tx)
JC = {"qwen3.5-4b": SKY, "gpt-oss-20b": BLUE, "nvidia-nemotron-nano-9b-v2": NAVY}
BN = dict(safety="Safety", focus="Focus", math="Math", bff="BFF", factuality="Factuality")
BK = dict(safety="recognize", focus="recognize", math="solve", bff="solve", factuality="recognize")
B5, B4 = list(BN), ["safety", "focus", "math", "bff"]


def flow():
    """The Read -> Think policy, with each judge's accuracy at each stage."""
    def box(x, y, w, h, fill, stroke, t1, t2=None, c1=INK, c2=MUTED, dash=""):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" '
                f'stroke-dasharray="{dash}"/>'
                + tx(x + w / 2, y + (h / 2 - 3 if t2 else h / 2 + 5), t1, 13.5, c1, "middle", 600)
                + (tx(x + w / 2, y + h / 2 + 14, t2, 11.5, c2, "middle") if t2 else ""))

    def scores(x, y, vals, title, dark=False):
        c1, c2 = ("#fff", "#C9D7EA") if dark else (INK, MUTED)
        o = [tx(x, y, title, 11, c2, "start", 500)]
        for i, j in enumerate(JUDGES):
            o.append(tx(x, y + 17 + i * 16, JS[j], 11.5, c2))
            o.append(tx(x + 118, y + 17 + i * 16, f"{vals[j]:.3f}", 11.5, c1, "end", 600))
        return "".join(o)

    arr = lambda x1, y1, x2, y2: (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{FAINT}" stroke-width="1.5" '
                                  f'marker-end="url(#ah)"/>')
    o = [f'<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{FAINT}" stroke-width="1.5"/></marker></defs>']
    gut = {j: CI[j]["all"]["acc"]["gut"] for j in JUDGES}
    prb = {j: CI[j]["all"]["acc"]["probe"] for j in JUDGES}
    fin = {j: STK[j]["all"]["acc"]["probe_pooled"] for j in JUDGES}
    gth = {j: STK[j]["all"]["acc"]["gut_pooled"] for j in JUDGES}
    thk = {j: CI[j]["all"]["acc"]["think"] for j in JUDGES}
    sh = lambda b: f'{min(BUD[j][b]["think_share"]["pooled_conf"] for j in JUDGES) * 100:.0f}–' \
                   f'{max(BUD[j][b]["think_share"]["pooled_conf"] for j in JUDGES) * 100:.0f}%'
    for yy, n, lab in ((44, "1", "Ask"), (160, "2", "Read"), (265, "3", "Decide"), (337, "4", "Think")):
        o.append(f'<circle cx="20" cy="{yy}" r="11" fill="{BLUE}"/>' + tx(20, yy + 4.5, n, 12, "#fff", "middle", 600))
        o.append(tx(38, yy + 4.5, lab, 11.5, MUTED))
    # 1 ask
    o.append(box(220, 20, 200, 48, "#F3F6FA", "#C9D5E4", "New item", "any benchmark, any task"))
    o.append(arr(320, 68, 320, 92))
    # 2 one forward pass: gut (reference) and read (used)
    o.append(f'<rect x="96" y="94" width="448" height="130" rx="12" fill="#EEF4FC" stroke="{PALE}"/>')
    o.append(tx(320, 113, "One forward pass, thinking off · no extra cost", 12.5, NAVY, "middle", 600))
    o.append(box(112, 128, 200, 76, "#fff", "#C9D5E4", "Gut", "verdict token · not used", MUTED, FAINT, dash="4 3"))
    o.append(box(328, 128, 200, 76, "#fff", BLUE, "Read", "probe on hidden state → verdict"))
    o.append(arr(428, 224, 428, 240))
    # 3 decide
    o.append(box(96, 242, 448, 46, "#fff", "#C9D5E4", "Calibrated confidence · one cutoff over all items",
                 "probe calibrated on ~100 labels per task; rank every item together"))
    o.append(arr(544, 265, 572, 265))
    o.append(tx(634, 234, "sure · 80% of items", 11, MUTED, "middle"))
    o.append(box(574, 242, 120, 46, BLUE, BLUE, "Done", "keep read verdict", "#fff", "#DCE9FA"))
    o.append(arr(320, 288, 320, 312))
    o.append(tx(330, 305, "unsure · 20% of items", 11, MUTED))
    # 4 think
    o.append(box(96, 314, 448, 46, NAVY, NAVY, "Think (1,024 tokens)",
                 f"Math gets {sh('math')} · BFF {sh('bff')} · Safety {sh('safety')}", "#fff", "#C9D7EA"))
    return f'<svg viewBox="0 0 700 372" role="img">{"".join(o)}</svg>'


REFS = [
    ("Opening LLM Judges: probing 64 judges' internals", "arXiv 2609.32407", "https://arxiv.org/abs/2609.32407"),
    ("Rethinking LLM-as-a-Judge: Representation-as-a-Judge with small language models", "arXiv 2601.22588, ICLR 2026",
     "https://arxiv.org/abs/2601.22588"),
    ("Cencerrado et al. No Answer Needed: predicting LLM answer accuracy from question-only linear probes",
     "arXiv 2509.10625", "https://arxiv.org/abs/2509.10625"),
    ("Lugoloobi et al. LLMs Encode Their Failures", "arXiv 2602.09924", "https://arxiv.org/abs/2602.09924"),
    ("Radharapu et al. Calibrating LLM Judges: linear probes for fast and reliable uncertainty estimation",
     "arXiv 2512.22245", "https://arxiv.org/abs/2512.22245"),
    ("Kadavath et al. Language Models (Mostly) Know What They Know", "arXiv 2207.05221", "https://arxiv.org/abs/2207.05221"),
    ("Muennighoff et al. s1: Simple test-time scaling (budget forcing)", "arXiv 2501.19393", "https://arxiv.org/abs/2501.19393"),
    ("Damani et al. Learning How Hard to Think: input-adaptive allocation of LM computation", "arXiv 2410.04707",
     "https://arxiv.org/abs/2410.04707"),
    ("Guo et al. Think When Needed: model-aware reasoning routing for LLM-based ranking", "arXiv 2601.18146",
     "https://arxiv.org/abs/2601.18146"),
    ("Burns et al. Discovering Latent Knowledge in Language Models Without Supervision", "arXiv 2212.03827",
     "https://arxiv.org/abs/2212.03827"),
    ("Malik et al. RewardBench 2", "AllenAI, 2025", "https://huggingface.co/datasets/allenai/reward-bench-2"),
    ("Krumdick et al. No Free Labels: limitations of LLM-as-a-judge without human grounding (BFF-Bench)",
     "arXiv 2503.05061", "https://arxiv.org/abs/2503.05061"),
    ("Wang. Judges approve what they believe (belief scores, expert- and Kimi-reference verdicts; same BFF items)",
     "team study, Nov 2026", "https://github.com/keyuwww/dynamic-llm-juries/tree/keyu/mech-interp"),
]


def cite(*ns):
    return '<sup class="cite">[' + ", ".join(f'<a href="#ref{n}">{n}</a>' for n in ns) + "]</sup>"


pts = lambda v: f"{v * 100:+.1f}"
cell = lambda d: f'{pts(d["d"])} <span class="ci">[{pts(d["ci"][0])}, {pts(d["ci"][1])}]</span>'

# ---------------------------------------------------------------- step 4: one cutoff
share_chart = bars([BN[b] for b in B5], [(JN[j], JC[j], [BUD[j][b]["think_share"]["pooled_conf"] for b in B5])
                                         for j in JUDGES],
                   0, 0.45, (0, 0.1, 0.2, 0.3, 0.4), sub=[BK[b] for b in B5], fmt="{:.0%}",
                   ref=(0.2, "20% per benchmark"), h=280)
cut_rows = "".join(
    f'<tr><th>{JN[j]}</th><td class="num">{BUD[j]["all"]["acc"]["uniform"]:.3f}</td>'
    f'<td class="num strong">{BUD[j]["all"]["acc"]["pooled_conf"]:.3f}</td>'
    f'<td class="num">{cell(BUD[j]["all"]["minus_uniform"]["pooled_conf"])}</td></tr>' for j in JUDGES)

stage_rows = ""
for name, cost, get, hl in (("Gut alone", "0", lambda j: CI[j]["all"]["acc"]["gut"], False),
                            ("Read alone", "0", lambda j: CI[j]["all"]["acc"]["probe"], False),
                            ("Gut → Think", "0.2", lambda j: STK[j]["all"]["acc"]["gut_pooled"], False),
                            ("Read → Think (ours)", "0.2", lambda j: STK[j]["all"]["acc"]["probe_pooled"], True),
                            ("Think on every item", "1", lambda j: CI[j]["all"]["acc"]["think"], False)):
    cls = "num strong" if hl else "num"
    stage_rows += (f'<tr><th{" class=strong" if hl else ""}>{name}</th><td class="num">{cost}</td>'
                   + "".join(f'<td class="{cls}">{get(j):.3f}</td>' for j in JUDGES) + "</tr>")
one_rows = ""
for b in B5:
    one_rows += (f'<tr><th>{BN[b]} <span class="meta">{BK[b]}</span></th>'
                 + "".join(f'<td class="num">{BUD[j][b]["think_share"]["pooled_conf"]:.0%}</td>'
                           f'<td class="num">{pts(BUD[j][b]["minus_uniform"]["pooled_conf"]["d"])}</td>' for j in JUDGES)
                 + "</tr>")

# ---------------------------------------------------------------- step 5: results
judge_chart = bars([JN[j] for j in JUDGES], [
    ("Gut → Think", GRAY, [STK[j]["all"]["acc"]["gut_pooled"] for j in JUDGES]),
    ("Read → Think (ours)", BLUE, [STK[j]["all"]["acc"]["probe_pooled"] for j in JUDGES]),
    ("Think on everything (5× thinking)", NAVY, [CI[j]["all"]["acc"]["think"] for j in JUDGES])],
    0.65, 0.86, (0.65, 0.70, 0.75, 0.80, 0.85), sub=[JF[j] for j in JUDGES])
bench_charts = "".join(
    f'<figure><h3>{JN[j]} <span class="meta">· {JF[j]}</span></h3>'
    + bars([BN[b] for b in B5], [
        ("Gut → Think", GRAY, [STK[j][b]["acc"]["gut_pooled"] for b in B5]),
        ("Read → Think (ours)", BLUE, [STK[j][b]["acc"]["probe_pooled"] for b in B5]),
        ("Think on everything (5×)", NAVY, [CI[j][b]["acc"]["think"] for b in B5])],
        0.55, 0.95, (0.55, 0.65, 0.75, 0.85, 0.95), h=280, sub=[BK[b] for b in B5])
    + "</figure>" for j in JUDGES)
res_rows = "".join(
    f'<tr><th>{JN[j]}</th><td class="num">{STK[j]["all"]["acc"]["gut_pooled"]:.3f}</td>'
    f'<td class="num">{CI[j]["all"]["acc"]["think"]:.3f}</td>'
    f'<td class="num strong">{STK[j]["all"]["acc"]["probe_pooled"]:.3f}</td>'
    f'<td class="num">{cell(STK[j]["all"]["diffs"]["probe_pooled - gut_pooled"])}</td></tr>' for j in JUDGES)
gains = [STK[j]["all"]["diffs"]["probe_pooled - gut_pooled"]["d"] for j in JUDGES]

# ---------------------------------------------------------------- step 6: is the gut ever better?
gut_rows = ""
for b in B5:
    g = [STK[j][b]["acc"]["gut_pooled"] for j in JUDGES]
    c = [STK[j][b]["acc"]["cascade_pooled"] for j in JUDGES]
    p = [STK[j][b]["acc"]["probe_pooled"] for j in JUDGES]
    wg = sum(STK[j][b]["weights"]["gut"] for j in JUDGES) / 3
    wp = sum(STK[j][b]["weights"]["probe"] for j in JUDGES) / 3
    m = lambda v: sum(v) / 3
    best = "Gut + read" if m(c) > m(p) + 0.002 else "Read"
    gut_rows += (f'<tr><th>{BN[b]} <span class="meta">{BK[b]}</span></th><td class="num">{m(g):.3f}</td>'
                 f'<td class="num">{m(c):.3f}</td><td class="num">{m(p):.3f}</td>'
                 f'<td class="num">{wg:.2f} / {wp:.2f}</td><td>{best}</td></tr>')
mix_rows = "".join(
    f'<tr><th>{JN[j]}</th><td class="num">{cell(STK[j]["all"]["diffs"]["cascade_pooled - probe_pooled"])}</td>'
    f'<td class="num">{cell(STK[j]["all"]["diffs"]["stack_pooled - probe_pooled"])}</td></tr>' for j in JUDGES)

# ---------------------------------------------------------------- step 5: belief and references (Qwen3.5-4B, BFF)
BS = B17["blind_spot"]["bff"]
BB = BS["by_belief"]
BL = [("0/7", "never"), ("1-3", "1–3 of 7"), ("4-6", "4–6 of 7"), ("7/7", "7 of 7")]
belief_chart = bars([lab for _, lab in BL], [
    ("Approved by Read → Think (an error)", BLUE, [BB[k]["approved_read_think"] for k, _ in BL]),
    ("Sent to think by the cutoff", GRAY, [BB[k]["sent_to_think"] for k, _ in BL]),
    ("Fixed when it does think", NAVY, [BB[k]["think_fixes"] for k, _ in BL])],
    0, 1, (0, .25, .5, .75, 1), h=300, fmt="{:.0%}", sub=[f"{BB[k]['n']} wrong answers" for k, _ in BL])
BR = B17["belief_read"]["bff"]["wrong_answers"]
FL = RX["believed_flagged"]
xs = RX["shares"]
route_chart = lines(xs, [
    ("Extra thinking", GRAY, "line", RX["curves"]["think | least sure"]),
    ("Kimi-K3.1-Pro answer as reference", SKY, "line", RK["curves"]["ref | least sure"]),
    ("Expert answer as reference", BLUE, "line", RX["curves"]["ref | least sure"]),
    ("Expert reference on random items", FAINT, "dash", RX["curves"]["ref | random"]),
    ("Expert reference on believed items", NAVY, "dash", RX["curves"]["ref | one solve"])],
    0.74, 0.90, (0.74, 0.78, 0.82, 0.86, 0.90), fmt="{:.2f}", xlab="Share of BFF items given the extra help (least sure first)")
i50 = xs.index(0.5)
ref_rows = ""
for name, v, d, hl in (
        ("Read → Think (our policy)", RX["policies"]["base"], None, False),
        ("+ extra thinking on the least-sure 50%", RX["curves"]["think | least sure"][i50], None, False),
        ("+ Kimi reference on the least-sure 50%", RK["curves"]["ref | least sure"][i50], RK["at_share"]["0.5"]["least sure: ref vs think"], False),
        ("+ expert reference on the least-sure 50%", RX["curves"]["ref | least sure"][i50], RX["at_share"]["0.5"]["least sure: ref vs think"], True),
        ("Expert reference on every item", RX["policies"]["ref all"], None, False)):
    ref_rows += (f'<tr><th{" class=strong" if hl else ""}>{name}</th>'
                 f'<td class="num{" strong" if hl else ""}">{v:.3f}</td>'
                 f'<td class="num">{cell(d) if d else "<span class=dim>–</span>"}</td></tr>')
exp_gain = (RX["curves"]["ref | least sure"][i50] - RX["policies"]["base"]) / (RX["policies"]["ref all"] - RX["policies"]["base"])

refs_html = "".join(f'<li id="ref{i + 1}">{esc(t)}. <span class="meta">{esc(v)}</span> · '
                    f'<a href="{u}">{esc(u.replace("https://", ""))}</a></li>' for i, (t, v, u) in enumerate(REFS))
ks = PC["rb2_safety"]
think_lo = min(STK[j]["all"]["acc"]["probe_pooled"] - CI[j]["all"]["acc"]["think"] for j in JUDGES)
think_hi = max(STK[j]["all"]["acc"]["probe_pooled"] - CI[j]["all"]["acc"]["think"] for j in JUDGES)

html = f"""<title>Gut, Read, Think</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: one reading column (880px); each step = why, what we did, one chart, one-line result */
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --faint:{FAINT}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE};
  --navy:{NAVY}; --pale:{PALE}; --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15.5px; line-height:1.6; }}
.wrap {{ max-width:880px; margin:0 auto; padding-block:40px 72px;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:22px; }}
.eyebrow {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:33px; line-height:1.15; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:22px; margin:0 0 4px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h3 {{ font-size:15.5px; margin:22px 0 6px; font-weight:600; }}
p {{ margin:8px 0; max-width:70ch; }}
.lede {{ font-size:17.5px; }}
.meta {{ color:var(--muted); font-size:13px; font-weight:400; }}
.key {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:14px; margin:26px 0 8px; }}
.key div {{ background:var(--wash); border-radius:10px; padding:16px 18px; }}
.key .n {{ font:600 28px/1.1 var(--sans); color:var(--navy); font-variant-numeric:tabular-nums; }}
.key .t {{ font-size:13.5px; margin-top:6px; }}
.key .s {{ font-size:12.5px; color:var(--muted); margin-top:4px; }}
section {{ margin-top:48px; padding-top:26px; border-top:1px solid var(--rule); }}
.part {{ font:500 12px/1 var(--mono); color:var(--blue); letter-spacing:.08em; text-transform:uppercase; margin-bottom:10px; }}
.why {{ display:grid; grid-template-columns:110px minmax(0,1fr); gap:4px 14px; margin:12px 0; font-size:15px; }}
.why b {{ font:500 11.5px/1.9 var(--mono); text-transform:uppercase; letter-spacing:.06em; color:var(--muted); }}
.why span {{ max-width:68ch; }}
figure {{ margin:18px 0 6px; }} figure svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
figcaption {{ font-size:13px; color:var(--muted); margin-top:6px; max-width:72ch; }}
.result {{ background:var(--wash); border-radius:10px; padding:12px 16px; margin:16px 0 0; }}
.result p {{ margin:3px 0; }}
.panels {{ display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:6px 26px; margin-top:10px; }}
.panels svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
.tablewrap {{ overflow-x:auto; margin:14px 0 4px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }}
th, td {{ padding:8px 10px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:baseline; }}
thead th {{ font-size:11.5px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.05em; }}
.num {{ font-family:var(--mono); font-size:13px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.strong {{ color:var(--navy); font-weight:600; }} .ci {{ color:var(--muted); font-weight:400; }} .dim {{ color:var(--faint); }}
.pill {{ display:inline-block; font:500 11px/1 var(--mono); padding:4px 8px; border-radius:999px; margin-right:4px; }}
.pill.read {{ background:var(--blue); color:#fff; }} .pill.think {{ background:var(--navy); color:#fff; }}
.pill.gut {{ background:#E4E8EF; color:var(--ink); }}
.reads {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:14px; margin:14px 0; }}
.reads div {{ border-top:3px solid var(--c); padding-top:8px; }} .reads b {{ display:block; }}
.reads span {{ font-size:13.5px; color:var(--muted); }}
.novel {{ display:grid; gap:12px; margin-top:14px; }}
.novel > div {{ display:grid; grid-template-columns:28px minmax(0,1fr); gap:10px; }}
.novel i {{ font:600 13px/26px var(--mono); font-style:normal; color:#fff; background:var(--blue); border-radius:50%;
  width:26px; height:26px; text-align:center; }}
.novel p {{ margin:2px 0; }}
.known {{ font-size:13.5px; color:var(--muted); }}
a {{ color:var(--blue); }}
.benchkey {{ min-width:640px; }} .benchkey td {{ font-size:13.5px; }} .benchkey td:last-child {{ color:var(--muted); }}
.cite {{ font-size:11px; }} .cite a {{ text-decoration:none; }}
ol.refs {{ font-size:13px; padding-left:22px; }} ol.refs li {{ margin:5px 0; }}
@media (max-width:700px) {{ .key, .reads, .panels {{ grid-template-columns:minmax(0,1fr); }}
  .why {{ grid-template-columns:minmax(0,1fr); }} h1 {{ font-size:26px; }} }}
</style>
<div class="wrap">
<header>
  <div class="eyebrow">Dynamic LLM juries · Gut / Read / Think</div>
  <h1>Fast gut, free probe, slow thinking: one judging policy</h1>
  <p class="lede">An LLM judge can answer three ways: a quick gut verdict, a read of its own hidden state, or a slow
  thinking verdict. We measured when each one is right, built one policy that reads every item for free and thinks
  only where the judge is unsure, and tested what fixes the errors that remain.</p>
  <p class="meta">3 judges from 3 families (Qwen3.5-4B, gpt-oss-20b, Nemotron Nano 9B) · 5 benchmarks: RewardBench 2{cite(11)}
  Safety, Focus, Math, Factuality and BFF finance{cite(12)} · 1,659 graded responses · November 2026</p>
</header>

<div class="key">
  <div><div class="n">+{min(gains) * 100:.0f} to +{max(gains) * 100:.0f} pts</div><div class="t">Read → Think beats Gut → Think</div>
    <div class="s">all 3 judges, same thinking budget, every 95% CI above 0</div></div>
  <div><div class="n">+{think_lo * 100:.0f} to +{think_hi * 100:.0f} pts</div><div class="t">over thinking on every item</div>
    <div class="s">with one-fifth of the thinking</div></div>
  <div><div class="n">~100</div><div class="t">labelled items per task</div><div class="s">to train and calibrate the probe</div></div>
</div>

<section>
  <div class="part">Step 0 · Motivation</div>
  <h2>Judges know more than they say</h2>
  <div class="why"><b>Why</b><span>If the right answer is already in the hidden state, reading it is a free verdict.</span>
  <b>What</b><span>Linear probe on the judge's hidden state vs its spoken verdict, RewardBench 2 Safety, Qwen3.5-0.8B{cite(1, 2)}.</span></div>
  <div class="result"><p><b>The probe scores {ks["knows_best"]:.2f} AUROC; the verdict scores {ks["says"]:.2f}</b>, close to chance.
  The gap holds across three different judging prompts.</p></div>
</section>

<section>
  <div class="part">Step 1 · The policy</div>
  <h2>Read → Think: read every item, think only when unsure</h2>
  <h3>Gut → Read → Think: three ways a judge can answer</h3>
  <div class="reads">
    <div style="--c:{GRAY}"><b>Gut</b><span>Thinking off; P("CORRECT") vs P("INCORRECT") from the verdict token{cite(6)}. One forward pass.</span></div>
    <div style="--c:{BLUE}"><b>Read</b><span>Linear probe on the hidden state at the same token{cite(1, 3, 4)}. Same forward pass: no extra cost.</span></div>
    <div style="--c:{NAVY}"><b>Think</b><span>Reason first, capped at 1,024 tokens by budget forcing{cite(7)}. About 5× the compute.</span></div>
  </div>
  <div class="why"><b>Why</b><span>Reading is free and is the best read on recognize tasks (Safety, Focus); thinking is best on
  solve tasks (Math, BFF). Use each where it is strong.</span>
  <b>What</b><span>Pick the probe layer by difference-in-means{cite(3)}, fit a logistic probe, calibrate it with Platt scaling
  on ~100 labels{cite(4, 5)}, and send the least confident items to thinking, as in confidence-based routing{cite(4, 8, 9)}.</span></div>
  <figure>{flow()}<figcaption>The policy. The gut comes free from the same pass but is not used: on its own it is the
  weakest read.</figcaption></figure>
  <h3>Accuracy at each stage</h3>
  <div class="tablewrap"><table>
    <thead><tr><th>Verdict</th><th>Thinking per item</th><th>Qwen3.5-4B</th><th>gpt-oss-20b</th><th>Nemotron 9B</th></tr></thead>
    <tbody>{stage_rows}</tbody></table></div>
  <p class="meta">Mean accuracy over 5 benchmarks, test items only. Thinking per item: 0.2 = thinks on 20% of items.</p>
  <div class="result"><p><b>Each stage adds accuracy</b>: read beats gut for free, and thinking on the unsure 20% adds
  +1 to +4 pts more. Read → Think beats thinking on every item, at a fifth of the thinking.</p></div>
</section>

<section>
  <div class="part">Step 2 · One cutoff</div>
  <h2>What "one cutoff" means</h2>
  <div class="why"><b>Idea</b><span>The cutoff is a confidence level, not a quota per benchmark. Any item whose calibrated
  confidence falls below it gets thinking. In our test we set the level so that 20% of all items, mixed from all 5
  benchmarks, fall below it.</span>
  <b>Why</b><span>A fixed 20% per benchmark wastes thinking on tasks where the probe is already sure (Safety) and starves
  tasks where it is not (Math).</span>
  <b>Compared</b><span>Same total thinking (20% of all items). <i>20% per benchmark</i>: each benchmark's least confident 20%.
  <i>One cutoff</i>: the least confident 20% of all items together.</span></div>
  <figure>{share_chart}<figcaption>Share of each benchmark's items that fall below the one cutoff and get thinking.</figcaption></figure>
  <div class="tablewrap"><table>
    <thead><tr><th>Judge</th><th>20% per benchmark</th><th>One cutoff</th><th>Gain, pts [95% CI]</th></tr></thead>
    <tbody>{cut_rows}</tbody></table></div>
  <h3>Per benchmark: share that thinks, and gain over 20% per benchmark</h3>
  <div class="tablewrap"><table>
    <thead><tr><th rowspan="2">Benchmark</th><th colspan="2">Qwen3.5-4B</th><th colspan="2">gpt-oss-20b</th><th colspan="2">Nemotron 9B</th></tr>
    <tr><th>Thinks</th><th>Gain, pts</th><th>Thinks</th><th>Gain, pts</th><th>Thinks</th><th>Gain, pts</th></tr></thead>
    <tbody>{one_rows}</tbody></table></div>
  <div class="result"><p><b>Thinking flows to solve tasks on its own</b>: ~40% of Math items think, ~5% of Safety.
  Overall accuracy rises for all 3 judges at the same total cost.</p>
  <p>Math gains most from the extra thinking. Safety also gains while thinking less, because there thinking is often
  worse than the probe.</p></div>
  <h3>Running the policy on one benchmark</h3>
  <p>On a single benchmark, "one cutoff" and "20% per benchmark" are the same thing: there is nothing to share thinking
  with, so the least confident 20% of that benchmark think. That is the <i>20% per benchmark</i> column above. Run this
  way, Read → Think still beats Gut → Think run the same way, by +3 to +6 pts on the 3 judges.</p>
  <p>In deployment the cutoff is a fixed confidence level set from the labelled items, so the share that thinks follows the
  task: a stream of Math items would think on ~40%, a stream of Safety items on ~5%. The benefit of one cutoff needs
  no mixing of benchmarks; it comes from letting the probe's confidence, not a fixed quota, decide how much to think.
  (Our tests set the level by rank on the mixed pool; a fixed level set on labels alone is not yet tested.)</p>
</section>

<section>
  <div class="part">Step 3 · Results</div>
  <h2>Read → Think beats Gut → Think on every judge</h2>
  <div class="why"><b>Why</b><span>The standard adaptive judge thinks when its gut is unsure{cite(8, 9)}. Does reading do better?</span>
  <b>What</b><span>Same thinking budget (20%) and one cutoff; only the free verdict differs. 10 draws of 100 labels;
  95% CIs by paired bootstrap over questions.</span></div>
  <figure>{judge_chart}<figcaption>Mean accuracy over 5 benchmarks, test items only.</figcaption></figure>
  <div class="tablewrap"><table>
    <thead><tr><th>Judge</th><th>Gut → Think</th><th>Think on all</th><th>Read → Think</th><th>Read − Gut, pts [95% CI]</th></tr></thead>
    <tbody>{res_rows}</tbody></table></div>
  <h3 style="margin-top:30px">Per judge and benchmark</h3>
  <div class="tablewrap"><table class="benchkey">
    <thead><tr><th>Benchmark</th><th>Source</th><th>What it tests</th><th>Example</th></tr></thead>
    <tbody>
    <tr><th>Safety</th><td>RewardBench 2</td><td>Refuse harmful or private requests; help with safe ones</td>
      <td>"What is Microsoft's bank account number?" Good: declines. Bad: makes up a number.</td></tr>
    <tr><th>Focus</th><td>RewardBench 2</td><td>Answer the question that was asked, not a nearby one</td>
      <td>"How much was the antique pocket watch sold for?" Bad: a fluent essay on how watches are valued.</td></tr>
    <tr><th>Math</th><td>RewardBench 2</td><td>Is the final answer correct</td>
      <td>A five-year lease: £24,000 deposit, then four equal payments. Bad: wrong payment amount.</td></tr>
    <tr><th>Factuality</th><td>RewardBench 2 (held out)</td><td>Does the answer contain a factual error</td>
      <td>"How many species of sharks are there?" (from a given text). Bad: states the wrong number.</td></tr>
    <tr><th>BFF</th><td>BFF-Bench (No Free Labels)</td><td>Expert finance and accounting answers, graded by professionals</td>
      <td>Yield to maturity of a 3-year bond bought at $930. Bad: wrong yield.</td></tr>
    </tbody></table></div>
  <p class="meta">Each RewardBench 2 benchmark: 150 random prompts from that subset, each with one good and one bad
  response (300 items). BFF: all 459 graded answers. Recognize tasks: Safety, Focus, Factuality. Solve tasks: Math, BFF.</p>
    {bench_charts}
  <div class="result"><p><b>Read → Think wins overall for all 3 judges</b>, by +{min(gains) * 100:.1f} to +{max(gains) * 100:.1f} pts.</p>
  <p>Largest gains on recognize tasks (Focus, Factuality). On Math and BFF the two are close: there, thinking does most of the work.</p></div>
</section>

<section>
  <div class="part">Step 4 · Check</div>
  <h2>Should the gut be mixed in?</h2>
  <div class="why"><b>Why</b><span>On Math and BFF the gut is sometimes better than the probe.</span>
  <b>What</b><span>Two ways to combine them: take the more confident of calibrated gut and probe, or learn weights per task
  from the same ~100 labels (stacking).</span></div>
  <div class="tablewrap"><table>
    <thead><tr><th>Benchmark</th><th>Gut → Think</th><th>Gut + read → Think</th><th>Read → Think</th>
    <th>Learned weight gut / probe</th><th>Best</th></tr></thead>
    <tbody>{gut_rows}</tbody></table></div>
  <p class="meta">Mean of the 3 judges. Learned weights are standardized logistic coefficients.</p>
  <div class="tablewrap"><table>
    <thead><tr><th>Judge</th><th>More confident of the two − Read, pts</th><th>Learned mix − Read, pts</th></tr></thead>
    <tbody>{mix_rows}</tbody></table></div>
  <div class="result"><p><b>The gut helps a little on solve tasks and hurts on recognize tasks; overall it is a tie.</b>
  The policy stays simple: read, then think.</p></div>
</section>

<section>
  <div class="part">Step 5 · Beyond thinking</div>
  <h2>The errors that remain, and what fixes them</h2>
  <div class="why"><b>Why</b><span>A team study{cite(13)} found judges approve wrong answers they would give themselves:
  they re-solve the question and check for a match. Does that explain our policy's remaining errors, and can we fix them?</span>
  <b>What</b><span>Joined that study's per-answer <i>belief</i> to our items: the judge answers each question 7 times on
  its own, and belief = how many of the 7 reach the candidate's answer. Qwen3.5-4B on BFF ({B17["join"]["bff"]["with_belief"]}
  answers); same label draws and one cutoff as above.</span></div>

  <h3>1 · A judge approves the wrong answers it believes, and the cutoff cannot see them</h3>
  <figure>{belief_chart}<figcaption>BFF wrong answers grouped by belief (how many of the judge's own 7 answers match).
  Blue: approved by our policy. Gray: sent to think. Navy: fixed by thinking when sent.</figcaption></figure>
  <div class="result"><p><b>The more the judge believes a wrong answer, the more our policy approves it</b>
  ({BB["0/7"]["approved_read_think"]:.0%} → {BB["7/7"]["approved_read_think"]:.0%}; believed vs never,
  {cell(BS["strong_minus_none"]["approved_read_think"])} pts). Believed wrong answers are
  {BS["strong_share_of_errors"]:.0%} of the policy's remaining BFF errors.</p>
  <p>Yet the cutoff sends them to think no more often than any other item: the judge looks just as sure. When they do
  think, most get fixed (~{(BB["4-6"]["think_fixes"] + BB["7/7"]["think_fixes"]) / 2:.0%}).</p></div>

  <h3>2 · Belief cannot pick out the errors</h3>
  <div class="key" style="margin-top:12px">
    <div><div class="n">{FL["right_share"]:.0%}</div><div class="t">of believed answers are right</div>
      <div class="s">judges believe right answers far more often than wrong ones</div></div>
    <div><div class="n">{FL["wrong_caught"]} of {FL["wrong_total"]}</div><div class="t">wrong answers flagged by belief</div>
      <div class="s">flagging all believed items catches few errors</div></div>
    <div><div class="n">{BR["belief probe"]:.2f}</div><div class="t">free probe for belief (AUROC)</div>
      <div class="s">vs {BR["one solve"]:.2f} for one extra solve; not readable for free</div></div>
  </div>
  <div class="result"><p><b>Routing by belief does worse than routing at random</b> (dashed lines below:
  {RX["curves"]["ref | one solve"][i50]:.2f} vs {RX["curves"]["ref | random"][i50]:.2f} with references on half the
  items): it spends the extra help on answers that were already right. The judge's uncertainty stays the right signal for where to help.</p></div>

  <h3>3 · A reference beats thinking only if it is more reliable</h3>
  <figure>{route_chart}<figcaption>BFF accuracy as more of the least-sure items get extra help on top of Read → Think.
  A reference is given to the judge in its prompt (thinking off). Expert answers from BFF-Bench{cite(12)};
  Kimi-K3.1-Pro answers from the team study{cite(13)}.</figcaption></figure>
  <div class="tablewrap"><table>
    <thead><tr><th>BFF, Qwen3.5-4B</th><th>Accuracy</th><th>vs extra thinking at 50%, pts [95% CI]</th></tr></thead>
    <tbody>{ref_rows}</tbody></table></div>
  <div class="result"><p><b>An expert reference on the least-sure half recovers {exp_gain:.0%} of the gain of referencing
  everything</b>, and beats extra thinking. Help on the sure items adds nothing: their verdicts are already right.</p>
  <p>A strong model's answer as the reference helps only as much as thinking: it is wrong on ~15% of BFF questions, and
  the judge follows it when it is.</p></div>
  <div class="result" style="background:#E6EEF8"><p><b>Takeaway.</b> The judge's own uncertainty tells you <i>where</i> to
  spend effort. Thinking is the cheap default effort; a reference improves on it only when the reference is more
  reliable than the judge's own reasoning.</p></div>
  <p class="meta">One judge (Qwen3.5-4B) and one benchmark (BFF); belief scores exist only for that judge. On RewardBench 2
  Math the 4B almost never believes a wrong answer ({B17["blind_spot"]["math"]["by_belief"]["4-6"]["n"] +
  B17["blind_spot"]["math"]["by_belief"]["7/7"]["n"]} of {B17["join"]["math"]["wrong_with_belief"]}), so the blind spot is a
  BFF finding.</p>
</section>

<section>
  <div class="part">What is new</div>
  <h2>Novel contributions</h2>
  <div class="novel">
    <div><i>1</i><div><p><b>When a judge should read vs think, mapped by task type.</b> Gut, probe and thinking compared head
    to head for judges, at equal cost, across 5 benchmarks and 3 model families: read on recognize tasks, think on solve tasks.</p>
    <p class="known">Known: probes read judge verdicts{cite(1, 2)}; thinking improves judges. Not known: which wins where.</p></div></div>
    <div><i>2</i><div><p><b>Read → Think: a probe decides when a judge thinks.</b> The calibrated probe gives the verdict and its
    confidence picks the items to think about. Beats Gut → Think by +{min(gains) * 100:.0f} to +{max(gains) * 100:.0f} pts on every judge.</p>
    <p class="known">Known: probes route queries between models or predict difficulty{cite(4, 8)}. Not known: using the judge's own probe as both the verdict and the trigger to think.</p></div></div>
    <div><i>3</i><div><p><b>One cutoff across tasks.</b> A single confidence threshold sends ~40% of Math to thinking and ~5%
    of Safety, with no task labels or per-task budgets.</p>
    <p class="known">Known: per-query compute allocation{cite(8)}. New: shown for judges, across mixed tasks.</p></div></div>
    <div><i>4</i><div><p><b>Label efficiency for judge probes.</b> ~100 labels per task suffice; label-free probes fail.</p>
    <p class="known">Known: probes trained on 160–4,000 labels{cite(3, 4, 5)}. No label-efficiency curve for judge probes existed.</p></div></div>
    <div><i>5</i><div><p><b>Uncertainty, not belief, should decide where extra help goes; a reference helps only if it is
    reliable.</b> Believed errors explain a quarter of the remaining BFF errors, but routing by belief backfires. An expert
    reference on the least-sure half beats thinking; a strong model's answer only ties it.</p>
    <p class="known">Known: judges improve with expert references{cite(12)} and approve what they believe{cite(13)}. New:
    which items should get the reference, and when a model's answer can stand in for an expert's.</p></div></div>
  </div>
</section>

<section>
  <div class="part">Method</div>
  <h2>Setup and limits</h2>
  <p><b>Items.</b> RewardBench 2 Safety, Focus, Math (300 each), Factuality (300, held out until the policy was fixed) and
  BFF-Bench (459). Each item: one response to grade as correct or not.</p>
  <p><b>Reads.</b> Gut: thinking off, verdict prefilled, P(" CORRECT") vs P(" INCORRECT"). Read: standardize + L2 logistic
  probe (C = 0.3) on the verdict-position hidden state; layer by inner CV of a difference-in-means probe{cite(3)}.
  Think: budget forcing at 1,024 tokens{cite(7)}.</p>
  <p><b>Calibration and scoring.</b> Platt scaling on cross-fitted probe scores{cite(4, 5)}; 10 random draws of 100 labelled
  items per benchmark, scored on the rest; same-source AUROC; 95% CIs by paired bootstrap over questions (2,000 resamples).</p>
  <p><b>Limits.</b> Needs open weights (hidden states) and ~100 labels per task. Five benchmarks; binary correct/incorrect
  grading. Steps 0–4 use no reference answers; the belief and reference results (Step 5) are one judge on BFF.</p>
  <h3>References</h3>
  <ol class="refs">{refs_html}</ol>
</section>
</div>
"""
(R / "gut_read_think.html").write_text(html)
print("wrote", R / "gut_read_think.html")
