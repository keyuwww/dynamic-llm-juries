"""BR3RR1 check E (post hoc, $0): two-way kappa of the noise-free 12-cue regex against Claude's first label, on unique checkroute
test items (uid) of JC's frame, overall and inside benchmark x subset cells where Claude's labels are not unanimous. Not G06's 812 units."""
import importlib.util, re
import numpy as np, pandas as pd
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
spec = importlib.util.spec_from_file_location("an", ROOT + "/overturn/freshroute/JC/code/analyze.py"); an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
res, sets = an.run(mock=True, write=False)
T = pd.read_parquet(f"{an.JC}/data/questions.parquet", columns=["qkey", "text"]).set_index("qkey").text
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
z = lambda t: 0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0)  # noqa: E731
def kap(a, b):
    a, b = np.asarray(a), np.asarray(b); po = (a == b).mean(); pe = sum((a == c).mean() * (b == c).mean() for c in set(a) | set(b)); return (po - pe) / (1 - pe)
for s in ("checkroute", "fresh"):
    S = sets[s][0]; U = S.drop_duplicates("uid").copy()
    U["c"] = an.two(U.claude_label.values); U["r"] = np.where(U.qkey.map(lambda k: z(T[k])) > 0, "REASONING", "HOLISTIC")
    U["cell"] = U.bench + "|" + U["sub"].astype(str)
    names = U.groupby("cell").c.agg(lambda v: v.value_counts().index[0]); U["n"] = U.cell.map(names)
    mixed = U.groupby("cell").c.transform(lambda v: v.nunique() > 1)
    W = U[mixed]
    print(f"{s}: items {len(U)}  kappa regex vs Claude {kap(U.r, U.c):.3f}  names majority (in sample) vs Claude {kap(U.n, U.c):.3f}  "
          f"| within non-unanimous cells ({len(W)} items, {W.cell.nunique()} cells): regex {kap(W.r, W.c):.3f}, names {kap(W.n, W.c):.3f}")
