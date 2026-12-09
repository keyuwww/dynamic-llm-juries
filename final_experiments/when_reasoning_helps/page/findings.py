import marimo

__generated_with = "0.24.2"
app = marimo.App(
    width="medium",
    app_title="When Reasoning Helps an LLM Judge",
)


@app.cell
def _():
    # Setup: imports, paths, house helpers. Export: marimo export html page/findings.py -o page/index.html --no-include-code -f
    # Data: every number comes from results/ and runs/ in this folder (see the data cells), or from FACTS with its source.
    # The notebook never calls a model. results/split_by_group.csv, new_flips.csv, routing.csv and gutcheck_inventory.csv are built by
    # interp_oct17/overturn/wrhpage/tools/build_stage4_gutcheck.py from saved files, which asserts every value against its source.
    import sys
    import warnings
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import pandas as pd

    warnings.filterwarnings("ignore")
    HERE = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
    ROOT = HERE.parent if HERE.name == "page" else HERE  # the when_reasoning_helps folder
    sys.path.insert(0, str(ROOT))
    from lib import nbkit as kit
    from lib import reasoning as RS

    kit.enable_theme()

    esc = kit.esc
    card = kit.card

    from decimal import ROUND_HALF_UP, Decimal

    def _round(x, d):
        """Round half away from zero, as the paper and EVIDENCE do: -4.05 -> -4.1, 3.15 -> 3.2. Float noise is cut at 6 decimals first, so a
        stored -4.0499999 still reads as -4.05 (HA1FIX: float formatting printed -4.0 where the paper prints -4.1)."""
        return Decimal(f"{x:.6f}").quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)

    # HA3FIX (HA3_HN.md must-fix 1): a value exactly on a half at the printed digit may itself be a rounded value (-9.545 stored as -9.55),
    # and half-up rounding would then print -9.6. The build now stores 6 decimals, so any exact half left is either a true half or a
    # low-precision source. _q raises on it unless it is listed here with the source that shows it is exact.
    EXACT_HALVES = {
        # gpt-5.4-mini's checkable lower bound on the six new benchmarks: 3.750000 at 6 decimals (paper/v2/recompute/ha3fix_exact.csv,
        # Track R frozen.py split_table by juror), so +3.8 is right
        "3.750000",
    }

    def _q(x, d):
        if abs(Decimal(f"{x:.6f}")).scaleb(d) % 1 == Decimal("0.5") and f"{abs(x):.6f}" not in EXACT_HALVES:
            raise ValueError(f"{x} sits exactly on a half at {d} decimals, so it may already be rounded: use its full-precision value "
                             "(tools/build_stage4_gutcheck.py) or list it in EXACT_HALVES with its source")
        return _round(x, d)

    def fx(x, d=1):
        """Unsigned-style number with a true minus sign, rounded half away from zero: fx(1.05) -> '1.1', fx(-4.05) -> '−4.1'."""
        v = _q(x, d)
        return f"{abs(v) if v == 0 else v:.{d}f}".replace("-", "\u2212")

    def sg(x, d=2):
        """Signed number with a true minus sign: sg(0.24) -> '+0.24', sg(-0.013, 3) -> '−0.013'. An exact zero has no sign, as in results.md."""
        v = _q(x, d)
        return f"{abs(v):.{d}f}" if v == 0 else f"{v:+.{d}f}".replace("-", "\u2212")

    assert (str(_round(-4.05, 1)), str(_round(3.15, 1)), fx(-1.0499), fx(0.29), sg(-0.001, 1), sg(12.69, 1), sg(3.75, 1)) == (
        "-4.1", "3.2", "\u22121.0", "0.3", "0.0", "+12.7", "+3.8")
    try:
        sg(-9.55, 1)
        raise AssertionError("the half guard did not fire")
    except ValueError:
        pass

    def iv(t, d=1, signed=True):
        """An interval in the page's form: iv((12.69, 9.9, 15.69)) -> '+12.7 (+9.9 to +15.7)'. signed=False drops the plus signs."""
        f = (lambda v: sg(v, d)) if signed else (lambda v: fx(v, d))
        return f"{f(t[0])} ({f(t[1])} to {f(t[2])})"

    # One legend position: on the line under the chart title, starting at the title's left edge. LEG_X is the y axis width that the legend
    # steps back over. The two-panel charts (cards C and D) put the legend higher, above the panel titles (LEG_Y2), with a larger title offset (LEG_OFF2).
    LEG_X = 54
    LEG_Y2, LEG_OFF2 = -62, 10

    # Figure tokens from plan3/STYLE_SPEC.md section 2: navy is reasoning and checkable, slate the gut, grey holistic, orange only for verdicts reasoning broke.
    TOK = {"gut": kit.SLATE, "neutral": "#9aa0a6", "navy_pale": "#d2dce4", "gut_pale": "#e9ecef", "gap_bar": "#dee2e6", "link": "#ced4da",
           "line_w": 2.2, "dash": [5, 3], "dot": 60, "wh_w": 1.25, "wh_op": 0.75, "thin_op": 0.35, "dodge_px": 5, "panel_h": 250, "spacing": 20}

    def read_scales(reads):
        """Cards C and D: colour and dash for the two verdicts (gut first), one merged legend whose symbol shows the dash. Returns (color, dash, color without legend)."""
        leg = alt.Legend(orient="none", legendX=-LEG_X, legendY=LEG_Y2, direction="horizontal", symbolType="stroke", symbolStrokeWidth=TOK["line_w"],
                         symbolSize=500, symbolOpacity=1, labelFontSize=11, labelColor=kit.TEXT_2, columnPadding=16)
        sc = alt.Scale(domain=reads, range=[TOK["gut"], kit.NAVY])
        return (alt.Color("read:N", sort=reads, scale=sc, legend=leg),
                alt.StrokeDash("read:N", sort=reads, scale=alt.Scale(domain=reads, range=[TOK["dash"], [1, 0]]), legend=leg),
                alt.Color("read:N", sort=reads, scale=sc, legend=None))

    def panel_title(text, first, **kw):
        """A 12 px bold panel title above the plot, anchored at the plot's left edge. Vega measures the offset from the panel's bounds, which on the
        first panel include the half of the "100%" tick label that rises above the plot, so later panels get 6 px more to line the titles up."""
        return alt.TitleParams(text, fontSize=12, fontWeight="bold", anchor="start", frame="group", color=kit.TEXT, **{"offset": 8 + 6 * (not first), **kw})

    return LEG_OFF2, LEG_X, RS, TOK, alt, card, esc, fx, iv, kit, mo, panel_title, pd, read_scales, sg


@app.cell
def _(RS):
    # The only typed values. The study numbers live in lib/reasoning.py FACTS, each with its source on the line above, so the page and
    # results.md quote the same values. Page-only entries carry their source here.
    FACTS = {
        **RS.FACTS,
        # source: interp_oct17/overturn/gutaxes/A/RESULTS.md l.27 (gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B): judges in the difficulty test
        "a_judges": 3,
        # HA3FIX: checked on gutaxes A's held-out frame (frozen_a.py, half "held"): oss20 4,656, oss120 4,656 and q36 4,655 of 13,967 calls.
        # Card C's tooltip, moved from its title (HA3_HD.md 1).
        "a_judge_names": "gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B",
        # source: paper/v2/recompute/sr2fix_rr1_checks.txt l.76 (EVIDENCE U2, exploratory): checkable minus holistic inside a benchmark on the
        # six new benchmarks, points; and paper/v2/recompute/sr2fix_within_bench.txt (EVIDENCE U1, exploratory): the same on the 14 at
        # B = 2,000. Card A's "within a benchmark (exploratory)". Asserted, not printed.
        "within_bench_new": (13.2, 3.6, 22.0),
        "within_bench_dev": (5.58, 2.76, 8.39),
        # source: interp_oct17/overturn/route/S1/audit_work/a5_procedure.txt seeds 1 to 3: procedure interval lower -0.86, -0.84, -0.84 and
        # upper +2.29, +2.29, +2.25 (mean -0.847 and +2.277). The AUDIT prints "about [-0.85, +2.28]" (RS.FACTS s1_proc_ci), which sits on a
        # half, so card F prints the seed mean (HA3FIX): -0.8 to +2.3. The bound moves by about 0.1 with the seed.
        "s1_proc_ci_mean": ((-0.86 - 0.84 - 0.84) / 3, (2.29 + 2.29 + 2.25) / 3),
        # source: paper/v2/recompute/chair2_checks.txt l.29, "without sciarena ... difference +13.99 [+7.12, +20.86]" (post hoc): checkable minus
        # holistic gain on the six new benchmarks without SciArena, points. Asserted, not printed.
        "nosci_split": (13.99, 7.12, 20.86),
        # source: interp_oct17/overturn/sweep/final/RESULTS.md l.13, "The domain rule failed: −4.2 points [−6.3, −1.8] against always reasoning,
        # pooled over six benchmarks", and l.71, "the domain rule 60%" of rows (calls; the run logged no token share, F_work/ has none)
        "sweep_rule": (-4.2, -6.3, -1.8),
        "sweep_rule_calls": 0.60,
        # source: interp_oct17/overturn/checkroute/RESULTS.md l.5, "CLAUDE-ROUTE − ALWAYS-R is −0.32 points [−0.58, −0.09] ... saves only 13.2%
        # [11.9, 14.6] of reasoning tokens" (pre-registered, the 14 benchmarks we built on)
        "dev_route": (-0.32, -0.58, -0.09),
        "dev_route_tokens": 0.132,
        # source: interp_oct17/overturn/checkroute/data/ana_reliability.json kappa_2way 0.8322 (881 units) and
        # interp_oct17/overturn/freshroute/R/out/ana_reliability.json kappa_2way 0.8752 (101 units): a second Claude labeller against the first
        "kappa_dev": 0.8322,
        "kappa_new": 0.8752,
        # source: interp_oct17/overturn/robustrun/freeze/out_a/results.json reliability kappa_2way 0.7572 (309 QA units, a second labeller
        # on X2's questions posted after training; RESULTS.md l.127 "kappa 0.76")
        "kappa_after": 0.7572,
        # source: interp_oct17/overturn/robustrun/RESULTS.md l.136, "373 of 700 logprobs saturate at 0.0" (GPT-6.1 Terra's gut, X4)
        "terra_saturated": (373, 700),
        # BRIEF49 ("What we tested" and "How far to trust the run"). Each bar is quoted from its frozen protocol; each result from its RESULTS.md.
        # source: interp_oct17/overturn/freshroute/R/RESULTS.md "Pooled" table, "REASONING - HOLISTIC gain +12.88 [+8.06, +18.01]"; no bar on the
        # split (isaacparts/SYNTHESIS.md section 1, "pre-registered replication (no bar on the split)")
        "split_new": (12.88, 8.06, 18.01),
        # source: interp_oct17/overturn/checkroute/PROTOCOL.md 3.5: routing holds if the lower bound is >= -1.0 and it saves >= 30% of reasoning tokens
        "route_margin": -1.0,
        "route_tokens_bar": 0.30,
        # source: interp_oct17/overturn/freshroute/R/RESULTS.md Bars table, B: CLAUDE - RANDOM +0.89 [+0.12, +1.67], beats (lower bound > 0)
        "new_route_vs_random": (0.89, 0.12, 1.67),
        # source: interp_oct17/overturn/freshroute/JC/RESULTS.md Bars table, B: JEV-ROUTE - RANDOM@JEV, checkroute +0.13 [-0.08, +0.32]
        # unresolved, fresh +1.30 [+0.47, +2.13] beats
        "jev_vs_random": {"built": (0.13, -0.08, 0.32), "new": (1.30, 0.47, 2.13)},
        # source: interp_oct17/overturn/gutaxes/PROTOCOL.md 2.6, A2c (D@30 - C@30) holds if point >= +0.5 and Holm-significant, fails if upper < 0
        "a2c_bar": 0.5,
        # source: interp_oct17/overturn/gutaxes/PROTOCOL.md 3.5, B2 (tuned gut minus reasoned, with the reference) holds if lower bound - F_B2 >= -1.0,
        # fails if upper bound < -1.0. gutaxes/B/CONF.md l.2: "B2 fails"
        "b2_margin": -1.0,
        # source: interp_oct17/overturn/robustrun/RESULTS.md section 1: X5 passes if the 90% lower bound > -4.0; X3 stops unless a twin type
        # gets an upper 90% transfer ratio r <= 0.5 (plant r: light 1.00, full 1.11)
        "x5_bar": -4.0,
        "x3_bar": 0.5,
        "x3_r": (1.00, 1.11),
        # source: interp_oct17/overturn/robustrun/X0/RESULTS.md l.7 to 9 (descriptive, audit score 4): judge x era difference in checkable gain,
        # dated by question origin, -0.1 [-2.5, +2.1], "so solution recall specific to gpt-oss is under about 2.5 points"
        "x0_era": (-0.1, -2.5, 2.1),
        # source: interp_oct17/overturn/robustrun/RESULTS.md 3.2: Sonnet's gut gate dropped 148 of 700 items (all 100 SmallMath, 47 SE, 1 holistic)
        "sonnet_dropped": (148, 700),
        # Label agreement, two-way (mixed folds into checkable), (units, agreement, kappa):
        # source: checkroute/RESULTS.md "Label reliability" (881 units, 95.2%, kappa 0.83); freshroute/R/RESULTS.md "Label reliability"
        # (101 units, 95.0%, 0.875); robustrun/freeze/out_a/results.json reliability (n 309, agree_2way 0.9223, kappa_2way 0.7572)
        "agree_claude": {"built": (881, 0.952), "new": (101, 0.950), "after": (309, 0.9223)},
        # source: freshroute/JC/RESULTS.md "Jev vs Claude agreement" (exploratory): checkroute all 8,808, 92.0%, kappa 0.67; fresh all 1,007,
        # 84.8%, kappa 0.62. M2, within benchmark on checkroute (pre-registered): Jev +3.99 [+0.09, +7.31], Claude +4.17
        "agree_jev": {"built": (8808, 0.920, 0.67), "new": (1007, 0.848, 0.62)},
        "jev_m2": ((3.99, 0.09, 7.31), 4.17),
        # source: checkroute/RESULTS.md "Hand checks" 276 of 280; freshroute/R/RESULTS.md "Hand check" 20+20+17+20+20+20 = 117 of 120 (both
        # agent reads, not human); gutaxes/A/RESULTS.md l.28, difficulty QA quadratic kappa 0.76 on 881 units
        "hand_checks": ((276, 280), (117, 120)),
        "kappa_difficulty": (0.76, 881),
    }
    return (FACTS,)


@app.cell
def _(RS):
    # Slots for results still running (PAGE_PLAN.md section 6). Each renders nothing while its flag is False, and its data file must not exist
    # yet. A slot opens only when its RESULTS.md and AUDIT.md exist and its driver line is logged: for JC, "BRIEF45 FINAL DONE" in
    # overturn/freshroute/driver.log; for robustrun, the part's RESULTS, AUDIT and the final driver line.
    # SLOT JC (BRIEF45): OPEN (HA1FIX, both sets since HA2FIX). freshroute/JC/RESULTS.md, AUDIT.md (grade B) and "BRIEF45 FINAL DONE"
    #   (driver.log l.85, 08:49:20) exist. PAGE_PLAN 6 prints pre-registered slot rows whatever their sign, so card F has four Jev rows:
    #   on the 14, the label rule saves 9% (A holds, B unresolved) and NOUL-30 does not clear bar A (unresolved, -0.96 [-1.49, -0.44]);
    #   on the six new benchmarks, the label rule passes (A holds, B beats random +1.30 [0.47, 2.13], 19% of tokens) and NOUL-30 is
    #   unresolved on A (-0.34 [-1.90, 1.13], 43%). No prose change: 19% is below Claude's 28%, so "saves little" holds. Takeaway 03's
    #   range covers both labellers (9% to 28%). results/routing_jev.csv is built and asserted by tools/build_stage4_gutcheck.py.
    #   Never print "beats random" or "beats metadata" on the page (on the 14 NOUL beats only raw metadata, not metadata matched to the
    #   same savings; the new-set pass is in the paper's App A).
    # Robustrun slots (HFILL, Nov 30, 14:17; HC1FIX after the HC1 reviews). Gates met: robustrun/RESULTS.md, AUDIT.md (grade B, 136 lines) and "BRIEF46 DONE"
    #   (robustrun/driver.log l.195, 14:04:10). Wording follows overturn/isaacparts/SYNTHESIS.md section 7, which overrides the pre-written
    #   branches where they read more than the audit allows. Data: results/split_after_training.csv, split_frontier.csv, robust_notes.csv
    #   and memory_math.csv, built and asserted by tools/build_stage4_robust.py from paper/v2/recompute/hfill_robust.csv (the frozen
    #   analyze_a functions at 6 decimals, checked against freeze/out_a/results.json). Holm over four primaries (P1a 0.004, X5 0.012,
    #   X4 0.038, P1b 1) flips no verdict, so no Holm p is printed.
    # SLOT X2 P1a: OPEN, HOLDS (+4.22 [1.56, 6.66] on 1,755 answer pairs, audit score 4). A forest panel "Posted after training" under
    #   the six new benchmarks, pooled over the three open judges (checkable +4.6, holistic +0.4). HC1FIX: "answers", not "questions"
    #   (HC1_HN.md 1: 130 of the 300 SmallMath problems predate Qwen3.6's weights, only the answers and labels are new to every judge).
    #   One prose sentence in card A, with the checkable gain as its comparator (HC1_HS.md 1).
    #   Takeaway 01 unchanged. The tooltip gives the SmallMath split, the cap-hit rate (31% to 51% of SmallMath calls), gpt-oss-20b's
    #   dropped level 6 rows and the plan-literal single-draw gut (+2.9, reads FAILS, AUDIT text fix 3).
    #   Never write "for each judge" about these questions (oss20 alone crosses zero) or "no contamination".
    # SLOT X2 P1b: gate failed (SE checkable gain +1.57 [-0.27, 3.29]), UNRESOLVED. Row only. HC1FIX: "no clear gain" and "unresolved"
    #   (HC1_HN.md 3: one-sided p 0.04 on checkable, so not "no gain", and the frozen verdict is UNRESOLVED, not "could not run").
    # SLOT X4: OPEN, HOLDS by the frozen rule only (audit score 2). HC2FIX: one clause in card A, "Two frontier judges point the same way,
    #   with checkable gains within noise" (HC2_HS.md 4, HC2_HD.md 1; AUDIT 4.1 and FOR_PAPER 2 "point the same way"). It replaces HC1FIX's
    #   copy of R4's "holds weakly", which all six CR1 paper reviews reject: every frontier checkable interval spans zero (pooled +1.4
    #   [-1.2, 4.0], both kept -0.6 [-3.4, 2.0]). Never "holistic losses" (SYNTHESIS 4.3). Two rows: pooled
    #   and the 552 questions both kept (+1.92 [-1.76, 5.55], post hoc, ANA_work/posthoc_x4.py, so exploratory). The per-vendor rows moved
    #   to the pooled row's tooltip to keep card A under 900 px (HC1_HS.md 3), with Sonnet's exclusions, Terra's saturation and the
    #   frontier contest dates (67 of 100 math problems before Jun 30, HC1_HN.md 1). The Judges tile names both judges.
    # SLOT X5: OPEN, PASS at a 98% to 100% reasoned ceiling (audit score 2). Tooltip only, on the open judges' checkable dot, named as a
    #   separate test (HC1_HN.md 6, HC1_HS.md 8).
    # X0: WritingPrefBench holistic -1.2 [-6.0, 3.3] (descriptive, audit score 4), tooltip only, on the open judges' holistic dot.
    # RETIRED(robustrun X3): stopped by its frozen plant rule (X3/PLANT.md, PROTOCOL_B B1). Nothing prints.
    # RETIRED(robustrun E): the memorization card needed X3 and X5 both.
    # Never printed: Opus 5.5 (cannot fail the split), X3 numbers, X0.3 terciles, the Jev 1.13 labels, the frontier "holistic losses" reading
    #   (SYNTHESIS 4.3: a hypothesis, both intervals touch zero).
    SLOTS = {"JC": True, "X2": True, "X4": True, "X3": False, "X5": True, "E": False}
    SLOT_FILES = {"JC": "routing_jev.csv", "X2": "split_after_training.csv", "X4": "split_frontier.csv", "X3": "memory_holistic.csv",
                  "X5": "memory_math.csv", "E": "memorization.csv"}
    for _k, _on in SLOTS.items():
        assert _on or not (RS.RESULTS / SLOT_FILES[_k]).exists(), f"slot {_k} is off but results/{SLOT_FILES[_k]} exists: open the slot or remove the file"
        assert not _on or (RS.RESULTS / SLOT_FILES[_k]).exists(), f"slot {_k} is open but results/{SLOT_FILES[_k]} is missing"
    return SLOTS, SLOT_FILES


@app.cell
def _(FACTS, RS, pd):
    # Data for cards A, B and F and the context tiles (results/, built by tools/build_stage4_gutcheck.py). Gains and shares are in points.
    SPLIT = pd.read_csv(RS.RESULTS / "split_by_group.csv")
    FLIPS = pd.read_csv(RS.RESULTS / "new_flips.csv")
    ROUTE = pd.read_csv(RS.RESULTS / "routing.csv").set_index("rule")
    INV = pd.read_csv(RS.RESULTS / "gutcheck_inventory.csv")
    # Card F row 1 (S1) quotes FACTS s1_*: recompute them from runs/skip_reasoning/ and assert they match (lib/reasoning.py skip_summary)
    _sk = RS.skip_cells()
    RS.check_skip(_sk)
    assert round(RS.skip_summary(_sk)["gain"], 2) == FACTS["s1_gain"][0]
    assert len(SPLIT) == 16 and set(SPLIT["set"]) == {"built", "new"} and set(SPLIT["klass"]) == {"checkable", "holistic"}
    assert not set(INV.loc[INV["set"] == "built", "bench"]) & set(INV.loc[INV["set"] == "new", "bench"])  # no benchmark in both sets
    _s = SPLIT.set_index(["set", "judge", "klass"])
    _t = lambda st, j, k: tuple(_s.loc[(st, j, k), c] for c in ("gain", "lo", "hi"))  # noqa: E731
    G = {"new_chk": _t("new", "all", "checkable"), "new_hol": _t("new", "all", "holistic"), "dev_chk": _t("built", "all", "checkable"),
         "dev_hol": _t("built", "all", "holistic")}
    assert round(G["new_chk"][0], 2) == 12.69 and round(G["new_hol"][0], 2) == -0.19 and G["new_hol"][1] < 0 < G["new_hol"][2]  # "none measurable"
    assert G["dev_hol"][1] > 0  # the 14 have a small holistic gain: never write "nothing" for them
    assert FACTS["nosci_split"][1] > 0  # "also without SciArena" (post hoc)
    # "far less on holistic ones, for each judge": checkable point above holistic point in every row
    _w = SPLIT.pivot_table(index=["set", "judge"], columns="klass", values="gain")
    assert (_w["checkable"] > _w["holistic"]).all()
    # the holistic share of calls, for "most questions in these benchmarks are checkable"
    _n = SPLIT[SPLIT["judge"] == "all"].pivot_table(index="set", columns="klass", values="n_calls")
    HOL_SHARE = (_n["holistic"] / (_n["holistic"] + _n["checkable"])).to_dict()
    assert max(HOL_SHARE.values()) < 0.5
    _f = FLIPS.set_index(["set", "klass", "what", "slice"])
    FLIP = {k: int(_f.loc[(st, kl, w, "all"), "count"]) for k, (st, kl, w) in {
        "hol_fix": ("new", "holistic", "fixed"), "hol_brk": ("new", "holistic", "broken"), "chk_fix": ("new", "checkable", "fixed"),
        "chk_brk": ("new", "checkable", "broken"), "dev_hol_fix": ("development", "holistic", "fixed"), "dev_hol_brk": ("development", "holistic", "broken")}.items()}
    # Fix and break rates (exploratory, paper/v2/recompute/sr1fix_rates.csv via the build script): share of wrong tuned-gut verdicts fixed
    # and of right ones broken. HA2FIX: takeaway 02 and card B now use the 14, as the paper's Figure 2b and R4 do since SR2FIX. On the
    # new set 84% of the wrong holistic gut verdicts are SciArena's and holistic breaks run at twice the checkable rate (12.8% vs 6.5%),
    # while on the 14 breaks match (10.9% vs 9.7%) and only fixes differ (61% vs 34%).
    RATE = {(st, k, w, sl): tuple(_f.loc[(st, k, w, sl), c] for c in ("pct", "lo", "hi", "count", "base"))
            for (st, k, w, sl) in _f.index if w in ("fix_rate", "break_rate")}
    _dv = lambda k, w: RATE[("development", k, w, "all")]  # noqa: E731
    assert (round(_dv("holistic", "fix_rate")[0], 2), round(_dv("checkable", "fix_rate")[0], 2)) == (34.44, 61.30)
    assert _dv("holistic", "fix_rate")[2] < _dv("checkable", "fix_rate")[1]  # "fewer": 37.52 < 59.29, the intervals do not overlap
    assert _dv("holistic", "fix_rate")[0] < 0.6 * _dv("checkable", "fix_rate")[0]  # "fewer" by a wide margin: under 0.6 of the checkable rate
    assert all(8 < _dv(k, "break_rate")[0] < 12 for k in ("checkable", "holistic"))  # "about one right verdict in ten of each kind"
    assert _dv("holistic", "fix_rate")[3:] == (FLIP["dev_hol_fix"], 1231) and _dv("holistic", "break_rate")[3:] == (FLIP["dev_hol_brk"], 3482)
    for _sl in ("all", "without SciArena"):  # the new set agrees on the point, with and without SciArena (the interval version is seed-fragile there)
        assert RATE[("new", "holistic", "fix_rate", _sl)][0] < RATE[("new", "checkable", "fix_rate", _sl)][0]
    assert RATE[("new", "holistic", "fix_rate", "all")][3:] == (FLIP["hol_fix"], 180) and RATE[("new", "checkable", "fix_rate", "all")][3:] == (FLIP["chk_fix"], 354)
    assert G["new_hol"][1] < 0 < G["new_hol"][2]  # "its 44 holistic fixes and 45 breaks cancel": the net interval spans 0
    # Nemotron-3-Super's calls are in the 14 only (card A and B tooltips). HA3FIX: per class, since each row holds only its class's calls
    # (881 checkable, 12 holistic; HA3_HN.md should-fix 4). calls_holistic is built from Claude's labels (tools/build_stage4_gutcheck.py).
    _nm = INV[INV["juror"] == "nemoS"]
    NEMO_N = {"holistic": int(_nm["calls_holistic"].sum()), "checkable": int((_nm["calls"] - _nm["calls_holistic"]).sum())}
    assert NEMO_N == {"checkable": 881, "holistic": 12} and not (_nm["set"] == "new").any()
    assert all(FACTS[k][1] > 0 for k in ("within_bench_new", "within_bench_dev"))  # card A's "within a benchmark (exploratory)"
    assert ROUTE.loc["claude", "skipped"] <= ROUTE.loc["metadata", "skipped"]  # "no more than the benchmarks' own categories"
    assert ROUTE.loc["claude", "lo"] > -1.1 and ROUTE.loc["claude", "hi"] < 1.2  # "kept accuracy within about a point"
    # Card F Jev rows (SLOT JC): results/routing_jev.csv, tested on the 14 we built on and on the six new benchmarks
    JEV = pd.read_csv(RS.RESULTS / "routing_jev.csv").set_index(["rule", "tested_on"])
    assert len(JEV) == 4
    # "saves little": Jev's label rule skips less than Claude's on each set. NOUL-30 does not keep accuracy within a point on either set
    # (lower bound below -1.0: does not clear bar A, unresolved on the new set).
    assert JEV.loc[("jev", "built"), "skipped"] < FACTS["dev_route_tokens"] and JEV.loc[("jev", "new"), "skipped"] < ROUTE.loc["claude", "skipped"]
    assert JEV.loc[("jev_noul30", "built"), "lo"] < -1.0 and JEV.loc[("jev_noul30", "new"), "lo"] < -1.0
    assert JEV.loc[("jev", "new"), "lo"] > -1.0  # the label rule keeps accuracy within a point on the new set (its pass)
    # Robustrun (SLOTS X2, X4, X5, HFILL): card A's two extra forest panels and their tooltips (tools/build_stage4_robust.py)
    AFTER = pd.read_csv(RS.RESULTS / "split_after_training.csv")
    FRONT = pd.read_csv(RS.RESULTS / "split_frontier.csv")
    RNOTE = pd.read_csv(RS.RESULTS / "robust_notes.csv").set_index("key")
    MEM = pd.read_csv(RS.RESULTS / "memory_math.csv").set_index("key")
    _a = AFTER.set_index(["judge", "klass"])
    # Card A's "Answers posted after training show it too, smaller and mostly in contest math" (HC3FIX wording): P1a's split is clear of zero, below the 14's pooled split (8.7), and
    # far below the SmallMath-only split; within Stack Exchange the checkable gain is not clear of zero (P1b's gate failed)
    _s14 = G["dev_chk"][0] - G["dev_hol"][0]
    assert _a.loc[("open", "checkable"), "s_lo"] > 0 and _a.loc[("open", "checkable"), "s_hi"] < _s14 < RNOTE.loc["smallmath_S", "lo"]
    assert _a.loc[("open_se", "checkable"), "lo"] <= 0 and _a.loc[("open", "holistic"), "lo"] < 0 < _a.loc[("open", "holistic"), "hi"]
    # Card A's "with checkable gains within noise" (HC2FIX): every frontier checkable interval spans zero, drawn or not
    assert all(FRONT.set_index(["judge", "klass"]).loc[(j, "checkable"), "lo"] < 0 < FRONT.set_index(["judge", "klass"]).loc[(j, "checkable"), "hi"]
               for j in ("both", "terra", "sonnet", "both_matched"))
    # X5 tooltip: "on easy errors, where reasoning is right 98% of the time or more" (every judge and arm at 98.24% to 99.87%)
    assert MEM.loc["delta", "verdict"] == "PASS" and MEM.loc["delta", "reasoned_min"] >= 98.0
    return AFTER, FLIP, FLIPS, FRONT, G, HOL_SHARE, INV, JEV, MEM, NEMO_N, RATE, RNOTE, ROUTE, SPLIT


@app.cell(hide_code=True)
def _(SCOPE, kit, mo):
    # BRIEF49: title, one-line question, byline with the data (as the self-agreement site). The counts are the context tiles' (SCOPE).
    # dates: overturn/scale/OX02 (first saved calls, Nov 7, 2026) to robustrun's X4 and X2 reads (last calls Nov 30, 2026: RUNP.md
    # "All calls finished by 10:10", robustrun/driver.log l.177). HC2FIX: was "Nov 7 to 25" (HC2_HS.md 1)
    mo.vstack([
        mo.md("# When Reasoning Helps an LLM Judge"),
        mo.Html(f"<div style='font-size:19px;line-height:1.4;color:{kit.TEXT_3};margin:-4px 0 10px'>"
                "On which questions does reasoning make an LLM judge more accurate?</div>"),
        kit.byline(f"Isaac Chang · Nov 30, 2026, updated Dec 9, 2026 · {kit.num(SCOPE['calls'])} judge calls by {SCOPE['judges']} judges on {SCOPE['benchmarks']} benchmarks "
                   "and on answers posted after training, Nov 7 to 30, 2026 · source: page/findings.py"),
    ], gap=0)
    return


@app.cell
def _(FACTS, G, JEV, RATE, ROUTE, iv, kit, mo):
    # 01 <- "Where does reasoning add accuracy?" (A); "Would difficulty split better" (C) and "Does an expert answer" (D) are its controls
    # 02 <- "What does reasoning fix and break?" (B), the head word for word as B's bold line. HA2FIX: rates on the 14, as the paper's R4
    # 03 <- "Can a judge skip reasoning on holistic questions?" (F), the head word for word as F's bold line. The range covers both
    #       labellers' label rules on both sets: Jev on the 14 (9%) to Claude on the new set (28%). HC2FIX: "label routing", since card F's
    #       Jev score-cut rows (33% and 43%) are per-question too (HC2_HN.md 1). "Count on", not "Turn ... on", so T01 does not read as
    #       "off elsewhere" against T03's "Keep reasoning on by default" (HC2_HS.md 6)
    _fr = lambda k: RATE[("development", k, "fix_rate", "all")][0]  # noqa: E731
    _lab = [FACTS["dev_route_tokens"], ROUTE.loc["claude", "skipped"], JEV.loc[("jev", "built"), "skipped"], JEV.loc[("jev", "new"), "skipped"]]
    # HPOL: T03 says "kept accuracy within about a point", as card F's finding: every label rule's lower bound is above -1.1 on both sets
    # (Claude -0.58 and -1.07, Jev -0.55 and -0.62). Jev's score cuts (NOUL-30) are not label rules and are not covered.
    assert min(FACTS["dev_route"][1], ROUTE.loc["claude", "lo"], JEV.loc[("jev", "built"), "lo"], JEV.loc[("jev", "new"), "lo"]) > -1.1
    mo.vstack([
        mo.md("# Key takeaways"),
        kit.takeaways([
            # HC3FIX: the head is a finding, as T02 and T03 (HC3_HS.md 3)
            # BRIEF49: a bold claim and one supporting line that carries the number, as the self-agreement site
            ("Reasoning pays where the answer can be checked.",
             f"On six new benchmarks it added {iv(G['new_chk'])} points on checkable questions, and none measurable on holistic ones."),
            ("Reasoning fixes fewer holistic gut errors.",
             f"Across 14 benchmarks it fixed {_fr('holistic'):.0f}% of holistic gut errors, against {_fr('checkable'):.0f}% of checkable ones "
             "(exploratory)."),
            ("Skipping holistic questions saves little.",
             # HC3FIX: plain words for "per-question label routing" (HC3_HS.md 5). Covers Claude's and Jev's label rules, not Jev's score cuts.
             f"Sending questions labelled holistic to the gut kept accuracy within about a point, but skipped only "
             f"{100 * min(_lab):.0f}% to {100 * max(_lab):.0f}% of reasoning."),
        ]),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # What we tested
    """)
    return


@app.cell
def _(AFTER, FRONT, INV, kit):
    _b = INV.groupby("set")["bench"].nunique()
    _c = INV.groupby("set")["calls"].sum()
    _u = INV.drop_duplicates("set").set_index("set")["set_units"]
    _nemo = int(INV.loc[INV["juror"] == "nemoS", "calls"].sum())
    assert (_b["built"], _b["new"]) == (14, 6) and (_c["built"], _c["new"]) == (26197, 1770) and INV["juror"].nunique() == 5
    # HFILL: answers posted after every judge was trained (robustrun X2 and X4 test calls, scored). The frontier questions are among X2's
    # 1,755, so they add calls and two judges but no labels. Sonnet's 148 gated-out calls are not counted (552 of 700 scored).
    _op = AFTER[AFTER["judge"] == "open"]
    _n_after = int(_op["n_calls"].sum()) + int(FRONT.loc[FRONT["judge"].isin(["terra", "sonnet"]), "n_calls"].sum())
    _u_after = int(_op["n_items"].sum())
    assert (_n_after, _u_after) == (5180 + 700 + 552, 1755)
    KPI = [
        ("Benchmarks", str(_b.sum()), f"{_b['built']} we built the method on, {_b['new']} new"),
        # S5FIX (S5_S.md 4): shorter tiles. The κ values moved to the label agreement card.
        ("Judges", str(INV["juror"].nunique() + 2), f"gpt-oss-20b, gpt-oss-120b, Qwen3.6-35B, gpt-5.4-mini and Nemotron-3-Super ({kit.num(_nemo)} calls). "
                                                 "GPT-6.1 Terra and Claude Sonnet 5.5 on answers posted after training"),
        ("Judge calls", kit.num(_c.sum() + _n_after), f"{kit.num(_c['built'])} on the 14, {kit.num(_c['new'])} on the 6, {kit.num(_n_after)} on answers "
                                                     "posted after training, each a gut and a reasoned verdict"),
        ("Claude labels", kit.num(_u.sum() + _u_after), "One per question, blind to gold and verdicts. No human has checked them"),
    ]
    # the byline's counts, the same as the tiles'
    SCOPE = {"calls": int(_c.sum() + _n_after), "judges": INV["juror"].nunique() + 2, "benchmarks": int(_b.sum())}
    return KPI, SCOPE


@app.cell
def _(FACTS, KPI, card, kit, mo):
    # BRIEF49: KPI tiles, a definitions table with the split under test highlighted, one bold closing sentence (self-agreement site).
    # HA3FIX: "expert answer", as card D names it (HA3_HS.md 3). The definition carries Ingrid's knowledge case, as the paper's Setup does
    # ("a fact the judge knows"), and "blind to gold and verdicts" stays in the Claude labels tile only (HA3_HS.md 4).
    card([
        mo.md("## The experiment."),
        kit.kpi_strip(KPI, width=1400),  # wider than the card, so the four tiles fill its full width
        kit.rules_table([
            ("Gut verdict", "One token and no reasoning: the verdict the judge finds more likely right after \"VERDICT:\""),
            ("Tuned gut", f"The gut verdict with its cut-off set on {FACTS['calib_labels']} or more graded answers. It is the bar reasoning has to beat"),
            ("Reasoned verdict", "The judge reasons first, then gives its verdict. Neither read sees an expert answer, except in the expert answer test"),
            ("Checkable", "Claude's label when a judge can work out the answer or knows the fact, as in math, code and rules. "
                          "Questions with a checkable part count as checkable"),
            # S5FIX (S5_S.md 4): the hypothesis caveat is in the label note and the Human labels row
            ("Holistic", "Every other question, where the verdict is a matter of taste, as in writing or open advice"),
        ], highlight={3, 4}, highlight_label="The split we test"),
        mo.md("**Each judge read every answer twice, and we asked on which questions its reasoned verdict beats its tuned gut.**"),
    ])
    return


@app.cell
def _(DIFF, FACTS, JEV, REF, ROUTE, card, fx, iv, kit, mo, pd, sg):
    # BRIEF49: the tests set before each run, with their bars (quoted from each frozen protocol in FACTS) and outcomes. Each outcome is
    # recomputed here from its numbers and bar, and asserted against the verdict its RESULTS.md gives.
    _m = FACTS["route_margin"]
    _s1, _s1h = FACTS["s1_gain"], FACTS["s1_skip"]["holistic_calls"]
    assert _s1[1] >= FACTS["s1_margin"] and _s1h >= FACTS["s1_skip_bar"]  # S1 passes (route/S1/AUDIT.md grade A)
    _d14 = FACTS["dev_route"]
    assert _d14[1] >= _m and FACTS["dev_route_tokens"] < FACTS["route_tokens_bar"]  # checkroute fails on tokens only (RESULTS.md "Bars")
    _c6 = tuple(ROUTE.loc["claude", ["gain", "lo", "hi"]])
    assert -1.1 < _c6[1] < _m < _c6[2] and FACTS["new_route_vs_random"][1] > 0  # bar A unresolved by 0.07, bar B beats: routing works "no"
    # S5FIX (S5_N.md 2, S5_S.md 2): both routing rows print the combined verdict (A and B), as R/RESULTS.md and JC/RESULTS.md "Routing works".
    # "does not pass" is the protocols' "no" (a bar unresolved, none ruled out); "fails" is kept for a bar the interval rules out.
    _short = _m - _c6[1]
    assert round(_short, 2) == 0.07
    _jb = lambda t: JEV.loc[("jev", t), "lo"] >= _m and FACTS["jev_vs_random"][t][1] > 0  # noqa: E731  (A holds and B beats)
    assert all(JEV.loc[("jev", t), "lo"] >= _m for t in ("built", "new")) and (_jb("built"), _jb("new")) == (False, True)
    _d = DIFF["d"]
    assert _d[2] < 0 < FACTS["a2c_bar"]  # A2c fails: upper bound below 0
    _b2 = REF["b2"]
    assert _b2[2] < FACTS["b2_margin"]  # B2 fails: upper bound below -1.0 (gutaxes/B/CONF.md l.2)
    _pct = lambda v: f"{100 * v:.0f}%"  # noqa: E731
    _t = pd.DataFrame([
        {"Rule": "The split, six new benchmarks",
         "What it needs": "Pre-registered estimate, no pass bar: reasoning's gain on checkable questions minus its gain on holistic ones",
         "Result": iv(FACTS['split_new'])},
        {"Rule": "Skip by topic",
         "What it needs": f"On new RewardBench 2 prompts, accuracy within a point of always reasoning (lower bound {sg(FACTS['s1_margin'], 1)} or more), "
                          f"with {_pct(FACTS['s1_skip_bar'])} or more of holistic reasoning skipped",
         "Result": f"passes, {iv(_s1)}"},
        {"Rule": "Skip by Claude's labels, the 14",
         "What it needs": f"Lower bound {sg(_m, 1)} or more against always reasoning, with {_pct(FACTS['route_tokens_bar'])} or more of reasoning tokens skipped",
         "Result": f"fails, skips {_pct(FACTS['dev_route_tokens'])}"},
        {"Rule": "Skip by Claude's labels, six new",
         "What it needs": f"Lower bound {sg(_m, 1)} or more against always reasoning, and better than random routing at equal savings",
         "Result": f"does not pass, {iv(_c6)}, {_short:.2f} short of the bar"},
        {"Rule": "Skip by Jev's labels",
         "What it needs": f"Lower bound {sg(_m, 1)} or more, and better than random at equal savings, on both sets",
         "Result": f"does not pass on the 14 (against random {iv(FACTS['jev_vs_random']['built'])}), "
                   f"passes on the six ({iv(FACTS['jev_vs_random']['new'])})"},
        {"Rule": "Skip by difficulty instead",
         "What it needs": f"Skipping by Claude-rated difficulty beats skipping by checkability at equal savings, by {fx(FACTS['a2c_bar'], 1)} points or more",
         "Result": f"fails, {iv(_d)} (exploratory)"},
        {"Rule": "Expert answer makes the gut enough",
         "What it needs": f"Shown the expert answer, the tuned gut is within a point of reasoning (lower bound {sg(FACTS['b2_margin'], 1)} or more, "
                          "after a noise allowance)",
         "Result": f"fails, {iv(_b2)}"},
    ])
    card([
        mo.md("## The tests, and the rules we set before the run."),
        kit.html_table(_t, right=("Result",), breaks=(1, 5), width=1040),  # S5FIX: card width, so results wrap less (S5_S.md 6)
        # HC3FIX: the paper's printed words since CR1FIX (../paper/v2/work/main.tex l.634 to 635, "fixed its analysis before its labels and
        # verdicts both existed"). Difficulty is exploratory: Stage A froze after its ratings (gutaxes/AUDIT.md l.149).
        kit.note("Results are pre-registered, with the analysis and its bar fixed before labels and verdicts both existed, unless marked exploratory. "
                 "Accuracy is in points, with a 95% interval over questions, and a lower bound is that interval's low end. "
                 "Fails means the interval rules the bar out. Does not pass means a bar was missed but not ruled out. "
                 "The difficulty test froze after its ratings existed, so it is exploratory. The tests on answers posted after training are in the last chapter.", width=1040),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Where reasoning pays
    """)
    return


@app.cell
def _(AFTER, FACTS, FRONT, INV, LEG_X, MEM, NEMO_N, RNOTE, SPLIT, TOK, alt, fx, iv, kit, panel_title, pd, sg):
    # Card A (results/split_by_group.csv): a forest of dot rows, two dodged series per row (after Sprague et al. 2409.12183 Fig 1, and our paper's
    # Figure 2a). One panel per set of benchmarks, rows "All judges" then each judge. Dots: gain from reasoning over the tuned gut, points,
    # with 95% question-cluster intervals. Checkable (navy, above) and holistic (grey, below), dodged 5 px. Mixed-part questions count as checkable.
    _CLS = ["Checkable", "Holistic"]
    _COL = {"Checkable": kit.NAVY, "Holistic": TOK["neutral"]}
    _ROW_H = 24  # HC1FIX: was 28, so card A fits the 900 px card cap (HC1_HS.md 3)
    _W = 660  # HA1FIX: wider (was 520) so the new-set whiskers separate, still inside the 820 px chart budget with the y labels
    _LAB_W = 134  # the y label column ("gpt-5.4-mini, untuned gut" at 11 px plus 8 px padding): the legend steps back over it to the title's edge
    _XD = [-10, 20]
    assert _XD[0] < SPLIT["lo"].min() and SPLIT["hi"].max() < _XD[1]  # every interval fits (new gpt-oss-20b holistic low is -9.55)
    _DY = TOK["dodge_px"] / _ROW_H  # 5 px in row units
    _xs = alt.Scale(domain=_XD, nice=False, zero=False)
    _col = alt.Color("cls:N", sort=_CLS, scale=alt.Scale(domain=_CLS, range=[_COL[c] for c in _CLS]),
                     legend=alt.Legend(orient="none", legendX=-_LAB_W, legendY=-84, direction="horizontal", symbolType="circle", symbolSize=TOK["dot"],
                                       symbolOpacity=1, labelFontSize=11, labelColor=kit.TEXT_2, columnPadding=16))
    # every layer uses the legend-bearing encoding: Vega-Lite drops a merged legend when its first layer says legend=None
    _tip = [alt.Tooltip("set_t:N", title="Benchmarks"), alt.Tooltip("row_label:N", title="Judge"), alt.Tooltip("cls:N", title="Question type"),
            alt.Tooltip("gain_t:N", title="Gain, points (95%)"), alt.Tooltip("n_calls:Q", format=",", title="Calls"),
            alt.Tooltip("gut:N", title="Gut"), alt.Tooltip("status:N", title="Status"), alt.Tooltip("note:N", title="Note")]
    # HA2FIX: "new" means we did not build the method on them, not unseen in training (robustrun X2 tests that), so no "new to our judges"
    # HC1FIX: "answers", since 130 of the 300 math problems predate Qwen3.6's weights (HC1_HN.md 1), and the frontier set is 700 of them
    _SET_T = {"built": "14 we built the method on", "new": "Six new benchmarks", "after_training": "Answers posted after every judge was trained",
              "frontier": "Frontier judges, 700 of those answers"}
    _ST = {"post hoc": "exploratory"}  # the page's one status word, as in the paper

    # HFILL (SLOTS X2, X4, X5): tooltip notes for the robustrun rows, keyed (set, judge, klass). Each opens with the row's split
    # (checkable minus holistic gain). Wording per SYNTHESIS.md 7 and robustrun/AUDIT.md section 4 (fixes 1 to 3).
    _sp = lambda d, j: iv(tuple(d.set_index("judge").loc[j, ["s_gain", "s_lo", "s_hi"]].iloc[0]))  # noqa: E731
    _nt = lambda k: tuple(RNOTE.loc[k, ["gain", "lo", "hi"]])  # noqa: E731
    _cap = RNOTE.loc["smallmath_cap_share"]
    _m = MEM.loc["delta"]
    _ts = FACTS["terra_saturated"]
    # HC1FIX (HC1_HN.md must-fix 1): the contest-date facts, from robust_notes.csv (tools/build_stage4_robust.py asserts them against
    # results.json and X2/sm_items.parquet). gpt-oss carries the frozen hold rule, and every math problem postdates its weights.
    _nn = lambda k: (int(RNOTE.loc[k, "n"]), int(RNOTE.loc[k, "of"]))  # noqa: E731
    # HC2FIX (HC2_HN.md 3 and 4): the Qwen3.6 pair prints with both intervals and no "same" (their difference is +0.2 (-10.2 to +11.5),
    # recompute/hc2hn), and gpt-oss's split names gpt-oss as its subject, since it covers all 1,755 answers, not the math alone
    assert RNOTE.loc["gpt_oss_S", "lo"] > 0  # "gpt-oss alone splits": its own split clears zero
    _q36 = lambda k: (RNOTE.loc[k, "gain"], RNOTE.loc[k, "lo"], RNOTE.loc[k, "hi"])  # noqa: E731
    _x4b = _nn("x4_sm_before_frontier")
    # HC1FIX: neither frontier kind clears zero on its own (HC1_HN.md 4). The holistic upper bound is exactly 0.0, so never "below zero".
    _fb = FRONT.set_index(["judge", "klass"])
    assert _fb.loc[("both", "checkable"), "lo"] < 0 and _fb.loc[("both", "holistic"), "hi"] >= 0
    EXTRA = {
        # HC1FIX: the X5 clause is a full sentence naming its own test (HC1_HN.md 6, HC1_HS.md 8)
        ("after_training", "open", "checkable"):
            f"Split {_sp(AFTER, 'open')}. Judges gpt-oss-20b, gpt-oss-120b and Qwen3.6-35B. Mostly contest math: on SmallMath alone the split is "
            f"{sg(_nt('smallmath_S')[0], 1)}. Every math problem postdates gpt-oss's weights, and gpt-oss alone splits {iv(_nt('gpt_oss_S'))}. But "
            f"{_nn('sm_test_before_q36')[0]} of {_nn('sm_test_before_q36')[1]} predate Qwen3.6's. Its math gain is {iv(_q36('q36_sm_before'))} "
            f"before and {iv(_q36('q36_sm_after'))} after (exploratory). Reasoning hit its length cap "
            f"on {100 * _cap['lo']:.0f}% to {100 * _cap['hi']:.0f}% of math calls, and gpt-oss-20b's level 6 math is left out. With one 30-label gut instead "
            f"of the average over draws, the split is {iv(_nt('plan_literal_P1a'))}. A separate test reworded {int(_m['n_problems'])} old math problems. "
            f"The gain moved by {iv((_m['gain'], _m['lo'], _m['hi']))}, but reasoning was right {_m['reasoned_min']:.0f}% of the time or more either way, "
            "so it says little",
        ("after_training", "open", "holistic"):
            f"Split {_sp(AFTER, 'open')}. Every holistic question here is from Stack Exchange, judged by crowd votes. On WritingPrefBench, released after "
            f"gpt-oss's weights, gpt-oss's holistic gain was {iv(_nt('wpb_holistic'))} (exploratory)",
        ("after_training", "open_se", "checkable"):
            f"Split {_sp(AFTER, 'open_se')}. Stack Exchange votes showed no clear reasoning gain on either kind, so this test is unresolved",
        # HC1FIX: the holistic dot here is the row above's (HC1_HD.md 5, HC1_HN.md 5)
        ("after_training", "open_se", "holistic"):
            f"Split {_sp(AFTER, 'open_se')}. Same holistic questions as the row above, since all of them are from Stack Exchange. Stack Exchange votes "
            "showed no clear reasoning gain on either kind, so this test is unresolved",
        # HC1FIX: the per-vendor rows moved here (HC1_HS.md 3)
        **{("frontier", "both", k): f"Split {_sp(FRONT, 'both')}. Neither kind's gain clears zero on its own. GPT-6.1 Terra's split is {_sp(FRONT, 'terra')} "
                                    f"and Claude Sonnet 5.5's {_sp(FRONT, 'sonnet')}. Terra's split sits in contest math, which Sonnet's part lacks: Sonnet's "
                                    "quick read could not answer 148 questions without working (all 100 math, 47 checkable and 1 holistic Stack Exchange), so they are "
                                    f"left out. Terra's gut puts a probability of about 1 on its verdict on {_ts[0]} of {_ts[1]} reads. Of the {_x4b[1]} math "
                                    # HPOL: no "cutoff" next to the gut's "cut-off" (CR2_RS.md 1 on the paper)
                                    f"problems, {_x4b[0]} were posted before the frontier judges' training ended. Sonnet is a Claude judge on Claude labels"
           for k in ("checkable", "holistic")},
        **{("frontier", "both_matched", k): f"Split {_sp(FRONT, 'both_matched')}. Terra and Sonnet on the 552 questions Sonnet's quick read answered"
           for k in ("checkable", "holistic")},
    }
    _RST = {"open": "pre-registered, holds", "open_se": "pre-registered, unresolved (votes did not clearly reward reasoning)",
            "both": "pre-registered, holds by its frozen rule (each judge's point is part of it)",
            "terra": "pre-registered (each judge's point is part of the rule)", "sonnet": "pre-registered (each judge's point is part of the rule)",
            "both_matched": "exploratory"}

    def forest_panel(d, title, subtitle, first, last):
        """One panel: rows in file order (All judges first), checkable 5 px above the row centre, holistic 5 px below."""
        d = d.sort_values("row").copy()
        # HA2FIX: gpt-oss read 4 of the 6 new benchmarks (gutcheck_inventory.csv), as the paper's "(4)"
        d["row_label"] = [f"{r}, 4 of 6" if (st == "new" and j in ("oss20", "oss120")) else r for r, st, j in zip(d["row_label"], d["set"], d["judge"])]
        rows = list(dict.fromkeys(d["row_label"]))
        d = d.assign(i=d["row_label"].map(rows.index), cls=d["klass"].str.capitalize(), set_t=d["set"].map(_SET_T),
                     gain_t=[f"{sg(g, 1)} ({sg(lo, 1)} to {sg(hi, 1)})" for g, lo, hi in zip(d["gain"], d["lo"], d["hi"])],
                     # HA3FIX: each All judges row on the 14 names only its own class's Nemotron-3-Super calls (881 and 12)
                     # HC2FIX: joined with ". ", not a semicolon (HC2_HN.md 5)
                     note=[". ".join(([EXTRA[(s, j, k)]] if (s, j, k) in EXTRA else []) +
                                     (["Mixed-part questions count as checkable"] if k == "checkable" else []) +
                                     ([f"Includes {NEMO_N[k]:,} Nemotron-3-Super calls"] if (s == "built" and j == "all") else []))
                           for k, s, j in zip(d["klass"], d["set"], d["judge"])],
                     # HA1FIX: the new rows' status says what was known before labelling (paper App B, Data)
                     status=[f"{st}, though the benchmark-level split was known before labelling" if (s == "new" and st == "pre-registered") else
                             (_RST[j] if s in ("after_training", "frontier") else _ST.get(st, st))
                             for s, st, j in zip(d["set"], d["status"], d["judge"])])
        d = d.assign(y=d["i"] + d["klass"].map({"checkable": -_DY, "holistic": _DY}))
        ys = alt.Scale(domain=[-0.5, len(rows) - 0.5], nice=False, zero=False, reverse=True)
        lab = "[" + ", ".join(repr(r) for r in rows) + "][datum.value]"
        YAX = alt.Axis(values=list(range(len(rows))), labelExpr=lab, grid=False, ticks=False, domain=False, labelFontSize=11, labelColor=kit.TEXT_2,
                       labelFontWeight={"expr": "datum.value == 0 ? 'bold' : 'normal'"}, labelPadding=8, labelLimit=200)
        # HA3FIX: no x title, as the chart title names the measure (STYLE_NOTES 4, HA3_HD.md 1, HA3_HS.md 5). HC1FIX: tick labels under the
        # first panel too, so the headline panel has numbers (HC1_HD.md 2)
        XAX = (alt.Axis(values=list(range(_XD[0], _XD[1] + 1, 5)), title=None, domain=False,
                        labelExpr="datum.value == 0 ? '0' : (datum.value > 0 ? '+' : '\u2212') + abs(datum.value)") if (first or last) else
               alt.Axis(values=list(range(_XD[0], _XD[1] + 1, 5)), labels=False, ticks=False, domain=False, title=None))
        X = lambda f: alt.X(f"{f}:Q", scale=_xs, axis=XAX)  # noqa: E731
        Y = lambda f: alt.Y(f"{f}:Q", scale=ys, axis=YAX, title=None)  # noqa: E731
        zero = pd.DataFrame({"x": [0.0]})
        layers = [
            alt.Chart(zero).mark_rule(color=kit.REF, strokeDash=[4, 3], strokeWidth=1).encode(x=X("x")),
            alt.Chart(d).mark_rule(strokeWidth=TOK["wh_w"], opacity=TOK["wh_op"]).encode(x=X("lo"), x2="hi:Q", y=Y("y"), color=_col),
            alt.Chart(d).mark_point(filled=True, size=TOK["dot"], opacity=1, stroke="white", strokeWidth=1).encode(
                x=X("gain"), y=Y("y"), color=_col, tooltip=_tip),
        ]
        if first:  # the zero line, labelled once, at the top of the first panel
            layers.append(alt.Chart(pd.DataFrame([{"x": 0.0, "t": "no gain"}])).mark_text(align="left", baseline="top", dx=4, dy=-14, fontSize=11,
                                                                                         color=kit.TEXT_3, clip=False).encode(x=X("x"), y=alt.value(0), text="t:N"))
        kw = {"subtitle": subtitle, "subtitleFontSize": 11, "subtitleColor": kit.TEXT_4, "subtitlePadding": 2} if subtitle else {}
        return alt.layer(*layers).properties(width=_W, height=_ROW_H * len(rows), title=panel_title(title, True, offset=10, **kw))

    # HA2FIX: the new benchmarks on top, as the paper's Figure 2a since SR2FIX, because the headline is the held-out set
    _nw = SPLIT[SPLIT["set"] == "new"]
    assert set(INV.loc[(INV["set"] == "new") & INV["juror"].isin(["oss20", "oss120"]), "bench"]) == {"felm", "rmbench", "sciarena", "verifybench"}  # "4 of 6"
    assert (_nw.loc[_nw["judge"].isin(["oss20", "oss120"]), "n_bench"] == 4).all()
    # HFILL (SLOTS X2 and X4, open): two panels directly under the new set. Questions posted after training are SmallMath and Stack Exchange
    # pairs (robustrun X2), read by the three open judges; the frontier panel is GPT-6.1 Terra and Claude Sonnet 5.5 on 700 of them (X4).
    # Card A's bold line is a point claim (checkable above holistic in every row), asserted here across all four panels.
    for _d in (SPLIT, AFTER, FRONT):
        _w = _d.pivot_table(index=["set", "judge"], columns="klass", values="gain")
        assert (_w["checkable"] > _w["holistic"]).all()
    assert _XD[0] < min(AFTER["lo"].min(), FRONT["lo"].min()) and max(AFTER["hi"].max(), FRONT["hi"].max()) < _XD[1]
    # HC1FIX: panel titles 1 to 3 words, subtitles at most 10 (STYLE_NOTES 1 and 2, HC1_HD.md 4). The frontier panel draws the pooled row and
    # the questions both judged. Its per-vendor rows are in the pooled tooltip (HC1_HS.md 3), and the assert above still covers them.
    assert set(FRONT["judge"]) == {"both", "terra", "sonnet", "both_matched"}
    # HC2FIX: the after-training subtitle no longer repeats its title (HC2_HD.md 3), and the frontier one says "untuned", since Sonnet's
    # read is a stated probability with thinking off, not a gut (HC2_HS.md 8, HC2_HN.md 6, FOR_PAPER 3)
    _panels = [forest_panel(_nw, "Six new benchmarks", "all three judges are OpenAI's", True, False),
               forest_panel(AFTER, "Posted after training", "gpt-oss and Qwen3.6 judges", False, False),
               forest_panel(FRONT[FRONT["judge"].isin(["both", "both_matched"])], "Frontier judges", "700 of those answers, untuned reads, last row exploratory",
                            False, False),
               forest_panel(SPLIT[SPLIT["set"] == "built"], "The 14 we built on", "per-judge rows exploratory", False, True)]
    # HA3FIX: 9 words before the interval suffix (STYLE_NOTES 1). HC1FIX: panel spacing 10 px (was 14) for the 900 px cap, and "over the gut", since some rows use an untuned gut (HC1_HD.md 3)
    split_chart = alt.vconcat(*_panels, spacing=10).resolve_scale(x="shared", color="shared").properties(title=alt.TitleParams(
        "Accuracy reasoning adds over the gut, points (95% interval)", anchor="start", offset=12))
    return (split_chart,)


@app.cell
def _(AFTER, FRONT, G, card, kit, mo, sg, split_chart):
    # HC1FIX (HC1_HS.md 1): claim first, novelty last. "Each judge" sits on the six new benchmarks, where the per-judge split is pre-registered
    # (paper R4), so the bold line no longer needs "for each judge on our benchmarks". The robustrun sentence matches the paper's R4 since
    # CR1FIX ("the split is 4.2 points ... mostly on contest math ... and two frontier judges lean that way"). "Answers", not "questions" (HC1_HN.md 1).
    _a = AFTER.set_index(["judge", "klass"])
    _f = FRONT.set_index(["judge", "klass"])
    # "Answers posted after training show it too ... (checkable +4.6 points)": P1a's split clears zero, and its checkable gain is the printed 4.6
    assert _a.loc[("open", "checkable"), "s_lo"] > 0 and round(_a.loc[("open", "checkable"), "gain"], 1) == 4.6
    # HC2FIX (HC2_HS.md 4, HC2_HD.md 1): "point the same way": the pooled frozen split clears zero; "with checkable gains within noise": both
    # drawn frontier rows' checkable intervals span zero. Nothing claims a frontier checkable gain or a holistic loss (SYNTHESIS 4.3).
    assert _f.loc[("both", "checkable"), "s_lo"] > 0
    assert all(_f.loc[(j, "checkable"), "lo"] < 0 < _f.loc[(j, "checkable"), "hi"] for j in ("both", "both_matched"))
    # HC3FIX (HC3_HS.md 2): "smaller" holds against the six new benchmarks too, not only the 14 (data cell)
    assert _a.loc[("open", "checkable"), "s_hi"] < G["new_chk"][0] - G["new_hol"][0]
    card([
        # HC1FIX: the how-to-read line is back (recipe, check.sh convention 5, HC1_HS.md 2). "The gut", since some rows are untuned.
        mo.md("## Where does reasoning add accuracy?\n\n"
              "Right of zero, reasoning beats the gut."),
        split_chart,
        # "also without SciArena": FACTS nosci_split, asserted in the data cell. SciArena is 366 of the 533 holistic calls, so "largest".
        # "within a benchmark": FACTS within_bench_new +13.2 [3.6, 22.0] and within_bench_dev +5.58 [2.76, 8.39] (both exploratory, asserted in
        # the data cell).
        mo.md("**Reasoning pays on checkable questions, far less on holistic ones.** "
              f"Each judge shows it on six new benchmarks: reasoning adds {G['new_chk'][0]:.1f} points ({G['new_chk'][1]:.1f} to {G['new_chk'][2]:.1f}) "
              "on checkable questions, none measurable on holistic ones."),
        # S5FIX (S5_S.md 4): the side results move to a note, as the self-agreement cards hold them. No number changed.
        kit.note("The split holds without SciArena, their largest holistic set, and within a benchmark (exploratory). "
              # SLOT X2 P1a (HOLDS, pre-registered, untagged): pooled over the three open judges, as the panel subtitle says. Never "for each
              # judge" here (oss20 alone crosses zero).
              # HC3FIX (HC3_HS.md 2): the two robustrun results joined in one sentence, so "the same way" has its referent. Card A's finding is
              # now 89 words in 5 sentences (was 93 in 6).
              "Answers posted after training show it too, smaller and mostly in contest math "
              f"(checkable {sg(_a.loc[('open', 'checkable'), 'gain'], 1)} points), "
              # SLOT X4 (HOLDS by its frozen rule, audit score 2): the matched row carries the tag in the panel subtitle
              "and two frontier judges point the same way, their checkable gains within noise. "
              # novelty, as the paper's R4 since SR3FIX ("Prior work splits a judge's gain by benchmark (zhang2026racer) ... New here are the
              # per-item split for judges, held out"). Authors and year: paper/v2/work/refs.bib zhang2026racer.
              "New here is the split per question, not per benchmark (Zhang et al., 2026).", width=1040),  # card width, for the 900 px cap
    ])
    return


@app.cell
def _(FLIPS, G, NEMO_N, RATE, TOK, alt, fx, kit, panel_title, pd, sg):
    # Card B (results/new_flips.csv): a waterfall per question type on the 14 benchmarks we built on (after GSM-Symbolic Fig 8a bars, GenRM
    # Fig 1's delta subtitle): tuned gut, minus the right verdicts reasoning broke, plus the wrong ones it fixed, equals the reasoned verdict.
    # HA2FIX: redrawn on the 14, as the paper's Figure 2b since SR2FIX. The new-set break bars were a SciArena artefact (holistic breaks
    # 12.8% vs 6.5% of right gut verdicts there, 9.7% vs 10.9% on the 14). Steps are exploratory counts on pre-registered calls
    # (paper/v2/recompute/steer_fixbreak.csv development rows), shares of calls with 95% question-cluster whiskers. Levels come from the
    # rate bases (right gut verdicts = the break-rate base), so no level interval is saved and the tooltip gives counts. The net is card A's
    # pre-registered "All judges" row on the 14 (split_by_group.csv), so card A and card B print one interval.
    _f = FLIPS[(FLIPS["set"] == "development")].set_index(["klass", "what", "slice"])
    _NET = {"checkable": G["dev_chk"], "holistic": G["dev_hol"]}
    _BW = 0.29  # half bar width, in step units
    _ys = alt.Scale(domain=[0, 1], nice=False)
    _pc = lambda v: f"{fx(100 * v)}%"  # noqa: E731
    _ci = lambda a, b: f"{fx(100 * a)}% to {fx(100 * b)}%"  # noqa: E731
    _rt = lambda k, w, sl="all", st="development": RATE[(st, k, w, sl)]  # noqa: E731  (pct, lo, hi, count, base)
    _rs = lambda t, of: f"Exploratory: {fx(t[0])}% of {of} ({fx(t[1])}% to {fx(t[2])}%), {int(t[3]):,} of {int(t[4]):,}"  # noqa: E731
    _yv = [0, 0.25, 0.5, 0.75, 1.0]

    def _get(k, w, c="pct", s="all"):
        return _f.loc[(k, w, s), c] / 100

    def _panel(k, title, first):
        # Totals (levels) are a pale fill with a 1 px outline in their role colour; steps (changes) are solid, broken orange and fixed navy,
        # each with a whisker on its moving end. Step values sit 4 px beyond the whisker.
        n = int(_f.loc[(k, "fixed", "all"), "n_calls"])
        nb, nf = int(_f.loc[(k, "broken", "all"), "count"]), int(_f.loc[(k, "fixed", "all"), "count"])
        br, fr = _rt(k, "break_rate"), _rt(k, "fix_rate")
        n_right = int(br[4])
        assert int(br[3]) == nb and int(fr[3]) == nf and int(br[4]) + int(fr[4]) == n  # right plus wrong gut verdicts are all the calls
        # levels and steps from counts (the CSV's percentages are rounded to 2 decimals), whiskers from the CSV's question-cluster intervals
        g, b, f = n_right / n, nb / n, nf / n
        rs = g - b + f
        assert abs(100 * b - _f.loc[(k, "broken", "all"), "pct"]) < 0.006 and abs(100 * f - _f.loc[(k, "fixed", "all"), "pct"]) < 0.006
        # the net is card A's pre-registered row: the waterfall closes to it within 0.06 points (rounding of the stored gain)
        net = _NET[k]
        assert abs(100 * (rs - g) - net[0]) < 0.06, (k, 100 * (rs - g), net[0])
        # Tooltips (exploratory): the step as a rate of the gut verdicts it could change; for holistic, the new set's pair
        brk_x, fix_x = _rs(br, "right gut verdicts"), _rs(fr, "wrong gut verdicts")
        if k == "holistic":
            nw = lambda w: _rt(k, w, st="new")  # noqa: E731
            fix_x += (f". On six new benchmarks: {int(nw('fix_rate')[3])} fixed of {int(nw('fix_rate')[4])} wrong, {int(nw('break_rate')[3])} broken "
                      f"of {int(nw('break_rate')[4])} right, mostly SciArena")
        n_rs = n_right - nb + nf
        gut_x = f"{n_right:,} of {n:,} calls right. Includes {NEMO_N[k]:,} Nemotron-3-Super calls"  # HA3FIX: this panel's class only
        bars = pd.DataFrame([
            (0, 0.0, g, TOK["gut_pale"], TOK["gut"], "Tuned gut, right", _pc(g), "none saved", gut_x),
            (1, g - b, g, kit.ORANGE, kit.ORANGE, "Right verdicts reasoning broke", f"{_pc(b)} ({nb:,} of {n:,})", _ci(_get(k, "broken", "lo"), _get(k, "broken", "hi")), brk_x),
            (2, g - b, rs, kit.NAVY, kit.NAVY, "Wrong verdicts reasoning fixed", f"{_pc(f)} ({nf:,} of {n:,})", _ci(_get(k, "fixed", "lo"), _get(k, "fixed", "hi")), fix_x),
            (3, 0.0, rs, TOK["navy_pale"], kit.NAVY, "Reasoned verdict, right", _pc(rs), "none saved", f"{n_rs:,} of {n:,} calls right"),
        ], columns=["i", "y0", "y1", "c", "oc", "what", "v", "ci", "extra"])
        bars = bars.assign(x0=bars["i"] - _BW, x1=bars["i"] + _BW, xm=bars["i"].astype(float))
        totals = pd.DataFrame([{"xm": 0.0, "y": g, "t": _pc(g)}, {"xm": 3.0, "y": rs, "t": _pc(rs)}])
        wh = pd.DataFrame([{"xm": 1.0, "lo": g - _get(k, "broken", "hi"), "hi": g - _get(k, "broken", "lo")},
                           {"xm": 2.0, "lo": g - b + _get(k, "fixed", "lo"), "hi": g - b + _get(k, "fixed", "hi")}])
        assert wh["hi"].max() < 1.0 and wh["lo"].min() > 0
        steps = pd.DataFrame([{"xm": 1.0, "y": wh.loc[0, "lo"], "t": sg(-100 * b, 1), "c": kit.ORANGE_TEXT, "bl": "top", "dy": 4},
                              {"xm": 2.0, "y": wh.loc[1, "hi"], "t": sg(100 * f, 1), "c": kit.NAVY, "bl": "bottom", "dy": -4}])
        links = pd.DataFrame({"x0": [i + _BW for i in range(3)], "x1": [i + 1 - _BW for i in range(3)], "y": [g, g - b, rs]})
        xs = alt.Scale(domain=[-0.5, 3.5], nice=False, zero=False)
        # HA2FIX: the finding's rates on the chart, as a third label line under each step (the bars are shares of calls)
        steps_lab = ["Tuned\ngut", f"Right ones\nbroken\n{br[0]:.0f}% of right", f"Wrong ones\nfixed\n{fr[0]:.0f}% of wrong", "Reasoned\nverdict"]
        _ax = "split([" + ", ".join(f"'{t}'" for t in steps_lab).replace("\n", "\\n") + "][datum.value], '\\n')"
        XAX = alt.Axis(values=[0, 1, 2, 3], labelExpr=_ax, labelAngle=0, labelFontSize=11, labelColor=kit.TEXT_2, ticks=False, domain=False, grid=False, labelPadding=6)
        X = alt.X("x0:Q", scale=xs, title=None, axis=XAX)
        Yax = (alt.Axis(values=_yv, format=".0%", title="Accuracy", domain=False) if first else
               alt.Axis(values=_yv, labels=False, ticks=False, domain=False, title=None))
        Y = lambda f_: alt.Y(f"{f_}:Q", scale=_ys, axis=Yax)  # noqa: E731
        tip = [alt.Tooltip("what:N", title="Step"), alt.Tooltip("v:N", title="Share of calls"), alt.Tooltip("ci:N", title="95% interval"),
               alt.Tooltip("extra:N", title="Note")]
        tot = bars[bars["i"].isin([0, 3])]
        stp = bars[bars["i"].isin([1, 2])]
        layers = [
            alt.Chart(links).mark_rule(color=TOK["link"], strokeWidth=1).encode(x=alt.X("x0:Q", scale=xs, title=None, axis=XAX), x2="x1:Q", y=Y("y")),
            alt.Chart(tot).mark_bar(opacity=1, strokeWidth=1).encode(x=X, x2="x1:Q", y=Y("y0"), y2="y1:Q", color=alt.Color("c:N", scale=None, legend=None),
                                                                    stroke=alt.Stroke("oc:N", scale=None, legend=None), tooltip=tip),
            alt.Chart(stp).mark_bar(opacity=1, strokeWidth=0).encode(x=X, x2="x1:Q", y=Y("y0"), y2="y1:Q", color=alt.Color("c:N", scale=None, legend=None), tooltip=tip),
            alt.Chart(wh).mark_rule(color=kit.TEXT_2, strokeWidth=TOK["wh_w"], opacity=TOK["wh_op"]).encode(x=alt.X("xm:Q", scale=xs), y=Y("lo"), y2="hi:Q"),
        ]
        halo = {"stroke": "white", "strokeWidth": 3, "strokeJoin": "round", "color": "white"}
        tk = dict(baseline="bottom", dy=-4, fontSize=12, fontWeight="bold")
        layers += [alt.Chart(totals).mark_text(**tk, **kk).encode(x=alt.X("xm:Q", scale=xs), y=Y("y"), text="t:N") for kk in (halo, {"color": kit.TEXT})]
        # an invisible 12 px label just above the 100% line gives both panels the same top bound, so the two headers line up
        layers.append(alt.Chart(pd.DataFrame([{"xm": 0.0, "y": 1.0, "t": "0"}])).mark_text(baseline="bottom", dy=-4, fontSize=12, opacity=0, clip=False).encode(
            x=alt.X("xm:Q", scale=xs), y=Y("y"), text="t:N"))
        for _i, s in steps.iterrows():
            layers += [alt.Chart(steps.iloc[[_i]]).mark_text(baseline=s["bl"], dy=s["dy"], fontSize=12, fontWeight="bold", clip=False, **kk).encode(
                x=alt.X("xm:Q", scale=xs), y=Y("y"), text="t:N") for kk in (halo, {"color": s["c"]})]
        # the net, once, in the panel subtitle: the pre-registered gain and its interval. Navy if it clears 0, orange only if wholly below 0, else grey.
        assert (sg(net[0], 1), sg(net[1], 1), sg(net[2], 1)) == {"checkable": ("+10.5", "+9.4", "+11.7"), "holistic": ("+1.8", "+0.5", "+3.2")}[k]  # as card A and the paper print them
        ncol = kit.NAVY if net[1] > 0 else (kit.ORANGE_TEXT if net[2] < 0 else kit.TEXT_3)
        # HA2FIX: 330 px (was 300), so the third label lines under the two steps ("11% of right", "61% of wrong") do not crowd each other
        # HA3FIX: panel titles 2 words (STYLE_NOTES 1). The call counts are in the gut bar's tooltip ("15,114 of 21,484 calls right")
        return alt.layer(*layers).properties(width=330, height=TOK["panel_h"], title=panel_title(
            title, first, subtitle=f"Net {sg(net[0], 1)} points ({sg(net[1], 1)} to {sg(net[2], 1)})", subtitleFontSize=12,
            subtitleFontWeight=600, subtitleColor=ncol, subtitlePadding=3, offset=8))

    flips_chart = alt.hconcat(_panel("checkable", "Checkable questions", True), _panel("holistic", "Holistic questions", False),
                              spacing=TOK["spacing"]).resolve_scale(y="shared").properties(
        # HA3FIX: 10 words before the interval suffix (STYLE_NOTES 1, HA3_HD.md 1). Signed step labels and the how-to-read carry "points"
        title=alt.TitleParams("Accuracy from tuned gut to reasoned verdict on the 14 (95% interval)", anchor="start", offset=12))
    return (flips_chart,)


@app.cell
def _(RATE, card, flips_chart, mo):
    _fr = lambda k: RATE[("development", k, "fix_rate", "all")][0]  # noqa: E731
    card([
        mo.md("## What does reasoning fix and break?\n\n"
              "Tuned gut, minus right verdicts broken, plus wrong ones fixed, gives the reasoned verdict."),
        flips_chart,
        # HA2FIX: the finding is the 14's fix rates, as the paper's R4 P4 and Figure 2b since SR2FIX. "About one in ten of each kind": both
        # break rates are between 8% and 12% (10.9% and 9.7%, asserted in the data cell). The new-set pair is in the holistic tooltip. "Fewer", not "few": 34% is one in three (the paper's P4 head since SR3FIX is "Thinking fixes fewer holistic errors").
        # RETIRED(robustrun X3): its "Label memory explains at most R points of this." clause can no longer print.
        mo.md("**Reasoning fixes fewer holistic gut errors.** "
              # HC3FIX: "gut" dropped to pay for T03's plain words (HC3_HS.md 4 and 5), the header line already names the gut
              f"On the 14 it broke about one right verdict in ten of each kind, but fixed {_fr('checkable'):.0f}% of checkable errors "
              f"and {_fr('holistic'):.0f}% of holistic ones (exploratory)."),
              # HC1FIX: the new-set 44 vs 45 sentence is cut to pay for card A (HC1_HS.md 4). Card A's "none measurable on holistic ones"
              # says it, the pair stays in the holistic fixed step's tooltip, and the paper's R4 keeps it (STEER 5).
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # What else could explain it
    """)
    return


@app.cell
def _(FACTS, LEG_OFF2, RS, TOK, alt, fx, kit, panel_title, pd, read_scales, sg):
    # Difficulty card (Stage A, held-out halves of six of the 14; post hoc on the page, as Stage A froze after the ratings, gutaxes/AUDIT.md l.149). Sources: results/difficulty_contrasts.csv (from gutaxes/A/out/a_contrasts.csv, paired router
    # differences), results/difficulty_routing.csv (from gutaxes/A/out/a_routers.csv) and results/difficulty_hard_minus_easy_by_bench.csv
    # (from gutaxes/A/out/a_a1_bench.csv, one row per held-out benchmark). Fractions in the CSVs, points (x100) on the page.
    # The chart: results/difficulty_accuracy.csv (plan2/work/difficulty_accuracy.py, a copy of gutaxes/A/out/a_shape.csv: tuned gut and
    # reasoned read accuracy by item class and Claude-rated difficulty, question-cluster 95% intervals; checkable = reasoning + mixed items).
    _c = pd.read_csv(RS.RESULTS / "difficulty_contrasts.csv").set_index("contrast")
    _rt = pd.read_csv(RS.RESULTS / "difficulty_routing.csv").set_index("router")
    _nb = len(pd.read_csv(RS.RESULTS / "difficulty_hard_minus_easy_by_bench.csv"))
    _gn = pd.read_csv(RS.RESULTS / "difficulty_gain.csv")  # held-out reads: holistic plus checkable at difficulty "all" (checkable folds in reasoning and mixed)
    _n_reads = int(_gn.loc[(_gn["difficulty"] == "all") & _gn["item_class"].isin(["holistic", "checkable"]), "rows"].sum())
    assert _n_reads == 13967  # a_summary.json n_rows
    _pt = lambda r, s=1: tuple(100 * s * _c.loc[r, k] for k in ("diff", "diff_lo", "diff_hi"))  # noqa: E731
    _rand = _pt("C@30 - RANDOM@30", -1)
    DIFF = {"d": _pt("D@30 - C@30"), "cd": _pt("CD@30 - C@30"), "rand": (_rand[0], _rand[2], _rand[1]),  # negated, so the interval flips
            "c_always": tuple(100 * _rt.loc["C@30", k] for k in ("minus_always", "minus_always_lo", "minus_always_hi")),
            "saved": _rt.loc[["C@30", "D@30", "CD@30", "RANDOM@30"], "tokens_saved"], "n_bench_word": {6: "six"}[_nb], "n_reads": _n_reads}
    assert (_c.loc[["D@30 - C@30", "CD@30 - C@30", "C@30 - RANDOM@30"], "matched_on"] == "tokens").all()
    assert round(DIFF["d"][0], 2) == -1.05 and round(DIFF["cd"][0], 2) == 0.37 and round(-DIFF["rand"][0], 2) == 2.18 and round(DIFF["c_always"][0], 2) == -1.48
    assert DIFF["d"][2] < 0 and _nb == 6  # "costs more" (interval wholly below 0), "six"
    assert DIFF["saved"].round(2).eq(0.30).all()  # every rule saves 30% of reasoning tokens

    # The chart: accuracy by difficulty, tuned gut and reasoned verdict, checkable and holistic panels
    _a = pd.read_csv(RS.RESULTS / "difficulty_accuracy.csv")
    assert int(_a.loc[_a["difficulty"] == "all", "reads"].sum()) == _n_reads  # the same held-out reads as the routing test
    assert ((_a["reasoned"] - _a["tuned"]) - _a["gain"]).abs().max() < 2e-4
    _LEV = ["easy", "medium", "hard"]
    _CLS = ["checkable", "holistic"]
    _a = _a[_a["difficulty"].isin(_LEV)].assign(i=lambda d: d["difficulty"].map({l: n for n, l in enumerate(_LEV)}))
    _a = _a.assign(faint=(_a["item_class"] == "holistic") & (_a["difficulty"] == "hard"))  # 10 items: drawn hollow and faint
    assert int(_a.loc[_a["faint"], "items"].iloc[0]) == 10 and _a.loc[~_a["faint"], "items"].min() > 250
    _s = _a.set_index(["item_class", "difficulty"])
    for _k in _CLS:  # "both lines fall as difficulty rises" (on every cell with more than 10 items)
        _g = _a[(_a["item_class"] == _k) & ~_a["faint"]].sort_values("i")
        assert _g["tuned"].is_monotonic_decreasing and _g["reasoned"].is_monotonic_decreasing
    _ck = _a[_a["item_class"] == "checkable"]
    _hm = _a[(_a["item_class"] == "holistic") & ~_a["faint"]]
    assert (_ck["gain_lo"] > 0).all() and _hm["gain"].max() < 0.04  # checkable gap clear of 0 at every level; holistic easy and medium under 4 points
    DIFF.update({"chk_gap": (100 * _ck["gain"].min(), 100 * _ck["gain"].max()), "hol_gap_max": 100 * _hm["gain"].max()})

    # Paper form (STYLE_SPEC chart 3, after Illusion of Thinking Fig 4): the gut slate and dashed, reasoning navy and solid, one shared y,
    # panel titles above the plots, thin uncapped whiskers, the gap filled and labelled once per level in a row along the bottom.
    import numpy as _np

    _reads = ["Tuned gut", "Reasoned verdict"]
    _W = 300
    _xd = [-0.4, 2.4]
    _DG = TOK["dodge_px"] * (_xd[1] - _xd[0]) / _W  # 5 px dodge in difficulty steps (0.047), so the two whiskers at a level do not overlap
    _long = pd.concat([_a.assign(read=_reads[0], acc=_a["tuned"], lo=_a["tuned_lo"], hi=_a["tuned_hi"], x=_a["i"] - _DG),
                       _a.assign(read=_reads[1], acc=_a["reasoned"], lo=_a["reasoned_lo"], hi=_a["reasoned_hi"], x=_a["i"] + _DG)])
    # HA3FIX: accuracy printed by fx (half guard), not by Vega's .1% (HA3_HN.md Low). The judges and the call count moved here from the title.
    _long = _long.assign(lv=_long["difficulty"].str.capitalize(), ci=[f"{fx(100 * lo)}% to {fx(100 * hi)}%" for lo, hi in zip(_long["lo"], _long["hi"])],
                         acc_t=[f"{fx(100 * v)}%" for v in _long["acc"]], judges=FACTS["a_judge_names"],
                         test=f"{_n_reads:,} held-out calls on {DIFF['n_bench_word']} of the 14")
    assert len(FACTS["a_judge_names"].replace(" and ", ", ").split(", ")) == FACTS["a_judges"]
    _ydom = [0.40, 1.0]
    assert _ydom[0] + 0.08 < _long["lo"].min() and _long["hi"].max() <= _ydom[1]  # every interval fits above the gap row
    _xs, _ys = alt.Scale(domain=_xd, nice=False, zero=False), alt.Scale(domain=_ydom, nice=False, zero=False)
    _col, _dash, _coln = read_scales(_reads)
    _tip = [alt.Tooltip("read:N", title="Verdict"), alt.Tooltip("lv:N", title="Difficulty"), alt.Tooltip("acc_t:N", title="Accuracy"),
            alt.Tooltip("ci:N", title="95% interval"), alt.Tooltip("reads:Q", format=",", title="Calls"), alt.Tooltip("items:Q", format=",", title="Items"),
            alt.Tooltip("judges:N", title="Judges"), alt.Tooltip("test:N", title="Test")]
    _GAP_Y = 0.43  # the row of gaps, under the lowest interval
    _yv = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]

    def _panel(cls, name, first):
        g = _long[_long["item_class"] == cls]
        s = _a[_a["item_class"] == cls].sort_values("i")
        XAX = alt.Axis(values=[0, 1, 2], labelExpr="['Easy', 'Medium', 'Hard'][datum.value]", grid=False, ticks=False, domain=False, labelFontSize=11,
                       labelColor=kit.TEXT_2, labelPadding=8)
        X = alt.X("x:Q", scale=_xs, title="Difficulty, rated by Claude", axis=XAX)
        Yax = (alt.Axis(values=_yv, format=".0%", title="Accuracy", domain=False) if first else
               alt.Axis(values=_yv, labels=False, ticks=False, domain=False, title=None))
        Y = lambda f: alt.Y(f"{f}:Q", scale=_ys, axis=Yax)  # noqa: E731
        # segments between cells with more than 10 items are drawn in full; the segment into holistic Hard (10 items) is faint, each read keeping its dash
        thin = cls == "holistic"
        seg = [(s[s["i"] <= 1] if thin else s, 1.0), (s[s["i"] >= 1] if thin else s.iloc[0:0], TOK["thin_op"])]  # (cells, line opacity)
        # the gap between the two reads, what reasoning adds, drawn first. It follows the dodged lines exactly: both lines are evaluated at every
        # break point of either, from the first reasoned dot to the last gut dot. Holistic splits at Medium, the fill into Hard at opacity 0.4.
        xt, xr = (s["i"] - _DG).tolist(), (s["i"] + _DG).tolist()

        def fill(x0, x1):
            xx = sorted({x0, x1, *[v for v in xt + xr if x0 < v < x1]})
            return pd.DataFrame({"x": xx, "lo": _np.interp(xx, xt, s["tuned"]), "hi": _np.interp(xx, xr, s["reasoned"])})
        # both fill edges sit at the category centres (x = 0 and 2), so the two ends mirror each other
        fills = [(fill(0.0, 1.0), 1.0), (fill(1.0, 2.0), 0.4)] if thin else [(fill(0.0, 2.0), 1.0)]
        layers = [alt.Chart(fd).mark_area(color=kit.TINT, opacity=aop).encode(x=alt.X("x:Q", scale=_xs, title="Difficulty, rated by Claude", axis=XAX), y=Y("lo"), y2="hi:Q")
                  for fd, aop in fills]
        for d, lop in seg:
            if len(d):
                gd = g[g["difficulty"].isin(d["difficulty"])]
                layers.append(alt.Chart(gd).mark_line(strokeWidth=TOK["line_w"], opacity=lop).encode(x=X, y=Y("acc"), color=_col, strokeDash=_dash, detail="read:N", order="x:Q"))
        for f, op in [(False, TOK["wh_op"]), (True, TOK["thin_op"])]:
            gf = g[g["faint"] == f]
            if len(gf):
                layers.append(alt.Chart(gf).mark_rule(strokeWidth=TOK["wh_w"], opacity=op).encode(x=alt.X("x:Q", scale=_xs), y=Y("lo"), y2="hi:Q", color=_coln))
                pk = {"filled": False, "fill": "white", "strokeWidth": 1.6} if f else {"filled": True, "stroke": "white", "strokeWidth": 1}  # hollow for the 10-item cell
                layers.append(alt.Chart(gf).mark_point(size=TOK["dot"], opacity=1, **pk).encode(x=alt.X("x:Q", scale=_xs), y=Y("acc"), color=_coln, tooltip=_tip))
        # the gap row: reasoned verdict minus tuned gut, points, signed, no unit (the how-to-read names it)
        gp = s.assign(t=[sg(100 * v, 1) for v in s["gain"]], y=_GAP_Y, rt=f"each rule skips {100 * DIFF['saved'].iloc[0]:.0f}% of reasoning tokens",
                      ci=[f"{sg(100 * lo, 1)} to {sg(100 * hi, 1)}" for lo, hi in zip(s["gain_lo"], s["gain_hi"])])
        gtip = [alt.Tooltip("t:N", title="Reasoning adds, points"), alt.Tooltip("ci:N", title="95% interval"), alt.Tooltip("rt:N", title="Routing test")]
        for f, w, op in [(False, "bold", 1.0), (True, "normal", 0.45)]:
            if len(gp[gp["faint"] == f]):
                layers.append(alt.Chart(gp[gp["faint"] == f]).mark_text(baseline="middle", fontSize=12, fontWeight=w, color=kit.NAVY, opacity=op).encode(
                    x=alt.X("i:Q", scale=_xs), y=Y("y"), text="t:N", tooltip=gtip))
        layers.append(alt.Chart(pd.DataFrame([{"x": _xd[0], "y": _GAP_Y, "t": "Gap"}])).mark_text(align="left", baseline="middle", fontSize=11, color=kit.TEXT_4).encode(
            x=alt.X("x:Q", scale=_xs), y=Y("y"), text="t:N"))
        if thin:  # mark the 10-item cell above its higher interval
            h = g[g["faint"]]
            layers.append(alt.Chart(pd.DataFrame([{"x": 2.0, "y": h["hi"].max(), "t": "n = 10"}])).mark_text(baseline="bottom", dy=-5, fontSize=11, color=kit.TEXT_4).encode(
                x=alt.X("x:Q", scale=_xs), y=Y("y"), text="t:N"))
        return alt.layer(*layers).properties(width=_W, height=TOK["panel_h"], title=panel_title(name, first))

    diff_chart = alt.hconcat(_panel("checkable", "Checkable questions", True), _panel("holistic", "Holistic questions", False),
                             spacing=TOK["spacing"]).resolve_scale(y="shared").properties(
        # HA3FIX: 3 words (STYLE_NOTES 1: no sample size or "against"). The x title says who rated it, the legend names both verdicts
        title=alt.TitleParams("Accuracy by difficulty (95% interval)",
                              anchor="start", offset=LEG_OFF2))
    return DIFF, diff_chart




@app.cell
def _(DIFF, card, diff_chart, fx, mo):
    _d = DIFF["d"]
    card([
        mo.md("## Would difficulty split better than checkability?\n\n"
              f"The shaded gap is what reasoning adds, on {DIFF['n_bench_word']} of the 14 (exploratory)."),
        diff_chart,
        mo.md("**No: difficulty lowers both verdicts, but checkability sets the gap.** "
              f"Reasoning adds {DIFF['chk_gap'][0]:.0f} to {DIFF['chk_gap'][1]:.0f} points on checkable questions, "
              # HPOL: "and" cut as T03's payer, the same form as card A's "none measurable on holistic ones"
              f"under {-(-DIFF['hol_gap_max'] // 1):.0f} on easy and medium holistic ones. "
              f"Skipping by difficulty costs {fx(-_d[0])} points more ({fx(-_d[2])} to {fx(-_d[1])}) than by checkability, at equal savings."),
    ])
    return


@app.cell
def _(LEG_OFF2, RS, TOK, alt, fx, kit, panel_title, pd, read_scales, sg):
    # Expert-answer card (Stage B). Held-out: results/reference_acc.csv and reference_gain.csv (from gutaxes/B/out/b_conf_summary.json, recomputed
    # from gutaxes/B/raw/). Gains are reasoned verdict minus tuned gut. Fractions in the CSVs, points (x100) on the page.
    # (The exploratory seen-data table, results/reference_bff_exploratory.csv, left the page in the Gut Check update.)
    _a = pd.read_csv(RS.RESULTS / "reference_acc.csv")
    _g = pd.read_csv(RS.RESULTS / "reference_gain.csv").set_index("slice")
    _t3 = lambda r, c: tuple(100 * r[f"{c}{s}"] for s in ("", "_lo", "_hi"))  # noqa: E731
    _p, _fb, _ppe = _g.loc["pooled"], _g.loc["financebench"], _g.loc["ppe"]
    REF = {"g0": _t3(_p, "gain_no_answer"), "g1": _t3(_p, "gain_with_answer"), "fb": _t3(_fb, "gut_minus_reasoned_with_answer"),
           "ppe": _t3(_ppe, "gut_minus_reasoned_with_answer"), "b2": _t3(_p, "gut_minus_reasoned_with_answer"), "fb_gain": _t3(_fb, "gain_with_answer"), "judges": len(_p["jurors"].split(", ")),
           "items": int(_p["items"])}
    assert REF["items"] == _fb["items"] + _ppe["items"] == 874
    assert round(REF["g0"][0], 2) == 10.49 and round(REF["g1"][0], 2) == 3.66 and REF["g1"][1] > 0  # "cuts from +10.5 to +3.7", still above 0
    assert REF["fb"][1] < 0 < REF["fb"][2] and REF["fb_gain"][1] < 0 < REF["fb_gain"][2] and REF["ppe"][2] < 0  # FinanceBench "within noise", PPE gut still behind
    _d = _a[_a["slice"] != "pooled"].rename(columns={"acc_lo": "lo", "acc_hi": "hi"})
    _fbr = _d[(_d["bench"] == "FinanceBench") & (_d["answer"] == "With answer")].set_index("read")["acc"]
    assert round(100 * _fbr["Tuned gut"], 2) == 88.78 and round(100 * _fbr["Reasoned read"], 2) == 89.42  # the CSV names it "Reasoned read"
    assert _d.loc[(_d["bench"] == "PPE") & (_d["answer"] == "With answer") & (_d["read"] == "Reasoned read"), "acc"].iloc[0] > 0.99  # "near perfect"
    assert (_d["rows"] == _d["bench"].map({"FinanceBench": _fb["rows"], "PPE": _ppe["rows"]})).all()
    _d = _d.assign(read=_d["read"].replace({"Reasoned read": "Reasoned verdict"}))  # one name per thing on the page
    # HA3FIX: each accuracy is a whole number of right calls over its rows, so recover it exactly from the 4-decimal CSV before printing
    # (PPE's reasoned verdict with no answer is 635 of 732, 86.75% stored, 86.7% true; HA3_HN.md Low)
    _right = (_d["acc"] * _d["rows"]).round()
    assert ((_right / _d["rows"] - _d["acc"]).abs() < 5e-5).all()
    _d = _d.assign(acc=_right / _d["rows"])
    _d = _d.assign(acc_t=[f"{fx(100 * v)}% ({int(r):,} of {int(n):,})" for v, r, n in zip(_d["acc"], _right, _d["rows"])])
    assert set(_d["read"]) == {"Tuned gut", "Reasoned verdict"}
    assert REF["g1"][0] < REF["g0"][0] / 2  # "closes most of the gap"

    # The slope chart (STYLE_SPEC chart 4, after Turpin et al. Fig 1): per benchmark, the tuned gut (slate, dashed) and the reasoned verdict (navy, solid)
    # from "No answer" (x = 0) to "With answer" (x = 1), dodged 5 px. The gap at each end is a pale 5 px span outside the pair with its value in bold navy.
    _reads, _ans = ["Tuned gut", "Reasoned verdict"], ["No answer", "With answer"]
    _W = 240
    _xd = [-0.5, 1.5]
    _DG = TOK["dodge_px"] * (_xd[1] - _xd[0]) / _W  # 5 px in answer units (0.042)
    _d = _d.assign(x=_d["answer"].map({_ans[0]: 0.0, _ans[1]: 1.0}) + _d["read"].map({_reads[0]: -_DG, _reads[1]: _DG}),
                   ci=[f"{fx(100 * lo)}% to {fx(100 * hi)}%" for lo, hi in zip(_d["lo"], _d["hi"])])
    _ydom = [0.55, 1.0]
    assert _ydom[0] < _d["lo"].min() and _d["hi"].max() <= _ydom[1]  # every interval fits
    _xs, _ys = alt.Scale(domain=_xd, nice=False, zero=False), alt.Scale(domain=_ydom, nice=False, zero=False)
    _col, _dash, _coln = read_scales(_reads)
    # HFILL moved card D's how-to-read line here. HC2FIX restored it under the header too (HC2_HS.md 3), and this tooltip field stays
    _d = _d.assign(qs="Checkable only, expert answer hidden or shown")
    _tip = [alt.Tooltip("bench:N", title="Benchmark"), alt.Tooltip("qs:N", title="Questions"), alt.Tooltip("read:N", title="Verdict"),
            alt.Tooltip("answer:N", title="Expert answer"), alt.Tooltip("acc_t:N", title="Accuracy"), alt.Tooltip("ci:N", title="95% interval"),
            alt.Tooltip("rows:Q", format=",", title="Calls")]
    _gsrc = {"FinanceBench": _fb, "PPE": _ppe}
    _yv = [0.6, 0.7, 0.8, 0.9, 1.0]
    _SPAN = 0.12  # the gap span sits this far outside each x position, where no line runs

    def _panel(bench, first):
        g = _d[_d["bench"] == bench]
        XAX = alt.Axis(values=[0, 1], labelExpr="datum.value == 0 ? 'No answer' : 'With answer'", grid=False, ticks=False, domain=False, labelFontSize=11,
                       labelColor=kit.TEXT_2, labelPadding=8)
        X = alt.X("x:Q", scale=_xs, title=None, axis=XAX)
        Yax = (alt.Axis(values=_yv, format=".0%", title="Accuracy", domain=False) if first else
               alt.Axis(values=_yv, labels=False, ticks=False, domain=False, title=None))
        Y = lambda f: alt.Y(f"{f}:Q", scale=_ys, axis=Yax)  # noqa: E731
        # the gap at each end: reasoned verdict minus tuned gut from reference_gain.csv, signed with no unit (the how-to-read says points),
        # printed from the CSV value as is: 0.2145 prints +21.4 (157 of 732 reads, 0.21448).
        gaps = []
        for a, side in [(_ans[0], -1), (_ans[1], 1)]:
            v = g[g["answer"] == a].set_index("read")["acc"]
            lab = _gsrc[bench]["gain_no_answer" if side < 0 else "gain_with_answer"]
            assert abs(lab - (v[_reads[1]] - v[_reads[0]])) < 0.002  # the label matches the plotted gap to 0.2 points
            # the CSV keeps 4 decimals, so half-up rounding would double-round 157/732 = 0.214481 (stored 0.2145) to +21.5. Both verdicts are
            # read on the same rows, so the gap is a whole number of rows: recover it exactly before rounding (HA1FIX).
            _nr = int(_gsrc[bench]["rows"])
            assert abs(round(lab * _nr) / _nr - lab) < 5e-5
            lab = round(lab * _nr) / _nr
            gaps.append({"xb": (0.0 if side < 0 else 1.0) + side * _SPAN, "y0": v[_reads[0]], "y1": v[_reads[1]], "ym": (v[_reads[0]] + v[_reads[1]]) / 2,
                         "t": sg(100 * lab, 1), "al": "right" if side < 0 else "left", "dx": 7.5 * side})
        gp = pd.DataFrame(gaps)
        assert bench != "PPE" or gp.loc[0, "t"] == "+21.4"  # PPE no answer: 157 of 732 reads (b_conf_wide.csv), 0.21448, not +21.5
        span = gp[(gp["y1"] - gp["y0"]).abs() >= 0.02]  # gaps under 2 points get the label alone
        layers = [
            alt.Chart(span).mark_rule(color=TOK["gap_bar"], strokeWidth=5, strokeCap="butt").encode(x=alt.X("xb:Q", scale=_xs, title=None, axis=XAX), y=Y("y0"), y2="y1:Q"),
            alt.Chart(g).mark_line(strokeWidth=TOK["line_w"]).encode(x=X, y=Y("acc"), color=_col, strokeDash=_dash, detail="read:N"),
            alt.Chart(g).mark_rule(strokeWidth=TOK["wh_w"], opacity=TOK["wh_op"]).encode(x=alt.X("x:Q", scale=_xs), y=Y("lo"), y2="hi:Q", color=_coln),
            alt.Chart(g).mark_point(filled=True, size=TOK["dot"], opacity=1, stroke="white", strokeWidth=1).encode(x=alt.X("x:Q", scale=_xs), y=Y("acc"), color=_coln, tooltip=_tip),
        ]
        for _i, r in gp.iterrows():
            layers.append(alt.Chart(gp.iloc[[_i]]).mark_text(align=r["al"], baseline="middle", dx=r["dx"], fontSize=12, fontWeight="bold", color=kit.NAVY).encode(
                x=alt.X("xb:Q", scale=_xs), y=Y("ym"), text="t:N"))
        # an invisible 11 px label centred on the 100% line, the size of the "100%" tick label, gives both panels the same top bound (card 2's fix),
        # so the headers line up even though PPE's reasoned dot at 99.6% rises above the plot. Sized like the tick label, not card 2's dy=-4,
        # so the titles keep card 3's height and the legend gap
        layers.append(alt.Chart(pd.DataFrame([{"x": 0.0, "y": 1.0, "t": "0"}])).mark_text(baseline="middle", fontSize=11, opacity=0, clip=False).encode(
            x=alt.X("x:Q", scale=_xs), y=Y("y"), text="t:N"))
        return alt.layer(*layers).properties(width=_W, height=TOK["panel_h"], title=panel_title(bench, first, offset=8))

    ref_chart = alt.hconcat(_panel("FinanceBench", True), _panel("PPE", False), spacing=TOK["spacing"]).resolve_scale(y="shared").properties(
        title=alt.TitleParams("Accuracy without and with the expert answer, gaps in points (95% interval)", anchor="start", offset=LEG_OFF2))
    return REF, ref_chart




@app.cell
def _(REF, card, fx, mo, ref_chart):
    # HA2FIX: "most of the pooled gap" now prints the gap it is cut from (REF g0 10.49 and g1 3.66, asserted in the chart cell)
    card([
        # HA3FIX: the panel titles name both benchmarks. HC2FIX: the how-to-read line is back (HC2_HS.md 3, recipe and check.sh convention 5),
        # and it carries the checkable scope, so the finding says "the gap" again
        mo.md("## Does an expert answer make the gut enough?\n\n"
              "Checkable questions, with the expert answer hidden or shown."),
        ref_chart,
        # "graders' own key": gutaxes/B/CONF.md l.95 to 96. FinanceBench's lead is within noise: REF fb_gain spans 0 (asserted in the data cell).
        mo.md("**Partly: shown the expert answer, the gut closes most of the gap.** "
              f"Reasoning's lead falls from {fx(REF['g0'][0])} to {fx(REF['g1'][0])} points ({fx(REF['g1'][1])} to {fx(REF['g1'][2])}). "
              "On FinanceBench, whose answer is the graders' own key, the lead is within noise."),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # When a judge can skip it
    """)
    return


@app.cell
def _(FACTS, JEV, ROUTE, SLOTS, iv, kit, pd, sg):
    # Card F: rules that send some questions to the tuned gut and reason on the rest, against always reasoning.
    # Rows 1 to 3 from FACTS (S1 on new RewardBench 2 prompts, the same topic rule in the sweep, Claude labels on the 14 we built on).
    # Rows 4 to 6 from results/routing.csv (freshroute/R/out/ana_routing.csv pooled row, pre-registered): Claude labels, the benchmarks'
    # own categories and a random share, on the six new benchmarks. Row 2's run logged calls, not tokens.
    _r = lambda k: (ROUTE.loc[k, "gain"], ROUTE.loc[k, "lo"], ROUTE.loc[k, "hi"])  # noqa: E731
    _tok = lambda v: f"{100 * v:.0f}% of tokens"  # noqa: E731
    # HA3FIX (HA3_HN.md should-fix 3): row 1 pairs each point with its own interval. The saved cut-off gives +1.7 (+0.5 to +2.8), S1 AUDIT
    # grade A. The auditor's procedure interval, with the cut-off refit inside each resample, is exploratory (grade B) and centred near
    # +0.84, so it is named apart. Its bounds are the mean of the three audit seeds (FACTS s1_proc_ci_mean), since the AUDIT's -0.85 sits
    # on a half. The redraw mean (+1.1) is dropped: the refit interval makes that point. Rows in three blocks by "Tested on".
    _pm = FACTS["s1_proc_ci_mean"]
    assert (round(_pm[0], 2), round(_pm[1], 2)) == FACTS["s1_proc_ci"]
    _rows = [
        ("Holistic subsets, by topic", "New RewardBench 2 prompts, where the rule was built",
         f"{iv(FACTS['s1_gain'])} at its saved cut-off. Refit: {sg(_pm[0], 1)} to {sg(_pm[1], 1)} (exploratory)", _tok(FACTS["s1_skip"]["tokens"])),
        ("The same rule", "Six other benchmarks we built on", iv(FACTS["sweep_rule"]), f"about {100 * FACTS['sweep_rule_calls']:.0f}% of calls"),
        ("Questions Claude labels holistic", "The 14 we built on", iv(FACTS["dev_route"]), _tok(FACTS["dev_route_tokens"])),
    ]
    # SLOT JC (BRIEF45, PAGE_PLAN 6), open: Jev's two pre-registered rules on each set, from results/routing_jev.csv. The second is
    # NOUL-30: to the gut iff Jev's p_check <= t30, the cut where dev reasoning tokens reach 30% (JC PROTOCOL l.82), set on the 14, so it is
    # named by its tokens column, not as "a third of questions".
    assert SLOTS["JC"]
    _j = lambda k, t: (JEV.loc[(k, t), "gain"], JEV.loc[(k, t), "lo"], JEV.loc[(k, t), "hi"])  # noqa: E731
    _jrows = lambda t, name: [  # noqa: E731
        ("Questions Jev labels holistic", name, iv(_j("jev", t)), _tok(JEV.loc[("jev", t), "skipped"])),
        ("Questions Jev scores least checkable", name, iv(_j("jev_noul30", t)), _tok(JEV.loc[("jev_noul30", t), "skipped"])),
    ]
    _rows += _jrows("built", "The 14 we built on")
    _rows += [("Questions Claude labels holistic", "Six new benchmarks", iv(_r("claude")), _tok(ROUTE.loc["claude", "skipped"]))]
    _rows += _jrows("new", "Six new benchmarks")
    _rows += [
        ("The benchmark's holistic categories", "Six new benchmarks", iv(_r("metadata")), _tok(ROUTE.loc["metadata", "skipped"])),
        ("A random share of questions", "Six new benchmarks", iv(_r("random")), _tok(ROUTE.loc["random", "skipped"])),
    ]
    assert FACTS["s1_gain"][1] > 0 and FACTS["sweep_rule"][2] < 0 and FACTS["dev_route"][1] > -1.0  # the signs the table's readers will see
    # Jev's served handle is jev-1.14.0 (JC DEVIATIONS 4). HA3FIX: kept out of reader-facing text (HA3_HS.md 5).
    # HC3FIX (HC3_HD.md 1, 2): the header reads forwards, and a heavier rule starts the 14's block (row 3) and the new set's block (row 6)
    assert [r[1] for r in _rows[2:5]] == ["The 14 we built on"] * 3 and all(r[1] == "Six new benchmarks" for r in _rows[5:])
    route_table = kit.html_table(pd.DataFrame(_rows, columns=["Sent to the tuned gut", "Tested on", "Accuracy, points (95%)", "Reasoning skipped"]),
                                 right=("Accuracy, points (95%)", "Reasoning skipped"), breaks=(2, 5),
                                 # HPOL: 7 words before the suffix (STYLE_NOTES 1 caps titles at 10), was 11
                                 caption="Accuracy against always reasoning, and reasoning skipped (95% interval)",
                                 # HC2FIX: 20 words, was 24 (HC2_HD.md 5)
                                 subcaption="Jev is TypeSafe AI's question-only classifier. Its score cut was set on the 14, and it may know these benchmarks.")
    return (route_table,)


@app.cell
def _(HOL_SHARE, JEV, ROUTE, card, mo, route_table):
    # "Most questions in these benchmarks are checkable": holistic share of calls, 18% on the 14 and 30% on the six (asserted below half in the data cell)
    assert all(v < 0.5 for v in HOL_SHARE.values())
    # HA2FIX: "per-question labels" covers Claude's and Jev's label rules on the new set, so "at most" Claude's 28% (Jev's is 19%), both within a
    # point (lower bounds -1.07 and -0.62). The topic rule's sentence is cut: rows 1 and 2 show that its 79% did not carry over.
    assert JEV.loc[("jev", "new"), "skipped"] <= ROUTE.loc["claude", "skipped"] and min(ROUTE.loc["claude", "lo"], JEV.loc[("jev", "new"), "lo"]) > -1.1
    card([
        mo.md("## Can a judge skip reasoning on holistic questions?\n\n"
              "Each rule sends some questions to the tuned gut."),
        route_table,
        mo.md("**Skipping holistic questions saves little.** "
              f"On new benchmarks, per-question labels kept accuracy within about a point but skipped at most {100 * ROUTE.loc['claude', 'skipped']:.0f}% "
              "of reasoning, no more than the benchmarks' own categories. "
              "Most questions here are checkable, leaving little to skip."),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # How far to trust the run
    """)
    return


@app.cell
def _(FACTS, card, kit, mo, pd):
    # BRIEF49 closing chapter, card 1: label agreement. Two-way: checkable (mixed included) against holistic. Jev rows are exploratory
    # (isaacparts/SYNTHESIS.md section 2); its within-benchmark split (M2) is pre-registered.
    _a, _j = FACTS["agree_claude"], FACTS["agree_jev"]
    _k = {"built": FACTS["kappa_dev"], "new": FACTS["kappa_new"], "after": FACTS["kappa_after"]}
    _set = {"built": "the 14 we built on", "new": "six new benchmarks", "after": "answers posted after training"}
    _t = pd.DataFrame([{"Labels compared": f"Two Claude runs, {_set[s]}", "Questions": kit.num(_a[s][0]), "Agreement": f"{100 * _a[s][1]:.1f}%",
                        "κ": f"{_k[s]:.2f}"} for s in ("built", "new", "after")]
                      + [{"Labels compared": f"Jev against Claude, {_set[s]}", "Questions": kit.num(_j[s][0]), "Agreement": f"{100 * _j[s][1]:.1f}%",
                          "κ": f"{_j[s][2]:.2f}"} for s in ("built", "new")])
    _ks = sorted(_k.values())
    _m2, _m2c = FACTS["jev_m2"]
    assert _m2[1] > 0 and abs(_m2[0] - _m2c) < 0.5  # "about as well as Claude's"
    _h = FACTS["hand_checks"]
    card([
        mo.md("## Do two labellers agree on which questions are checkable?\n\n"
              "Each row compares two labels of the same questions: checkable, with mixed ones included, or holistic. κ is agreement beyond chance, where 1 is perfect."),
        kit.html_table(_t, right=("Questions", "Agreement", "κ"), breaks=(3,)),
        mo.md(f"**Two Claude runs mostly agree, but no human checked the labels.** They reach κ {_ks[0]:.2f} to {_ks[-1]:.2f}. "
              f"Jev, a question-only classifier from another maker, agrees with Claude less (exploratory), yet its labels split reasoning's gain "
              f"inside a benchmark about as well, {_m2[0]:.1f} points against {_m2c:.1f} on the 14."),
        # S5FIX (S5_N.md 5): Jev never saw our protocol, so the hypothesis clause names Claude's labellers only
        kit.note(f"Labellers never saw the benchmark's labels or the judges' verdicts. Claude's labellers knew our hypothesis. Rubric reads of {_h[0][1]} and {_h[1][1]} sampled labels "
                 f"found {_h[0][0]} and {_h[1][0]} that fit. Claude's difficulty ratings agree at a quadratic κ of {FACTS['kappa_difficulty'][0]:.2f} "
                 f"on {kit.num(FACTS['kappa_difficulty'][1])} questions."),
    ])
    return


@app.cell
def _(AFTER, FACTS, FRONT, G, MEM, RNOTE, card, fx, iv, kit, mo, pd, sg):
    # BRIEF49 closing chapter, card 2: memorization and post-training checks (robustrun, audit grade B). Bars from robustrun/RESULTS.md section 1;
    # each outcome is recomputed from its numbers and asserted. Wording per SYNTHESIS.md 6.1 "Do not write" and AUDIT.md section 4.
    _a = AFTER.set_index(["judge", "klass"])
    _f = FRONT.set_index(["judge", "klass"])
    _s = lambda d, j: tuple(d.loc[(j, "checkable"), ["s_gain", "s_lo", "s_hi"]])  # noqa: E731  (the split: checkable minus holistic gain)
    _p1a, _gate, _x4, _x4m = _s(_a, "open"), tuple(_a.loc[("open_se", "checkable"), ["gain", "lo", "hi"]]), _s(_f, "both"), _s(_f, "both_matched")
    _m = MEM.loc["delta"]
    assert _p1a[1] > 0 and RNOTE.loc["gpt_oss_S", "gain"] > 0  # P1a HOLDS
    assert _gate[1] <= 0  # P1b's gate fails, so UNRESOLVED
    assert _x4[1] > 0 and all(_s(_f, j)[0] > 0 for j in ("terra", "sonnet"))  # X4 HOLDS by the frozen rule
    assert _x4m[1] < 0 < _x4m[2]  # not shown on the questions both kept (post hoc)
    assert _m["lo90"] > FACTS["x5_bar"] and _m["verdict"] == "PASS"  # X5 PASS
    assert min(FACTS["x3_r"]) > FACTS["x3_bar"]  # X3 stopped by its plant
    _s14 = G["dev_chk"][0] - G["dev_hol"][0]
    assert _p1a[2] < _s14  # "smaller than on the 14"
    # S5FIX (S5_N.md 1, 6, 8; S5_S.md 1, 2, 5, 6): bars quoted as frozen (robustrun/RESULTS.md section 1: P1a and X4 need points, not
    # bounds, per judge; X5 is one-sided on the 90% lower bound; X3 needs an upper 90% ratio of 0.5 or less). One verdict word set.
    assert round(_m["lo90"], 1) == -2.2 and _m["reasoned_min"] >= 98.0
    _t = pd.DataFrame([
        {"Rule": "Posted after training",
         "What it needs": "On answers first posted after every judge was trained, the split's lower bound is above 0, and gpt-oss's own estimate is above 0",
         "Result": f"passes, {iv(_p1a)}"},
        {"Rule": "Within Stack Exchange",
         "What it needs": "Runs only if crowd votes show a reasoning gain on checkable answers, with a lower bound above 0",
         "Result": f"unresolved, the gain is {iv(_gate)}"},
        {"Rule": "Frontier judges",
         "What it needs": "For GPT-6.1 Terra and Claude Sonnet 5.5, the pooled split's lower bound is above 0, and each judge's point estimate is above 0",
         "Result": f"passes, {iv(_x4)}. On the questions both kept, {iv(_x4m)} (exploratory)"},
        {"Rule": "Reworded math problems",
         "What it needs": f"Rewording old problems lowers reasoning's gain by less than {-FACTS['x5_bar']:.0f} points (90% lower bound above {sg(FACTS['x5_bar'], 1)})",
         "Result": f"passes, {sg(_m['gain'], 1)}, 90% lower bound {sg(_m['lo90'], 1)}. Reasoning was right {_m['reasoned_min']:.0f}% of the time or more, "
                   "so it says little"},
        {"Rule": "Reworded holistic questions",
         "What it needs": "Runs only if rewording cuts a label memory planted in a test model by half or more",
         "Result": "stopped: the memory survived"},
    ])
    _sd = FACTS["sonnet_dropped"]
    card([
        mo.md("## Could memorized answers explain the gain?\n\n"
              "Each row is a test set before its run. The split is reasoning's gain on checkable questions minus its gain on holistic ones, in points."),
        kit.html_table(_t, right=("Result",), width=1040),
        mo.md(f"**No check finds memory behind the checkable gain, but label memory is untested.** On answers posted after training the split is "
              f"{fx(_p1a[0])} points, against {fx(_s14)} on the 14, and mostly contest math. "
              "So the claim that holistic questions gain little still rests on benchmarks the judges may have seen."),
        kit.note(f"With the plan's single 30-label gut instead of the average over draws, the split after training is {iv(tuple(RNOTE.loc['plan_literal_P1a', ['gain', 'lo', 'hi']]))}. "
                 f"The frontier pass rests on Sonnet's quick read, which could not answer {_sd[0]} of {_sd[1]} questions, all its math among them. "
                 f"On saved calls, recall specific to gpt-oss adds under about {-FACTS['x0_era'][1]:.1f} points (exploratory).", width=1040),
    ])
    return


@app.cell
def _(card, kit, mo, pd):
    # BRIEF49 closing chapter, card 3: what was not tested. Sources: robustrun/SUMMARY.md and SYNTHESIS.md sections 4 and 8 (holistic gold
    # after training, label memory, Sonnet's gate), gutaxes/RESULTS.md ("The holistic side is untested"), freshroute/R/RESULTS.md caveats
    # (the label call is not costed), freshroute/JC/RESULTS.md (Jev's training data unknown), gutpaper/promote/C3/CONF.md (gpt-5.4-mini ran
    # at its API default temperature; 20 repeat reads changed no verdict).
    _t = pd.DataFrame([
        {"Not tested": "Holistic questions with expert gold, posted after training",
         "Why it matters": "Every holistic answer posted after training is from Stack Exchange, where votes reward reasoning on neither kind"},
        {"Not tested": "Label memory", "Why it matters": "Rewording kept a planted label memory, so holistic results could include remembered labels"},
        {"Not tested": "Human labels", "Why it matters": "Only Claude and Jev labelled questions, and Claude knew our hypothesis"},
        {"Not tested": "Holistic questions with an expert answer", "Why it matters": "No such set exists, so the expert answer test covers checkable questions only"},
        {"Not tested": "The label's own cost", "Why it matters": "Reasoning skipped counts reasoning tokens only. A router also pays for a label on every question"},
        # S5FIX (S5_N.md 7, S5_S.md 7): gpt-5.4-mini is not one of the page's frontier judges
        {"Not tested": "Judges on equal terms", "Why it matters": "gpt-5.4-mini ran at its API's default temperature, not 0, with an untuned gut, "
                                                               "and Sonnet's quick read dropped all its math"},
        {"Not tested": "Whether Jev saw these benchmarks", "Why it matters": "Unknown for 19 of the 20. Its maker built BFF-Bench, and every benchmark here is public"},
    ])
    card([
        mo.md("## What was not tested."),
        kit.html_table(_t),
        # S5FIX (S5_S.md 3, minimum option): the page ends on a finding. It restates card 2's finding, asserted there.
        mo.md("**No check we ran explains away the checkable gain, but the holistic side still rests on Claude's labels and on benchmarks "
              "the judges may have seen.**"),
        kit.note("Still open: does the split hold on fresh holistic questions with expert gold, and on frontier judges rerun with room to answer every question?"),
    ])
    return


@app.cell(hide_code=True)
def _(card, kit, mo, pd):
    # DEC9: context from the team's final presentation (AC297r Team 10, Kensho, Dec 9, 2026) and paper section think-route (Ingrid).
    # Team numbers are quoted from main.tex (Dec 1 draft), not computed here. Ingrid's TODO gives +8.4 and about a fifth of the tokens;
    # the text gives +8.5 and a quarter, so the page says "about 8 points" and "a fifth to a quarter".
    _t = [
        {"Question": "Where does this page sit?", "Answer": "Finding 4 of Team 10's AC297r capstone with Kensho: when is an LLM judge worth trusting, "
                                                         "and when is reasoning worth paying for"},
        {"Question": "What handles holistic questions?", "Answer": "Ingrid's follow-up: a probe on the judge's hidden state beats its own verdict on "
                                                              "holistic areas. Sending only the least sure 20% to reasoning beats reasoning on every "
                                                              "question by about 8 points on RewardBench 2, with a fifth to a quarter of the reasoning tokens"},
        {"Question": "What does that need?", "Answer": "An open-weight, self-hosted judge and about 100 graded answers per benchmark. It does not "
                                                     "help on checkable questions, where reasoning on every question stays best"},
        {"Question": "What comes next?", "Answer": "An ACL submission, a blinded human check of the gold labels judges disputed, and a cleaned "
                                                 "repo so every result can be rerun"},
    ]
    card([
        mo.md("## Where this fits in the team project."),
        kit.html_table(pd.DataFrame(_t)),
        mo.md("**Reason on checkable questions. On holistic ones, reasoning on everything is not the answer, and a probe on the judge's "
              "hidden state is the better use of a small budget.**"),
        kit.note("From the team paper (draft of Dec 1, 2026) and final presentation (Dec 9, 2026). These numbers are quoted, not recomputed on this page."),
    ])
    return


if __name__ == "__main__":
    app.run()
