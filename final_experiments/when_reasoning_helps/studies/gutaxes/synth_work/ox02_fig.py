"""SSYN: descriptive figure of the OX02 reference 2x2 (seen data, BFF + CMT), from B/out/b_ox02_summary.json. $0."""
import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, numpy as np
R = json.load(open("overturn/gutaxes/B/out/b_ox02_summary.json"))
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
cells = [("acc_G0", "gut, no ref"), ("acc_R0", "reasoned, no ref"), ("acc_G1", "gut + ref"), ("acc_R1", "reasoned + ref")]
cols = ["#9ecae1", "#3182bd", "#fdae6b", "#e6550d"]
groups = [("REASONING", R["by_klass"]["REASONING"]), ("MIXED + HOLISTIC", R["by_klass"]["LOW"]), ("BFF", R["by_bench"]["bff"]), ("MT-Bench math (CMT)", R["by_bench"]["cmt"])]
x = np.arange(len(groups)); w = 0.2
for k, ((c, lab), col) in enumerate(zip(cells, cols)):
    v = np.array([g[c] for _, g in groups])
    ax[0].bar(x + (k - 1.5) * w, v[:, 0], w, color=col, label=lab, yerr=[v[:, 0] - v[:, 1], v[:, 2] - v[:, 0]], capsize=3)
ax[0].set_xticks(x); ax[0].set_xticklabels([f"{n}\n{g['n']} reads, {g['n_q']} q" for n, g in groups], fontsize=9)
ax[0].set_ylim(50, 100); ax[0].set_ylabel("accuracy vs expert label, %"); ax[0].legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4)
ax[0].set_title("Accuracy in each cell of the 2 x 2")
rows = [("pooled", R["pooled"]), ("REASONING", R["by_klass"]["REASONING"]), ("MIXED + HOLISTIC", R["by_klass"]["LOW"]), ("BFF", R["by_bench"]["bff"]), ("CMT", R["by_bench"]["cmt"])]
for i, (n, g) in enumerate(rows):
    for c, col, off in (("gain0", "#3182bd", -0.15), ("gain1", "#e6550d", 0.15)):
        p, lo, hi = g[c]; ax[1].errorbar(p, i + off, xerr=[[p - lo], [hi - p]], fmt="o", color=col, capsize=3,
                                          label=("reasoning gain, no ref" if c == "gain0" else "reasoning gain, with ref") if i == 0 else None)
ax[1].axvline(0, color="k", lw=0.8); ax[1].set_yticks(range(len(rows))); ax[1].set_yticklabels([n for n, _ in rows]); ax[1].invert_yaxis()
ax[1].set_xlabel("reasoned minus tuned gut, points"); ax[1].legend(fontsize=8, loc="lower left"); ax[1].set_title("Reasoning's gain without and with the reference")
fig.suptitle("Seen data, descriptive only: OX02 arms A and B (BFF + CMT, oss20, oss120, q36; 95% question-cluster intervals). Not the frozen Stage B test.", fontsize=10)
fig.tight_layout(); fig.savefig("overturn/gutaxes/figs/B_ox02_seen.png", dpi=150)
