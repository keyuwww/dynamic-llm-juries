#!/usr/bin/env python3
"""Builds results/rmbench_compare.html: the original 5 benchmarks vs the held-out RM-Bench, side by side.
Reads only saved result JSONs (step9_ci.json, step19_rmbench.json for each judge). Light mode, inline SVG.

  .venv/bin/python experiments/trust_read_think/build_rmbench.py
"""
import json
from pathlib import Path

from charts import BLUE, FAINT, GRID, INK, MUTED, NAVY, SKY, esc, legend, tx  # noqa: E402

HERE = Path(__file__).resolve().parent
R = HERE / "results"
J = ["qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2"]
JN = {"qwen3.5-4b": "Qwen3.5-4B", "gpt-oss-20b": "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2": "Nemotron Nano 9B"}
JC = {"qwen3.5-4b": SKY, "gpt-oss-20b": BLUE, "nvidia-nemotron-nano-9b-v2": NAVY}
O = {j: json.loads((R / j / "step9_ci.json").read_text())["results"] for j in J}
M = {j: json.loads((R / j / "step19_rmbench.json").read_text())["results"] for j in J}
TYPES = {"recognize": (["safety", "focus", "factuality"], "recognize"), "solve": (["math", "bff"], "solve")}


def acc(j, src, kind, p):
    """Accuracy of policy p for one judge on a task type of one benchmark set (mean of its benchmarks)."""
    if src == "rmb":
        return M[j][kind]["acc"][p]
    bs = TYPES[kind][0]
    return sum(O[j][b]["acc"][p] for b in bs) / len(bs)


def diff(j, src, kind, a, b):
    return 100 * (acc(j, src, kind, a) - acc(j, src, kind, b))


def dbars(groups, values, lo, hi, ticks, h=280, w=680):
    """Diverging grouped bars around 0. groups: labels (two lines each); values[g][judge] in points."""
    leg, ly = legend([(JN[j], JC[j], "box") for j in J], 52, 16, w)
    L, Rr, T, B = 52, 10, ly + 22, 50
    pw, ph = w - L - Rr, h - T - B
    y = lambda v: T + ph * (hi - v) / (hi - lo)
    out = [leg]
    for t in ticks:
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/>')
        out.append(tx(L - 8, y(t) + 4, f"{t:+d}" if t else "0", 11, FAINT, "end"))
    gw = pw / len(groups)
    bw = 26
    for i, (g1, g2) in enumerate(groups):
        gx = L + gw * i + (gw - (bw + 4) * len(J)) / 2
        for k, j in enumerate(J):
            v = values[i][j]
            x0 = gx + k * (bw + 4)
            top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
            out.append(f'<rect x="{x0:.1f}" y="{top:.1f}" width="{bw}" height="{max(bot - top, 1):.1f}" rx="3" '
                       f'fill="{JC[j]}"><title>{esc(JN[j])} · {esc(g1)} {esc(g2)}: {v:+.1f} pts</title></rect>')
            out.append(tx(x0 + bw / 2, (top - 5) if v >= 0 else (bot + 13), f"{v:+.0f}", 10, INK, "middle"))
        out.append(tx(L + gw * i + gw / 2, h - B + 20, g1, 12.5, INK, "middle", 600))
        out.append(tx(L + gw * i + gw / 2, h - B + 36, g2, 11, MUTED, "middle"))
        if i == 1:
            sx = L + gw * 2
            out.append(f'<line x1="{sx:.1f}" x2="{sx:.1f}" y1="{T}" y2="{h - B + 38}" stroke="{GRID}" stroke-dasharray="3 3"/>')
    out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{FAINT}"/>')
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


GROUPS = [("Recognize", "original"), ("Recognize", "RM-Bench"), ("Solve", "original"), ("Solve", "RM-Bench")]
SRC = [("recognize", "orig"), ("recognize", "rmb"), ("solve", "orig"), ("solve", "rmb")]
vals = lambda a, b: [{j: diff(j, s, k, a, b) for j in J} for k, s in SRC]
read_vs_gut = dbars(GROUPS, vals("probe", "gut"), -10, 25, (-10, 0, 10, 20))
read_vs_think = dbars(GROUPS, vals("probe", "think"), -25, 15, (-20, -10, 0, 10))
pol_vs_think = dbars(GROUPS, vals("cascade_cal", "think"), -15, 15, (-10, 0, 10))


def pts(d):
    lo, hi = d["ci"]
    sig = lo > 0 or hi < 0
    cls = ("win" if d["d"] > 0 else "loss") if sig else "tie"
    return (f'<td class="num {cls}">{100 * d["d"]:+.1f}<br><span class="ci">[{100 * lo:+.1f}, {100 * hi:+.1f}]</span></td>')


rows = ""
for j in J:
    oo, mm = O[j]["all"]["cascade_cal_minus"], M[j]["all"]["cascade_cal_minus"]
    rows += f'<tr><th>{JN[j]}</th>'
    for p in ("gut_think", "router_think", "think"):
        rows += pts(oo[p]) + pts(mm[p])
    rows += "</tr>"

mix = {}
for src in ("orig", "rmb"):
    for p in ("cascade_cal", "gut_think", "router_think", "think"):
        if src == "orig":
            mix[(src, p)] = sum(O[j]["all"]["acc"][p] for j in J) / 3
        else:
            mix[(src, p)] = sum(0.6 * M[j]["recognize"]["acc"][p] + 0.4 * M[j]["solve"]["acc"][p] for j in J) / 3
n_items = sum(1 for _ in open(R / "raw" / "step1" / "items_rmbench.jsonl"))

html = f"""<title>RM-Bench Held-Out Check</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --faint:{FAINT}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE};
  --navy:{NAVY}; --win:#1F5FAD; --loss:#A3412D; --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15.5px; line-height:1.6; }}
.wrap {{ max-width:820px; margin:0 auto; padding-block:40px 72px;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:20px; }}
.eyebrow, .part {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:31px; line-height:1.15; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:20px; margin:8px 0 6px; color:var(--navy); font-weight:600; text-wrap:balance; }}
p {{ margin:8px 0; max-width:68ch; }}
.lede {{ font-size:17px; }}
.key {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:12px; margin:22px 0 0; }}
.key div {{ background:var(--wash); border-radius:10px; padding:14px 16px; }}
.key .s {{ font:500 12px var(--mono); text-transform:uppercase; letter-spacing:.06em; }}
.key .s.ok {{ color:var(--win); }} .key .s.no {{ color:var(--loss); }}
.key b {{ display:block; font-size:15.5px; margin:4px 0 2px; color:var(--navy); }}
.key span {{ font-size:13.5px; color:var(--muted); }}
section {{ margin-top:40px; padding-top:22px; border-top:1px solid var(--rule); }}
figure {{ margin:14px 0 4px; }} figure svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
.read {{ font-size:13.5px; color:var(--muted); max-width:72ch; }}
.result {{ background:var(--wash); border-radius:10px; padding:12px 16px; margin:14px 0 0; }}
.result p {{ margin:3px 0; }}
.tablewrap {{ overflow-x:auto; margin:12px 0 4px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; min-width:560px; }}
th, td {{ padding:7px 9px; border-bottom:1px solid var(--rule); text-align:left; }}
thead th {{ font-size:11.5px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.04em; }}
thead tr:first-child th {{ text-align:center; color:var(--navy); }}
.num {{ font-family:var(--mono); font-size:12.5px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.win {{ color:var(--win); font-weight:500; }} .loss {{ color:var(--loss); font-weight:500; }} .tie {{ color:var(--muted); }}
.ci {{ color:var(--faint); font-weight:400; font-size:11px; }}
.setup td:first-child {{ color:var(--muted); width:28%; }}
.end {{ background:var(--navy); color:#fff; border-radius:12px; padding:18px 22px; margin-top:40px; }}
.end h2 {{ color:#fff; margin-top:0; }} .end p {{ max-width:none; }}
.meta {{ color:var(--muted); font-size:13px; }}
@media (max-width:700px) {{ .key {{ grid-template-columns:minmax(0,1fr); }} h1 {{ font-size:25px; }} }}
</style>
<div class="wrap">
<header>
  <div class="eyebrow">Gut + Read → Think · held-out check</div>
  <h1>The task-type pattern holds on a new benchmark; "beats full thinking" does not</h1>
  <p class="lede">We ran the same policy, unchanged, on RM-Bench, an independent benchmark never used to design anything,
  and put it side by side with the original 5 benchmarks.</p>
  <div class="key">
    <div><div class="s ok">Holds</div><b>Read on recognize, think on solve</b><span>Same split on both benchmark sets, all 3 judges</span></div>
    <div><div class="s ok">Holds, smaller</div><b>Beats standard routing</b><span>All 3 judges on both sets; about half the margin on RM-Bench (Qwen not significant)</span></div>
    <div><div class="s no">Does not hold</div><b>Beats thinking on everything</b><span>Only where most tasks are recognize-type</span></div>
  </div>
</header>

<section>
  <div class="part">Setup</div>
  <div class="tablewrap"><table class="setup">
    <thead><tr><th></th><th>Original 5</th><th>RM-Bench (held out)</th></tr></thead>
    <tbody>
      <tr><td>Recognize tasks</td><td>Safety, Focus, Factuality</td><td>Chat, Safety</td></tr>
      <tr><td>Solve tasks</td><td>Math, BFF (finance)</td><td>Math, Code</td></tr>
      <tr><td>Task mix</td><td>60% recognize / 40% solve</td><td>50% / 50%</td></tr>
      <tr><td>Items · labels</td><td>1,659 · 50/50 (BFF 56/44)</td><td>{n_items:,} · 50/50</td></tr>
      <tr><td>Recipe</td><td colspan="2">Same for both: 3 judges, ~100 labels per benchmark, 20% thinking budget, 10 label draws</td></tr>
    </tbody></table></div>
</section>

<section>
  <div class="part">1 · Read vs instant verdict</div>
  <h2>Reading the hidden state wins on recognize tasks, in both sets</h2>
  <figure>{read_vs_gut}</figure>
  <p class="read">Probe accuracy minus instant-verdict accuracy, in points. Above 0 = reading is better.</p>
</section>

<section>
  <div class="part">2 · Read vs thinking</div>
  <h2>On solve tasks, thinking wins, and by more on RM-Bench</h2>
  <figure>{read_vs_think}</figure>
  <p class="read">Probe accuracy minus thinking-on-everything accuracy, in points. Below 0 = thinking is better.</p>
  <div class="result"><p><b>The split replicates:</b> on recognize tasks reading ties or beats thinking; on solve tasks thinking wins
  by 12–21 points on RM-Bench.</p></div>
</section>

<section>
  <div class="part">3 · The policy vs each baseline</div>
  <h2>It still beats both routing baselines; full thinking wins on RM-Bench</h2>
  <div class="tablewrap"><table>
    <thead>
      <tr><th></th><th colspan="2">vs standard escalation</th><th colspan="2">vs learned router</th><th colspan="2">vs thinking on everything</th></tr>
      <tr><th>Judge</th><th>Original</th><th>RM-Bench</th><th>Original</th><th>RM-Bench</th><th>Original</th><th>RM-Bench</th></tr>
    </thead>
    <tbody>{rows}</tbody></table></div>
  <p class="read">Policy minus baseline, points [95% CI]. <span class="win">Blue</span> = policy significantly better,
  <span class="loss">red</span> = significantly worse, gray = no clear difference. Same 20% thinking budget, except "thinking on everything" (5× the thinking).</p>
</section>

<section>
  <div class="part">4 · The fair comparison</div>
  <h2>Split by task type, both sets tell the same story</h2>
  <figure>{pol_vs_think}</figure>
  <p class="read">Policy minus thinking on everything, in points (point estimates).</p>
  <div class="result"><p><b>Recognize tasks:</b> the policy beats full thinking on both sets, at a fifth of the thinking.
  <b>Solve tasks:</b> full thinking wins on both. The original average hid this, because it was 60% recognize.</p>
  <p>Reweighting RM-Bench to the original 60/40 mix: policy {mix[("rmb", "cascade_cal")]:.3f} vs full thinking
  {mix[("rmb", "think")]:.3f} (original: {mix[("orig", "cascade_cal")]:.3f} vs {mix[("orig", "think")]:.3f}). The mix explains part of the gap, not all of it.</p></div>
</section>

<div class="end">
  <h2>What we can claim</h2>
  <p>Read where the judge recognizes, think where it must solve. Across 9 benchmarks (5 original, 4 held-out) and 3 judges,
  the policy beats or ties standard escalation and a learned router at the same cost, and beats full thinking on recognize
  tasks at a fifth of the thinking. On solve tasks, full thinking is still worth paying for.</p>
</div>
<p class="meta" style="margin-top:14px">Caveats: RM-Bench Chat has only 129 prompts; Nemotron often skips thinking; the per-type
splits have no confidence intervals yet; each benchmark gets exactly 20% thinking (a shared cutoff across tasks is untested).
Source: step9_ci.json and step19_rmbench.json per judge.</p>
</div>
"""
(R / "rmbench_compare.html").write_text(html)
print("wrote", R / "rmbench_compare.html")
