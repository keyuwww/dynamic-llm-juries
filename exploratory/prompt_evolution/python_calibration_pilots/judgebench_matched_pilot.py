"""Problem-disjoint Python pilot on the public JudgeBench LiveCodeBench pairs."""
import argparse
import ast
import asyncio
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'judge_initialization_evolution'),
                str(HERE.parent / 'judge_evolution_published')]
from engine import Engine
from single_answer_search import parse_verdict

OUT = HERE / 'results/judgebench_matched_v1'
REV = '57dd5e0b9817d07f05ec8f45a91b2ce1e310e308'
SEED = 11641
MODES = {
    'calibrate': 'Infer a general rubric for single-answer Python correctness from labeled examples. During refinement revise missing or misleading criteria using disagreements.',
    'targeted': 'Diagnose one recurring reasoning mistake the judge made. Add one conditional check addressing it. During refinement use disagreements to sharpen that same check. Do not generalize a single bug to unrelated code.'
}
BASE = json.loads((HERE / 'results/rewardbench_transfer/design.json').read_text())['rubrics']['published']

def save(name, value):
    (OUT / (name + '.json')).write_text(json.dumps(value, indent=2))

def shingles(text):
    words = re.findall(r'\w+|[^\w\s]', text.lower())
    return set(zip(*(words[i:] for i in range(5))))

def split():
    folder = Path.home() / '.cache/huggingface/hub/datasets--ScalerLab--JudgeBench/snapshots' / REV / 'data'
    seen = []
    rows = []
    for f in sorted(folder.glob('*.jsonl')):
        for line in f.open():
            row = json.loads(line)
            if row['source'] != 'livecodebench':
                continue
            for side in 'AB':
                ast.parse(row['response_' + side])
            signatures = [shingles(row[k]) for k in ('question','response_A','response_B')]
            if any(len(a & b) / max(1, len(a | b)) >= 0.72 for prior in seen for a in signatures for b in prior):
                continue
            seen.append(signatures)
            assert row['label'] in ('A>B','B>A')
            rows.append(row)
    random.Random(SEED).shuffle(rows)
    assert len(rows) >= 34
    # Replace internally contradictory pairs after shuffling to preserve unaffected splits.
    reserve = iter(rows[34:])
    for i in range(34):
        while ast.dump(ast.parse(rows[i]['response_A'])) == ast.dump(ast.parse(rows[i]['response_B'])):
            rows[i] = next(reserve)
    partitions = {}
    for key, subset in [('discovery',rows[:6]),('refinement',rows[6:12]),('selection',rows[12:18]),('test',rows[18:34])]:
        partitions[key] = [dict(problem=r['pair_id'],question=r['question'],code=r['response_'+s],gold=int(r['label'][0]==s),side=s) for r in subset for s in 'AB']
    return partitions

async def grade(engine, rubric, examples, phase):
    async def one(x):
        msgs = [dict(role='system',content=rubric),dict(role='user',content=x['question']+'\n\n[Assistant response]\n'+x['code'])]
        rec = await engine.call('9b',msgs,dict(phase=phase,problem=x['problem'],side=x['side']),max_tokens=4096)
        raw = rec['response']['outputs'][0]['text']
        parsed = parse_verdict(raw)
        return dict(**x,**parsed,correct=parsed['valid'] and parsed['pred']==x['gold'],judgment=raw,request=rec['hash'])
    return await asyncio.gather(*(one(x) for x in examples))

async def propose(engine, mode, stage, evidence, previous):
    instruction = (MODES[mode] + ' Return only concise additional judging criteria (at most 120 words). '
                   'The original judging instructions are fixed. Omit problem names, sample answers and output-format instructions.')
    packet = dict(stage=stage,published=BASE,previous_addition=previous,
                  evidence=[{k:r[k] for k in ('question','code','gold','pred','judgment')} for r in evidence])
    rec = await engine.call('optimizer',[dict(role='system',content=instruction),dict(role='user',content=json.dumps(packet))],
                            dict(phase=stage,strategy=mode),seed=SEED+int(stage=='refine'),max_tokens=4096)
    output = rec['response']['outputs'][0]
    if not output['clean'] or not output['text'].strip():
        raise ValueError('Incomplete optimizer response')
    return output['text'].strip()

def stats(rows):
    return dict(correct=sum(r['correct'] for r in rows),n=len(rows),invalid=sum(not r['valid'] for r in rows))

def literal_inner_loop(code):
    """Narrow, label-blind proxy for the learned check: literal bounds on nested for-loops."""
    for outer in ast.walk(ast.parse(code)):
        if not isinstance(outer, (ast.For, ast.While)):
            continue
        for block in outer.body:
            for inner in ast.walk(block):
                if not isinstance(inner, ast.For):
                    continue
                seq = inner.iter
                if isinstance(seq, (ast.Tuple, ast.List, ast.Set, ast.Constant)):
                    return True
                if (isinstance(seq, ast.Call) and isinstance(seq.func, ast.Name)
                    and seq.func.id == 'range' and seq.args
                    and all(isinstance(arg, ast.Constant) for arg in seq.args)):
                    return True
    return False

def compare(before, after):
    pairs = list(zip(before, after, strict=True))
    assert all((a['problem'], a['side']) == (b['problem'], b['side']) for a,b in pairs)
    return dict(fixed=sum(not a['correct'] and b['correct'] for a,b in pairs),
                lost=sum(a['correct'] and not b['correct'] for a,b in pairs), n=len(pairs))

async def run(parts):
    engine = Engine(OUT,budget=2)
    engine.sem = asyncio.Semaphore(12)
    await engine.init()
    discovery = await grade(engine,BASE,parts['discovery'],'baseline_discovery')
    save('discovery',discovery)
    candidates = {'published':BASE}
    for mode in MODES:
        draft = await propose(engine,mode,'draft',discovery,'')
        candidates[mode+'_draft'] = BASE+'\n\n'+draft
        feedback = await grade(engine,candidates[mode+'_draft'],parts['refinement'],mode+'_feedback')
        save(mode+'_feedback',feedback)
        refined = await propose(engine,mode,'refine',[r for r in feedback if not r['correct']] or feedback,draft)
        candidates[mode+'_refined'] = BASE+'\n\n'+refined
    save('candidates',candidates)
    dev = {k:await grade(engine,v,parts['selection'],'dev_'+k) for k,v in candidates.items()}
    save('dev',dev)
    # An unmodified rubric wins a tie; otherwise prefer the draft on ties.
    winners = {mode:max(['published',mode+'_draft',mode+'_refined'],key=lambda k:stats(dev[k])['correct']) for mode in MODES}
    save('frozen',winners)
    held = {k:await grade(engine,candidates[k],parts['test'],'test_'+k) for k in dict.fromkeys(['published',*winners.values()])}
    save('heldout',held)
    summary = dict(winners=winners,dev={k:stats(v) for k,v in dev.items()},test={k:stats(v) for k,v in held.items()},calls=engine.calls,cost=engine.spent)
    summary['paired'] = {key:compare(held['published'], rows) for key, rows in held.items()}
    summary['targeted_vs_general'] = compare(held[winners['calibrate']], held[winners['targeted']])
    mask = [literal_inner_loop(x['code']) for x in parts['test']]
    summary['explicitly_bounded_inner_loop'] = {key:stats([r for r,flag in zip(rows,mask) if flag]) for key,rows in held.items()}
    save('summary',summary)
    print(summary,flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run',action='store_true')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    parts = split()
    save('split',parts)
    print({k:len(v)//2 for k,v in parts.items()},flush=True)
    if args.run:
        asyncio.run(run(parts))
