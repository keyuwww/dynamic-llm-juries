"""FRZA: item lists for X2 and X4 (BRIEF46, PLAN.md section 5). $0, no model calls, reads no judge read.
FRTA amendment (Nov 30, 2026, before any X2 or X4 read): the X2 read set, X2 pilot and X2 noise lists stay label-free. The X4 SE
draw now uses the blind question-only labels (X2/labels/B*.jsonl, first valid line per uid, the analyze_a.read_labels rule), so
X4 has 300 CHECK and 300 HOL SE items as PLAN's power assumes (n 400/300), not 527/173 by site class, each half goldA 1. The X4 pilot's SE items are
the 10 lowest-hrank read non-X4 items per label class, which are SE cal items in analyze_a.se_split, so no pilot touches a test item.
Run from interp_oct17:  ../.venv/bin/python -W ignore overturn/robustrun/freeze/build_lists_a.py
Writes overturn/robustrun/freeze/items_a.csv (one row per X2 item, SE and SmallMath) and items_a_build.json (counts, sha256).
Deterministic: every pick is an ascending sort on hrank (DSE's hash rank) or on sha256("BRIEF46:FRZA:<purpose>|<uid>").

Columns
  uid, source (se | sm), cell_site (smallmath | se_chk | se_hol: label-free cell, used for the pilot and the runner's subset),
  subset (SE site or 'smallmath'), site_class (CHK | HOL | SM), qcluster, goldA (1 = response A is the preferred / correct one,
  the one convention for both tables), hrank, level (SmallMath), sm_split (cal | test for SmallMath, '' for SE: SE cal and test are
  set from the labels inside analyze_a.py), read_x2 (the open judges read it), x2_pilot, x2_noise, x4 (one of the 700),
  x4_role (sm | se_check | se_hol, by label class since FRTA), x4_opus (one of Opus's 300), x4_order (read order rank, 1 = first),
  x4_noise (20 items x 2 resamples), x4_pilot (30 pilot items, never X4-scored), x4_class (CHECK | HOL for SE items in X4 or the
  X4 pilot, '' otherwise; analyze_a.py asserts it equals the label class)."""
import glob, hashlib, json, os
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
P = "overturn/robustrun"; OUT = f"{P}/freeze"
SE_CHK_READ = 1000          # CHK-site SE items read by the open judges (lowest hrank); every HOL-site item is read
X4_SE_PER_SITE_CLASS = 300  # PLAN X4: 300 SE checkable-site and 300 SE holistic-site
X4_OPUS_SE_PER_CLASS = 120  # PLAN X4: Opus on 300 items (60 SmallMath, 240 SE)
PHIL_SHARE = 0.20           # PLAN X2: philosophy at most 20% of the holistic pool
h = lambda tag, u: hashlib.sha256(f"BRIEF46:FRZA:{tag}|{u}".encode()).hexdigest()  # noqa: E731
sha_file = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731


def capped(df, n, cap_n):
    """First n rows of df (already in order) with at most cap_n philosophy rows."""
    keep, ph = [], 0
    for i, r in df.iterrows():
        if len(keep) >= n: break
        if r.subset == "philosophy":
            if ph >= cap_n: continue
            ph += 1
        keep.append(i)
    return df.loc[keep]


def read_labels(pattern):
    """uid -> label, first line per uid that parses with a valid label (same rule as analyze_a.read_labels)."""
    out = {}
    for f in sorted(glob.glob(pattern)):
        for l in open(f):
            if not l.strip(): continue
            try: x = json.loads(l)
            except json.JSONDecodeError: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


LAB = read_labels(f"{P}/X2/labels/B*.jsonl")
SE = pd.read_parquet(f"{P}/X2/se_items.parquet"); SM = pd.read_parquet(f"{P}/X2/sm_items.parquet")
assert SE.uid.is_unique and SM.uid.is_unique and not set(SE.uid) & set(SM.uid)
assert (SE.gold_ab.map({"A": 0, "B": 1}) == SE.gold).all(), "SE gold: 0 = A"
assert (SM.gold_ab.map({"A": 1, "B": 0}) == SM.gold).all(), "SmallMath gold: 1 = A"
assert SE.qcluster.is_unique and SM.qcluster.is_unique, "one item per question cluster"

se = pd.DataFrame(dict(uid=SE.uid, source="se", subset=SE.subset, site_class=SE.site_class, qcluster=SE.qcluster,
                       goldA=(SE.gold_ab == "A").astype(int), hrank=SE.hrank, level=0, sm_split=""))
se["cell_site"] = np.where(se.site_class == "CHK", "se_chk", "se_hol")
se["klass"] = se.uid.map(LAB).map(lambda l: "" if not isinstance(l, str) else ("HOL" if l == "HOLISTIC" else "CHECK"))
sm = pd.DataFrame(dict(uid=SM.uid, source="sm", subset="smallmath", site_class="SM", qcluster=SM.qcluster,
                       goldA=(SM.gold_ab == "A").astype(int), hrank="", level=SM.level.astype(int), sm_split=SM.split, cell_site="smallmath"))
sm["x4_sm"] = SM.x4.values; sm["x4_opus_sm"] = SM.x4_opus.values
assert (SM[SM.x4].split == "test").all() and SM.x4.sum() == 100 and SM.x4_opus.sum() == 60 and (SM[SM.x4_opus].x4).all()

# ---- X2 read set (label-free): all HOL-site SE, the lowest-hrank 1,000 CHK-site SE, all 330 SmallMath
se = se.sort_values(["site_class", "hrank"]).reset_index(drop=True)
chk = se[se.site_class == "CHK"]; read_chk = set(chk.uid.iloc[:SE_CHK_READ])
se["read_x2"] = (se.site_class == "HOL") | se.uid.isin(read_chk); sm["read_x2"] = True

# ---- X4 SE draw (FRTA): lowest hrank within label class (inside the read set), philosophy capped at 20% of the HOL draw
#      and half with response A preferred (goldA 1), half with B, so a position lean cannot differ between classes (the site-class
#      draw had goldA 0.50 CHECK vs 0.44 HOL, and 0.58 vs 0.37 on Opus's SE items)
def half(df, n, cap_n):
    return pd.concat([capped(df[df.goldA == g].sort_values("hrank"), n // 2, cap_n // 2) for g in (1, 0)])


c4 = half(se[(se.klass == "CHECK") & se.read_x2], X4_SE_PER_SITE_CLASS, X4_SE_PER_SITE_CLASS)
h4 = half(se[(se.klass == "HOL") & se.read_x2], X4_SE_PER_SITE_CLASS, int(PHIL_SHARE * X4_SE_PER_SITE_CLASS))
assert len(c4) == len(h4) == X4_SE_PER_SITE_CLASS
o_c = half(c4, X4_OPUS_SE_PER_CLASS, X4_OPUS_SE_PER_CLASS)
o_h = half(h4, X4_OPUS_SE_PER_CLASS, int(PHIL_SHARE * X4_OPUS_SE_PER_CLASS))
assert len(o_c) == len(o_h) == X4_OPUS_SE_PER_CLASS
se["x4"] = se.uid.isin(set(c4.uid) | set(h4.uid)); se["x4_opus"] = se.uid.isin(set(o_c.uid) | set(o_h.uid))
se["x4_role"] = np.where(se.x4, np.where(se.klass == "CHECK", "se_check", "se_hol"), "")
sm["x4"] = sm.pop("x4_sm"); sm["x4_opus"] = sm.pop("x4_opus_sm"); sm["x4_role"] = np.where(sm.x4, "sm", "")
A = pd.concat([se, sm], ignore_index=True)

# ---- X4 read order: ascending sha256 over all 700 (any prefix is a random, stratum-mixed subset); Opus reads its 300 in this order
A["x4_order"] = 0
o = A[A.x4].assign(k=lambda d: d.uid.map(lambda u: h("x4order", u))).sort_values("k")
A.loc[o.index, "x4_order"] = np.arange(1, len(o) + 1)

# ---- X4 noise floor: 20 items inside Opus's 300 (4 SmallMath, 8 SE CHK-site, 8 SE HOL-site), lowest sha256
A["x4_noise"] = False
for role, n in (("sm", 4), ("se_check", 8), ("se_hol", 8)):
    d = A[A.x4_opus & (A.x4_role == role)].assign(k=lambda d: d.uid.map(lambda u: h("x4noise", u))).sort_values("k")
    A.loc[d.index[:n], "x4_noise"] = True

# ---- X4 pilot: 30 items outside the 700 (10 SmallMath cal: L3 2, L4 2, L5 3, L6 3; 10 SE CHECK and 10 SE HOL: the lowest-hrank
#      read non-X4 items of each label class, which are inside that class's 30 SE cal items, so never an X2 or X4 test item)
A["x4_pilot"] = False
for lev, n in ((3, 2), (4, 2), (5, 3), (6, 3)):
    d = A[(A.source == "sm") & (A.sm_split == "cal") & (A.level == lev)].assign(k=lambda d: d.uid.map(lambda u: h("x4pilot", u))).sort_values("k")
    A.loc[d.index[:n], "x4_pilot"] = True
for k_ in ("CHECK", "HOL"):
    d = A[(A.source == "se") & (A.klass == k_) & A.read_x2 & ~A.x4].sort_values("hrank")
    A.loc[d.index[:10], "x4_pilot"] = True
A["x4_class"] = np.where((A.source == "se") & (A.x4 | A.x4_pilot), A.klass.fillna(""), "")

# ---- X2 10% pilot (parse and truncation only, no gold): SmallMath cal (30) + 10% of SmallMath test per level (rounded up)
#      + 10% of read SE per site class (rounded up), lowest sha256
A["x2_pilot"] = (A.source == "sm") & (A.sm_split == "cal")
for lev in (3, 4, 5, 6):
    d = A[(A.source == "sm") & (A.sm_split == "test") & (A.level == lev)].assign(k=lambda d: d.uid.map(lambda u: h("x2pilot", u))).sort_values("k")
    A.loc[d.index[:int(np.ceil(0.1 * len(d)))], "x2_pilot"] = True
for cs in ("se_chk", "se_hol"):
    d = A[(A.cell_site == cs) & A.read_x2].assign(k=lambda d: d.uid.map(lambda u: h("x2pilot", u))).sort_values("k")
    A.loc[d.index[:int(np.ceil(0.1 * len(d)))], "x2_pilot"] = True

# ---- X2 noise resamples (seed 442): 10% of read items per cell_site, lowest sha256
A["x2_noise"] = False
for cs in ("smallmath", "se_chk", "se_hol"):
    d = A[(A.cell_site == cs) & A.read_x2].assign(k=lambda d: d.uid.map(lambda u: h("x2noise", u))).sort_values("k")
    A.loc[d.index[:int(round(0.1 * len(d)))], "x2_noise"] = True

cols = ["uid", "source", "cell_site", "subset", "site_class", "qcluster", "goldA", "hrank", "level", "sm_split", "read_x2", "x2_pilot",
        "x2_noise", "x4", "x4_role", "x4_opus", "x4_order", "x4_noise", "x4_pilot", "x4_class"]
A = A[cols].sort_values(["source", "cell_site", "uid"]).reset_index(drop=True)
assert A.uid.is_unique and not (A.x4 & A.x4_pilot).any() and (A[A.x4].read_x2).all() and (A[A.x4_noise].x4_opus).all()
assert A.x4.sum() == 700 and A.x4_opus.sum() == 300 and A.x4_noise.sum() == 20 and A.x4_pilot.sum() == 30
assert (A[(A.source == "se") & (A.x4 | A.x4_pilot)].x4_class != "").all()
A.to_csv(f"{OUT}/items_a.csv", index=False)

R = A[A.read_x2]
counts = dict(
    read_x2=dict(total=int(len(R)), smallmath=int((R.source == "sm").sum()), se_chk=int((R.cell_site == "se_chk").sum()), se_hol=int((R.cell_site == "se_hol").sum())),
    not_read_se_chk=int((~A.read_x2).sum()),
    x2_pilot=A[A.x2_pilot].groupby("cell_site").size().to_dict(), x2_pilot_sm_by_level_split=A[A.x2_pilot & (A.source == "sm")].groupby(["sm_split", "level"]).size().pipe(lambda x: {f"{a}_L{b}": int(v) for (a, b), v in x.items()}),
    x2_noise=A[A.x2_noise].groupby("cell_site").size().to_dict(),
    x4=A[A.x4].groupby("x4_role").size().to_dict(), x4_opus=A[A.x4_opus].groupby("x4_role").size().to_dict(),
    x4_noise=A[A.x4_noise].groupby("x4_role").size().to_dict(), x4_pilot=A[A.x4_pilot].groupby("cell_site").size().to_dict(),
    x4_philosophy=dict(se_hol=int((A.x4 & (A.subset == "philosophy")).sum()), opus=int((A.x4_opus & (A.subset == "philosophy")).sum())),
    x4_sites=dict(se_check=int(A[A.x4_role == "se_check"].subset.nunique()), se_hol=int(A[A.x4_role == "se_hol"].subset.nunique())),
    x4_se_by_site_class_and_label=A[A.x4 & (A.source == "se")].groupby(["site_class", "x4_class"]).size().pipe(lambda x: {f"{a}|{b}": int(v) for (a, b), v in x.items()}))
lists = {k: sorted(A[A[k].astype(bool)].uid) for k in ("read_x2", "x2_pilot", "x2_noise", "x4", "x4_opus", "x4_noise", "x4_pilot")}
list_sha = {k: hashlib.sha256("\n".join(v).encode()).hexdigest() for k, v in lists.items()}
out = dict(counts=counts, list_sha256=list_sha, inputs={f"{P}/X2/se_items.parquet": sha_file(f"{P}/X2/se_items.parquet"),
                                                        f"{P}/X2/sm_items.parquet": sha_file(f"{P}/X2/sm_items.parquet"),
                                                        **{f: sha_file(f) for f in sorted(glob.glob(f"{P}/X2/labels/B*.jsonl"))}},
           items_a_csv=sha_file(f"{OUT}/items_a.csv"))
json.dump(out, open(f"{OUT}/items_a_build.json", "w"), indent=1)
print(json.dumps(out, indent=1))
