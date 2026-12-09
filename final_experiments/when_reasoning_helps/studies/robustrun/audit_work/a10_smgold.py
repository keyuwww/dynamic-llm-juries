"""AUD: SmallMath and X5 gold checks. SmallMath: last \\boxed{} of each response vs gold_answer. X5: the same on X5 pairs."""
import re, os, sys, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from alib import P  # noqa
def last_boxed(s):
    i = s.rfind("\\boxed{")
    if i < 0: return None
    j = i + 7; d = 1; k = j
    while k < len(s) and d:
        d += {"{": 1, "}": -1}.get(s[k], 0); k += 1
    return s[j:k - 1].strip().replace(" ", "").replace("\\!", "").replace(",", "")
SM = pd.read_parquet(f"{P}/X2/sm_items.parquet")
g = [last_boxed(x) for x in SM.good]; b = [last_boxed(x) for x in SM.bad]; ga = SM.gold_answer.astype(str).str.replace(" ", "")
print("SmallMath: good box == gold", sum(x == y for x, y in zip(g, ga)), "of", len(SM), "| bad box == gold", sum(x == y for x, y in zip(b, ga)), "| bad unboxed", sum(x is None for x in b))
X = pd.read_parquet(f"{P}/X5/x5_pairs.parquet")
norm = lambda s: None if s is None else s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("$", "")
g = [norm(last_boxed(x)) for x in X.good]; b = [norm(last_boxed(x)) for x in X.bad]; ga = [norm(str(x).replace(" ", "")) for x in X.gold_answer]
print("X5: good box == gold", sum(x == y for x, y in zip(g, ga)), "of", len(X), "| bad box == gold", sum(x == y for x, y in zip(b, ga)))
print("X5 goldA == (response_a == good):", bool(((X.response_a == X.good) == (X.gold == 1)).all()), "| SmallMath:", bool(((SM.response_a == SM.good) == (SM.gold == 1)).all()))
