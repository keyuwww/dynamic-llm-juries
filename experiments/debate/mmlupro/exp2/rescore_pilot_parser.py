#!/usr/bin/env python
"""Amendment 3 check: re-parse the stored pilot outputs with the new verdict parser (no model calls).

  python rescore_pilot_parser.py --run traces/pilot --out-run traces/pilot_reparsed

For every finished output (round 0 and round 1) the final text is parsed with e2_common.parse_verdict (old parser:
jb_common.parse_verdict). Writes a copy of the run where a newly parseable output takes its parsed verdict instead of the
forced one (round 1) or instead of "no verdict" (round 0), then it can be scored with score_exp2.py. Round-0 outputs that
remain unparsed would get a forced verdict in the new code; that needs a model call, so here they stay without a verdict.
"""
import argparse
import json
import os
import shutil
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("vllm", types.SimpleNamespace(__version__="not-needed"))
import e2_common as E  # noqa: E402

C = E.C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out-run", required=True)
    a = ap.parse_args()
    if os.path.exists(a.out_run):
        shutil.rmtree(a.out_run)
    shutil.copytree(a.run, a.out_run)
    panel = json.load(open(os.path.join(a.run, "panel.json")))
    L = []
    P = L.append
    P("| step | judge | finished outputs | old parser: parsed | new parser: parsed | forced → parsed | parsed agrees with forced verdict | "
      "no verdict → parsed | old-parsed outputs whose verdict changes |")
    P("|---|---|---|---|---|---|---|---|---|")
    tot = dict(f2p=0, agree=0, none2p=0, changed=0)
    examples = []
    files = [("round0", j, f"round0/{j}__round0.jsonl") for j in panel] + \
            [(f"{c} r1", j, f"round1/{c}_r1__{j}.jsonl") for c in ("evidence", "self") for j in panel]
    for step, j, rel in files:
        rows = [json.loads(x) for x in open(os.path.join(a.run, rel))]
        n_fin = old_p = new_p = f2p = agree = none2p = changed = 0
        out = []
        for r in rows:
            if r.get("abstained_too_long") or r["finish_reason"] == "length":
                out.append(r)
                continue
            n_fin += 1
            ft = C.final_text(r["text"])
            vo, vn = C.parse_verdict(ft), E.parse_verdict(ft)
            old_p += vo is not None
            new_p += vn is not None
            if vo is not None and vn != vo:
                changed += 1
            if vo is None and vn is not None:
                tail = ft.strip()[-80:]
                if r["forced"]:
                    f2p += 1
                    fv = r["force"]["verdict"]
                    agree += fv == vn
                    examples.append((step, j, r["pair_id"][:8], tail, "forced", fv, vn))
                else:
                    none2p += 1
                    examples.append((step, j, r["pair_id"][:8], tail, "none", None, vn))
                r = dict(r, verdict_parsed=vn, reparsed_v2=True)
                if step == "round0":
                    r.update(verdict=vn, unparsed_finished=False)
                else:
                    r.update(verdict_after=vn, kept_previous=False)
            out.append(r)
        with open(os.path.join(a.out_run, rel), "w") as f:
            for r in out:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        P(f"| {step} | {j} | {n_fin} | {old_p} | {new_p} | {f2p} | {agree} / {f2p} | {none2p} | {changed} |")
        for k, v in zip(("f2p", "agree", "none2p", "changed"), (f2p, agree, none2p, changed)):
            tot[k] += v
    P(f"| **total** | | | | | **{tot['f2p']}** | {tot['agree']} / {tot['f2p']} | **{tot['none2p']}** | {tot['changed']} |")
    P("\nNewly parsed outputs (step, judge, pair, last 80 characters, was, forced verdict, new parsed verdict; 1 = A, 0 = B):\n")
    for e in examples:
        P(f"- {e[0]} / {e[1]} / {e[2]}: `{e[3]!r}` → was {e[4]}" + (f" (forced {e[5]})" if e[4] == "forced" else "") + f", parsed {e[6]}")
    print("\n".join(L))


if __name__ == "__main__":
    main()
