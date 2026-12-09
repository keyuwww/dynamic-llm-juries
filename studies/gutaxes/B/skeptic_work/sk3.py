"""Skeptic checks 3 ($0): fix/break accounting of the reference within each read, and A without the reference's breaks."""
import sys; sys.path.insert(0, 'overturn/gutaxes/B/code')
import frozen_b as FB
from common import K
import numpy as np, pandas as pd
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[W.split == 'test'].copy()
for nm, G in [('pooled', W)] + list(W.groupby('bench')) + [(f'FB {j}', g) for j, g in W[W.bench == 'financebench'].groupby('juror')]:
    gf = ((G.ok_g_0 == 0) & (G.ok_g_1 == 1)).mean() * 100; gb = ((G.ok_g_0 == 1) & (G.ok_g_1 == 0)).mean() * 100
    rf = ((G.ok_r_0 == 0) & (G.ok_r_1 == 1)).mean() * 100; rb = ((G.ok_r_0 == 1) & (G.ok_r_1 == 0)).mean() * 100
    # A if the reference never broke a correct reasoned read (R1 := max(R0, R1))
    r1n = np.maximum(G.ok_r_0, G.ok_r_1); An = (G.ok_r_0 - G.ok_g_0) - (r1n - G.ok_g_1)
    print(f'{nm:14s} gut fix {gf:5.1f} break {gb:4.1f} | rsn fix {rf:5.1f} break {rb:4.1f} | A if reasoning never broken',
          [round(100 * v, 2) for v in K.boot(An.values.astype(float), G.qcluster.values, 0, 2000)])
