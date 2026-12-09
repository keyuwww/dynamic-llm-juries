"""AUD: recompute the twin checker agreement rates and kept counts from X3/twins.csv (saved units, one row per unit x twin type)."""
import os, sys, pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from alib import P  # noqa
t = pd.read_csv(f"{P}/X3/twins.csv"); u = t.drop_duplicates(["unit", "twin_type"])
for ty in ("full", "light"):
    g = u[(u.twin_type == ty) & u.A_done & u.H_done]
    a = g.A_keep.astype(bool); h = g.H_keep.astype(bool)
    po = (a == h).mean(); pe = a.mean() * h.mean() + (1 - a.mean()) * (1 - h.mean())
    print(ty, "checked", len(g), "agree %.4f kappa %.3f both keep %.4f" % (po, (po - pe) / (1 - pe), (a & h).mean()), "kept units", int(u[(u.twin_type == ty)].kept.astype(bool).sum()),
          "kept = both keep & code pass:", bool((u[u.twin_type == ty].kept.astype(bool) == (u[u.twin_type == ty].A_keep.astype(bool) & u[u.twin_type == ty].H_keep.astype(bool) & u[u.twin_type == ty].code_pass.astype(bool) & ~u[u.twin_type == ty].xs_name_swap.astype(bool))).all()))
    print("   kept test primary items", t[(t.twin_type == ty) & t.kept.astype(bool) & (t.split == "test") & t.in_primary.astype(bool)].item_key.nunique(), "clusters", t[(t.twin_type == ty) & t.kept.astype(bool) & (t.split == "test") & t.in_primary.astype(bool)].qcluster.nunique())
