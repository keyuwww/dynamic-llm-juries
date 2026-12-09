"""Small AutoCalibrate transfer and verified-error Python search; Tinker exact-request cache."""
import argparse
import asyncio
from collections import defaultdict
import fcntl
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'experiments/judge_initialization_evolution'))
import run as old
from engine import Engine

M = old.read(old.OUT / 'manifest.json')
RNG_SEED = 15112026
DRAFT = """Infer concise reusable criteria for judging single-answer correctness from the scored examples.
Use only general principles. Omit names, specific values, labels of individual examples and reference answers.
Return only the rubric text for an evaluator. No preamble."""
REFINE = """Refine the supplied judging criteria using the cases where its grades disagreed with verified labels.
Modify, paraphrase, add missing details, or otherwise calibrate the criteria. Preserve useful checks.
Omit example-specific facts, names and values. Return only the revised rubric text."""
PUBLISHED = M['rubrics']['D_published']


def score(rows):
    return sum(sum(bool(r['correct']) for r in rows if r['gold'] == g) /
               sum(r['gold'] == g for r in rows) for g in (0, 1)) / 2


def pick(items, per_label, rng):
    used = set()
    result = []
    for category in sorted({x['category'] for x in items}):
        for label in (0, 1):
            pool = [x for x in items if x['category'] == category and x['gold'] == label]
            rng.shuffle(pool)
            count = 0
            for x in pool:
                if x['component'] in used:
                    continue
                used.add(x['component'])
                result.append(x)
                count += 1
                if count == per_label:
                    break
            assert count == per_label
    return result


def datasets(bench):
    rng = random.Random(RNG_SEED)
    pool = [x for x in M['items'] if x['bench'] == bench]
    # Source-group disjoint examples for drafting, selection, and final comparison.
    n = 4 if bench == 'bff' else 2
    draft = pick(pool, n, rng)
    selection = pick([x for x in pool if x['component'] not in {z['component'] for z in draft}], 2*n, rng)
    test = pick([x for x in M['test_items'] if x['bench'] == bench], 6 if bench == 'bff' else 2*n, rng)
    assert not {x['component'] for x in draft+selection} & {x['component'] for x in test}
    return draft, selection, test


async def evaluate(engine, rubric, items, tag, original=False):
    c = dict(turn1_rubric=rubric, turn2_rubric=rubric, original_reference=original)
    return await asyncio.gather(*(old.judge(engine, M, c, x, dict(phase=tag, item=x['key']), '9b') for x in items))


async def propose(engine, system, evidence, seed, phase):
    messages = [dict(role='system', content=system), dict(role='user', content=json.dumps(evidence, ensure_ascii=False))]
    rec = await engine.call('optimizer', messages, dict(phase=phase), seed=seed, max_tokens=4096)
    out = rec['response']['outputs'][0]
    if not out['text'].strip() or not out['clean']:
        raise ValueError('Incomplete optimizer response; see cached raw output')
    return out['text'].strip()


def examples(items):
    return [dict(conversation=x['conv'], target_turn=x['turn'], correct=bool(x['gold'])) for x in items]


async def calibrate(engine, bench, out):
    draft, dev, test = datasets(bench)
    rng = random.Random(RNG_SEED)
    old.dump(out/'split.json', dict(draft=draft, selection=dev, heldout=test))
    candidates = []
    async def add(rubric, stage):
        rows = await evaluate(engine, rubric, dev, stage)
        candidates.append(dict(rubric=rubric, stage=stage, score=score(rows), rows=rows))
        old.dump(out/'candidates.json', candidates)
    for k in (4, 8):
        for trial in range(2):
            # Use one example per class/category before drawing the next block.
            buckets = defaultdict(list)
            for x in draft:
                buckets[x['category'],x['gold']].append(x)
            for bucket in buckets.values():
                rng.shuffle(bucket)
            sample = [v[i] for i in range(len(next(iter(buckets.values())))) for v in buckets.values()][:k]
            await add(await propose(engine, DRAFT, examples(sample), 100*k+trial, 'draft'), 'draft')
    parent = max(candidates, key=lambda c:c['score'])
    wrong = [(x,r) for x,r in zip(dev,parent['rows']) if not r['correct']]
    for k in (1, 4):
        if not wrong:
            break
        sample = rng.sample(wrong, min(k,len(wrong)))
        evidence = [dict(**examples([x])[0], judgment=r['judgment_text']) for x,r in sample]
        await add(await propose(engine, REFINE, dict(criteria=parent['rubric'], disagreements=evidence), 5000+k,'refine'), 'refine')
    winner = max(candidates, key=lambda c:c['score'])
    old.dump(out/'frozen.json',dict(rubric=winner['rubric'], score=winner['score'],stage=winner['stage']))
    results = {}
    for name, rubric in [('empty',''),('published',None),('calibrated',winner['rubric'])]:
        rows = await evaluate(engine,rubric,test,'heldout_'+name,original=name=='published')
        results[name] = dict(score=score(rows), rows=rows)
        old.dump(out/'heldout.json',results)
    return {k:v['score'] for k,v in results.items()}


async def main(mode):
    out = HERE/'results'/mode
    out.mkdir(parents=True,exist_ok=True)
    lock = (out/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    engine = Engine(out, budget=4 if mode=='python_clean' else 5)
    if mode=='python_clean':
        import sqlite3
        prior=HERE/'results/python/cache.sqlite'
        engine.sources.append((sqlite3.connect(f'file:{prior}?mode=ro',uri=True),True,str(prior)))
    engine.sem = asyncio.Semaphore(12)
    await engine.init()
    if mode == 'auto':
        results = {}
        for bench in ('bff','rewardbench_reasoning'):
            results[bench] = await calibrate(engine,bench,out/bench)
    else:
        from python_search import search
        results = await search(engine,out)
    old.dump(out/'summary.json',dict(results=results,cost=engine.spent))
    print(json.dumps(results),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['auto','python_clean'])
    asyncio.run(main(parser.parse_args().mode))
