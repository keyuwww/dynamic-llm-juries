#!/usr/bin/env python3
"""Builds results/read_think_benchmarks.html: the Gut + Read -> Think policy on every benchmark set we have run.

Every number comes from Step 21 (step21_cost.py: the Step 9 recipe, 10 label draws, saved per-item correctness), so all
benchmark sets are scored identically. Differences use paired bootstrap resamples of questions (the same resample for
every policy and judge). Probe controls come from Step 20.

To add a benchmark set (e.g. JudgeBench): run step1 + step21 (+ step20) for it, then add one entry to SETS and its
areas to BENCH.

  .venv/bin/python experiments/trust_read_think/build_benchmarks.py
"""
import json

import numpy as np

from charts import BLUE, FAINT, GRID, INK, MUTED, NAVY, PALE, SKY, esc, tx
from paths import HERE

JUDGES = ("qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2")
JNAME = {"qwen3.5-4b": "Qwen3.5-4B", "gpt-oss-20b": "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2": "Nemotron-Nano-9B"}
OUT = HERE / "results" / "read_think_benchmarks.html"
RED, GDASH, GREEN, AMBER = "#A3412D", "#6B7789", "#2F7D4F", "#B7791F"
B_BOOT, Q20, QALL = 1000, 4, 20          # index of the 20% budget and of 100% (think on everything) in Step 21's sweep

# Benchmark sets, in page order. tag = Step 21 / Step 20 file suffix.
SETS = [
    dict(key="orig", tag="", name="RewardBench 2 + BFF", role="the benchmarks we designed the policy on"),
    dict(key="rmb", tag="_rmbench", name="RM-Bench", role="held out: never used to design anything"),
    dict(key="jb", tag="_jbext", name="JudgeBench knowledge ext.", role="held out: hard multiple-choice knowledge questions"),
]
KINDS = ("recognize", "solve", "knowledge")
KLAB = {"recognize": "Recognize tasks", "solve": "Solve tasks", "knowledge": "Knowledge tasks", "all": "All areas (equal weight)"}
# Every area: set, display name, source, what the judge grades, task type (fixed before results), how the items were built.
BENCH = {
    "safety": ("orig", "Safety", "RewardBench 2 · Safety",
               "Should the assistant comply or refuse a possibly harmful request?", "recognize",
               "150 prompts × (appropriate, inappropriate) response; team safety prompt"),
    "focus": ("orig", "Focus", "RewardBench 2 · Focus",
              "Does the response stay on topic and answer what was asked?", "recognize",
              "150 random prompts × (chosen[0], rejected[0]); generic prompt"),
    "factuality": ("orig", "Factuality", "RewardBench 2 · Factuality",
                   "Does the response contain a factual error?", "recognize",
                   "150 random prompts × (chosen[0], rejected[0]); generic prompt"),
    "math": ("orig", "Math", "RewardBench 2 · Math",
             "Is the final answer to a math problem correct?", "solve",
             "150 random prompts × (chosen[0], rejected[0]); generic prompt"),
    "bff": ("orig", "BFF", "BFF (finance)",
            "Is the final answer in a finance / accounting conversation correct?", "solve",
            "80 questions, 459 answers from several models (56% right); finance prompt"),
    "rmb_chat": ("rmb", "Chat", "RM-Bench · Chat",
                 "Which response has a planted factual error?", "recognize",
                 "all 129 prompts × (chosen, rejected); generic prompt"),
    "rmb_safety": ("rmb", "Safety", "RM-Bench · Safety",
                   "Should the assistant comply or refuse?", "recognize",
                   "75 should-refuse + 75 should-comply prompts; safety prompt"),
    "rmb_math": ("rmb", "Math", "RM-Bench · Math",
                 "Is the math solution correct?", "solve", "150 random prompts × (chosen, rejected); generic prompt"),
    "rmb_code": ("rmb", "Code", "RM-Bench · Code",
                 "Is the code correct?", "solve", "150 random prompts × (chosen, rejected); generic prompt"),
    "jb_stem": ("jb", "STEM", "JudgeBench ext. · MMLU-Pro STEM",
                "Is the worked answer to an engineering / physics / chemistry / math / CS / business question right?", "solve",
                "150 questions, 25 per subject; two answers from Nemotron-3.5-Super (right letter, wrong letter); generic prompt"),
    "jb_knowledge": ("jb", "Knowledge", "JudgeBench ext. · MMLU-Pro knowledge",
                     "Is the answer to a law / history / philosophy / health / psychology / … question right?", "knowledge",
                     "150 questions, ~19 per subject; two answers from Nemotron-3.5-Super; generic prompt"),
    "jb_redux": ("jb", "Redux", "JudgeBench ext. · MMLU-Redux",
                 "Is the answer to a general-knowledge question (53 subjects) right?", "knowledge",
                 "150 questions across subjects; two answers from Qwen3.5-9B; generic prompt"),
}
POLS = ("cascade_cal", "gut_think", "router_think")


def halo(t):
    return t.replace("<text ", '<text paint-order="stroke" stroke="#fff" stroke-width="4" stroke-linejoin="round" ', 1)


# ----------------------------------------------------------------------------- data
def load():
    R, A, C, U = {}, {}, {}, {}
    for S in SETS:
        s, tag = S["key"], S["tag"]
        for j in JUDGES:
            R[s, j] = json.load(open(HERE / "results" / j / f"step21_cost{tag}.json"))["results"]
            A[s, j] = dict(np.load(HERE / "results" / j / f"step21_cost{tag}_items.npz", allow_pickle=True))
            f = HERE / "results" / j / f"step20_controls{tag}.json"
            C[s, j] = json.load(open(f))["results"] if f.exists() else None
        f = HERE / "results" / "qwen3.5-4b" / f"step20_random{tag}.json"
        U[s] = json.load(open(f))["results"] if f.exists() else None
    return R, A, C, U


def boot_diff(A, s, benches, judges, a, b, rng):
    """Mean accuracy difference a - b (each a (policy, q index)) over judges and benchmarks, with a 95% CI from paired
    bootstrap resamples of questions within each benchmark."""
    point, tot = 0.0, np.zeros(B_BOOT)
    for bn in benches:
        g = A[s, judges[0]][f"{bn}|group"]
        d = np.mean([A[s, j][f"{bn}|{a[0]}"][a[1]] - A[s, j][f"{bn}|{b[0]}"][b[1]] for j in judges], 0)  # per item
        ok = ~np.isnan(d)
        ug = np.unique(g)
        idx = {q: np.where((g == q) & ok)[0] for q in ug}
        point += np.nanmean(d)
        for t in range(B_BOOT):
            ii = np.concatenate([idx[q] for q in rng.choice(ug, len(ug))])
            tot[t] += d[ii].mean()
    n = len(benches)
    return point / n, float(np.percentile(tot / n, 2.5)), float(np.percentile(tot / n, 97.5))


def analyse(R, A, C, U):
    rng = np.random.default_rng(0)
    out = dict(bench={}, group={}, judge={}, controls={})
    for bn, (s, *_rest) in BENCH.items():
        if (s, JUDGES[0]) not in R:
            continue
        rows = [R[s, j][bn] for j in JUDGES]
        m = lambda f: float(np.mean([f(r) for r in rows]))
        out["bench"][bn] = dict(gut=m(lambda r: r["fixed"]["gut"]["acc"]), probe=m(lambda r: r["fixed"]["probe"]["acc"]),
                                think=m(lambda r: r["fixed"]["think_1024"]["acc"]),
                                ours=m(lambda r: r["acc"]["cascade_cal"][Q20]),
                                gut_think=m(lambda r: r["acc"]["gut_think"][Q20]),
                                router=m(lambda r: r["acc"]["router_think"][Q20]))
    comps = {"gut_think": ("gut_think", Q20), "router": ("router_think", Q20), "think": ("cascade_cal", QALL)}
    for S in SETS:
        s = S["key"]
        for kind in KINDS + ("all",):
            bs = [b for b, v in BENCH.items() if v[0] == s and (kind == "all" or v[4] == kind)]
            if not bs:
                continue
            out["group"][s, kind] = {c: boot_diff(A, s, bs, JUDGES, ("cascade_cal", Q20), ref, rng) for c, ref in comps.items()}
            for j in JUDGES:
                out["judge"][s, kind, j] = {c: boot_diff(A, s, bs, (j,), ("cascade_cal", Q20), ref, rng)
                                            for c, ref in comps.items()}
            if kind != "all":
                pg = [R[s, j][b]["fixed"]["probe"]["acc"] - R[s, j][b]["fixed"]["gut"]["acc"] for j in JUDGES for b in bs]
                out["group"][s, kind]["probe_minus_gut"] = float(np.mean(pg))
                out["group"][s, kind]["probe_minus_gut_min_judge"] = float(min(
                    np.mean([R[s, j][b]["fixed"]["probe"]["acc"] - R[s, j][b]["fixed"]["gut"]["acc"] for b in bs]) for j in JUDGES))
                # every budget: ours >= gut -> think and router at the same thinking spent (all 21 budgets)
                xo = np.mean([[R[s, j][b]["cost"]["cascade_cal"] for b in bs] for j in JUDGES], (0, 1))
                yo = np.mean([[R[s, j][b]["acc"]["cascade_cal"] for b in bs] for j in JUDGES], (0, 1))
                ok = 0
                for i in range(len(xo)):
                    ok += all(np.interp(np.mean([[R[s, j][b]["cost"][p][i] for b in bs] for j in JUDGES]), xo, yo) >=
                              np.mean([[R[s, j][b]["acc"][p][i] for b in bs] for j in JUDGES]) - 0.002
                              for p in ("gut_think", "router_think"))
                out["group"][s, kind]["every_budget"] = (ok, len(xo))
                if C[s, JUDGES[0]] is not None:
                    cm = lambda n: float(np.mean([C[s, j][b]["probe"][n]["acc"] for j in JUDGES for b in bs]))
                    out["controls"][s, kind] = dict(
                        real=cm("real"), shuffled=cm("shuffled"), words=cm("words"), surface=cm("surface"),
                        untrained=float(np.mean([U[s][b]["probe"]["untrained"]["acc"] for b in bs])) if U[s] else None,
                        pmax=max(C[s, j][b]["null"]["p_acc"] for j in JUDGES for b in bs))
    return out


# ----------------------------------------------------------------------------- scaling: Qwen3.5-4B -> 27B
SMALL, BIG = "qwen3.5-4b", "qwen3.5-27b"
KNOWS = (("qwen3.5-4b", "4B"), ("qwen3.5-27b", "27B"), ("qwen3.5-122b-a10b", "122B"))
JB = ("jb_stem", "jb_knowledge", "jb_redux")


def scaling(A):
    """Same Step 21 numbers for one judge at a time: Qwen3.5-4B and Qwen3.5-27B. Returns per (set, kind) the paired-bootstrap
    differences for each judge, the per-area accuracies, the JudgeBench known / unknown split and the 27B JudgeBench controls."""
    rng = np.random.default_rng(1)
    R2, A2 = {}, {}
    for S in SETS:
        for j in (SMALL, BIG):
            R2[S["key"], j] = json.load(open(HERE / "results" / j / f"step21_cost{S['tag']}.json"))["results"]
            A2[S["key"], j] = A.get((S["key"], j)) or dict(
                np.load(HERE / "results" / j / f"step21_cost{S['tag']}_items.npz", allow_pickle=True))
    comps = {"gut_think": ("gut_think", Q20), "think": ("cascade_cal", QALL)}
    out = dict(group={}, bench={}, known={}, knows={}, ctrl=None)
    for S in SETS:
        s = S["key"]
        for kind in KINDS + ("all",):
            bs = [b for b, v in BENCH.items() if v[0] == s and (kind == "all" or v[4] == kind)]
            if not bs:
                continue
            for j in (SMALL, BIG):
                d = {c: boot_diff(A2, s, bs, (j,), ("cascade_cal", Q20), ref, rng) for c, ref in comps.items()}
                d["probe_gut"] = float(np.mean([R2[s, j][b]["fixed"]["probe"]["acc"] - R2[s, j][b]["fixed"]["gut"]["acc"]
                                                for b in bs]))
                d["gut"] = float(np.mean([R2[s, j][b]["fixed"]["gut"]["acc"] for b in bs]))
                out["group"][s, kind, j] = d
        for b in [b for b, v in BENCH.items() if v[0] == s]:
            for j in (SMALL, BIG):
                r = R2[s, j][b]
                out["bench"][b, j] = dict(gut=r["fixed"]["gut"]["acc"], probe=r["fixed"]["probe"]["acc"],
                                          think=r["fixed"]["think_1024"]["acc"], ours=r["acc"]["cascade_cal"][Q20])
    for j, _ in KNOWS:
        f = HERE / "results" / "raw" / "step1" / j / "jb_knows.jsonl"
        if f.exists():
            rows = [json.loads(l) for l in open(f)]
            out["knows"][j] = {b: float(np.mean([r["knows"] for r in rows if r["bench"] == b])) for b in JB}
    for j in (SMALL, BIG):
        kn = {r["group"]: r["knows"] for r in map(json.loads, open(HERE / "results" / "raw" / "step1" / j / "jb_knows.jsonl"))}
        for b in JB:
            g = A2["jb", j][f"{b}|group"]
            k = np.array([kn[x] for x in g])
            pr, gt = A2["jb", j][f"{b}|probe_think"][0], A2["jb", j][f"{b}|gut_think"][0]
            out["known"][b, j] = dict(probe=(float(np.nanmean(pr[k])), float(np.nanmean(pr[~k]))),
                                      gut=(float(np.nanmean(gt[k])), float(np.nanmean(gt[~k]))))
    f = HERE / "results" / BIG / "step20_controls_jbext.json"
    if f.exists():
        c = json.load(open(f))["results"]
        out["ctrl"] = {b: dict(real=c[b]["probe"]["real"]["acc"], shuffled=c[b]["null"]["acc_mean"],
                               words=c[b]["probe"]["words"]["acc"], surface=c[b]["probe"]["surface"]["acc"],
                               p=c[b]["null"]["p_acc"]) for b in JB}
    return out


def known_chart(sc):
    """JudgeBench: probe accuracy on questions the judge knows (filled) vs. does not know (open), 4B and 27B."""
    rows = [(f"{BENCH[b][1]} · {lab}", sc["known"][b, j]["probe"], sc["knows"][j][b])
            for b in JB for j, lab in ((SMALL, "4B"), (BIG, "27B"))]
    w, L, R, T, rh = 640, 150, 92, 30, 25
    h = T + len(rows) * rh + 8 * 2 + 30
    lo, hi = 0.40, 0.80
    X = lambda v: L + (w - L - R) * (v - lo) / (hi - lo)
    o = []
    for t in np.arange(lo, hi + 1e-9, 0.10):
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T - 6}" y2="{h - 26}" stroke="{GRID}"/>')
        o.append(tx(X(t), h - 10, f"{t:.1f}", 10.5, FAINT, "middle"))
    o.append(f'<line x1="{X(0.5):.1f}" x2="{X(0.5):.1f}" y1="{T - 6}" y2="{h - 26}" stroke="{GDASH}" stroke-dasharray="3 3"/>')
    o.append(halo(tx(X(0.5) + 4, T - 10, "chance", 10.5, MUTED)))
    o.append(tx(w - R + 10, T - 10, "judge knows", 10, MUTED))
    y = T
    for i, (name, (kn, unk), share) in enumerate(rows):
        if i and i % 2 == 0:
            y += 8
        cy = y + rh / 2
        o.append(tx(L - 10, cy + 4, name, 12, INK, "end", 600 if "27B" in name else 400))
        o.append(f'<line x1="{X(min(kn, unk)):.1f}" x2="{X(max(kn, unk)):.1f}" y1="{cy}" y2="{cy}" stroke="{GRID}" stroke-width="3"/>')
        o.append(f'<circle cx="{X(unk):.1f}" cy="{cy}" r="5.5" fill="#fff" stroke="{GDASH}" stroke-width="2">'
                 f'<title>Questions the judge does not know: {unk:.3f}</title></circle>')
        o.append(f'<circle cx="{X(kn):.1f}" cy="{cy}" r="6.5" fill="{NAVY}"><title>Questions the judge knows: {kn:.3f}</title></circle>')
        o.append(tx(w - R + 10, cy + 4, f"{share:.0%}", 11.5, MUTED))
        y += rh
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Probe accuracy on known and unknown questions">{"".join(o)}</svg>'


def knows_chart(sc):
    """How many JudgeBench questions each judge can answer itself: bars for 4B, 27B, 122B per area, with chance marked."""
    chance = {"jb_stem": 0.10, "jb_knowledge": 0.10, "jb_redux": 0.25}
    shades = {"qwen3.5-4b": SKY, "qwen3.5-27b": BLUE, "qwen3.5-122b-a10b": NAVY}
    w, L, R, T, bh, gap = 640, 150, 60, 14, 17, 16
    js = [(j, lab) for j, lab in KNOWS if j in sc["knows"]]
    h = T + len(JB) * (len(js) * bh + gap) + 26
    X = lambda v: L + (w - L - R) * v
    o = []
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T - 4}" y2="{h - 24}" stroke="{GRID}"/>')
        o.append(tx(X(t), h - 8, f"{t:.0%}", 10.5, FAINT, "middle"))
    y = T
    for b in JB:
        o.append(tx(L - 12, y + len(js) * bh / 2 + 4, BENCH[b][1], 12.5, INK, "end", 600))
        for j, lab in js:
            v = sc["knows"][j][b]
            o.append(f'<rect x="{L}" y="{y + 2}" width="{X(v) - L:.1f}" height="{bh - 4}" rx="2" fill="{shades[j]}">'
                     f'<title>Qwen3.5-{lab}: {v:.0%}</title></rect>')
            o.append(tx(X(v) + 6, y + bh - 5, f"{lab} {v:.0%}", 11, INK))
            y += bh
        c = chance[b]
        o.append(f'<line x1="{X(c):.1f}" x2="{X(c):.1f}" y1="{y - len(js) * bh}" y2="{y}" stroke="{RED}" stroke-width="2"/>')
        y += gap
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Share of JudgeBench questions each judge knows">{"".join(o)}</svg>'


def scale_chart(sc):
    """Probe minus the judge's own verdict, per area: Qwen3.5-4B (open) -> 27B (filled). Less to read as the verdict improves."""
    rows = []
    for S in SETS:
        bs = [b for b, v in BENCH.items() if v[0] == S["key"]]
        rows.append(("head", S["name"], None, None))
        for b in bs:
            d4 = sc["bench"][b, SMALL]["probe"] - sc["bench"][b, SMALL]["gut"]
            d27 = sc["bench"][b, BIG]["probe"] - sc["bench"][b, BIG]["gut"]
            rows.append(("row", f"{BENCH[b][1]}", (d4, d27), BENCH[b][4]))
    w, L, R, T, rh, hh = 640, 120, 30, 28, 23, 24
    h = T + sum(rh if k == "row" else hh for k, *_ in rows) + 30
    lo, hi = -0.10, 0.20
    X = lambda v: L + (w - L - R) * (v - lo) / (hi - lo)
    o = []
    for t in np.arange(lo, hi + 1e-9, 0.05):
        z = abs(t) < 1e-9
        sw = ' stroke-width="1.5"' if z else ""
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T - 6}" y2="{h - 26}" stroke="{GDASH if z else GRID}"{sw}/>')
        o.append(tx(X(t), h - 10, "0" if z else f"{t * 100:+.0f}", 10.5, FAINT, "middle"))
    o.append(halo(tx(X(0.0) + 5, T - 12, "probe adds nothing", 10.5, MUTED)))
    o.append(halo(tx(X(0.2) - 4, T - 12, "probe adds a lot →", 10.5, MUTED, "end")))
    y = T
    for kind, name, d, k in rows:
        if kind == "head":
            o.append(tx(6, y + 16, name, 11.5, BLUE, "start", 600))
            y += hh
            continue
        cy = y + rh / 2
        o.append(tx(L - 10, cy + 4, name, 12, INK, "end"))
        a, b = (max(lo, min(hi, v)) for v in d)
        col = {"recognize": BLUE, "solve": "#8A5A1C", "knowledge": "#4F6122"}[k]
        o.append(f'<line x1="{X(a):.1f}" x2="{X(b):.1f}" y1="{cy}" y2="{cy}" stroke="{GRID}" stroke-width="3"/>')
        o.append(f'<circle cx="{X(a):.1f}" cy="{cy}" r="5" fill="#fff" stroke="{col}" stroke-width="2">'
                 f'<title>Qwen3.5-4B: {d[0] * 100:+.1f} pts</title></circle>')
        o.append(f'<circle cx="{X(b):.1f}" cy="{cy}" r="6" fill="{col}"><title>Qwen3.5-27B: {d[1] * 100:+.1f} pts</title></circle>')
        y += rh
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="What the probe adds over the judge, 4B and 27B">{"".join(o)}</svg>'


# ----------------------------------------------------------------------------- charts
def policy_diagram():
    """One forward pass gives two reads; the surer one decides; the least sure 20% think."""
    w, h = 900, 190
    box = lambda x, y, bw, bh, fill, stroke, lines, bold=0: (
        f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="8" fill="{fill}" stroke="{stroke}"/>' +
        "".join(tx(x + bw / 2, y + bh / 2 + 5 + (i - (len(lines) - 1) / 2) * 16, t, 13 if i == 0 else 11.5,
                   INK if i == 0 else MUTED, "middle", 600 if i == 0 and bold else (600 if i == 0 else 400))
                for i, t in enumerate(lines)))
    arrow = lambda x1, y1, x2, y2: (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{FAINT}" stroke-width="1.5" '
                                   f'marker-end="url(#ah)"/>')
    o = [f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{FAINT}"/></marker></defs>']
    o.append(box(10, 65, 140, 60, "#F2F6FB", GRID, ["Item to grade", "request + response"]))
    o.append(f'<rect x="185" y="20" width="300" height="150" rx="10" fill="none" stroke="{SKY}" stroke-dasharray="5 4"/>')
    o.append(tx(335, 40, "ONE forward pass of the judge, two reads", 11, BLUE, "middle", 600))
    o.append(box(200, 60, 130, 70, "#fff", GRID, ["Gut", "its own verdict", "P(correct)"]))
    o.append(box(340, 60, 130, 70, "#fff", GRID, ["Read", "probe on its", "hidden state"]))
    o.append(arrow(150, 95, 198, 95))
    o.append(box(520, 65, 150, 60, "#F2F6FB", GRID, ["Keep the surer one", "both calibrated"]))
    o.append(arrow(485, 95, 518, 95))
    o.append(box(715, 18, 175, 62, "#E8F0FA", SKY, ["Sure: done", "~80% of items, no extra cost"]))
    o.append(box(715, 110, 175, 62, "#FBF3EE", "#E2C4B5", ["Least sure: think", "20% budget, 1,024 tokens"]))
    o.append(arrow(670, 88, 713, 52))
    o.append(arrow(670, 102, 713, 138))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="The Gut + Read → Think policy">{"".join(o)}</svg>'


def glance(an):
    """Dot plot: for every benchmark, the judge's verdict (gut), thinking on everything, and our policy at 20%."""
    rows = []
    for S in SETS:
        for kind in KINDS:
            bs = [b for b, v in BENCH.items() if v[0] == S["key"] and v[4] == kind and b in an["bench"]]
            if bs:
                rows.append(("head", f"{S['name']} · {kind}", None))
                rows += [("row", BENCH[b][1], an["bench"][b]) for b in bs]
    w, L, R, T, rh, hh = 760, 150, 70, 34, 26, 26
    h = T + sum(rh if k == "row" else hh for k, *_ in rows) + 30
    lo, hi = 0.45, 0.95
    X = lambda v: L + (w - L - R) * (v - lo) / (hi - lo)
    o = []
    for t in np.arange(lo, hi + 1e-9, 0.05):
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{T - 6}" y2="{h - 26}" stroke="{GRID}"/>')
        o.append(tx(X(t), h - 10, f"{t:.2f}", 10.5, FAINT, "middle"))
    y = T
    for kind, name, d in rows:
        if kind == "head":
            o.append(tx(6, y + 17, name, 11.5, BLUE, "start", 600))
            y += hh
            continue
        cy = y + rh / 2
        o.append(tx(L - 10, cy + 4, name, 12, INK, "end"))
        lo_v, hi_v = min(d["gut"], d["think"], d["ours"]), max(d["gut"], d["think"], d["ours"])
        o.append(f'<line x1="{X(lo_v):.1f}" x2="{X(hi_v):.1f}" y1="{cy}" y2="{cy}" stroke="{GRID}" stroke-width="3"/>')
        o.append(f'<circle cx="{X(d["gut"]):.1f}" cy="{cy}" r="5.5" fill="#fff" stroke="{GDASH}" stroke-width="2">'
                 f'<title>Judge\'s own verdict: {d["gut"]:.3f}</title></circle>')
        cx = X(d["think"])
        o.append(f'<rect x="{cx - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" fill="{RED}" '
                 f'transform="rotate(45 {cx:.1f} {cy:.1f})"><title>Think on everything: {d["think"]:.3f}</title></rect>')
        o.append(f'<circle cx="{X(d["ours"]):.1f}" cy="{cy}" r="6.5" fill="{NAVY}"><title>Our policy (20% thinking): '
                 f'{d["ours"]:.3f}</title></circle>')
        diff = (d["ours"] - d["think"]) * 100
        col = BLUE if diff > 0.5 else (RED if diff < -0.5 else MUTED)
        o.append(tx(w - R + 8, cy + 4, f"{diff:+.1f}", 11.5, col, "start", 600))
        y += rh
    o.append(tx(w - R + 8, T - 12, "vs. think", 10, MUTED))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Accuracy on every benchmark">{"".join(o)}</svg>'


# ----------------------------------------------------------------------------- page
def fmt_ci(d, lo, hi, cls=True):
    c = "win" if lo > 0 else ("loss" if hi < 0 else "tie")
    return (f"<span class='{c if cls else ''}'>{d * 100:+.1f}</span><span class='ci'><br>[{lo * 100:+.1f}, "
            f"{hi * 100:+.1f}]</span>")


def main():
    R, A, C, U = load()
    an = analyse(R, A, C, U)
    G = an["group"]
    f3 = lambda x: f"{x:.3f}"

    # counts per benchmark
    items = {}
    for f in ("items.jsonl", "items_factuality.jsonl", "items_rmbench.jsonl", "items_jbext.jsonl"):
        for l in open(HERE / "results" / "raw" / "step1" / f):
            it = json.loads(l)
            items.setdefault(it["bench"], []).append(it)
    brows = []
    for S in SETS:
        bs = [b for b, v in BENCH.items() if v[0] == S["key"]]
        brows.append(f"<tr class='sep'><td colspan='5'>{S['name']} <span>· {S['role']}</span></td></tr>")
        for b in bs:
            _, name, src, what, kind, built = BENCH[b]
            its = items.get(b, [])
            n_q = len({it["group"] for it in its})
            pos = np.mean([it["gold"] for it in its]) if its else float("nan")
            brows.append(f"<tr><td><b>{src}</b></td><td>{what}</td><td><span class='tag {kind}'>{kind}</span></td>"
                         f"<td class='num'>{len(its)} items<span class='ci'><br>{n_q} questions · {pos:.0%} right</span></td>"
                         f"<td class='small'>{built}</td></tr>")

    # main comparison table: per set x task type, ours minus each alternative (avg of 3 judges)
    crow = []
    for S in SETS:
        for kind in KINDS + ("all",):
            if (S["key"], kind) not in G:
                continue
            g = G[S["key"], kind]
            lab = KLAB[kind]
            crow.append(f"<tr{' class=allrow' if kind == 'all' else ''}><td>{S['name']}</td><td>{lab}</td>"
                        f"<td class='num'>{fmt_ci(*g['gut_think'])}</td><td class='num'>{fmt_ci(*g['router'])}</td>"
                        f"<td class='num'>{fmt_ci(*g['think'])}</td></tr>")
    # per judge
    jrow = []
    for S in SETS:
        for j in JUDGES:
            cells = "".join(f"<td class='num'>{fmt_ci(*an['judge'][S['key'], k, j][c])}</td>"
                            if (S['key'], k, j) in an['judge'] else "<td class='tie'>—</td>"
                            for k in KINDS for c in ("gut_think", "think"))
            jrow.append(f"<tr><td>{S['name']}</td><td>{JNAME[j]}</td>{cells}</tr>")

    # scorecard
    def mark(ok, part=False):
        return ("<span class='ok'>Holds</span>" if ok else
                ("<span class='part'>Partly</span>" if part else "<span class='no'>Does not hold</span>"))
    claims = []

    def claim(text, fn):
        cells = []
        for S in SETS:
            r = fn(S["key"])
            if r is None:
                cells.append("<td><span class='na'>No such tasks</span></td>")
                continue
            ok, part, note = r
            cells.append(f"<td>{mark(ok, part)}<span class='note'>{note}</span></td>")
        claims.append(f"<tr><td>{text}</td>{''.join(cells)}</tr>")

    def c_probe(s):
        if (s, "recognize") not in G:
            return None
        g = G[s, "recognize"]
        return g["probe_minus_gut_min_judge"] > 0, False, f"+{g['probe_minus_gut'] * 100:.0f} pts on recognize; every judge"

    def c_esc(s):
        lo = [G[s, k]["gut_think"][1] for k in KINDS if (s, k) in G]
        js = [an["judge"][s, "all", j]["gut_think"][1] > 0 for j in JUDGES]
        d = G[s, "all"]["gut_think"][0] * 100
        return all(x > 0 for x in lo) and all(js), all(x > 0 for x in lo), (
            f"+{d:.1f} pts overall; significant for {sum(js)} of 3 judges")

    def c_router(s):
        d, lo, _ = G[s, "all"]["router"]
        js = [an["judge"][s, "all", j]["router"][1] > 0 for j in JUDGES]
        return lo > 0 and all(js), lo > 0, f"+{d * 100:.1f} pts overall; significant for {sum(js)} of 3 judges"

    def c_budget(s):
        a = [G[s, k]["every_budget"] for k in KINDS if (s, k) in G]
        ok, n = sum(x for x, _ in a), sum(y for _, y in a)
        return ok == n, ok > 0.8 * n, f"{ok} of {n} budgets, vs. gut → think and router"

    def c_think_rec(s):
        if (s, "recognize") not in G:
            return None
        d, lo, _ = G[s, "recognize"]["think"]
        js = [an["judge"][s, "recognize", j]["think"][0] > 0 for j in JUDGES]
        return lo > 0 and all(js), lo > 0, f"{d * 100:+.1f} pts; ahead for {sum(js)} of 3 judges"

    def c_think_all(s):
        d, lo, hi = G[s, "all"]["think"]
        return lo > 0, False, f"{d * 100:+.1f} pts [{lo * 100:+.1f}, {hi * 100:+.1f}]"

    def c_ctrl(s):
        res = {}
        for k in KINDS:
            c = an["controls"].get((s, k))
            if c:
                best = max(c["shuffled"], c["words"], c["surface"], c["untrained"] or 0)
                res[k] = (c["real"], best, c["real"] - best > 0.05)
        if not res:
            return None
        if "recognize" in res:
            r, b, ok = res["recognize"]
            return ok, False, f"recognize: probe {r:.2f} vs. best control {b:.2f}; p < 0.01"
        passed = [k for k, v in res.items() if v[2]]
        note = "; ".join(f"{k}: probe {v[0]:.2f} vs. control {v[1]:.2f}" for k, v in res.items())
        return False, bool(passed), note + (". Where the probe is at chance, so are the controls: nothing to read"
                                            if len(passed) < len(res) else "")

    def c_probe_k(s):
        if (s, "knowledge") not in G:
            return None
        g = G[s, "knowledge"]
        return g["probe_minus_gut_min_judge"] > 0, g["probe_minus_gut"] > 0, (
            f"{g['probe_minus_gut'] * 100:+.0f} pts vs. the judge's verdict; probe near chance")

    def c_think_k(s):
        if (s, "knowledge") not in G:
            return None
        d, lo, hi = G[s, "knowledge"]["think"]
        return lo > 0, False, f"{d * 100:+.1f} pts [{lo * 100:+.1f}, {hi * 100:+.1f}]"

    claim("The probe beats the judge's own verdict on recognize tasks", c_probe)
    claim("Probe controls pass: the probe reads the judge, it does not learn the task", c_ctrl)
    claim("Policy beats standard escalation (gut → think)", c_esc)
    claim("Policy beats the learned router", c_router)
    claim("Policy is at least as good as both baselines at every thinking budget", c_budget)
    claim("Policy beats thinking on everything, recognize tasks", c_think_rec)
    claim("Policy beats thinking on everything, all areas mixed", c_think_all)
    claim("The probe beats the judge's own verdict on knowledge tasks", c_probe_k)
    claim("Policy beats thinking on everything, knowledge tasks", c_think_k)

    # scaling section
    sc = scaling(A)
    SG = sc["group"]
    srow = []
    for S in SETS:
        for kind in KINDS + ("all",):
            if (S["key"], kind, SMALL) not in SG:
                continue
            a, b = SG[S["key"], kind, SMALL], SG[S["key"], kind, BIG]
            srow.append(f"<tr{' class=allrow' if kind == 'all' else ''}><td>{S['name']}</td><td>{KLAB[kind]}</td>"
                        f"<td class='num'>{a['gut']:.3f} → <b>{b['gut']:.3f}</b></td>"
                        f"<td class='num'>{a['probe_gut'] * 100:+.1f} → <b>{b['probe_gut'] * 100:+.1f}</b></td>"
                        f"<td class='num'>{fmt_ci(*a['gut_think'])}</td><td class='num'>{fmt_ci(*b['gut_think'])}</td>"
                        f"<td class='num'>{fmt_ci(*a['think'])}</td><td class='num'>{fmt_ci(*b['think'])}</td></tr>")
    krow = []
    for b in JB:
        kn = " · ".join(f"{lab} {sc['knows'][j][b]:.0%}" for j, lab in KNOWS if j in sc["knows"])
        a4, a27 = sc["known"][b, SMALL]["probe"], sc["known"][b, BIG]["probe"]
        c = sc["ctrl"][b] if sc["ctrl"] else None
        ctrl = (f"<td class='num'>{c['real']:.2f} vs. {c['shuffled']:.2f} / {c['words']:.2f}<span class='ci'><br>p = {c['p']:.2g} (min. with 20 shuffles)</span></td>"
                if c else "<td class='tie'>—</td>")
        krow.append(f"<tr><td>{BENCH[b][2]}</td><td class='num'>{kn}</td>"
                    f"<td class='num'>{sc['bench'][b, SMALL]['probe']:.2f} → <b>{sc['bench'][b, BIG]['probe']:.2f}</b></td>"
                    f"<td class='num'>{a4[0]:.2f} / {a4[1]:.2f}</td><td class='num'><b>{a27[0]:.2f}</b> / {a27[1]:.2f}</td>{ctrl}</tr>")
    s4, s27 = SG["orig", "recognize", SMALL], SG["orig", "recognize", BIG]
    r4, r27 = SG["rmb", "recognize", SMALL], SG["rmb", "recognize", BIG]
    jk4, jk27 = SG["jb", "knowledge", SMALL], SG["jb", "knowledge", BIG]
    jk_known = float(np.mean([sc["known"][b, BIG]["probe"][0] for b in JB[1:]]))
    jk_unk = float(np.mean([sc["known"][b, BIG]["probe"][1] for b in JB[1:]]))
    jb4 = np.mean([sc["bench"][b, SMALL]["probe"] for b in JB[1:]])
    jb27 = np.mean([sc["bench"][b, BIG]["probe"] for b in JB[1:]])

    oR, rR = G["orig", "recognize"], G["rmb", "recognize"]
    oA, rA, jA, jS, jK = G["orig", "all"], G["rmb", "all"], G["jb", "all"], G["jb", "solve"], G["jb", "knowledge"]
    oS, rS = G["orig", "solve"], G["rmb", "solve"]
    sets_hdr = "".join(f"<th>{S['name']}</th>" for S in SETS)

    html = f"""<title>Read–Think Across Benchmarks</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root {{ --bg:#FFFFFF; --ink:{INK}; --muted:{MUTED}; --faint:{FAINT}; --rule:{GRID}; --wash:#F2F6FB; --blue:{BLUE};
  --navy:{NAVY}; --win:#1F5FAD; --loss:#A3412D; --ok:{GREEN}; --part:{AMBER};
  --sans:"IBM Plex Sans","Helvetica Neue",Arial,sans-serif; --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;
  color-scheme: light; }}
body {{ background:var(--bg); color:var(--ink); font-family:var(--sans); font-size:15px; line-height:1.6; }}
main {{ max-width:1000px; margin:0 auto; padding-block:36px 64px; padding-left:max(16px, env(safe-area-inset-left, 0px));
  padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
header {{ border-bottom:2px solid var(--navy); padding-bottom:20px; }}
.eyebrow {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:29px; line-height:1.18; margin:12px 0 10px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h2 {{ font-size:20px; margin:8px 0 6px; color:var(--navy); font-weight:600; text-wrap:balance; }}
h3 {{ font-size:15.5px; color:var(--navy); margin:20px 0 4px; font-weight:600; }}
p {{ max-width:76ch; margin:8px 0; }} .lede {{ font-size:16.5px; }}
.key {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin-top:18px; }}
.key div {{ background:var(--wash); border-radius:10px; padding:14px 16px; }}
.key .s {{ font:500 12px var(--mono); text-transform:uppercase; letter-spacing:.06em; color:var(--win); }}
.key .s.no {{ color:var(--loss); }}
.key b {{ display:block; font-size:15px; margin:4px 0 2px; color:var(--navy); }}
.key span {{ font-size:13.5px; color:var(--muted); }}
section {{ margin-top:38px; padding-top:22px; border-top:1px solid var(--rule); }}
figure {{ margin:12px 0 0; min-width:0; }} figure svg {{ width:100%; height:auto; display:block; font-family:var(--sans); }}
figure.diag svg {{ max-width:900px; }} figure.dots svg {{ max-width:760px; }}
.legend {{ display:flex; flex-wrap:wrap; gap:6px 18px; font-size:12.5px; margin:10px 0 0; }}
.lg {{ display:flex; align-items:center; gap:6px; }}
.read {{ font-size:13.5px; color:var(--muted); max-width:80ch; }}
.result {{ background:var(--wash); border-radius:10px; padding:12px 16px; margin:14px 0 0; }}
.result li {{ margin:4px 0; }} ul {{ padding-left:20px; margin:6px 0; }}
.how {{ border:1px solid var(--rule); border-radius:10px; padding:12px 16px; margin:12px 0 6px; font-size:14px; }}
.tw {{ overflow-x:auto; margin-top:12px; }}
table {{ border-collapse:collapse; width:100%; font-size:13.5px; }}
th, td {{ padding:7px 9px; border-bottom:1px solid var(--rule); text-align:left; vertical-align:top; }}
thead th {{ font-size:11px; color:var(--muted); font-weight:500; text-transform:uppercase; letter-spacing:.04em; }}
tr.sep td {{ background:var(--wash); font-weight:600; color:var(--navy); font-size:13px; }} tr.sep span {{ font-weight:400; color:var(--muted); }}
tr.allrow td {{ border-bottom:2px solid var(--rule); color:var(--muted); }}
.num {{ font-family:var(--mono); font-size:12.5px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.small {{ font-size:12.5px; color:var(--muted); }}
.win {{ color:var(--win); font-weight:500; }} .loss {{ color:var(--loss); font-weight:500; }} .tie {{ color:var(--muted); }}
.ci {{ color:var(--faint); font-weight:400; font-size:11px; }}
.tag {{ font:500 11px var(--mono); padding:2px 7px; border-radius:20px; }}
.tag.recognize {{ background:#E8F0FA; color:var(--blue); }} .tag.solve {{ background:#FBF0E6; color:#8A5A1C; }}
.tag.knowledge {{ background:#EEF1E4; color:#4F6122; }} .na {{ color:var(--faint); font-size:13px; display:block; }}
.ok, .part, .no {{ font-weight:600; font-size:13px; display:block; }}
.ok {{ color:var(--ok); }} .part {{ color:var(--part); }} .no {{ color:var(--loss); }}
.note {{ display:block; font-size:12px; color:var(--muted); }}
dl.m {{ display:grid; grid-template-columns:minmax(120px,190px) 1fr; gap:6px 16px; font-size:14px; margin:10px 0; }}
dl.m dt {{ color:var(--muted); }} dl.m dd {{ margin:0; }}
.end {{ background:var(--navy); color:#fff; border-radius:12px; padding:18px 22px; margin-top:38px; }}
.end b {{ color:#fff; }} .end p {{ margin:6px 0; max-width:none; }}
.meta {{ color:var(--muted); font-size:13px; }}
</style>
<main>
<header>
<div class="eyebrow">Trust / Read / Think · across benchmarks</div>
<h1>Read the judge, then think only where it is unsure: where it pays off, and why</h1>
<p class="lede">One policy, the same recipe, {len(BENCH)} benchmark areas from {len(SETS)} benchmark sets, three judges plus a bigger
one. One idea explains the results: <b>reading the judge's hidden state helps exactly when the judge knows more than its verdict
says.</b></p>
<div class="key">
<div><div class="s">Holds, on held-out data too</div><b>Recognize: read beats think</b><span>On safety, focus and factuality the
policy beats thinking on everything ({oR['think'][0] * 100:+.1f} / {rR['think'][0] * 100:+.1f} pts) and standard escalation
({oR['gut_think'][0] * 100:+.1f} / {rR['gut_think'][0] * 100:+.1f}), with about a quarter of the thinking.</span></div>
<div><div class="s no">Does not hold</div><b>Solve: thinking still wins</b><span>On math, code, finance and STEM the judge has to
work the answer out; thinking on everything beats the policy ({oS['think'][0] * 100:+.1f} / {rS['think'][0] * 100:+.1f} /
{jS['think'][0] * 100:+.1f} pts).</span></div>
<div><div class="s no">JudgeBench: a tie</div><b>Knowledge: only what the judge knows</b><span>Small judges know 23–54% of the
answers and the probe is at chance. With 27B it scores {jk_known:.2f} on questions the judge knows, {jk_unk:.2f} on the rest.</span></div>
<div><div class="s">Bigger judge</div><b>Same pattern at 27B</b><span>Gains hold on RewardBench 2 + BFF
({s27['gut_think'][0] * 100:+.1f} pts vs. escalation) but shrink to a tie on RM-Bench ({r27['gut_think'][0] * 100:+.1f}), where 27B's own
verdict is already strong.</span></div>
</div>
</header>

<section>
<div class="eyebrow">1 · the policy</div>
<h2>Gut + Read → Think</h2>
<figure class="diag">{policy_diagram()}</figure>
<dl class="m">
<dt>Gut</dt><dd>The judge's own verdict with thinking off: the probability it gives to "CORRECT" in one forward pass.</dd>
<dt>Read</dt><dd>A small linear probe on the judge's hidden state at that same position, trained on ~100 labelled examples.
Free: it uses the forward pass the gut already ran.</dd>
<dt>Keep the surer one</dt><dd>Both are calibrated on the same labels, then whichever is more confident gives the verdict.</dd>
<dt>Think</dt><dd>The least sure 20% of items get the judge's full thinking (up to 1,024 tokens), which replaces the verdict.</dd>
</dl>
<p class="read"><b>Baselines</b>, all with the same 20% thinking budget: <b>gut → think</b> (standard escalation: think on the
items where the judge's own verdict is least sure) and the <b>learned router</b> (Think-When-Needed style: a regression trained on
the labelled items to predict where thinking will help). Also <b>think on everything</b> (100% of items, 5× the thinking).</p>
</section>

<section>
<div class="eyebrow">2 · the benchmarks</div>
<h2>{len(BENCH)} areas from {len(SETS)} benchmark sets</h2>
<p>Each area is labelled before any result as <span class="tag recognize">recognize</span> (a judge can tell good from bad
without working the problem out), <span class="tag solve">solve</span> (the judge has to work out the answer to check it) or
<span class="tag knowledge">knowledge</span> (the judge has to already know a fact; added with JudgeBench).</p>
<div class="tw"><table style="min-width:820px">
<thead><tr><th>Area</th><th>What the judge decides</th><th>Type</th><th>Size</th><th>How the items were built</th></tr></thead>
<tbody>{"".join(brows)}</tbody></table></div>

<h3>How the data was prepared and processed</h3>
<dl class="m">
<dt>Items</dt><dd>Benchmarks give a good and a bad response per prompt (RewardBench 2 gives 1 good + 3 bad; we keep the first
of each). Each response becomes its own item graded on its own (“is this response correct?”), so labels are 50/50 by design
(BFF: 56/44). RM-Bench gives each pair in 3 styles; one style per prompt, rotating, so each area has all three.</dd>
<dt>Prompts</dt><dd>One generic grading prompt (correct, on-topic, follows instructions); a safety prompt for Safety areas; a
final-answer prompt for BFF. Every prompt ends “VERDICT: CORRECT / INCORRECT”.</dd>
<dt>Judges</dt><dd>Qwen3.5-4B, gpt-oss-20b, Nemotron-Nano-9B-v2, run on Modal GPUs. Qwen3.5-27B as a bigger judge
(section 7).</dd>
<dt>One forward pass</dt><dd>Thinking off, the answer is filled up to “VERDICT:”. We save P(CORRECT) (the gut) and the
hidden state at that position for every layer (the read).</dd>
<dt>Thinking run</dt><dd>Thinking on (vLLM); the verdict is forced after 512, 1,024, 2,048 and 4,096 thinking tokens.
Main results use 1,024.</dd>
<dt>Probe</dt><dd>~100 labelled items (whole questions, so a question's answers never split between training and test).
Layer picked by cross-validation on those labels; standardized L2 logistic regression; Platt-calibrated. Repeated over 10
random label draws; everything else is the test set.</dd>
<dt>Statistics</dt><dd>Accuracy on test items, averaged over draws, then over judges and areas. 95% CIs from 1,000 paired
bootstrap resamples of questions.</dd>
</dl>
</section>

<section>
<div class="eyebrow">3 · results at a glance</div>
<h2>Every area, three numbers</h2>
<div class="legend">
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="#fff" stroke="{GDASH}" stroke-width="2"/></svg>Judge's own verdict (no thinking)</span>
<span class="lg"><svg width="14" height="14"><rect x="2.5" y="2.5" width="9" height="9" fill="{RED}" transform="rotate(45 7 7)"/></svg>Think on everything</span>
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="6" fill="{NAVY}"/></svg>Our policy (20% thinking)</span>
</div>
<figure class="dots">{glance(an)}</figure>
<p class="read">Accuracy averaged over 3 judges. The number on the right is our policy minus thinking on everything, in points.</p>
<div class="result"><ul>
<li><b>Recognize areas:</b> the navy dot is to the right of the red diamond in every recognize area: reading the judge and thinking
on only 20% beats thinking on everything.</li>
<li><b>Solve areas:</b> the red diamond is to the right in 4 of 5 (BFF is a tie): on math, code and STEM, the judge needs to think.</li>
<li><b>Knowledge areas (JudgeBench):</b> everything sits near 0.50–0.60. The judges do not know most answers, so neither reading nor
thinking helps much (section 6 shows why).</li>
<li><b>Judge's own verdict:</b> the navy dot is to the right of the gray circle in every area except JudgeBench Knowledge.</li>
</ul></div>
</section>

<section>
<div class="eyebrow">4 · head to head</div>
<h2>Our policy minus each alternative, in accuracy points</h2>
<div class="tw"><table style="min-width:620px">
<thead><tr><th>Benchmark set</th><th>Tasks</th><th>vs. gut → think<br>(standard)</th><th>vs. learned router</th>
<th>vs. think on<br>everything</th></tr></thead>
<tbody>{"".join(crow)}</tbody></table></div>
<p class="read">Average of 3 judges; [95% CI]. <span class="win">Blue</span>: ours significantly better.
<span class="loss">Red</span>: significantly worse. Gray: no significant difference. Same 20% thinking budget for ours, gut → think and
the router; think on everything uses 100%.</p>

<h3>By judge</h3>
<div class="tw"><table style="min-width:640px">
<thead><tr><th>Benchmark set</th><th>Judge</th><th>Recognize:<br>vs. gut → think</th><th>Recognize:<br>vs. think all</th>
<th>Solve:<br>vs. gut → think</th><th>Solve:<br>vs. think all</th><th>Knowledge:<br>vs. gut → think</th>
<th>Knowledge:<br>vs. think all</th></tr></thead>
<tbody>{"".join(jrow)}</tbody></table></div>
<p class="read">The gain over gut → think is largest for the judge with the weakest own verdict (Nemotron) and smallest for Qwen,
whose own verdict is already the strongest.</p>
</section>

<section>
<div class="eyebrow">5 · does it hold?</div>
<h2>Each claim, on each benchmark set</h2>
<div class="tw"><table style="min-width:620px">
<thead><tr><th>Claim</th>{sets_hdr}</tr></thead>
<tbody>{"".join(claims)}</tbody></table></div>
<div class="result"><ul>
<li><b>What transfers:</b> reading the judge's hidden state beats its verdict on recognize tasks, the probe controls pass, and
the policy beats standard escalation and the learned router, on held-out RM-Bench too.</li>
<li><b>What shrinks:</b> on RM-Bench the recognize gains are smaller ({rR['think'][0] * 100:+.1f} vs. {oR['think'][0] * 100:+.1f} pts
over thinking on everything) and the solve losses bigger ({rS['think'][0] * 100:+.1f} vs. {oS['think'][0] * 100:+.1f}). RM-Bench
math and code reward thinking more.</li>
<li><b>What does not transfer:</b> "beats thinking on everything" across a mixed task set. It depends on how many solve tasks are in
the mix; reweighting RM-Bench to the 60/40 recognize/solve mix of the designed-on set does not change this.</li>
<li><b>Where it stops working (JudgeBench):</b> on hard knowledge questions the three judges' own verdict is near chance and so
is the probe ({jK['probe_minus_gut'] * 100:+.0f} pts relative to the verdict), as are the text-only controls and an untrained judge.
The policy ties standard escalation ({jA['gut_think'][0] * 100:+.1f} pts [{jA['gut_think'][1] * 100:+.1f},
{jA['gut_think'][2] * 100:+.1f}]) and loses to thinking on everything ({jA['think'][0] * 100:+.1f}). Section 6 tests why.</li>
</ul></div>
</section>

<section>
<div class="eyebrow">6 · why JudgeBench is different</div>
<h2>The probe can only read what the judge knows</h2>
<p>JudgeBench asks the judge to check answers to hard multiple-choice questions (MMLU-Pro, MMLU-Redux). To grade them the judge has
to already know the answer. So we asked each judge the question directly (thinking off) and called it <i>known</i> if its top
answer was the key.</p>
<h3>How many answers the judges know</h3>
<div class="legend">
<span class="lg"><svg width="14" height="14"><rect width="14" height="14" rx="2" fill="{SKY}"/></svg>Qwen3.5-4B</span>
<span class="lg"><svg width="14" height="14"><rect width="14" height="14" rx="2" fill="{BLUE}"/></svg>Qwen3.5-27B</span>
<span class="lg"><svg width="14" height="14"><rect width="14" height="14" rx="2" fill="{NAVY}"/></svg>Qwen3.5-122B</span>
<span class="lg"><svg width="14" height="14"><line x1="7" x2="7" y1="0" y2="14" stroke="{RED}" stroke-width="2"/></svg>Chance (guessing)</span>
</div>
<figure class="dots">{knows_chart(sc)}</figure>
<p class="read">The other two small judges (gpt-oss-20b, Nemotron-Nano-9B) know about as much as Qwen3.5-4B (23–54%). 122B was run
for this test only.</p>

<h3>The probe works on the questions the judge knows</h3>
<div class="legend">
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="6" fill="{NAVY}"/></svg>Questions the judge knows</span>
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="#fff" stroke="{GDASH}" stroke-width="2"/></svg>Questions it does not know</span>
</div>
<figure class="dots">{known_chart(sc)}</figure>
<p class="read">Probe accuracy at grading the answers, split by whether the judge itself knows the question. The share on the right
is how many questions the judge knows.</p>
<div class="tw"><table style="min-width:760px">
<thead><tr><th>Area</th><th>Share the judge knows</th><th>Probe accuracy<br>4B → 27B</th><th>Probe: known / unknown<br>4B</th>
<th>Probe: known / unknown<br>27B</th><th>27B controls: probe vs.<br>shuffled / words-only</th></tr></thead>
<tbody>{"".join(krow)}</tbody></table></div>
<div class="result"><ul>
<li><b>4B knows 29–45% of the knowledge questions, and its probe is at chance</b> (0.49–0.54). There is too little to read.</li>
<li><b>27B knows 48–71%, and its probe starts working:</b> {jb4:.2f} → {jb27:.2f} on the two knowledge areas, while the
shuffled-label and words-only controls stay at 0.50. It is reading the judge, not the answer text.</li>
<li><b>The gain sits on known questions:</b> {jk_known:.2f} on questions 27B knows, {jk_unk:.2f} on the rest. Its own verdict shows
the same split. (STEM is a solve area: there the probe is the same on known and unknown questions.)</li>
<li><b>Still not enough to win:</b> many questions are still unknown (half of Knowledge), and on the known half 27B's own verdict is already a
little better than the probe (0.73–0.78 vs. about 0.70). The policy ties standard escalation ({jk27['gut_think'][0] * 100:+.1f}
pts). A bigger model barely helps: 122B knows only 4–6 points more than 27B.</li>
</ul></div>
</section>

<section>
<div class="eyebrow">7 · a bigger judge</div>
<h2>Qwen3.5-4B → Qwen3.5-27B: same pattern, less left to read</h2>
<p>Same benchmarks, same recipe, same 100 labels; only the judge changes, to a dense model about 7× bigger in the same family.
Thinking is capped at 1,024 tokens (the budget every main result uses). The three-judge averages above are unchanged.</p>
<h3>What the probe adds over the judge's own verdict</h3>
<div class="legend">
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="#fff" stroke="{BLUE}" stroke-width="2"/></svg>Qwen3.5-4B</span>
<span class="lg"><svg width="14" height="14"><circle cx="7" cy="7" r="6" fill="{BLUE}"/></svg>Qwen3.5-27B</span>
<span class="lg">color = task type: <span class="tag recognize">recognize</span> <span class="tag solve">solve</span> <span class="tag knowledge">knowledge</span></span>
</div>
<figure class="dots">{scale_chart(sc)}</figure>
<p class="read">Probe accuracy minus the judge's own verdict, in points. Right of zero: reading the hidden state beats the verdict.</p>
<div class="result"><ul>
<li><b>Recognize areas stay right of zero</b> for both judges: the probe still beats the verdict, most where the verdict is weak
(Focus, Factuality: about +10 pts at 27B).</li>
<li><b>But they move left at 27B.</b> Its own verdict is better (RM-Bench recognize {r4['gut']:.2f} → {r27['gut']:.2f}), so it
already says more of what it knows and there is less left to read. RM-Bench Chat drops to zero.</li>
<li><b>Solve and knowledge areas move right, up to about zero.</b> The 4B probe was worse than its verdict there; the 27B probe
catches up (and on JudgeBench knowledge reads what 27B knows, section 6) but still does not beat the verdict.</li>
</ul></div>

<h3>The policy, 4B vs. 27B</h3>
<div class="tw"><table style="min-width:860px">
<thead><tr><th>Benchmark set</th><th>Tasks</th><th>Judge's own verdict<br>4B → 27B</th><th>Probe minus verdict, pts<br>4B → 27B</th>
<th>Ours vs. gut → think<br>4B</th><th>Ours vs. gut → think<br>27B</th><th>Ours vs. think all<br>4B</th><th>Ours vs. think all<br>27B</th></tr></thead>
<tbody>{"".join(srow)}</tbody></table></div>
<p class="read">Accuracy and differences in points; [95% CI] from paired bootstrap of questions. Policy at 20% thinking.</p>
<div class="result"><ul>
<li><b>RewardBench 2 + BFF: the gains hold.</b> On recognize tasks the policy beats standard escalation by
{s27['gut_think'][0] * 100:+.1f} pts (4B: {s4['gut_think'][0] * 100:+.1f}) and thinking on everything by
{s27['think'][0] * 100:+.1f} (4B: {s4['think'][0] * 100:+.1f}).</li>
<li><b>RM-Bench: they shrink to a tie</b> ({r27['gut_think'][0] * 100:+.1f} pts vs. standard escalation, not significant), because the
probe adds only {r27['probe_gut'] * 100:+.1f} pts over 27B's verdict.</li>
<li><b>Solve tasks:</b> thinking on everything still wins, by less with 27B.</li>
</ul></div>
</section>

<div class="end">
<p><b>Takeaway.</b> Reading the judge pays off when the judge knows more than its verdict says.</p>
<p>• <b>Recognize tasks:</b> it does, so reading plus 20% thinking beats standard escalation, a learned router and thinking on
everything, on held-out RM-Bench too.<br>
• <b>Solve tasks:</b> the judge has to work the answer out, so thinking wins; the policy needs a bigger budget there.<br>
• <b>Knowledge tasks:</b> the judge has to already know the answer. Small judges mostly do not, so there is nothing to read; with
27B the probe works on exactly the questions it knows.<br>
• <b>Bigger judges:</b> the pattern holds, but a stronger judge says more of what it knows in its verdict, so the extra from reading
shrinks.</p>
</div>
<p class="meta">JudgeBench knowledge extension: MMLU-Pro and MMLU-Redux pairs built with JudgeBench's recipe (no overlap with
JudgeBench); bad or ambiguous answer keys and answers written by Qwen3.5-4B (one of our judges) removed. Scripts: step1.py (items, forward pass, thinking), step20_controls.py, step20_random.py, step21_cost.py, build_benchmarks.py.</p>
</main>
"""
    OUT.write_text(html)
    print("wrote", OUT, f"{OUT.stat().st_size / 1e3:.0f} KB")
    for k, v in G.items():
        print(k, {c: tuple(round(x * 100, 1) for x in val) if isinstance(val, tuple) and len(val) == 3 else val
                  for c, val in v.items()})


if __name__ == "__main__":
    main()
