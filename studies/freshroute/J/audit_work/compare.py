"""Compare audit.json (JAUD recompute) with J/out/all.json (JANA) and print every row with max abs diff."""
import json
M = json.load(open("overturn/freshroute/J/audit_work/audit.json"))
R = json.load(open("overturn/freshroute/J/out/all.json"))
worst = {"point": 0, "ci": 0}


def cmp(tag, mine, theirs, scale=1):
    mine = list(mine) if isinstance(mine, (list, tuple)) else [mine]; theirs = list(theirs) if isinstance(theirs, (list, tuple)) else [theirs]
    dp = abs(mine[0] - theirs[0] * scale)
    dc = max([abs(a - b * scale) for a, b in zip(mine[1:], theirs[1:])] or [0])
    worst["point"] = max(worst["point"], dp); worst["ci"] = max(worst["ci"], dc)
    flag = " <<< POINT" if dp > 0.06 else (" < ci" if dc > 1.5 else "")
    print(f"{tag:58s} mine {mine} | J {theirs}{flag}")


for a in M["j1"]:
    b = next(r for r in R["j1"] if r["type"] == a["type"] and r["cond"] == a["cond"]); t = f"{a['type'][:5]} {a['cond']}"
    assert a["n"] == b["n"] and a["nq"] == b["n_q"]
    cmp(t + " base", a["base"], b["acc_const_accept"])
    for k, kk in (("j5", "jev05"), ("jt", "jevt"), ("g", "gut"), ("r", "rsn")): cmp(t + f" acc {k}", a[f"acc_{k}"], b[f"acc_{kk}"])
    cmp(t + " maj3", a["acc_maj"], b["acc_maj3_rsn"])
    cmp(t + " d jt-g", a["d_jt_g"], b["d_jevt_gut"]); cmp(t + " d jt-r", a["d_jt_r"], b["d_jevt_rsn"])
    for k, kk in (("j5", "jev05"), ("jt", "jevt"), ("g", "gut"), ("r", "rsn")): cmp(t + f" kap {k}", [100 * x for x in a[f"kap_{k}"]], b[f"kap_{kk}"], 100)
    cmp(t + " auc j", [100 * x for x in a["auc_j"]], b["auc_jev"], 100); cmp(t + " auc g", [100 * x for x in a["auc_g"]], b["auc_gut"], 100)
    cmp(t + " auc d", [100 * x for x in a["auc_d"]], b["auc_jev_minus_gut"], 100)
for a in M["j1_juror"]:
    b = next(r for r in R["j1_juror"] if r["type"] == "all" and r["cond"] == a["cond"] and r["juror"] == a["juror"]); t = f"{a['juror']} {a['cond']}"
    for k, kk in (("g", "acc_gut"), ("r", "acc_rsn"), ("dg", "d_jevt_gut"), ("dr", "d_jevt_rsn")): cmp(t + " " + k, a[k], b[kk])
for a in M["sys1"]:
    b = next(r for r in R["j1_sys1"] if r["model"] == a["model"] and r["cond"] == a["cond"] and r["type"] == "all")
    cmp(f"{a['model']} {a['cond']} auroc", 100 * a["auroc"], b["auroc"], 100); cmp(f"{a['model']} {a['cond']} acct", a["acct"], b["acct"])
print("cut noise mine", M["cut_noise"], "J", R["cutoff_noise"])
for g in R["j2_gap_conc_minus_comp"]:
    c = g["cond"]
    for k, kk in (("jt", "jev"), ("g", "gut"), ("r", "rsn"), ("jt-g", "jev_minus_gut"), ("jt-r", "jev_minus_rsn")): cmp(f"gap {c} {k}", M["gap"][f"{c}_{k}"], g[kk])
for g in R["j2_ref_effect"]:
    t = g["type"]
    for k, kk in (("jt", "jev"), ("j5", "jev05"), ("g", "gut"), ("r", "rsn"), ("jt-g", "jev_minus_gut"), ("jt-r", "jev_minus_rsn")): cmp(f"refeff {t} {k}", M["ref_effect"][f"{t}_{k}"], g[kk])
for g in R["j2_error_phi"]:
    c = g["cond"]; cmp(f"phi {c} jg", [100 * x for x in M["phi"][c]["jg"]], g["jev_gut"], 100); cmp(f"phi {c} jr", [100 * x for x in M["phi"][c]["jr"]], g["jev_rsn"], 100)
    cmp(f"phi {c} d", [100 * x for x in M["phi"][c]["d"]], g["diff"], 100)
for g in R["j2_error_direction"]:
    if g["type"] == "all": continue
    a = next(r for r in M["j1"] if r["type"] == g["type"] and r["cond"] == g["cond"])
    print(f"errdir {g['cond']} {g['type']:14s} mine wrong {a['n_wrong']} J {a['fafr_j']} g {a['fafr_g']} r {a['fafr_r']} | theirs wrong {g['n_wrong']} J {g['jev']} g {g['gut']} r {g['rsn']}")
print("spearman mine", M["spear_jg"], M["spear_gg"]); print("spearman J", R["j2_spearman_jev_vs_gut"], R["j2_spearman_gut_vs_gut"])
print("within mine", M["spear_within"]); print("within J", R["j2_spearman_within_type"])
print("FA overall", M["fa_overall"], "gut accept conc", M["gut_accept_conc"])
names = {"always R": "always reasoning", "maj3": "majority of 3", "gut conc": "tuned gut on conceptual", "const conc": "constant", "jev t conc": "Jev (tuned) on conceptual",
         "jev 05 conc": "Jev (0.5) on conceptual", "jev t chk": "Claude", "gut all": "tuned gut everywhere", "jev t all": "Jev (tuned) everywhere", "jev 05 all": "Jev (0.5) everywhere",
         "random": "random", "jev ref all vs R noref": "with ref everywhere"}
for a in M["j3"]:
    w = {"noref": "noref", "ref": "ref", "x": "ref vs noref"}[a["world"]]
    b = next(r for r in R["j3"] if r["world"] == w and r["policy"].startswith(names[a["policy"]]) or (r["world"] == w and names[a["policy"]] in r["policy"] and a["policy"] in ("random", "jev t chk", "const conc", "jev ref all vs R noref", "maj3")))
    cmp(f"j3 {w} {a['policy']} acc", a["acc"], b["acc"]); cmp(f"j3 {w} {a['policy']} d", a["d"], b["d_vs_always_R"])
    if "saved" in a: print(f"   routed {a['routed']} / {b['share_routed']}  saved {a['saved']} / {b['rsn_tokens_saved']}  cost {a['cost']} / {b['cost_usd']}  bar {a['bar']} / {b['bar']}")
for k, v in M["contrasts"].items(): print("contrast mine", k, v)
for k, v in R["j3_contrasts"].items(): print("contrast J   ", k, v)
print("cost mine", json.dumps(M["cost"], indent=None)[:3000])
print("exact recipe", M["exact_recipe"])
print("WORST", worst)
