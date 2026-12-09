"""BRIEF34 Stage A item features (PROTOCOL.md 2.5). $0, reads no gold and no difficulty label. Run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/features.py
Output A/data/features.parquet, one row per item_key:
  q_chars, a_chars (pointwise: the answer; pairwise: both responses from the source files), len_chars = q_chars + a_chars,
  n_steps, n_eq, n_constraints, feat_score = n_steps + n_eq + n_constraints (frozen regexes below), len_join_fail,
  len_t, feat_t: terciles 0, 1, 2 within subset key (source:subset) over all its items.
Source fields: B1 `response` (both responses in one string; B1 has no `good`/`bad`), B2 `good` + `bad`, SW4/SW5 `response_a` +
`response_b`, OX02/XB (JudgeBench) `response`."""
import json, os, re
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
A = "overturn/gutaxes/A"
JL = lambda p: [json.loads(l) for l in open(p) if l.strip()]  # noqa: E731

# ---------------------------------------------------------------- frozen regexes (CF router only; written before any label was joined)
RX_STEP = re.compile(r"(?m)^\s*(?:\(?\d{1,2}[.)]|step\s*\d+|[-*\u2022]\s)", re.I)             # numbered or bulleted lines, "Step 3"
RX_EQ = re.compile(r"(?:[0-9a-zA-Z)\]]\s*[=<>\u2264\u2265]\s*[-0-9a-zA-Z(]|\\frac|\\sqrt|\$[^$\n]{1,80}\$|\^\d)")
RX_CON = re.compile(r"\b(?:must|should not|shouldn't|do not|don't|never|always|exactly|at least|at most|no more than|no fewer than|"
                    r"only|without|include|exclude|each|every|all of|none of|not exceed|limit(?:ed)? to|words?|sentences?|paragraphs?|"
                    r"format|json|bullet|capital|lowercase|uppercase)\b", re.I)

def counts(text):
    t = text or ""
    return len(RX_STEP.findall(t)), len(RX_EQ.findall(t)), len(RX_CON.findall(t))

def pair_text():
    """item_id -> concatenated response text for pairwise sources, keyed by (source, item_id)."""
    m = {}
    for x in JL("overturn/bench/B1/items.jsonl"):
        if not x.get("swap"): m[("B1", x["item_id"])] = x.get("response") or ""
    for x in JL("overturn/bench/B2/items.jsonl"): m[("B2", x["item_id"])] = (x.get("good") or "") + (x.get("bad") or "")
    for sw in ("SW4", "SW5"):
        for x in JL(f"overturn/sweep/{sw}/items.jsonl"): m[(sw, x["id"])] = (x.get("response_a") or "") + (x.get("response_b") or "")
    for p in ("overturn/scale/OX02/items.jsonl", "overturn/next/XB/items.jsonl"):
        for x in JL(p):
            if x.get("fmt") == "pair": m[("WRH", x["item_id"])] = x.get("response") or ""
    return m

def tercile(s):
    """0, 1, 2 by rank within the group (ties broken by order of the rank method 'first' on a stable sort of item_key)."""
    r = s.rank(method="first"); n = len(s)
    return np.minimum((3 * (r - 1) / max(n, 1)).astype(int), 2)

def build():
    I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
    I = I.sort_values("item_key").reset_index(drop=True)
    PT = pair_text(); pw = I.format == "pairwise"
    resp = [PT.get((s, i)) if p else None for s, i, p in zip(I.source, I.item_id, pw)]
    I["len_join_fail"] = [bool(p and r is None) for p, r in zip(pw, resp)]
    I["a_text"] = [(r or "") if p else (a or "") for p, r, a in zip(pw, resp, I.answer)]
    I["a_chars"] = I.a_text.str.len(); I["len_chars"] = I.q_chars + I.a_chars
    c = [counts((q or "") + "\n" + a) for q, a in zip(I.question, I.a_text)]
    I["n_steps"], I["n_eq"], I["n_constraints"] = zip(*c)
    I["feat_score"] = I.n_steps + I.n_eq + I.n_constraints
    I["cell"] = I.source + ":" + I.subset
    I["len_t"] = I.groupby("cell").len_chars.transform(tercile).astype(int)
    I["feat_t"] = I.groupby("cell").feat_score.transform(tercile).astype(int)
    out = I[["item_key", "uid", "bench", "source", "subset", "cell", "format", "q_chars", "a_chars", "len_chars", "n_steps", "n_eq",
             "n_constraints", "feat_score", "len_join_fail", "len_t", "feat_t"]]
    os.makedirs(f"{A}/data", exist_ok=True); out.to_parquet(f"{A}/data/features.parquet", index=False)
    return out

if __name__ == "__main__":
    F = build(); pw = F.format == "pairwise"
    print("items", len(F), "pairwise", int(pw.sum()), "join fail", int(F.len_join_fail.sum()),
          "share", round(float(F.len_join_fail[pw].mean()), 4), "a_chars >= 0 on pairwise", bool((F.a_chars[pw] >= 0).all()))
    print(F.groupby("bench")[["len_chars", "feat_score"]].median())
