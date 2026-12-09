# CR3FIX (Nov 30, 2026): print the frozen values CR3FIX newly prints, read from saved files only ($0, no recomputation).
# 1) Qwen3.6 contest-math gain by contest date vs its weights (PROTOCOL_A secondary, robustrun results.json).
# 2) Claude's labels vs JC's benchmark-matched random on the 14 (JC positive control, RESULTS.md).
import json, re
ROOT = '/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/overturn'
r = json.load(open(f'{ROOT}/robustrun/freeze/out_a/results.json'))
d = r['x2']['secondary']['smallmath_by_contest_date_vs_qwen36_weights']['q36']
for w in ('before', 'after', 'unsure'):
    g = d[w]['sm_gain']; print(f"q36 {w}: n_items {g['n_items']}, gain {g['pt']} [{g['lo']}, {g['hi']}]")
t = open(f'{ROOT}/freshroute/JC/RESULTS.md').read()
print(re.search(r"\*\*Positive control reproduced exactly\.\*\*.*?section 3", t, re.S).group(0).replace('\n', ' '))
