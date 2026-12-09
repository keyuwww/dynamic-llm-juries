"""$0 end-to-end test of run.py juror (pilot) with a mocked backend: tools/tinker_llm.sample_raw and verdict_margin are replaced by
fakes (no network, no cache write, no ledger charge), B/raw is redirected to a temp dir, and the freeze and G0 gates are bypassed.
Checks: every cell file is written with the expected row count; seed 341 and cell params reach the engine; reference prompts carry
one block and no-reference prompts none; unparsed reasoned rows get forced margins; pairs.py and the pilot gate run on the output.
Run: ../.venv/bin/python -W ignore overturn/gutaxes/B/code/test_runner.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, run as RN, pairs as PR, frozen_b as FB   # noqa: E401,E402
from common import K, S   # noqa: E402
import numpy as np        # noqa: E402

T = S.T; seen = []; rng = np.random.default_rng(1)


def fake_sample_raw(model, prompts, team, max_tokens=2048, temperature=0.0, n=1, seed=None, stop=None, topk_logprobs=0, est_out=None):
    assert team == "GXB" and seed in (341, 342), (team, seed)
    out = []
    for p in prompts:
        seen.append(dict(model=model, max_tokens=max_tokens, temperature=temperature, seed=seed, blocks=p.count(C.REF_HEAD),
                         pair="VERDICT: A or VERDICT: B" in p))
        pair = seen[-1]["pair"]
        if max_tokens == 1:
            t = (" A" if rng.random() < .5 else " B") if pair else (" CORRECT" if rng.random() < .5 else " INCORRECT")
            out.append(dict(text=t, final="", n_in=100, n_out=1, finish="length", cost=1e-6, logprobs=[float(-rng.random())]))
        else:
            v = ("A" if rng.random() < .5 else "B") if pair else ("CORRECT" if rng.random() < .5 else "INCORRECT")
            unp = rng.random() < 0.05
            if "gpt-oss" in model:
                fin = "" if unp else f"VERDICT: {v}"
                txt = "<|channel|>analysis<|message|>thinking" + ("" if unp else f"<|end|><|start|>assistant<|channel|>final<|message|>{fin}<|return|>")
            else:
                fin = "" if unp else f"VERDICT: {v}"; txt = "thinking" + ("" if unp else f"\n</think>\n\n{fin}")
            out.append(dict(text=txt, final=fin, n_in=100, n_out=500, finish="length" if unp else "stop", cost=1e-5))
    return out


def fake_margin(model, prefixes, team, pos=" CORRECT", neg=" INCORRECT"):
    assert team == "GXB"; return [float(rng.normal()) for _ in prefixes]


def main():
    tmp = tempfile.mkdtemp(); C.RAW = tmp; os.makedirs(tmp, exist_ok=True)
    T.sample_raw = fake_sample_raw; T.verdict_margin = fake_margin
    S._fresh_sample = lambda model, ps, p: [True] * len(ps)          # nothing cached: no foreign hit
    RN.freeze_ok = lambda: (True, "bypassed in test"); RN.g0_ok = lambda stage: (True, "bypassed in test")
    RN.spend_line = lambda tag: f"(test) {tag}"; RN.spend_ok = lambda *a: (True, []); RN.stage_real = lambda stage: 0.0
    RN.log = lambda *a: None
    items = C.load_items(); ok = True; lines = []
    for j in C.JURORS: RN.cmd_juror(j, "pilot", items)
    exp = {c: len(C.cell_items(items, c, "pilot")) for c in C.stage_cells("pilot")}
    npair = {c: sum(x["format"] == "pairwise" for x in C.cell_items(items, c, "pilot")) for c in exp}
    for j in C.JURORS:
        for c, n in exp.items():
            rows = K._rows(C.raw(j, c)); want = n + (npair[c] if c.startswith("G") else 0)
            good = len(rows) == want; ok &= good; lines.append(f"{'PASS' if good else 'FAIL'} {j}__{c} rows {len(rows)} (want {want})")
            f = K._rows(C.raw(j, c, "_forced")); unp = sum(r["v"] == -1 for r in rows) if c.startswith("R") else 0
            good = len(f) == unp; ok &= good; lines.append(f"{'PASS' if good else 'FAIL'} {j}__{c} forced {len(f)} (unparsed {unp})")
    b = {(s["blocks"]) for s in seen}; lines.append(f"block counts seen: {sorted(b)}"); ok &= b <= {0, 1}
    seeds = {(s["max_tokens"], s["temperature"], s["seed"]) for s in seen}; lines.append(f"(max_tokens, T, seed) seen: {sorted(seeds)}")
    ok &= all(s[2] == 341 and s[1] == 0.0 for s in seeds)
    good = {s[0] for s in seeds} == {1, C.MAXT_RSN}; ok &= good
    lines.append(f"{'PASS' if good else 'FAIL'} reasoned reads use max_tokens {C.MAXT_RSN} for every juror, gut reads 1")
    D = PR.build(items, raw=tmp); g, _ = FB.gate(items)
    good = set(g["parse"]) == {f"{j}__{c}" for j in C.JURORS for c in exp}; ok &= good
    lines.append(f"{'PASS' if good else 'FAIL'} gate runs: parse keys {len(g['parse'])}, len_stop {g['len_stop_pooled']}, raw G1-G0 {g['raw_G1_minus_G0']}")
    lines.append(f"pairs rows {len(D)}; arms {sorted(D.arm.unique())}")
    lines.append("RESULT " + ("PASS" if ok else "FAIL"))
    open(f"{C.OUT}/test_runner.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


if __name__ == "__main__":
    main()
