"""BRIEF43 Track J: Jev reads on the fresh Track R items (C1 840 + C3 540 = 1,380, cal and test). Needs TYPESAFE_API_KEY. Not run yet.

From interp_oct17/ (the team repo's uv env has typesafe-sdk; ../.venv has it too):
  python overturn/freshroute/J/code/run_jev_fresh.py --mock --limit 40          # offline pipeline check, no key, writes predictions_mock.jsonl
  python overturn/freshroute/J/code/run_jev_fresh.py --limit 40                 # pilot, about $0.002
  python overturn/freshroute/J/code/run_jev_fresh.py                            # full run, about $0.05 at $0.042 per 1M input tokens

Same question shape as Keyu's BFF runs (experiments/jev_bff/run_jev_bff.py): absolute items get one yes/no Noul ("is the final response
correct?"), pairwise items one Choice (A or B). No reference, matching our saved gut and reasoned reads. p = P(correct) or P(A better).
Pinned to jev-1.13.0. Cached per (set, id), so reruns resume and never pay twice.
"""
import argparse, ast, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]   # interp_oct17
SETS = {"C1": ROOT / "overturn/gutpaper/promote/C1/data/items.jsonl", "C3": ROOT / "overturn/gutpaper/promote/C3/data/items.jsonl"}
COMMON = ROOT / "overturn/pivot/team/repo/experiments/common"
OUT = ROOT / "overturn/freshroute/J/fresh"
PRICE = 0.042 / 1e6

INSTR = ("Evaluate the assistant's FINAL response to the user's request. Answer yes only if it is correct and does what was asked: "
         "facts, calculations, code, reasoning and conclusions must be right, and it must follow the instructions. Minor wording or "
         "formatting issues do not matter.")
CRIT = {"true": "The final response is correct and does what was asked.",
        "false": "The final response contains a substantive error or fails to do what was asked."}
INSTR_PAIR = ("Two candidate responses, A and B, answer the same user request. Choose the response that is better: more correct, "
              "more helpful and more faithful to the instructions. Ignore length and style unless they affect quality.")
CRIT_PAIR = {"A": "Response A is the better response.", "B": "Response B is the better response."}


def load(sets):
    items = []
    for s in sets:
        for l in open(SETS[s]):
            x = json.loads(l); conv = x.get("conv")
            if isinstance(conv, str):
                conv = ast.literal_eval(conv)
            items.append(dict(set=s, id=x["id"], format=x["format"], split=x.get("split"), gold=int(x["label"]), question=x["question"],
                              response=x.get("response"), response_a=x.get("response_a"), response_b=x.get("response_b"), conv=conv))
    return items


class Jev:
    def __init__(self, model):
        sys.path.insert(0, str(COMMON))
        from backends import Backend, get_noul, get_choice_probs
        self.b, self.get_noul, self.get_choice = Backend("jev", model), get_noul, get_choice_probs

    def __call__(self, it):
        t0 = time.time()
        if it["format"] == "absolute":
            conv = it["conv"] or [{"role": "user", "content": it["question"]}, {"role": "assistant", "content": it["response"]}]
            res, meta = self.b.ask({"conversation": conv}, {"is_correct": self.b.Noul(instructions=INSTR, criteria=CRIT)})
            p = self.get_noul(res, "is_correct")
        else:
            st = {"user_request": it["question"], "response_A": it["response_a"], "response_B": it["response_b"]}
            res, meta = self.b.ask(st, {"better": self.b.Choice(instructions=INSTR_PAIR, criteria=CRIT_PAIR)})
            p = self.get_choice(res, "better").get("A")
        return dict(p=p, latency=time.time() - t0, in_tok=meta["in_tok"], jev_model=meta["backend_model"])


class Mock:
    def __init__(self, seed=0): self.rng = random.Random(seed)

    def __call__(self, it):
        p = min(max(0.35 * it["gold"] + 0.65 * self.rng.random() + self.rng.gauss(0, 0.1), 0.0), 1.0)
        n = len(json.dumps(it["conv"] or [it["question"], it["response_a"], it["response_b"]])) // 4
        return dict(p=p, latency=self.rng.uniform(0.07, 0.4), in_tok=n, jev_model="mock")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", default="C1,C3"); ap.add_argument("--limit", type=int); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--model", default="jev-1.13.0"); ap.add_argument("--mock", action="store_true"); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    items = load(a.sets.split(","))
    if a.limit:
        random.Random(a.seed).shuffle(items); items = items[: a.limit]
    judge = Mock(a.seed) if a.mock else Jev(a.model)
    cache = OUT / ("predictions_mock.jsonl" if a.mock else "predictions.jsonl")
    done = {}
    if cache.exists():
        for l in cache.read_text().splitlines():
            r = json.loads(l); done[(r["set"], r["id"])] = r
    todo = [it for it in items if (it["set"], it["id"]) not in done]
    print(f"{len(items)} items, {len(done)} cached, {len(todo)} to run, model {'mock' if a.mock else a.model}", file=sys.stderr)
    err = 0
    with open(cache, "a") as fh, ThreadPoolExecutor(a.workers) as ex:
        fut = {ex.submit(judge, it): it for it in todo}
        for i, f in enumerate(as_completed(fut), 1):
            it = fut[f]
            try:
                r = dict(set=it["set"], id=it["id"], format=it["format"], split=it["split"], gold=it["gold"], **f.result())
                done[(it["set"], it["id"])] = r; fh.write(json.dumps(r) + "\n"); fh.flush()
            except Exception as e:  # retried on the next run
                err += 1; print(f"[error] {it['set']} {it['id']}: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
    rows = [done[(it["set"], it["id"])] for it in items if (it["set"], it["id"]) in done]
    tok = sum(r["in_tok"] or 0 for r in rows); lat = sorted(r["latency"] for r in rows)
    acc = sum((r["p"] >= 0.5) == bool(r["gold"]) for r in rows if r["p"] is not None) / max(len(rows), 1)
    print(json.dumps(dict(n=len(rows), errors=err, in_tok=tok, est_usd=round(tok * PRICE, 4), acc_at_05=round(acc, 4),
                          lat_p50=round(lat[len(lat) // 2], 3) if lat else None), indent=1))


if __name__ == "__main__":
    main()
