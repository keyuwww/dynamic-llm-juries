"""Skeptic checks 4 ($0): is A more than a proportional cut in every read's errors? Interaction on the log error scale,
log[(err G0 / err R0) / (err G1 / err R1)], same cluster bootstrap draws as frozen_b (K.M.cluster_weights, B 2000, seed 0).
Also A expected under equal proportional error reduction p = 1 - err1/err0 pooled across reads."""
import sys; sys.path.insert(0, 'overturn/gutaxes/B/code')
import frozen_b as FB
from common import K
import numpy as np, pandas as pd
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[W.split == 'test'].copy()
ci = lambda v: [round(float(v[0]), 3), round(float(np.percentile(v[1:], 2.5)), 3), round(float(np.percentile(v[1:], 97.5)), 3)]
def run(nm, X):
    q = X.qcluster.values; Wt = K.M.cluster_weights(q, 2000, 0); e = {}
    for c in ('ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1'):
        a = (Wt * X[c].values.astype(float)).sum(1) / Wt.sum(1); e[c] = np.clip(1 - np.r_[X[c].mean(), a], 1e-4, 1)
    L = np.log(e['ok_g_0'] / e['ok_r_0']) - np.log(e['ok_g_1'] / e['ok_r_1'])
    # proportional null: both reads lose the same share of errors (share fixed at the gut's and at the reasoner's observed share)
    pg = 1 - e['ok_g_1'] / e['ok_g_0']; pr = 1 - e['ok_r_1'] / e['ok_r_0']
    A = 100 * ((e['ok_g_0'] - e['ok_r_0']) - (e['ok_g_1'] - e['ok_r_1']))
    Apg = 100 * pg * (e['ok_g_0'] - e['ok_r_0']); Apr = 100 * pr * (e['ok_g_0'] - e['ok_r_0'])
    print(f'{nm:16s} n {len(X):5d} | errors G0 {100*e["ok_g_0"][0]:.1f} R0 {100*e["ok_r_0"][0]:.1f} G1 {100*e["ok_g_1"][0]:.1f} R1 {100*e["ok_r_1"][0]:.1f}'
          f' | share of errors cut: gut {100*pg[0]:.0f}% rsn {100*pr[0]:.0f}% | log ER interaction {ci(L)} | A {ci(A)[0]}'
          f' | A if equal share (gut share) {ci(Apg)[0]:.1f}, (rsn share) {ci(Apr)[0]:.1f} | A minus gut-share null {ci(A - Apg)}')
run('pooled', W)
for k in ('bench', 'family'):
    for v, G in W.groupby(k): run(f'{v}', G)
for (a, b), G in W.groupby(['family', 'bench']): run(f'{a}x{b}', G)
