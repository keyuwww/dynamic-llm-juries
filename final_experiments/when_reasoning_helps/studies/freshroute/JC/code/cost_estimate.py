"""BRIEF45 JBUILD: cost estimate from a token count of the real questions. $0, offline. Run from ROOT (interp_oct17):
    ../.venv/bin/python -W ignore overturn/freshroute/JC/code/cost_estimate.py
1. Calibrate: Keyu's real Jev BFF run (jev_bff/jev_bff_results/items.csv) logged Jev's billed input tokens per call. Rebuild those
   requests offline from the cached kensho/VERDICTS and kensho/BFFBench sets, count them with tiktoken (o200k_base) the same way
   as below, and fit billed = a + b * counted.
2. Count our requests: state {"question": text} plus the frozen instruction and criteria, per classifier, for every question in
   JC/data/questions.parquet (and the retest and paraphrase extras). Apply the fit. Writes JC/data/cost_estimate.json."""
import json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_jev_classify as C  # noqa: E402  (frozen texts only; nothing is called)
import tiktoken  # noqa: E402
enc = tiktoken.get_encoding("o200k_base"); PRICE = 0.042 / 1e6
count = lambda state, instr, crit: len(enc.encode(json.dumps(state, ensure_ascii=False))) + len(enc.encode(instr)) + \
    len(enc.encode(json.dumps(crit, ensure_ascii=False)))  # noqa: E731

# ---------------------------------------------------------------------------------------------- 1. calibration on Keyu's BFF run
cal = dict(note="no calibration")
try:
    os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
    EXP = "overturn/pivot/team/repo/experiments"
    sys.path.insert(0, f"{EXP}/jev_bff"); import run_jev_bff as RB  # noqa: E402
    v, b = RB.load_data()
    items, _ = RB.build_items(v, b, "unanimous"); by = {it["id"]: it for it in items}
    J = pd.read_csv(f"{EXP}/jev_bff/jev_bff_results/items.csv"); J = J[J.in_tok.notna() & J.id.isin(by)]
    xs, ys = [], []
    for r in J.itertuples():
        it = by[r.id]; st = {"conversation": it["conv"]}
        if r.cond == "ref": st["reference_answer_for_final_question"] = it["ref"]
        xs.append(count(st, RB.INSTR_REF if r.cond == "ref" else RB.INSTR, RB.CRITERIA)); ys.append(r.in_tok)
    xs, ys = np.array(xs, float), np.array(ys, float); bb, aa = np.polyfit(xs, ys, 1)
    cal = dict(source=f"{EXP}/jev_bff/jev_bff_results/items.csv", n_calls=len(xs), fit_intercept=round(float(aa), 1), fit_slope=round(float(bb), 4),
               ratio_billed_to_counted=round(float(ys.sum() / xs.sum()), 4), r2=round(float(np.corrcoef(xs, ys)[0, 1] ** 2), 4),
               billed_mean=round(float(ys.mean()), 1), counted_mean=round(float(xs.mean()), 1))
except Exception as e:  # offline cache missing: fall back to the raw count
    cal = dict(note=f"calibration unavailable ({type(e).__name__}: {str(e)[:200]}); estimate uses the raw tiktoken count")

# ---------------------------------------------------------------------------------------------- 2. our requests
Q = pd.read_parquet("overturn/freshroute/JC/data/questions.parquet")
per = {clf: np.array([count({"question": t}, C.CHOICE_INSTR if clf == "choice" else C.NOUL_INSTR,
                            C.CHOICE_CRIT if clf == "choice" else C.NOUL_CRIT) for t in Q.text], float) for clf in ("choice", "noul")}
fit = (lambda x: cal["fit_intercept"] + cal["fit_slope"] * x) if "fit_slope" in cal else (lambda x: x)
qtok = np.array([len(enc.encode(t)) for t in Q.text], float)
out = dict(questions=len(Q), question_tokens_o200k=int(qtok.sum()), question_tokens_mean=round(float(qtok.mean()), 1), calibration=cal)
tot_fit = 0.0
for clf, x in per.items():
    est = fit(x); tot_fit += est.sum()
    out[clf] = dict(counted_tokens=int(x.sum()), counted_mean=round(float(x.mean()), 1), est_billed_tokens=int(est.sum()),
                    est_usd_full=round(float(est.sum()) * PRICE, 4), est_usd_raw_count=round(float(x.sum()) * PRICE, 4),
                    est_usd_pilot40=round(float(est[Q.pilot.values].sum()) * PRICE, 5))
extra = sum(fit(per[c][Q.retest.values]).sum() for c in per)
pp = "overturn/freshroute/JC/data/paraphrase.parquet"
if os.path.exists(pp):
    P = pd.read_parquet(pp)
    para = sum(fit(np.array([count({"question": t}, C.CHOICE_INSTR if c == "choice" else C.NOUL_INSTR, C.CHOICE_CRIT if c == "choice" else C.NOUL_CRIT)
                             for t in P.text], float)).sum() for c in per)
else:
    para = sum(fit(per[c][Q.para.values]).sum() for c in per)
out.update(est_usd_main=round(tot_fit * PRICE, 4), est_usd_retest=round(float(extra) * PRICE, 4), est_usd_para=round(float(para) * PRICE, 4),
           est_usd_total=round((tot_fit + extra + para) * PRICE, 4), est_usd_total_2x_margin=round(2 * (tot_fit + extra + para) * PRICE, 4),
           cap_usd=5.0)
json.dump(out, open("overturn/freshroute/JC/data/cost_estimate.json", "w"), indent=1); print(json.dumps(out, indent=1))
