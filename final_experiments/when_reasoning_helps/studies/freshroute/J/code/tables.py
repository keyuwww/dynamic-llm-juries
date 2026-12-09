"""Markdown tables for J/RESULTS.md from J/out/all.json. From interp_oct17/: ../.venv/bin/python overturn/freshroute/J/code/tables.py"""
import json
R = json.load(open("overturn/freshroute/J/out/all.json"))


def a(x): return f"{x[0]:.1f} [{x[1]:.1f}, {x[2]:.1f}]"
def d(x): return f"{x[0]:+.1f} [{x[1]:+.1f}, {x[2]:+.1f}]" if len(x) == 3 else f"{x[0]:+.1f}"
def k(x): return f"{x[0]:.2f} [{x[1]:.2f}, {x[2]:.2f}]"
def kd(x): return f"{x[0]:+.3f} [{x[1]:+.3f}, {x[2]:+.3f}]"


print("### J1a accuracy\n")
print("| type | ref | items (q) | always 'correct' | Jev 0.5 | Jev tuned | tuned gut | reasoned | Jev tuned − gut | Jev tuned − reasoned |")
print("|---|---|---|---|---|---|---|---|---|---|")
for r in R["j1"]:
    print(f"| {r['type']} | {r['cond']} | {r['n']} ({r['n_q']}) | {r['acc_const_accept']:.1f} | {a(r['acc_jev05'])} | {a(r['acc_jevt'])} | {a(r['acc_gut'])} | {a(r['acc_rsn'])} | {d(r['d_jevt_gut'])} | {d(r['d_jevt_rsn'])} |")
print("\n### J1b kappa and AUROC\n")
print("| type | ref | κ Jev 0.5 | κ Jev tuned | κ tuned gut | κ reasoned | AUROC Jev | AUROC gut | AUROC Jev − gut |")
print("|---|---|---|---|---|---|---|---|---|")
for r in R["j1"]:
    print(f"| {r['type']} | {r['cond']} | {k(r['kap_jev05'])} | {k(r['kap_jevt'])} | {k(r['kap_gut'])} | {k(r['kap_rsn'])} | {k(r['auc_jev'])} | {k(r['auc_gut'])} | {kd(r['auc_jev_minus_gut'])} |")
print("\n### J1c per juror, all types\n")
print("| juror | ref | tuned gut | reasoned | Jev tuned − gut | Jev tuned − reasoned |\n|---|---|---|---|---|---|")
for r in R["j1_juror"]:
    if r["type"] == "all": print(f"| {r['juror']} | {r['cond']} | {a(r['acc_gut'])} | {a(r['acc_rsn'])} | {d(r['d_jevt_gut'])} | {d(r['d_jevt_rsn'])} |")
print("\n### J1d other System One models\n")
print("| model | ref | type | AUROC | acc 0.5 | acc tuned | κ tuned |\n|---|---|---|---|---|---|---|")
for r in R["j1_sys1"]:
    print(f"| {r['model']} | {r['cond']} | {r['type']} | {r['auroc']:.3f} | {a(r['acc05'])} | {a(r['acct'])} | {k(r['kapt'])} |")
print("\n### J2a conceptual − computational accuracy\n")
print("| ref | Jev tuned | tuned gut | reasoned | Jev − gut | Jev − reasoned |\n|---|---|---|---|---|---|")
for r in R["j2_gap_conc_minus_comp"]:
    print(f"| {r['cond']} | {d(r['jev'])} | {d(r['gut'])} | {d(r['rsn'])} | {d(r['jev_minus_gut'])} | {d(r['jev_minus_rsn'])} |")
print("\n### J2b reference effect (with − without)\n")
print("| type | Jev tuned | Jev 0.5 | tuned gut | reasoned | Jev − gut | Jev − reasoned |\n|---|---|---|---|---|---|---|")
for r in R["j2_ref_effect"]:
    print(f"| {r['type']} | {d(r['jev'])} | {d(r['jev05'])} | {d(r['gut'])} | {d(r['rsn'])} | {d(r['jev_minus_gut'])} | {d(r['jev_minus_rsn'])} |")
print("\n### J2c error correlation (phi)\n")
print("| ref | Jev, gut | Jev, reasoned | difference | gut, reasoned (same juror) | gut, gut | reasoned, reasoned |\n|---|---|---|---|---|---|---|")
for r in R["j2_error_phi"]:
    print(f"| {r['cond']} | {k(r['jev_gut'])} | {k(r['jev_rsn'])} | {kd(r['diff'])} | {k(r['ref_gut_rsn'])} | {k(r['ref_gut_gut'])} | {k(r['ref_rsn_rsn'])} |")
print("\n### J2d error direction (false accept FA, false reject FR)\n")
print("| ref | type | wrong / right answers | Jev FA, FR | gut FA, FR | reasoned FA, FR |\n|---|---|---|---|---|---|")
for r in R["j2_error_direction"]:
    f = lambda z: f"{z['FA']:.2f}, {z['FR']:.2f}"  # noqa: E731
    print(f"| {r['cond']} | {r['type']} | {r['n_wrong']} / {r['n_right']} | {f(r['jev'])} | {f(r['gut'])} | {f(r['rsn'])} |")
print("\n### J3 routing\n")
print("| world | policy | accuracy | Δ vs always reasoning | routed | reasoning tokens saved | cost, 399 items | BRIEF33 bar |\n|---|---|---|---|---|---|---|---|")
for r in R["j3"]:
    print(f"| {r['world']} | {r['policy']} | {a(r['acc'])} | {d(r['d_vs_always_R'])} | {100 * r['share_routed']:.0f}% | "
          f"{'' if 'rsn_tokens_saved' not in r else f'{100 * r['rsn_tokens_saved']:.0f}%'} | {'' if 'cost_usd' not in r else f'${r['cost_usd']:.3f}'} | {r.get('bar', '') if r['share_routed'] > 0 else 'n/a'} |")
print("\n### J3 contrasts\n")
for kk, v in R["j3_contrasts"].items(): print(f"- {kk}: {d(v)}")
