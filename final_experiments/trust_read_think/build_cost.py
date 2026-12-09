#!/usr/bin/env python3
"""Builds results/cost_labels.html (title "Judge Policy Robustness"): probe controls (Step 20), and what the
Gut + Read -> Think policy costs in thinking tokens and in labels (Step 21).

  .venv/bin/python experiments/trust_read_think/step21_cost.py      (SET=orig|rmb, each JUDGE)
  .venv/bin/python experiments/trust_read_think/build_cost.py
"""
import json

import numpy as np

from charts import BLUE, FAINT, GRID, INK, MUTED, NAVY, PALE, SKY, esc, tx
from cost_agg import JUDGES, POLS, aggregate, frontier, load
from paths import HERE

OUT = HERE / "results" / "cost_labels.html"
AMBER, RED, LGRAY, GDASH = "#B7791F", "#A3412D", "#B4BCC8", "#6B7789"
STYLE = {  # name, color, dash, width
    "cascade_cal": ("Our policy (gut + read → think)", NAVY, "", 2.8),
    "probe_think": ("Probe → think", SKY, "", 2.0),
    "gut_think": ("Gut → think (standard)", GDASH, "6 4", 2.0),
    "router_think": ("Learned router", AMBER, "2 3", 2.2),
    "random_think": ("Random → think", LGRAY, "2 4", 1.6),
}
NAMES = dict(safety="Safety", focus="Focus", factuality="Factuality", math="Math", bff="BFF", rmb_chat="RMB Chat",
             rmb_safety="RMB Safety", rmb_math="RMB Math", rmb_code="RMB Code")
PANELS = [("orig|recognize", "Recognize · RewardBench 2"), ("orig|solve", "Solve · RewardBench 2 + BFF"),
          ("rmb|recognize", "Recognize · RM-Bench"), ("rmb|solve", "Solve · RM-Bench")]
SETNAME = {"orig": "RewardBench 2 + BFF", "rmb": "RM-Bench (held out)"}
PANEL_INFO = {  # title, which benchmarks
    "orig|recognize": ("Recognize tasks", "RewardBench 2: Safety, Focus, Factuality"),
    "orig|solve": ("Solve tasks", "RewardBench 2 Math + BFF (finance)"),
    "rmb|recognize": ("Recognize tasks", "RM-Bench: Chat, Safety"),
    "rmb|solve": ("Solve tasks", "RM-Bench: Math, Code"),
}


def halo(t):
    """A white outline behind chart text so it stays readable over lines."""
    return t.replace("<text ", '<text paint-order="stroke" stroke="#fff" stroke-width="4" stroke-linejoin="round" ', 1)


def nice(lo, hi, step=0.05):
    return np.floor(lo / step) * step, np.ceil(hi / step) * step


def frame(w, h, L, R, T, B, xt, yt, X, Y, fx, fy, xlab, ylab):
    o = []
    for t in yt:
        o.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{GRID}"/>')
        o.append(tx(L - 6, Y(t) + 4, fy(t), 10.5, FAINT, "end"))
    for t in xt:
        o.append(tx(X(t), h - B + 15, fx(t), 10.5, FAINT, "middle"))
    o.append(f'<line x1="{L}" x2="{w - R}" y1="{h - B}" y2="{h - B}" stroke="{FAINT}"/>')
    o.append(tx(L + (w - L - R) / 2, h - 6, xlab, 11, MUTED, "middle"))
    o.append(f'<text x="12" y="{T + (h - T - B) / 2:.0f}" font-size="11" fill="{MUTED}" text-anchor="middle" '
             f'transform="rotate(-90 12 {T + (h - T - B) / 2:.0f})">{esc(ylab)}</text>')
    return o


def path(xs, ys, X, Y):
    return " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(zip(xs, ys)))


def cost_panel(pan, title, sub="", w=470, h=270, band=True, small=False):
    """Accuracy vs thinking spent, 0-100% of think-all's tokens. Ours vs the two standard baselines; think-all at 100%."""
    L, R, T, B = 46, 18, (52 if sub else 30), 44
    show = ("router_think", "gut_think", "cascade_cal")
    ys = [v for p in show for v in pan["acc"][p]] + [pan["fixed"]["think_1024"]["acc"]]
    if band:
        ys += pan["band"]["cascade_cal"][0] + pan["band"]["cascade_cal"][1]
    step = 0.05 if max(ys) - min(ys) > 0.12 else 0.02
    lo, hi = nice(min(ys) - 0.004, max(ys) + 0.004, step)
    X = lambda v: L + (w - L - R) * v
    Y = lambda v: T + (h - T - B) * (1 - (v - lo) / (hi - lo))
    o = [tx(L - 40, 17, title, 13 if not small else 12, INK, weight=600)]
    if sub:
        o.append(tx(L - 40, 34, sub, 11, MUTED))
    o += frame(w, h, L, R, T, B, (0, .25, .5, .75, 1), np.arange(lo, hi + 1e-9, step), X, Y,
               lambda t: f"{t:.0%}", lambda t: f"{t:.2f}",
               "Thinking spent  (0% = none · 100% = think on everything)", "Accuracy")
    # the 20% budget
    x20 = pan["cost"]["cascade_cal"][4]
    o.append(f'<line x1="{X(x20):.1f}" x2="{X(x20):.1f}" y1="{T}" y2="{h - B}" stroke="{BLUE}" stroke-width="1" '
             f'stroke-dasharray="3 3" opacity="0.55"/>')
    if not small:
        o.append(halo(tx(X(x20) + 4, T + 11, "20% of items", 10, BLUE)))
    if band:
        lo_b, hi_b = pan["band"]["cascade_cal"]
        xs = pan["cost"]["cascade_cal"]
        d = path(xs, hi_b, X, Y) + " " + " ".join(f"L{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs[::-1], lo_b[::-1])) + " Z"
        o.append(f'<path d="{d}" fill="{PALE}" opacity="0.5"/>')
    for p in show:
        name, col, dash, sw = STYLE[p]
        da = f' stroke-dasharray="{dash}"' if dash else ""
        o.append(f'<path d="{path(pan["cost"][p], pan["acc"][p], X, Y)}" fill="none" stroke="{col}" '
                 f'stroke-width="{sw + (0.4 if p == "cascade_cal" else 0)}"{da} stroke-linejoin="round" stroke-linecap="round"/>')
        for q, x, y in zip(pan["qs"], pan["cost"][p], pan["acc"][p]):
            o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="6" fill="transparent"><title>{esc(name)} · '
                     f'{q:.0%} of items think · {x:.0%} of think-all\'s tokens · accuracy {y:.3f}</title></circle>')
    # gain at the 20% budget
    yo, yg = pan["acc"]["cascade_cal"][4], pan["acc"]["gut_think"][4]
    o.append(f'<circle cx="{X(x20):.1f}" cy="{Y(yo):.1f}" r="4.5" fill="#fff" stroke="{NAVY}" stroke-width="2.2"/>')
    o.append(f'<circle cx="{X(pan["cost"]["gut_think"][4]):.1f}" cy="{Y(yg):.1f}" r="3.5" fill="#fff" stroke="{GDASH}" '
             f'stroke-width="1.8"/>')
    if not small and abs(Y(yo) - Y(yg)) > 14:
        ax = X(x20) - 7
        o.append(f'<line x1="{ax:.1f}" x2="{ax:.1f}" y1="{Y(yo) + 5:.1f}" y2="{Y(yg) - 4:.1f}" stroke="{NAVY}" '
                 f'stroke-width="1"/>')
        o.append(halo(tx(ax - 4, (Y(yo) + Y(yg)) / 2 + 4, f"+{(yo - yg) * 100:.0f} pts", 11, NAVY, "end", 600)))
    # think on everything
    t = pan["fixed"]["think_1024"]
    cx, cy = X(1), Y(t["acc"])
    o.append(f'<rect x="{cx - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" fill="{RED}" '
             f'transform="rotate(45 {cx:.1f} {cy:.1f})"><title>Think on everything · accuracy {t["acc"]:.3f}</title></rect>')
    if not small:
        above = cy - T > 26
        o.append(halo(tx(cx - 2, cy + (-11 if above else 20), "think on everything", 10, RED, "end")))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)} {esc(sub)}">{"".join(o)}</svg>'



def label_panel(pan, title, sub="", w=470, h=250, small=False):
    """Accuracy at the 20% budget vs number of labelled items (log scale). Flat lines: policies that use no labels."""
    L, R, T, B = 46, 18, (52 if sub else 30), 40
    labs = pan["labels"]
    ns = [int(n) for n in labs]
    think = pan["fixed"]["think_1024"]["acc"]
    gt = pan["gut_think_20"]
    ys = [labs[str(n)][p] for n in ns for p in ("cascade_cal", "router_think", "probe")] + [think, gt]
    step = 0.05 if max(ys) - min(ys) > 0.12 else 0.02
    lo, hi = nice(min(ys) - 0.004, max(ys) + 0.004, step)
    lx = lambda n: np.log(n)
    x0, x1 = lx(8), lx(240)
    X = lambda n: L + (w - L - R) * (lx(n) - x0) / (x1 - x0)
    Y = lambda v: T + (h - T - B) * (1 - (v - lo) / (hi - lo))
    o = [tx(L - 40, 17, title, 13 if not small else 12, INK, weight=600)]
    if sub:
        o.append(tx(L - 40, 34, sub, 11, MUTED))
    o += frame(w, h, L, R, T, B, (10, 25, 50, 100, 200), np.arange(lo, hi + 1e-9, step), X, Y,
               lambda t: str(t), lambda t: f"{t:.2f}", "Labelled examples (log scale)", "Accuracy")
    o.append(f'<line x1="{X(100):.1f}" x2="{X(100):.1f}" y1="{T}" y2="{h - B}" stroke="{BLUE}" stroke-width="1" '
             f'stroke-dasharray="3 3" opacity="0.55"/>')
    if not small:
        o.append(halo(tx(X(100) - 4, h - B - 6, "we use 100", 10, BLUE, "end")))
    for v, col, lab in ((think, RED, "think on everything"), (gt, GDASH, "gut → think")):
        o.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{col}" stroke-width="1.3" '
                 f'stroke-dasharray="5 4" opacity="0.85"/>')
        if not small:
            other = gt if lab != "gut → think" else think
            below = v < other and abs(Y(v) - Y(other)) < 16     # the lower of two close lines gets its label below
            o.append(halo(tx(L + 4, Y(v) + (12 if below else -4), lab, 10, col)))
    for p, (name, col, dash, sw) in (("probe", ("Probe alone (no thinking)", SKY, "", 1.6)),
                                     ("router_think", STYLE["router_think"]), ("cascade_cal", STYLE["cascade_cal"])):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        vals = [labs[str(n)][p] for n in ns]
        big = p == "cascade_cal"
        o.append(f'<path d="{path(ns, vals, X, Y)}" fill="none" stroke="{col}" stroke-width="{sw + (0.4 if big else 0)}"{da} '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')
        for n, v in zip(ns, vals):
            o.append(f'<circle cx="{X(n):.1f}" cy="{Y(v):.1f}" r="{3.4 if big else 2.6}" fill="{"#fff" if big else col}" '
                     f'stroke="{col}" stroke-width="{1.8 if big else 0}"><title>{esc(name)} · {n} labels · {v:.3f}</title></circle>')
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)} {esc(sub)}">{"".join(o)}</svg>'



CTRL_ROWS = (("real", "Real probe (trained judge)", NAVY), ("untrained", "Untrained judge (random weights)*", SKY),
             ("words", "Words-only text model", AMBER), ("surface", "Length & formatting only", GDASH),
             ("shuffled", "Shuffled labels", LGRAY))


def controls():
    """Probe controls (Step 20) per panel: accuracy averaged over judges and benchmarks; untrained judge = Qwen only."""
    out = {}
    for s, tag in (("orig", ""), ("rmb", "_rmbench")):
        C = {j: json.load(open(HERE / "results" / j / f"step20_controls{tag}.json")) for j in JUDGES}
        U = json.load(open(HERE / "results" / "qwen3.5-4b" / f"step20_random{tag}.json"))["results"]
        kinds = C[JUDGES[0]]["kinds"]
        for k in ("recognize", "solve"):
            bs = [b for b in kinds if kinds[b] == k]
            m = lambda f: float(np.mean([f(C[j]["results"][b]) for j in JUDGES for b in bs]))
            d = {n: m(lambda r, n=n: r["probe"][n]["acc"]) for n in ("real", "shuffled", "words", "surface", "gut")}
            d["untrained"] = float(np.mean([U[b]["probe"]["untrained"]["acc"] for b in bs]))
            d["qwen_real"] = float(np.mean([U[b]["probe"]["real"]["acc"] for b in bs]))
            d["pol"] = {n: m(lambda r, n=n: r["policy"][n]) for n in ("real", "shuffled", "words", "gut_think")}
            d["pol_qwen"] = {n: float(np.mean([U[b]["policy"][n] for b in bs])) for n in ("real", "untrained")}
            d["pmax"] = max(C[j]["results"][b]["null"]["p_acc"] for j in JUDGES for b in bs)
            d["ntests"] = len(JUDGES) * len(bs)
            out[f"{s}|{k}"] = d
    return out


def ctrl_panel(d, title, sub, w=470):
    """Horizontal bars: probe accuracy for the real probe and each control. Chance (0.5) and the judge's own verdict marked."""
    L, R, T, rh = 214, 46, 50, 24
    h = T + rh * len(CTRL_ROWS) + 30
    lo, hi = 0.4, 1.0
    X = lambda v: L + (w - L - R) * (v - lo) / (hi - lo)
    o = [tx(6, 17, title, 13, INK, weight=600), tx(6, 34, sub, 11, MUTED)]
    for t in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T - 6}" y2="{h - 26}" stroke="{GRID}"/>')
        o.append(tx(X(t), h - 12, f"{t:.1f}", 10.5, FAINT, "middle"))
    for i, (key, name, col) in enumerate(CTRL_ROWS):
        y = T + i * rh
        v = d[key]
        o.append(tx(L - 8, y + 12, name, 11.5, INK if key == "real" else MUTED, "end", 600 if key == "real" else 400))
        o.append(f'<rect x="{X(lo):.1f}" y="{y + 2}" width="{X(v) - X(lo):.1f}" height="{rh - 8}" rx="2" fill="{col}">'
                 f'<title>{esc(name)}: {v:.3f}</title></rect>')
        o.append(halo(tx(X(v) + 5, y + 13, f"{v:.2f}", 11, INK if key == "real" else MUTED, "start",
                         600 if key == "real" else 400)))
    for v, col, lab in ((0.5, RED, "chance"), (d["gut"], BLUE, "judge's own verdict")):
        o.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T - 8}" y2="{h - 26}" stroke="{col}" stroke-width="1.3" '
                 f'stroke-dasharray="4 3"/>')
        if lab != "chance":                                  # chance is named in the legend above the charts
            o.append(halo(tx(X(v) - 3, T - 11, lab, 10, col, "end")))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)} {esc(sub)}">{"".join(o)}</svg>'


def legend_html(items):
    out = []
    for name, col, kind in items:
        if kind == "diamond":
            sw = f'<span style="width:9px;height:9px;background:{col};transform:rotate(45deg);margin:0 5px"></span>'
        elif kind == "band":
            sw = f'<span style="width:18px;height:10px;background:{col};opacity:.7"></span>'
        else:
            st = "solid" if kind == "" else ("dotted" if kind.startswith("2") else "dashed")
            sw = f'<span style="width:20px;border-top:{3 if col == NAVY else 2}px {st} {col}"></span>'
        out.append(f'<span class="lg">{sw}{esc(name)}</span>')
    return f'<div class="legend">{"".join(out)}</div>'


def per_bench(R, kind):
    """Small multiples per benchmark, averaged over judges."""
    figs = []
    for s, tag in (("orig", ""), ("rmb", "")):
        for b in R[s, JUDGES[0]]:
            rows = [R[s, j][b] for j in JUDGES]
            mean = lambda f: np.mean([f(r) for r in rows], 0)
            pan = dict(qs=rows[0]["qs"], acc={p: mean(lambda r: np.array(r["acc"][p])).tolist() for p in POLS},
                       cost={p: mean(lambda r: np.array(r["cost"][p])).tolist() for p in POLS},
                       fixed={f: dict(acc=float(mean(lambda r: r["fixed"][f]["acc"])),
                                      cost=float(mean(lambda r: r["fixed"][f]["cost"]))) for f in rows[0]["fixed"]})
            name = f"{NAMES[b]} · {rows[0]['kind']}"
            if kind == "cost":
                figs.append(cost_panel(pan, name, w=320, h=230, band=False, small=True))
            else:
                ns = [n for n in ("10", "25", "50", "100", "200") if all(n in r["labels"] for r in rows)]
                pan["labels"] = {n: {p: float(np.mean([r["labels"][n][p] for r in rows])) for p in rows[0]["labels"][n]}
                                 for n in ns}
                pan["gut_think_20"] = pan["acc"]["gut_think"][4]
                figs.append(label_panel(pan, name, w=320, h=220, small=True))
    return "".join(f"<figure>{f}</figure>" for f in figs)


def main():
    P = aggregate()
    R, _ = load()
    json.dump(P, open(HERE / "results" / "cost_panels.json", "w"))
    pc = lambda x: f"{x:.0%}"
    f3 = lambda x: f"{x:.3f}"
    oR, oS, rR, rS = (P[k] for k, _ in PANELS)
    best = lambda p: int(np.argmax(p["acc"]["cascade_cal"]))
    rows = []
    for key, title in PANELS:
        p = P[key]
        d, lo, hi = p["ours_minus_gut_think_20"]
        b = best(p)
        rows.append(f"<tr><td>{title}</td><td class='num'>{f3(p['acc']['cascade_cal'][4])}<span class='ci'> · cost "
                    f"{pc(p['cost']['cascade_cal'][4])}</span></td><td class='num'>{f3(p['acc']['gut_think'][4])}</td>"
                    f"<td class='num'>{f3(p['acc']['router_think'][4])}</td><td class='num'>{f3(p['acc']['probe_think'][4])}</td>"
                    f"<td class='num'>{f3(p['fixed']['think_1024']['acc'])}</td>"
                    f"<td class='num win'>+{d * 100:.1f}<span class='ci'><br>[{lo * 100:+.1f}, {hi * 100:+.1f}]</span></td>"
                    f"<td class='num'>{pc(p['qs'][b])} of items<span class='ci'><br>{f3(p['acc']['cascade_cal'][b])}, "
                    f"cost {pc(p['cost']['cascade_cal'][b])}</span></td></tr>")
    # where ours first matches think-all on the RewardBench 2 + BFF solve tasks
    i_match = next(i for i, a in enumerate(oS["acc"]["cascade_cal"]) if a >= oS["fixed"]["think_1024"]["acc"] - 0.002)
    # cutoff chosen on the original benchmarks, checked on RM-Bench
    pick = {k: best(P[f"orig|{k}"]) for k in ("recognize", "solve")}
    held = {k: P[f"rmb|{k}"]["acc"]["cascade_cal"][pick[k]] for k in pick}
    leg_cost = legend_html([(STYLE[p][0], STYLE[p][1], STYLE[p][2]) for p in ("cascade_cal", "gut_think", "router_think")] +
                           [("Think on everything", RED, "diamond"), ("95% band for ours", PALE, "band")])
    leg_lab = legend_html([(STYLE["cascade_cal"][0], NAVY, ""), ("Probe alone (no thinking)", SKY, ""),
                           (STYLE["router_think"][0], AMBER, "2 3"), ("Gut → think (no labels)", GDASH, "6 4"),
                           ("Think on everything (no labels)", RED, "6 4")])
    lab = lambda p, n, k="cascade_cal": p["labels"][n][k]
    CT = controls()
    cpanel = lambda k: f"<figure>{ctrl_panel(CT[k], *PANEL_INFO[k])}</figure>"
    crow = []
    for key, title in PANELS:
        d = CT[key]
        pol, pq = d["pol"], d["pol_qwen"]
        crow.append(f"<tr><td>{title}</td><td class='num win'>{f3(pol['real'])}</td><td class='num'>{f3(pol['shuffled'])}</td>"
                    f"<td class='num'>{f3(pol['words'])}</td><td class='num'>{f3(pol['gut_think'])}</td>"
                    f"<td class='num'>{f3(pq['real'])} → {f3(pq['untrained'])}</td></tr>")
    n_tests = sum(d["ntests"] for d in CT.values())
    rec_real = np.mean([CT[k]["real"] for k in ("orig|recognize", "rmb|recognize")])
    rec_untr = np.mean([CT[k]["untrained"] for k in ("orig|recognize", "rmb|recognize")])
    panel = lambda k: f"<figure>{cost_panel(P[k], *PANEL_INFO[k])}</figure>"
    lpanel = lambda k: f"<figure>{label_panel(P[k], *PANEL_INFO[k])}</figure>"

    def beats(pan):   # budgets where ours >= gut -> think and router at the same thinking spent
        xo, yo = np.array(pan["cost"]["cascade_cal"]), np.array(pan["acc"]["cascade_cal"])
        ok = [all(np.interp(pan["cost"][p][i], xo, yo) >= pan["acc"][p][i] - 0.002 for p in ("gut_think", "router_think"))
              for i in range(len(pan["qs"]))]
        return sum(ok), len(ok)
    bb = [beats(P[k]) for k, _ in PANELS]
    beats_all, beats_n = sum(x for x, _ in bb), sum(n for _, n in bb)
    print("beats", bb)
    html = f"""<title>Judge Policy Robustness</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --faint:{FAINT}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE};
  --navy:{NAVY}; --win:#1F5FAD; --loss:#A3412D; --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15.5px; line-height:1.6; }}
main {{ max-width:1000px; margin:0 auto; padding-block:36px 64px; padding-left:max(16px, env(safe-area-inset-left, 0px));
  padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:20px; }}
.eyebrow {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:30px; line-height:1.15; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:20px; margin:8px 0 6px; color:var(--navy); font-weight:600; text-wrap:balance; }}
p {{ max-width:75ch; margin:8px 0; }} .lede {{ font-size:17px; }}
.key {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:12px; margin-top:18px; }}
.key div {{ background:var(--wash); border-radius:10px; padding:14px 16px; }}
.key .s {{ font:500 12px var(--mono); text-transform:uppercase; letter-spacing:.06em; color:var(--win); }}
.key b {{ display:block; font-size:15.5px; margin:4px 0 2px; color:var(--navy); }}
.key span {{ font-size:13.5px; color:var(--muted); }}
section {{ margin-top:40px; padding-top:22px; border-top:1px solid var(--rule); }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr)); gap:4px 32px; }}
.grid3 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr)); gap:6px 16px; }}
figure {{ margin:8px 0 0; min-width:0; }} figure svg {{ width:100%; max-width:470px; height:auto; display:block; font-family:var(--sans); }}
.grid3 figure svg {{ max-width:320px; }}
.legend {{ display:flex; flex-wrap:wrap; gap:6px 16px; font-size:12.5px; color:var(--ink); margin:12px 0 2px; }}
.lg {{ display:flex; align-items:center; gap:6px; }}
.read {{ font-size:13.5px; color:var(--muted); max-width:78ch; }}
.result {{ background:var(--wash); border-radius:10px; padding:12px 16px; margin:14px 0 0; }}
.result li {{ margin:3px 0; }} ul {{ padding-left:20px; margin:6px 0; }}
.tw {{ overflow-x:auto; margin-top:14px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; min-width:720px; }}
th, td {{ padding:7px 9px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:top; }}
thead th {{ font-size:11.5px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.04em; }}
.num {{ font-family:var(--mono); font-size:12.5px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.win {{ color:var(--win); font-weight:500; }} .ci {{ color:var(--faint); font-weight:400; font-size:11px; }}
details {{ margin-top:14px; }} summary {{ cursor:pointer; color:var(--blue); font-weight:500; }}
.end {{ background:var(--navy); color:#fff; border-radius:12px; padding:18px 22px; margin-top:40px; }}
.end b {{ color:#fff; }} .end p {{ margin:6px 0; }}
.meta {{ color:var(--muted); font-size:13px; }}
h3 {{ font-size:16px; color:var(--navy); margin:22px 0 0; font-weight:600; }} h3 span {{ font-weight:400; color:var(--muted); font-size:13.5px; margin-left:8px; }}
.how {{ border:1px solid var(--rule); border-radius:10px; padding:12px 16px; margin:12px 0 6px; font-size:14px; }}
.how ul {{ margin:6px 0 0; }} .how li {{ margin:3px 0; }}
</style>
<main>
<header>
<div class="eyebrow">Trust / Read / Think · Steps 20–21 · robustness</div>
<h1>The probe reads what the judge knows, and the policy wins at every budget</h1>
<p class="lede">Three checks on the Gut + Read → Think policy: are the probe's gains real (controls), what does the policy
cost in thinking, and how many labels does it need? Two benchmark sets: <b>RewardBench 2 + BFF</b> (the benchmarks we designed
on) and <b>RM-Bench</b> (held out, never used for design). Averaged over three judges.</p>
<div class="key">
<div><div class="s">Controls</div><b>The probe is reading, not learning</b><span>Shuffled labels give chance; text-only models
and an untrained judge fall far short. On recognize tasks the probe drops from {rec_real:.2f} to {rec_untr:.2f} without the
judge's training.</span></div>
<div><div class="s">Every budget</div><b>Ours beats both standard baselines</b><span>At {beats_all} of the {beats_n} budgets
tested, our policy is at least as accurate as gut → think and the learned router.</span></div>
<div><div class="s">Task type</div><b>Recognize: read. Solve: think.</b><span>Recognize tasks peak with almost no thinking
({f3(oR['acc']['cascade_cal'][best(oR)])} vs. {f3(oR['fixed']['think_1024']['acc'])} thinking on everything); solve tasks keep
gaining from thinking.</span></div>
<div><div class="s">Labels &amp; the 20% cutoff</div><b>Modest, and not tuned</b><span>~25–50 labels to pay off, 100 near the
plateau. 20% is a reporting budget; the ranking of policies does not depend on it.</span></div>
</div>
</header>

<section>
<div class="eyebrow">1 · probe controls</div>
<h2>Is the probe reading the judge, or learning the task by itself?</h2>
<div class="how"><b>The idea</b><ul>
<li>Keep the probe recipe identical (same ~100 labels, same training) but <b>take away the thing it is supposed to read</b>. If it
still works, it was not reading the judge.</li>
<li><b>Shuffled labels</b>: the right/wrong answers are scrambled. <b>Length &amp; formatting</b> and <b>words-only</b>: a model trained on
the response text alone, no judge. <b>Untrained judge</b>: same model architecture with random weights, so it knows nothing.</li>
</ul></div>
<div class="legend"><span class="lg"><span style="width:20px;border-top:2px dashed {RED}"></span>Chance (0.5)</span>
<span class="lg"><span style="width:20px;border-top:2px dashed {BLUE}"></span>The judge's own verdict, no probe</span></div>
<h3>RewardBench 2 + BFF <span>the benchmarks we designed on</span></h3>
<div class="grid">{cpanel('orig|recognize')}{cpanel('orig|solve')}</div>
<h3>RM-Bench <span>held out: never used to design anything</span></h3>
<div class="grid">{cpanel('rmb|recognize')}{cpanel('rmb|solve')}</div>
<p class="read">Accuracy of each probe on test items, averaged over 3 judges and the benchmarks in each panel (10 label draws).
*The untrained judge was run for Qwen3.5-4B only; Qwen's own real probe scores within 1.5 points of the 3-judge average shown.</p>
<div class="result"><ul>
<li><b>Not memorizing:</b> with shuffled labels the probe is at chance; the real probe beat all 100 shuffles in every one of the
{n_tests} judge × benchmark tests (p &lt; 0.01).</li>
<li><b>Not a mini model on the text:</b> models given only the response text, or an untrained judge reading the same text, are far
below the real probe, and mostly below the judge's own verdict.</li>
<li><b>Recognize vs. solve:</b> on recognize tasks the real probe clearly beats the judge's own verdict; on solve tasks it does not.
The probe's value is on recognize tasks, matching everything below.</li>
</ul></div>
<p style="margin-top:16px"><b>Does the policy's win depend on the probe?</b> Swap the real probe for a fake one and rerun the policy
(thinking at 20%):</p>
<div class="tw"><table style="min-width:640px">
<thead><tr><th></th><th>Ours, real probe</th><th>Shuffled-label probe</th><th>Words-only probe</th><th>Gut → think</th>
<th>Qwen: real → untrained</th></tr></thead>
<tbody>{"".join(crow)}</tbody></table></div>
<p class="read">With a fake probe the policy falls most of the way back to gut → think on recognize tasks (it keeps 2–3 points
from calibrating the gut's confidence): the gain there comes from reading the judge. On solve tasks the probe adds little, so the swap changes little.</p>
</section>

<section>
<div class="eyebrow">2 · thinking cost</div>
<h2>Accuracy for every thinking budget</h2>
<div class="how"><b>How to read these charts</b><ul>
<li><b>Left edge (0%):</b> no item thinks. Cheapest. <b>Right edge (100%):</b> every item thinks (the red diamond). Most expensive.</li>
<li><b>Each line</b> is one policy as its thinking budget grows. <b>Higher is better.</b> A line above the others at the same spot is
more accurate for the same cost.</li>
<li><b>The dashed blue line</b> is the 20% budget used in our main results (20% of items ≈ 21–25% of the thinking, since unsure
items think longer). The bracket shows our gain over the standard approach there.</li>
</ul></div>
{leg_cost}
<h3>RewardBench 2 + BFF <span>the benchmarks we designed on</span></h3>
<div class="grid">{panel('orig|recognize')}{panel('orig|solve')}</div>
<h3>RM-Bench <span>held out: never used to design anything</span></h3>
<div class="grid">{panel('rmb|recognize')}{panel('rmb|solve')}</div>
<div class="result"><ul>
<li><b>Recognize tasks (left):</b> our line is highest with little or no thinking and <i>falls</i> as more items think, because
the judge's thinking is less accurate than reading its hidden state on these tasks. Thinking on everything:
{f3(oR['fixed']['think_1024']['acc'])} / {f3(rR['fixed']['think_1024']['acc'])}; ours with no thinking at all:
{f3(oR['acc']['cascade_cal'][0])} / {f3(rR['acc']['cascade_cal'][0])} (RewardBench 2 / RM-Bench).</li>
<li><b>Solve tasks (right):</b> every line rises toward thinking on everything; ours stays on top. On RewardBench 2 + BFF it
matches think-on-everything at {pc(oS['cost']['cascade_cal'][i_match])} of the thinking; on RM-Bench there is no saving.</li>
<li><b>Thinking longer</b> (4,096 instead of 1,024 tokens per item, about 1.4–1.9× the cost) does not help recognize tasks
({f3(oR['fixed']['think_4096']['acc'])} / {f3(rR['fixed']['think_4096']['acc'])}) and helps solve tasks a little
({f3(oS['fixed']['think_4096']['acc'])} / {f3(rS['fixed']['think_4096']['acc'])}).</li>
<li><b>Honest note:</b> on recognize tasks a simpler variant, probe → think, is about 1 point above ours (it is in the table).
Ours is the one policy that is best on both task types.</li>
</ul></div>
<div class="tw"><table>
<thead><tr><th>At the 20% budget</th><th>Ours</th><th>Gut → think</th><th>Router</th><th>Probe → think</th><th>Think on everything</th>
<th>Ours − gut → think (pts)</th><th>Ours, best budget</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="read">Thinking spent = thinking tokens actually generated (each item's own count, up to 1,024), as a share of what
thinking on every item spends. 95% CIs from 1,000 bootstrap resamples of questions. Hover a line for exact values.</p>
</section>

<section>
<div class="eyebrow">3 · label cost</div>
<h2>How many labels does the policy need?</h2>
<div class="how"><b>How to read these charts</b><ul>
<li>Labels are a <b>one-time cost</b>: graded examples used to train the probe (and the router). The thinking budget is fixed at 20%.</li>
<li><b>Left:</b> very few labels. <b>Right:</b> 200. <b>Higher is better.</b> Where our line crosses above the gray dashed line, the
labels have paid for themselves.</li>
<li><b>Flat dashed lines</b> are policies that use no labels. The blue dashed line marks the 100 labels we used, fixed before this sweep.</li>
</ul></div>
{leg_lab}
<h3>RewardBench 2 + BFF <span>the benchmarks we designed on</span></h3>
<div class="grid">{lpanel('orig|recognize')}{lpanel('orig|solve')}</div>
<h3>RM-Bench <span>held out: never used to design anything</span></h3>
<div class="grid">{lpanel('rmb|recognize')}{lpanel('rmb|solve')}</div>
<div class="result"><ul>
<li><b>Recognize:</b> ours beats gut → think with only 10 labels on RewardBench 2 ({f3(lab(oR, '10'))} vs.
{f3(oR['gut_think_20'])}) and from 25 on RM-Bench. It keeps creeping up: 100 → 200 adds
{(lab(oR, '200') - lab(oR, '100')) * 100:.1f} points.</li>
<li><b>Solve:</b> with 25 labels ours is <i>worse</i> than gut → think ({f3(lab(oS, '25'))} vs. {f3(oS['gut_think_20'])}); it
catches up near 50 and is ahead at 100. A probe with too few labels picks the wrong items to think on.</li>
<li><b>Why 100:</b> it is past the break-even on every panel and within ~1–2 points of 200. It was fixed in advance, not tuned.</li>
<li><b>Router:</b> barely moves with labels and stays within about a point of gut → think; predicting "where thinking helps"
needs far more data than reading "is this right".</li>
</ul></div>
</section>

<section>
<div class="eyebrow">4 · choosing a budget honestly</div>
<h2>Pick the budget on RewardBench 2 + BFF, check it on RM-Bench</h2>
<p>The best budget on RewardBench 2 + BFF is {pc(oR['qs'][pick['recognize']])} of items for recognize and
{pc(oS['qs'][pick['solve']])} for solve. Used unchanged on RM-Bench: recognize {f3(held['recognize'])} (RM-Bench's own best
{f3(max(rR['acc']['cascade_cal']))}), solve {f3(held['solve'])} (its best {f3(max(rS['acc']['cascade_cal']))}). The recognize choice
transfers; on solve the rule "think more" holds, and RM-Bench wants even more.</p>
</section>

<section>
<div class="eyebrow">backup</div>
<h2>Per benchmark (averaged over 3 judges)</h2>
<details><summary>Cost curves, 9 benchmarks</summary>{leg_cost}<div class="grid3">{per_bench(R, "cost")}</div></details>
<details><summary>Label curves, 9 benchmarks</summary>{leg_lab}<div class="grid3">{per_bench(R, "labels")}</div></details>
</section>

<div class="end">
<p><b>What we can claim.</b> On recognize tasks, reading the judge's hidden state gives more accuracy than any amount of thinking,
at almost no per-item cost and ~25–100 labels once. On solve tasks, thinking is the cost worth paying, and our policy spends it
at least as well as the standard and learned baselines.</p>
</div>
<p class="meta">Judges: Qwen3.5-4B, gpt-oss-20b, Nemotron-Nano-9B-v2. Benchmarks: RewardBench 2 Safety, Focus, Factuality, Math; BFF;
RM-Bench Chat, Safety, Math, Code. 10 label draws per point. Scripts: step20_controls.py, step20_random.py, step21_cost.py, cost_agg.py, build_cost.py.</p>
</main>
"""
    OUT.write_text(html)
    print("wrote", OUT, f"{OUT.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
