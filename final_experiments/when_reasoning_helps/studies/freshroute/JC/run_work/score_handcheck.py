"""BRIEF45 JRUN3: score the blind hand check without a second analyze.py run (DEVIATIONS.md section 4). The scoring lines are
copied from analyze.py handcheck() (two-way fold, match against Jev and Claude). Reads JC/out/handcheck_key.csv and
JC/out/handcheck_reader.csv (hc_id, label); writes JC/out/handcheck.csv. Run from interp_oct17."""
import json
import numpy as np, pandas as pd
out = "overturn/freshroute/JC/out"
two = lambda s: np.where(np.asarray(s) == "HOLISTIC", "HOLISTIC", "REASONING")  # noqa: E731   (as analyze.py)
H = pd.read_csv(f"{out}/handcheck_key.csv")
Rd = pd.read_csv(f"{out}/handcheck_reader.csv")[["hc_id", "label"]].rename(columns=dict(label="reader"))
Hs = H.merge(Rd, on="hc_id", how="left"); Hs["reader2"] = two(Hs.reader.fillna("").str.upper())
Hs["reader_matches_jev"] = Hs.reader2 == two(Hs.jev_label); Hs["reader_matches_claude"] = Hs.reader2 == two(Hs.claude_label)
Hs.to_csv(f"{out}/handcheck.csv", index=False)
res = dict(n=len(Hs), read=int(Hs.reader.notna().sum()), matches_jev=int(Hs.reader_matches_jev.sum()),
           matches_claude=int(Hs.reader_matches_claude.sum()))
res["by_set"] = {s: dict(n=int(len(g)), matches_jev=int(g.reader_matches_jev.sum()), matches_claude=int(g.reader_matches_claude.sum()))
                 for s, g in Hs.groupby("set")}
res["by_direction"] = {f"jev={j} claude={c}": dict(n=int(len(g)), reader_sides_jev=int(g.reader_matches_jev.sum()))
                       for (j, c), g in Hs.assign(j=two(Hs.jev_label), c=two(Hs.claude_label)).groupby(["j", "c"])}
print(json.dumps(res, indent=1))
