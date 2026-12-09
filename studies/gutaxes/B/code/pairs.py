"""One row per (juror, item, arm) from B/raw (PROTOCOL 3.8). arm '0' = G0 + R0, '1' = G1 + R1, 'pl' = Gpl + Rpl,
'0d' = G0d + R0d, '1d' = G1d + R1d. Columns follow K.pairs: margin m (= -margin) gut01 gut_nan m_sw m2 rsn_v unp forced rsn01 finish
n_out len_stop, plus bench role chk klass qcluster bsplit arm, and has_g / has_r (a row may hold only one read, e.g. Rpl off the third).
Unparsed reasoned verdicts take the sign of their forced margin (kit rule), else 0.
Run: ../.venv/bin/python -W ignore overturn/gutaxes/B/code/pairs.py  (writes B/data/pairs.parquet)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C        # noqa: E402
from common import K      # noqa: E402
import numpy as np, pandas as pd  # noqa: E402

ARMS = {"0": ("G0", "R0"), "1": ("G1", "R1"), "pl": ("Gpl", "Rpl"), "0d": ("G0d", "R0d"), "1d": ("G1d", "R1d")}


def _parts(it, ref):
    return json.dumps([it["format"], it.get("conv"), it.get("question"), it.get("response_a"), it.get("response_b"), it.get("instr"), ref])


def by_item(rows, items, cell):
    """{item_id: row}; an item with no row of its own takes the row of an item with the same shown text and reference (the engine
    stores one row per prompt key under the first id)."""
    d = {r["item_id"]: r for r in rows}; grp = {}
    for x in items: grp.setdefault(_parts(x, C.shown_ref(x, cell)), []).append(x["id"])
    for ids in grp.values():
        src = next((d[i] for i in ids if i in d), None)
        if src is not None and len(ids) > 1:
            for i in ids: d.setdefault(i, dict(src, item_id=i, alias_of=src["item_id"]))
    return d


def build(items, raw=None, jurors=C.JURORS, arms=ARMS):
    raw = raw or C.RAW
    sw = [K.swap(x) for x in items if x["format"] == "pairwise"]; out = []
    for j in jurors:
        for a, (gc, rc) in arms.items():
            g = by_item(K._rows(os.path.join(raw, f"{j}__{gc}.jsonl")), items + sw, gc)
            r = by_item(K._rows(os.path.join(raw, f"{j}__{rc}.jsonl")), items, rc)
            fr = {x["src_key"]: x["margin"] for x in K._rows(os.path.join(raw, f"{j}__{rc}_forced.jsonl")) if x.get("src_key")}
            for x in items:
                i = x["id"]
                if i not in g and i not in r: continue
                d = dict(juror=j, arm=a, item_id=i, qid=x["qid"], qcluster=x["qcluster"], subset=x["subset"], bench=x["bench"],
                         role=x["role"], format=x["format"], gold=int(x["label"]), split=x["split"], bsplit=x["bsplit"],
                         chk=x["chk"], dup=bool(x["dup"]), pl_third=bool(x["pl_third"]), pl_same=bool(x["pl_same"]),
                         has_g=i in g, has_r=i in r)
                gg = g.get(i, {}); mg = gg.get("margin"); d["margin"] = np.nan if mg is None else mg; d["gut_cost"] = gg.get("cost")
                d["gut_paid"] = gg.get("paid")
                if x["format"] == "pairwise":
                    b = g.get(i + "-sw"); d["m_sw"] = np.nan if (b is None or b.get("margin") is None) else b["margin"]
                rr = r.get(i)
                if rr is not None:
                    fm = fr.get(rr.get("key"), np.nan); fm = np.nan if fm is None else fm
                    d.update(rsn_v=int(rr["v"]), forced=fm, finish=str(rr.get("finish")), n_out=rr.get("n_out"), n_in=rr.get("n_in"),
                             rsn_cost=rr.get("cost"), rsn_paid=rr.get("paid"), unp=int(rr["v"] == -1),
                             len_stop=int("length" in str(rr.get("finish"))))
                    d["rsn01"] = rr["v"] if rr["v"] in (0, 1) else (int(fm < 0) if np.isfinite(fm) else 0)
                out.append(d)
    D = pd.DataFrame(out)
    if D.empty: return D
    D["m"] = -D["margin"]
    D = K.finish_pairs(D)
    D["klass"] = np.where(D.chk == "HOLISTIC", "HOLISTIC", "CHECKABLE")       # MIXED folds into checkable (PROTOCOL 1)
    D["family"] = np.where(D.juror == "q36", "qwen", "gptoss")
    return D


if __name__ == "__main__":
    D = build(C.load_items()); os.makedirs(f"{C.B}/data", exist_ok=True)
    D.to_parquet(f"{C.B}/data/pairs.parquet"); print(D.groupby(["juror", "arm", "bsplit"]).size().to_string())
