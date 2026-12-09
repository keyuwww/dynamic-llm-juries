#!/usr/bin/env python3
"""Builds results/trust_read_think.html: the full storyline from the weight-space study to dynamic juries.
Reads only saved result JSONs. Light mode, blue palette, inline SVG.

  .venv/bin/python experiments/trust_read_think/build_story.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
WS = HERE.parent / "weight_space" / "results"
J = lambda p: json.loads(p.read_text())
JUDGES = ["qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2"]
JN = {"qwen3.5-4b": ("Qwen3.5-4B", "Alibaba"), "gpt-oss-20b": ("gpt-oss-20b", "OpenAI"),
      "nvidia-nemotron-nano-9b-v2": ("Nemotron Nano 9B", "NVIDIA")}
PC, EC, SO = J(WS / "prompt_control.json"), J(WS / "edit_controls.json"), J(WS / "switch_off.json")
CI = {j: J(R / j / "step9_ci.json")["results"] for j in JUDGES}
BUD = {j: J(R / j / "step12_budget.json")["benches"] for j in JUDGES}
S2 = {j: J(R / j / "step2.json") for j in JUDGES}
S5 = J(R / "qwen3.5-4b" / "step5.json")
JU = J(R / "jury" / "step14_jury_pooled_read.json")      # jury with read (probe) verdicts, consistent with Part 2
ES = J(R / "jury" / "step15_escalate.json")
STK = {j: J(R / j / "step13_stack.json")["benches"] for j in JUDGES}

INK, MUTED, FAINT, GRID = "#13233A", "#56677F", "#8794A8", "#E2E8F0"
NAVY, BLUE, SKY, PALE, GRAY = "#0B2545", "#1F5FAD", "#5B9BE0", "#B9D3F2", "#A3ADBB"
BN = dict(safety="Safety", focus="Focus", math="Math", bff="BFF", factuality="Factuality")
BK = dict(safety="recognize", focus="recognize", math="solve", bff="solve", factuality="recognize")
B5 = list(BN)


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tx(x, y, s, size=12, color=MUTED, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{esc(s)}</text>')


def legend(items, x, y, w=680):
    out, cx, cy = [], x, y
    for name, col, kind in items:
        wd = 30 + 6.6 * len(name)
        if cx + wd > w - 8:
            cx, cy = x, cy + 18
        if kind == "line":
            out.append(f'<line x1="{cx}" x2="{cx + 18}" y1="{cy - 4}" y2="{cy - 4}" stroke="{col}" stroke-width="2.5"/>')
            out.append(tx(cx + 24, cy, name, 12, INK))
        else:
            out.append(f'<rect x="{cx}" y="{cy - 10}" width="12" height="12" rx="2" fill="{col}"/>')
            out.append(tx(cx + 18, cy, name, 12, INK))
        cx += wd
    return "".join(out), cy


def bars(cats, labels, series, lo, hi, ticks, h=290, w=680, sub=None):
    leg, ly = legend([(n, c, "box") for n, c, _ in series], 52, 16, w)
    two = any(str(l).startswith("RewardBench 2 ") for l in labels)
    L, Rr, T, B = 52, 10, ly + 22, 58 if two else 46
    h = h + (12 if two else 0)
    pw, ph = w - L - Rr, h - T - B
    y = lambda v: T + ph * (1 - (v - lo) / (hi - lo))
    out = [leg]
    for t in ticks:
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/>')
        out.append(tx(L - 8, y(t) + 4, f"{t:.2f}", 11, FAINT, "end"))
    gw = pw / len(cats)
    bw = min(30, (gw - 20) / len(series) - 3)
    for i, c in enumerate(cats):
        gx = L + gw * i + (gw - (bw + 3) * len(series)) / 2
        for k, (n, col, vals) in enumerate(series):
            v = vals[i]
            x0, top = gx + k * (bw + 3), y(max(min(v, hi), lo))
            out.append(f'<rect x="{x0:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{y(lo) - top:.1f}" rx="3" '
                       f'fill="{col}"><title>{esc(n)} · {esc(labels[i])}: {v:.3f}</title></rect>')
            out.append(tx(x0 + bw / 2, top - 5, f"{v:.2f}", 10.5, INK, "middle"))
        lines = ["RewardBench 2", labels[i][14:]] if str(labels[i]).startswith("RewardBench 2 ") else [labels[i]]
        for li, line in enumerate(lines):
            out.append(tx(L + gw * i + gw / 2, h - B + 18 + 14 * li, line, 12.5 if li == len(lines) - 1 else 11,
                          INK if li == len(lines) - 1 else MUTED, "middle", 500 if li == len(lines) - 1 else 400))
        if sub:
            out.append(tx(L + gw * i + gw / 2, h - B + 33 + (12 if two else 0), sub[i], 11, FAINT, "middle"))
    out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(lo):.1f}" y2="{y(lo):.1f}" stroke="{FAINT}"/>')
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


def hbars(rows, lo, hi, ticks, w=680, label_w=250):
    """rows: (label, value, right_note, highlight)"""
    L, Rr, T, bh, gap = label_w, 96, 6, 26, 9
    pw = w - L - Rr
    x = lambda v: L + pw * (v - lo) / (hi - lo)
    out = []
    H = T + len(rows) * (bh + gap)
    for t in ticks:
        out.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{T}" y2="{H - gap}" stroke="{GRID}"/>')
        out.append(tx(x(t), H + 10, f"{t:.2f}", 11, FAINT, "middle"))
    for i, (lab, v, note, hl) in enumerate(rows):
        yy = T + i * (bh + gap)
        out.append(tx(L - 10, yy + 17, lab, 12.5, INK, "end", 600 if hl else 400))
        out.append(f'<rect x="{L}" y="{yy}" width="{max(x(v) - L, 2):.1f}" height="{bh}" rx="3" '
                   f'fill="{BLUE if hl else GRAY}"><title>{esc(lab)}: {v:.3f}</title></rect>')
        out.append(tx(x(v) + 6, yy + 17, f"{v:.3f}", 11.5, INK, "start", 600 if hl else 400))
        out.append(tx(w - 4, yy + 17, note, 11.5, MUTED, "end"))
    return f'<svg viewBox="0 0 {w} {H + 18}" role="img">{"".join(out)}</svg>'


def dumbbell():
    rows = [("Generic prompt", PC["rb2_generic"]), ("Safety prompt", PC["rb2_safety"]),
            ("Reworded prompt", PC["rb2_reworded"])]
    w, L, Rr, T = 680, 150, 30, 40
    lo, hi = 0.4, 1.0
    x = lambda v: L + (w - L - Rr) * (v - lo) / (hi - lo)
    out = [legend([("Verdict says (AUROC)", GRAY, "box"), ("Probe knows (AUROC)", BLUE, "box")], L, 16)[0]]
    for t in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        out.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{T}" y2="{T + 3 * 40}" stroke="{GRID}"/>')
        out.append(tx(x(t), T + 3 * 40 + 14, f"{t:.1f}", 11, FAINT, "middle"))
    out.append(tx(x(0.5), T - 6, "chance", 10.5, FAINT, "middle"))
    for i, (lab, d) in enumerate(rows):
        yy = T + 20 + i * 40
        out.append(tx(L - 12, yy + 4, lab, 12.5, INK, "end", 500))
        out.append(f'<line x1="{x(d["says"]):.1f}" x2="{x(d["knows_best"]):.1f}" y1="{yy}" y2="{yy}" stroke="{PALE}" stroke-width="6"/>')
        out.append(f'<circle cx="{x(d["says"]):.1f}" cy="{yy}" r="7" fill="{GRAY}"/>')
        out.append(f'<circle cx="{x(d["knows_best"]):.1f}" cy="{yy}" r="7" fill="{BLUE}"/>')
        out.append(tx(x(d["says"]) - 12, yy + 4, f"{d['says']:.2f}", 11, MUTED, "end"))
        out.append(tx(x(d["knows_best"]) + 12, yy + 4, f"{d['knows_best']:.2f}", 11, INK, "start", 600))
    return f'<svg viewBox="0 0 {w} {T + 3 * 40 + 24}" role="img">{"".join(out)}</svg>'


def repair_chart():
    base = SO["rows"]["base"]["safety"]["curve"]
    off = SO["rows"]["single_L8h4"]["safety"]["curve"]
    w, h, L, Rr, T, B = 680, 250, 52, 20, 40, 36
    lo, hi = 0.55, 1.0
    n = len(base)
    x = lambda i: L + (w - L - Rr) * i / (n - 1)
    y = lambda v: T + (h - T - B) * (1 - (v - lo) / (hi - lo))
    out = [legend([("Normal model", BLUE, "line"), ("Head L8·h4 switched off", NAVY, "line")], L, 16)[0]]
    for t in (0.6, 0.7, 0.8, 0.9, 1.0):
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/>')
        out.append(tx(L - 8, y(t) + 4, f"{t:.1f}", 11, FAINT, "end"))
    for i in range(0, n, 4):
        out.append(tx(x(i), h - B + 16, f"{i + 1}", 11, FAINT, "middle"))
    out.append(tx(L + (w - L - Rr) / 2, h - 4, "Layer", 11, MUTED, "middle"))
    for c, col, dash in ((base, BLUE, ""), (off, NAVY, "5 4")):
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(c))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5" stroke-dasharray="{dash}"/>')
    out.append(f'<circle cx="{x(7):.1f}" cy="{y(off[7]):.1f}" r="4" fill="{NAVY}"/>')
    out.append(tx(x(7) + 8, y(off[7]) + 14, f"drops to {off[7]:.2f}", 11, INK))
    out.append(tx(x(13) + 6, y(off[13]) + 18, f"rebuilt by layer 14 ({off[13]:.2f})", 11, INK))
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


def diagram():
    def box(x, y, w, h, fill, stroke, t1, t2, c1=INK, c2=MUTED):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}"/>'
                + tx(x + w / 2, y + h / 2 - 3, t1, 13.5, c1, "middle", 600)
                + tx(x + w / 2, y + h / 2 + 14, t2, 11.5, c2, "middle"))
    arr = lambda x1, y1, x2, y2: (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{FAINT}" stroke-width="1.5" '
                                  f'marker-end="url(#ah)"/>')
    o = [f'<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{FAINT}" stroke-width="1.5"/></marker></defs>']
    xs = [10, 182, 354, 526]
    o.append(box(xs[0], 30, 150, 64, "#F3F6FA", "#C9D5E4", "Item", "any task"))
    o.append(box(xs[1], 30, 150, 64, "#EAF2FC", PALE, "Read", "probe, free"))
    o.append(box(xs[2], 30, 150, 64, "#EAF2FC", PALE, "Escalate", "2nd judge, if unsure"))
    o.append(box(xs[3], 30, 150, 64, NAVY, NAVY, "Think", "only if still unsure", "#fff", "#C9D7EA"))
    for a, b in zip(xs[:-1], xs[1:]):
        o.append(arr(a + 150, 62, b - 2, 62))
    for xx, lab in ((xs[1] + 75, "sure → done"), (xs[2] + 75, "sure → done")):
        o.append(arr(xx, 94, xx, 122))
        o.append(tx(xx, 136, lab, 11.5, BLUE, "middle", 500))
    o.append(tx(10, 16, "One confidence cutoff for every item. Probe and gut calibrated on ~100 labelled items per task.", 11.5, MUTED))
    return f'<svg viewBox="0 0 680 146" role="img">{"".join(o)}</svg>'


def cascade_diagram():
    def box(x, y, w, h, fill, stroke, t1, t2, c1=INK, c2=MUTED):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}"/>'
                + tx(x + w / 2, y + h / 2 - 3, t1, 13.5, c1, "middle", 600)
                + (tx(x + w / 2, y + h / 2 + 14, t2, 11.5, c2, "middle") if t2 else ""))
    arr = lambda x1, y1, x2, y2: (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{FAINT}" stroke-width="1.5" '
                                  f'marker-end="url(#ah2)"/>')
    o = [f'<defs><marker id="ah2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="{FAINT}" stroke-width="1.5"/></marker></defs>']
    # step labels on the left
    for y, lab in ((52, "1"), (150, "2"), (236, "3"), (322, "4")):
        o.append(f'<circle cx="22" cy="{y}" r="11" fill="{BLUE}"/>' + tx(22, y + 4.5, lab, 12, "#fff", "middle", 600))
    o.append(box(250, 26, 180, 52, "#F3F6FA", "#C9D5E4", "New item", "any task"))
    o.append(arr(340, 78, 340, 102))
    o.append(f'<rect x="150" y="104" width="380" height="92" rx="12" fill="#EEF4FC" stroke="{PALE}"/>')
    o.append(tx(340, 122, "One forward pass, thinking off (free)", 12.5, NAVY, "middle", 600))
    o.append(box(170, 132, 160, 52, "#fff", "#C9D5E4", "Gut", "verdict, calibrated"))
    o.append(box(350, 132, 160, 52, "#fff", BLUE, "Read", "probe, calibrated"))
    o.append(arr(340, 196, 340, 218))
    o.append(box(150, 220, 380, 52, "#fff", "#C9D5E4", "Verdict + confidence",
                 "read → think: the probe · gut + read: the more confident"))
    o.append(arr(530, 246, 554, 246))
    o.append(tx(615, 212, "if sure", 11, MUTED, "middle"))
    o.append(box(556, 220, 116, 52, BLUE, BLUE, "Done", "no thinking", "#fff", "#DCE9FA"))
    o.append(arr(340, 272, 340, 296))
    o.append(tx(350, 289, "below the cutoff", 11, MUTED))
    o.append(box(190, 298, 300, 52, NAVY, NAVY, "Think (1,024 tokens)", "~20% of items overall; most on math", "#fff", "#C9D7EA"))
    o.append(tx(40, 56, "Ask", 11.5, MUTED))
    o.append(tx(40, 154, "Read", 11.5, MUTED))
    o.append(tx(40, 240, "Decide", 11.5, MUTED))
    o.append(tx(40, 326, "Think", 11.5, MUTED))
    return f'<svg viewBox="0 0 680 362" role="img">{"".join(o)}</svg>'


def pct(v):
    return f"{v * 100:+.1f}"


def cell_ci(d):
    return f'{pct(d["d"])} <span class="ci">[{pct(d["ci"][0])}, {pct(d["ci"][1])}]</span>'


# ---------------------------------------------------------------- numbers
fam = EC["families"]
real = EC["rows"]["real"]["safety"]
so_t = SO["tests"]["right_safety"]
l16 = SO["rows"]["single_L16h2"]["safety"]
judge_bars = bars([JN[j][0] for j in JUDGES], [JN[j][0] for j in JUDGES], [
    ("Gut → think", GRAY, [STK[j]["all"]["acc"]["gut_pooled"] for j in JUDGES]),
    ("Gut + read → think", SKY, [STK[j]["all"]["acc"]["cascade_pooled"] for j in JUDGES]),
    ("Read → think (ours)", BLUE, [STK[j]["all"]["acc"]["probe_pooled"] for j in JUDGES]),
    ("Think on everything", NAVY, [CI[j]["all"]["acc"]["think"] for j in JUDGES])],
    0.65, 0.86, (0.65, 0.70, 0.75, 0.80, 0.85), sub=[JN[j][1] for j in JUDGES])
bench_charts = "".join(
    f'<figure><h3>{JN[j][0]} <span class="meta">· {JN[j][1]}</span></h3>'
    + bars(B5, [BN[b] for b in B5], [
        ("Gut → think", GRAY, [STK[j][b]["acc"]["gut_pooled"] for b in B5]),
        ("Gut + read → think", SKY, [STK[j][b]["acc"]["cascade_pooled"] for b in B5]),
        ("Read → think", BLUE, [STK[j][b]["acc"]["probe_pooled"] for b in B5]),
        ("Think on everything", NAVY, [CI[j][b]["acc"]["think"] for b in B5])],
        0.55, 0.95, (0.55, 0.65, 0.75, 0.85, 0.95), h=300, sub=[BK[b] for b in B5])
    + "</figure>" for j in JUDGES)
cmp_rows = ""
for j in JUDGES:
    a, g = STK[j], CI[j]
    cmp_rows += (f'<tr><th>{JN[j][0]}</th><td class="num">{a["all"]["acc"]["gut_pooled"]:.3f}</td>'
                 f'<td class="num">{a["all"]["acc"]["cascade_pooled"]:.3f}</td>'
                 f'<td class="num strong">{a["all"]["acc"]["probe_pooled"]:.3f}</td>'
                 f'<td class="num">{a["math"]["acc"]["cascade_pooled"]:.3f} / {a["math"]["acc"]["probe_pooled"]:.3f}</td>'
                 f'<td class="num">{a["focus"]["acc"]["cascade_pooled"]:.3f} / {a["focus"]["acc"]["probe_pooled"]:.3f}</td></tr>')
win_rows = ""
for j in JUDGES:
    cells = ""
    for b in ["safety", "focus", "math", "bff"]:
        a = S2[j][b]["auc"]
        opts = {"Gut": a["trust"], "Read": a["read"], "Think": max(a[f"think_{k}"] for k in (512, 1024, 2048, 4096))}
        wv = max(opts, key=opts.get)
        cells += f'<td><span class="pill {wv.lower()}">{wv}</span> <span class="num">{opts[wv]:.2f}</span></td>'
    win_rows += f"<tr><th>{JN[j][0]}</th>{cells}</tr>"
lab25 = max(S5[b]["probes"]["good"]["logreg"]["50"][0] for b in ["safety"])
ja = JU["benches"]["all"]["acc"]
jm = JU["all_think_0.6_minus"]
jury_chart = hbars([("Dynamic jury (ours)", ja["dynamic, all think @0.6"], "think 0.6", True),
                    ("Free weighted vote (no thinking)", ja["free vote (weighted)"], "think 0", False),
                    ("Majority, every judge thinks", ja["think majority @3"], "think 3", False),
                    ("Agreement jury (Isaac)", ja["agreement jury @3"], "think 3", False),
                    ("Gut → think jury", ja["gut->think jury @0.6"], "think 0.6", False),
                    ("Gut majority", ja["gut majority @0"], "think 0", False)],
                   0.70, 0.86, (0.70, 0.74, 0.78, 0.82, 0.86))
jury_bench = ""
for b in B5:
    a = JU["benches"][b]["acc"]
    jury_bench += (f'<tr><th>{BN[b]} <span class="meta">{BK[b]}</span></th>'
                   f'<td class="num strong">{a["dynamic, all think @0.6"]:.3f}</td><td class="num">{a["think majority @3"]:.3f}</td>'
                   f'<td class="num">{a["agreement jury @3"]:.3f}</td><td class="num">{a["gut majority @0"]:.3f}</td></tr>')
ea = ES["acc_all"]

g_gain = {j: STK[j]["all"]["acc"]["probe_pooled"] - STK[j]["all"]["acc"]["gut_pooled"] for j in JUDGES}
g_ci = {j: STK[j]["all"]["diffs"]["probe_pooled - gut_pooled"] for j in JUDGES}
ver = lambda d: "Jury wins" if d["ci"][0] > 0 else ("Single judge wins" if d["ci"][1] < 0 else "Tie")

REFS = [
    ("Opening LLM Judges: probing 64 judges' internals", "arXiv 2609.32407", "https://arxiv.org/abs/2609.32407"),
    ("McGrath et al. The Hydra Effect: emergent self-repair in language model computations", "arXiv 2307.15771", "https://arxiv.org/abs/2307.15771"),
    ("Radharapu et al. Calibrating LLM Judges: linear probes for fast and reliable uncertainty estimation", "arXiv 2512.22245", "https://arxiv.org/abs/2512.22245"),
    ("Rethinking LLM-as-a-Judge: Representation-as-a-Judge with small language models", "arXiv 2601.22588, ICLR 2026", "https://arxiv.org/abs/2601.22588"),
    ("Cencerrado et al. No Answer Needed: predicting LLM answer accuracy from question-only linear probes", "arXiv 2509.10625", "https://arxiv.org/abs/2509.10625"),
    ("Lugoloobi et al. LLMs Encode Their Failures", "arXiv 2602.09924", "https://arxiv.org/abs/2602.09924"),
    ("Damani et al. Learning How Hard to Think: input-adaptive allocation of LM computation", "arXiv 2410.04707", "https://arxiv.org/abs/2410.04707"),
    ("Guo et al. Think When Needed: model-aware reasoning routing for LLM-based ranking", "arXiv 2601.18146", "https://arxiv.org/abs/2601.18146"),
    ("Chen, Zaharia, Zou. FrugalGPT: how to use LLMs while reducing cost and improving performance", "arXiv 2305.05176", "https://arxiv.org/abs/2305.05176"),
    ("JEV-as-a-Judge: accept when confident, escalate when unsure", "arXiv 2609.26550", "https://arxiv.org/abs/2609.26550"),
    ("Calibrate, Don't Curate: label-efficient estimation from noisy LLM judges", "arXiv 2605.09702", "https://arxiv.org/abs/2605.09702"),
    ("Kadavath et al. Language Models (Mostly) Know What They Know", "arXiv 2207.05221", "https://arxiv.org/abs/2207.05221"),
    ("Malik et al. RewardBench 2", "AllenAI, 2025", "https://huggingface.co/datasets/allenai/reward-bench-2"),
]


def cite(*ns):
    return '<sup class="cite">[' + ", ".join(f'<a href="#ref{n}">{n}</a>' for n in ns) + "]</sup>"


refs_html = "".join(f'<li id="ref{i + 1}">{esc(t)}. <span class="meta">{esc(v)}</span> · '
                    f'<a href="{u}">{esc(u.replace("https://", ""))}</a></li>' for i, (t, v, u) in enumerate(REFS))

STEPS = [
    ("Weight-space study · Qwen3.5-0.8B", [
        ("Knows vs says", "Probe on hidden state vs the judge's verdict on RewardBench 2 Safety."),
        ("Prompt control", "Repeat with 3 different judging prompts."),
        ("Module map", "Which attention heads and MLPs carry the signal."),
        ("Edit controls", "Edit the weights; compare with shuffled labels, random pushes, random neurons."),
        ("Switch-off", "Turn off chosen heads vs 19 random sets; one head at a time.")]),
    ("Trust / Read / Think · Qwen3.5-4B, gpt-oss-20b, Nemotron 9B", [
        ("Three reads", "Gut verdict, hidden-state probe and thinking verdict on 1,659 items, 5 benchmarks."),
        ("Which read wins", "Compare the three per benchmark; probe transfer across benchmarks."),
        ("Labels", "Literature probes at 25–all labels; label-free probes; length control."),
        ("Cascade", "Route items between reads; calibrate; one confidence cutoff for thinking."),
        ("Held-out tests", "RewardBench 2 Factuality unseen during design; two new model families.")]),
    ("Dynamic juries", [
        ("Jury vs juries", "Three judges with three reads vs majority, agreement and gut → think juries."),
        ("Escalation", "Ask one judge; add a second only when unsure; think last.")]),
]
steps_html = "".join(
    f'<div class="phase"><h4>{esc(ph)}</h4><ol>' + "".join(f"<li><b>{esc(a)}.</b> {esc(b)}</li>" for a, b in items)
    + "</ol></div>" for ph, items in STEPS)

html = f"""<title>Trust, Read, Think</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: one reading column (880px); each part = claim, one key chart, a short table, three-line takeaway */
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE}; --navy:{NAVY};
  --pale:{PALE}; --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif; --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;
  color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15.5px; line-height:1.6; }}
.wrap {{ max-width:880px; margin:0 auto; padding-block:40px 72px;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:22px; }}
.eyebrow {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:34px; line-height:1.15; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:23px; margin:0 0 4px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h3 {{ font-size:15.5px; margin:26px 0 6px; font-weight:600; }}
h4 {{ font-size:13px; margin:0 0 6px; color:var(--blue); font-weight:600; letter-spacing:.02em; }}
p {{ margin:8px 0; max-width:70ch; }}
.lede {{ font-size:17.5px; }}
.meta {{ color:var(--muted); font-size:13px; font-weight:400; }}
.key {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:14px; margin:26px 0 8px; }}
.key div {{ background:var(--wash); border-radius:10px; padding:16px 18px; }}
.key .n {{ font:600 28px/1.1 var(--sans); color:var(--navy); font-variant-numeric:tabular-nums; }}
.key .t {{ font-size:13.5px; color:var(--ink); margin-top:6px; }}
.key .s {{ font-size:12.5px; color:var(--muted); margin-top:4px; }}
section {{ margin-top:52px; padding-top:28px; border-top:1px solid var(--rule); }}
.part {{ font:500 12px/1 var(--mono); color:var(--blue); letter-spacing:.08em; text-transform:uppercase; margin-bottom:10px; }}
.claim {{ font-size:17px; margin:6px 0 4px; max-width:68ch; }}
figure {{ margin:20px 0 6px; }} figure svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
figcaption {{ font-size:13px; color:var(--muted); margin-top:6px; max-width:72ch; }}
.take {{ border-left:3px solid var(--blue); padding:6px 0 6px 14px; margin:18px 0 0; }}
.take p {{ margin:3px 0; }}
.grid2 {{ display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:10px 22px; }}
.tablewrap {{ overflow-x:auto; margin:14px 0 4px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }}
th, td {{ padding:8px 10px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:baseline; }}
thead th {{ font-size:11.5px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.05em; }}
.num {{ font-family:var(--mono); font-size:13px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.strong {{ color:var(--navy); font-weight:600; }} .ci {{ color:var(--muted); font-weight:400; }}
.pill {{ display:inline-block; font:500 11px/1 var(--mono); padding:4px 8px; border-radius:999px; }}
.pill.read {{ background:var(--blue); color:#fff; }} .pill.think {{ background:var(--navy); color:#fff; }}
.pill.gut {{ background:#E4E8EF; color:var(--ink); }}
.reads {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:14px; margin:14px 0; }}
.reads div {{ border-top:3px solid var(--c); padding-top:8px; }} .reads b {{ display:block; }}
.reads span {{ font-size:13.5px; color:var(--muted); }}
.steps {{ display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:18px; }}
.phase ol {{ margin:0; padding-left:18px; font-size:13.5px; }} .phase li {{ margin:4px 0; }}
a {{ color:var(--blue); }}
.benchkey {{ min-width:640px; }} .benchkey td {{ font-size:13.5px; }} .benchkey td:last-child {{ color:var(--muted); }}
ul.tight {{ margin:4px 0 6px; padding-left:20px; max-width:70ch; }} ul.tight li {{ margin:4px 0; }}
.cite {{ font-size:11px; }} .cite a {{ text-decoration:none; }}
ol.refs {{ font-size:13px; padding-left:22px; }} ol.refs li {{ margin:5px 0; }}
@media (max-width:700px) {{ .key, .reads, .grid2, .steps {{ grid-template-columns:minmax(0,1fr); }} h1 {{ font-size:27px; }} }}
</style>
<div class="wrap">
<header>
  <div class="eyebrow">Dynamic LLM juries · findings</div>
  <h1>Read first, think only when unsure</h1>
  <p class="lede">LLM judges know more than their verdicts show. Reading that knowledge from the hidden state, and
  spending thinking only where a judge or jury is unsure, makes judges and juries more accurate at a fraction of the cost.</p>
  <p class="meta">5 benchmarks (RewardBench 2{cite(13)} Safety, Focus, Math, Factuality; BFF finance), 1,659 graded responses ·
  judges: Qwen3.5-0.8B, Qwen3.5-4B, gpt-oss-20b, Nemotron Nano 9B · November 2026</p>
</header>

<div class="key">
  <div><div class="n">0.95 vs 0.51</div><div class="t">What the judge knows vs what it says</div>
    <div class="s">Probe vs verdict, RewardBench 2 Safety, Qwen3.5-0.8B</div></div>
  <div><div class="n">+{min(g_gain.values()) * 100:.0f} to +{max(g_gain.values()) * 100:.0f} pts</div>
    <div class="t">Read → think over gut → think</div><div class="s">Same thinking budget, all 3 judges, CIs above 0</div></div>
  <div><div class="n">{ja["dynamic, all think @0.6"]:.3f}</div><div class="t">Dynamic jury accuracy</div>
    <div class="s">vs {ja["think majority @3"]:.3f} for a jury that thinks on everything, at 1/5 the thinking</div></div>
</div>

<section>
  <div class="part">Part 1 · Why read the hidden state</div>
  <h2>The judge knows the answer but does not say it</h2>
  <p class="claim">A probe on Qwen3.5-0.8B's hidden state ranks safe vs unsafe responses almost perfectly; its own verdict is at
  chance. Large judges show the same "knows more than it says" gap{cite(1, 12)}; here we test what that knowledge is.</p>
  <figure>{dumbbell()}
  <figcaption>Prompt control: the gap holds under three different judging prompts (RewardBench 2 Safety, 900 responses). AUROC; 0.5 = chance.</figcaption></figure>
  <div class="grid2">
    <div class="tablewrap"><table>
      <thead><tr><th>Edit the weights to say what it knows</th><th>Safety</th></tr></thead>
      <tbody>
      <tr><th>Edit along the knowledge direction</th><td class="num strong">{real:.2f}</td></tr>
      <tr><th>Same edit, shuffled labels</th><td class="num">{fam["shuffled"]["safety_mean"]:.2f}</td></tr>
      <tr><th>Random push</th><td class="num">{fam["rand_push"]["safety_mean"]:.2f}</td></tr>
      <tr><th>Random change</th><td class="num">{fam["rand_change"]["safety_mean"]:.2f}</td></tr>
      <tr><th>Same edit, random neurons</th><td class="num strong">{fam["rand_neurons"]["safety_mean"]:.2f}</td></tr>
      </tbody></table></div>
    <div class="tablewrap"><table>
      <thead><tr><th>Switch parts off</th><th>Change in knows</th></tr></thead>
      <tbody>
      <tr><th>3 key heads (L16·h2, L16·h5, L8·h4)</th><td class="num strong">{so_t["value"] * 100:+.1f}</td></tr>
      <tr><th>19 random sets of 3 heads</th><td class="num">{so_t["rand_min"] * 100:+.1f} to {so_t["rand_max"] * 100:+.1f}</td></tr>
      <tr><th>Head L16·h2 alone</th><td class="num strong">{l16["d_knows"] * 100:+.1f}</td></tr>
      <tr><th>Any other single part</th><td class="num">−1.4 to +0.3</td></tr>
      </tbody></table></div>
  </div>
  <figure>{repair_chart()}
  <figcaption>Switching off one key head erases the knowledge at that layer; later layers rebuild it. Probe AUROC per layer.</figcaption></figure>
  <div class="take">
    <p><b>Real:</b> specific heads carry the signal; switching them off hurts more than 19 of 19 random sets.</p>
    <p><b>Spread out:</b> editing random neurons works as well as the targeted edit, and the model repairs itself
    (the Hydra effect{cite(2)}).</p>
    <p><b>So:</b> do not edit the judge. Read the knowledge directly with a probe. The motivating finding is from the 0.8B
    model; Parts 2–4 test it on stronger judges. Detail:
    <a href="https://claude.ai/artifact/Vaj4zN7NZifBAKDMd3z89y">module map report</a>.</p>
  </div>
</section>

<section>
  <div class="part">Part 2 · The cascade</div>
  <h2>Read first, think only when unsure</h2>
  <p class="claim">Each judge has three ways to answer. Two are free; only thinking costs tokens.</p>
  <div class="reads">
    <div style="--c:{GRAY}"><b>Trust</b><span>The gut verdict, thinking off.</span></div>
    <div style="--c:{BLUE}"><b>Read</b><span>A linear probe on the hidden state from the same pass{cite(3, 4)}. Needs ~100 labels.</span></div>
    <div style="--c:{NAVY}"><b>Think</b><span>Reason first (up to 1,024 tokens), then answer.</span></div>
  </div>
  <div class="tablewrap"><table>
    <thead><tr><th>Best single read (AUROC)</th><th>Safety · recognize</th><th>Focus · recognize</th><th>Math · solve</th><th>BFF · solve</th></tr></thead>
    <tbody>{win_rows}</tbody></table></div>
  <p class="meta">Reading wins on recognize tasks for every judge; thinking wins on solve tasks (Nemotron thinks only briefly).</p>
  <h3>The policy, step by step</h3>
  <figure>{cascade_diagram()}
  <figcaption>Gut and probe come from the same forward pass, calibrated (Platt scaling, as in{cite(3, 6)}) on ~100 labelled
  items per task so their confidence means the same thing everywhere. One confidence cutoff decides who thinks: math crosses it often (~40% of items),
  safety rarely (~5%); 20% of all items think.</figcaption></figure>
  <h3>Gut + read → think vs read → think</h3>
  <div class="tablewrap"><table>
    <thead><tr><th>Judge · mean of 5</th><th>Gut → think</th><th>Gut + read → think</th><th>Read → think</th>
    <th>Math (G+R / R)</th><th>Focus (G+R / R)</th></tr></thead>
    <tbody>{cmp_rows}</tbody></table></div>
  <p class="meta">All three use the same thinking budget and the same one cutoff. Both read policies beat gut → think by
  4–6 points and tie each other (within 0.4). Adding the gut helps a little on solve tasks (Math, BFF) and costs a little on
  recognize tasks, so read → think is the default.</p>
  <figure>{judge_bars}
  <figcaption>Mean accuracy over 5 benchmarks (axis starts at 0.65). Gut → think and read → think both think on 20% of items
  with one confidence cutoff; think on everything thinks on all. Gut → think is the usual confidence-based escalation{cite(8, 9)}.</figcaption></figure>
  <h3>Across benchmarks</h3>
  <p class="meta">Accuracy on held-out items (axis starts at 0.55). All policies except "think on everything" think on 20% of
  all items with one confidence cutoff, so math gets more thinking and safety less.</p>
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
  <div class="take">
    <p><b>Better:</b> {cell_ci(g_ci["qwen3.5-4b"])}, {cell_ci(g_ci["gpt-oss-20b"])} and {cell_ci(g_ci["nvidia-nemotron-nano-9b-v2"])}
    points over gut → think with the same budget (Qwen, gpt-oss, Nemotron).</p>
    <p><b>Cheaper:</b> beats thinking on everything for all three judges with a fifth of the thinking.</p>
    <p><b>Few labels</b> (prior work used 160–4,000{cite(3, 5, 6)}):</p>
    <ul class="tight">
      <li><b>Tested:</b> probe trained on 25, 50, 100, 200 or all labelled items (Qwen3.5-4B, 3 draws each), scored on held-out items.</li>
      <li><b>Recognize tasks:</b> beats the gut from 25–50 labels (Safety: gut {S5["safety"]["trust"]["good"]:.2f}, probe
      {S5["safety"]["probes"]["good"]["logreg"]["50"][0]:.2f} with 50); near its best by 100.</li>
      <li><b>Solve tasks:</b> need ~200 labels.</li>
      <li><b>Label-free probes</b> (trained on the judge's own confident or agreeing verdicts) only matched the gut.</li>
      <li><b>Why 100:</b> smallest budget near the ceiling on recognize tasks; the same items calibrate the cutoff. Fixed
      before the held-out benchmark and the other two judges.</li>
    </ul>
    <p><b>One cutoff:</b> spending thinking where the judge is unsure is the idea behind difficulty-adaptive compute{cite(7)};
    here the probe's own confidence does it.</p>
  </div>
</section>

<section>
  <div class="part">Part 3 · Dynamic jury vs other juries</div>
  <h2>A jury that thinks only where it is unsure</h2>
  <p class="claim">Three judges from three model families. Each gives its free probe verdict (read); the jury sums their
  calibrated confidence{cite(11)}; all three think only on the items where the jury is least sure (one cutoff).</p>
  <figure>{jury_chart}
  <figcaption>Mean accuracy over 5 benchmarks. Right: thinking calls per item (1 = one judge thinks on one item; 3 = all judges on every item).</figcaption></figure>
  <div class="grid2">
    <div class="tablewrap"><table>
      <thead><tr><th>Dynamic jury vs</th><th>Points [95% CI]</th></tr></thead>
      <tbody>
      <tr><th>Majority, every judge thinks</th><td class="num">{cell_ci(jm["think majority @3"])}</td></tr>
      <tr><th>Agreement jury (Isaac, team)</th><td class="num">{cell_ci(jm["agreement jury @3"])}</td></tr>
      <tr><th>Gut → think jury</th><td class="num">{cell_ci(jm["gut->think jury @0.6"])}</td></tr>
      <tr><th>Gut majority</th><td class="num">{cell_ci(jm["gut majority @0"])}</td></tr>
      </tbody></table></div>
    <div class="tablewrap"><table>
      <thead><tr><th>Benchmark</th><th>Dynamic</th><th>Think maj.</th><th>Agree.</th><th>Gut maj.</th></tr></thead>
      <tbody>{jury_bench}</tbody></table></div>
  </div>
  <div class="take">
    <p><b>More accurate:</b> beats every standard jury, by +{jm["think majority @3"]["d"] * 100:.1f} to +{jm["gut majority @0"]["d"] * 100:.1f} points.</p>
    <p><b>Cheaper:</b> one fifth of the thinking of juries that think on everything.</p>
    <p><b>Where:</b> biggest wins on recognize tasks; on math, thinking on everything is still best.</p>
  </div>
</section>

<section>
  <div class="part">Part 4 · Cheaper and more robust</div>
  <h2>Add judges only when needed</h2>
  <p class="claim">Ask one judge. If it is unsure, add a second. If still unsure, think. The same cascade, with judges as a
  rung; escalating to another model when unsure is a known pattern{cite(9, 10)}, here driven by free probe reads.</p>
  <figure>{diagram()}</figure>
  <div class="tablewrap"><table>
    <thead><tr><th>Policy</th><th>Accuracy</th><th>Forward passes</th><th>Thinking calls</th></tr></thead>
    <tbody>
    <tr><th>Full dynamic jury (3 judges)</th><td class="num">{ja["dynamic, all think @0.6"]:.3f}</td><td class="num">3</td><td class="num">0.6</td></tr>
    <tr><th>Escalation: read → 2nd judge → think</th><td class="num strong">{ea["escalate read e=0.5 t=0.2"]:.3f}</td><td class="num strong">1.5</td><td class="num strong">0.2</td></tr>
    <tr><th>Best judge alone (gpt-oss), read → think</th><td class="num">{ea["gptoss alone read t=0.2"]:.3f}</td><td class="num">1</td><td class="num">0.2</td></tr>
    </tbody></table></div>
  <p class="meta">Escalation keeps most of the full jury's accuracy with half the forward passes and a third of the thinking,
  and still beats the best single judge.</p>

  <h3>Robust when the best judge is unknown</h3>
  <div class="tablewrap"><table>
    <thead><tr><th>Dynamic jury vs a single judge</th><th>Points [95% CI]</th><th>Verdict</th></tr></thead>
    <tbody>
    <tr><th>Judge picked per task from the ~100 labels</th><td class="num">{cell_ci(jm["label-picked judge @0.2"])}</td><td>{ver(jm["label-picked judge @0.2"])}</td></tr>
    <tr><th>gpt-oss, known in hindsight to be best</th><td class="num">{cell_ci(jm["gptoss alone @0.2"])}</td><td>{ver(jm["gptoss alone @0.2"])}</td></tr>
    </tbody></table></div>
  <div class="take">
    <p><b>Cheaper:</b> escalation needs half the forward passes and a third of the thinking of the full jury.</p>
    <p><b>Robust:</b> the jury beats the judge you would pick from the labels, and the best judge known in hindsight.</p>
    <p><b>Trade-off:</b> the full jury costs 3× a single judge in forward passes; escalation brings that to 1.5×.</p>
  </div>
</section>

<section>
  <div class="part">Method</div>
  <h2>What we did</h2>
  <div class="steps">{steps_html}</div>
  <h3>What is new</h3>
  <p><b>Known, and cited:</b> judges know more than they say{cite(1, 12)}; models repair damaged circuits{cite(2)}; probes can
  act as judges{cite(3, 4)} and predict failures{cite(5, 6)}; compute can be allocated by difficulty{cite(7)}; uncertain items
  can be escalated{cite(8, 9, 10)}; noisy judge panels can be calibrated{cite(11)}.</p>
  <p><b>New here</b> (not found in our literature search): (1) for judges, reading the hidden state beats thinking on
  recognize tasks but not on solve tasks, at equal cost, across three model families; (2) ~50–100 labels suffice and
  label-free probes fail; (3) a read → escalate → think cascade with one confidence cutoff; (4) a dynamic jury built on probe
  confidence that beats majority, agreement and gut → think juries with a fifth of the thinking.</p>
  <h3>Limits</h3>
  <p class="meta">300–459 items per benchmark; three judges in the jury; probes need ~100 labels per task. The policy was refined
  after seeing results (calibration, one cutoff), so the held-out benchmark (Factuality) and the two added judges are the
  cleanest tests. The motivating weight-space study uses a smaller model (0.8B) than Parts 2–4. Code and numbers:
  <code>experiments/weight_space</code> and <code>experiments/trust_read_think</code> in the team repo.</p>
  <h3>References</h3>
  <ol class="refs">{refs_html}</ol>
</section>
</div>
"""
(R / "trust_read_think.html").write_text(html)
print("wrote", R / "trust_read_think.html", len(html) // 1024, "KB")
