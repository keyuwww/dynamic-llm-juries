"""JAUD3 a03b: the subsets that meet the M3 flag on the three-way labels (Jev >= 95% one label, Claude < 90%)."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import common as c
S_all, *_ = c.frames()
for k, subs in (("checkroute", ["WRH:fin_conc"]), ("fresh", ["C3:summedits:news", "C3:summedits:qmsumm", "C3:summedits:shakespeare"])):
    U = S_all[k].drop_duplicates(["sub", "uid"])
    for s in subs:
        G = U[U["sub"] == s]; print(k, s, "units", len(G), "jev", G.jev.value_counts().to_dict(), "claude", G.claude.value_counts().to_dict())
