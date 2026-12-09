"""Resumable, budgeted single-answer pilot. prepare/check are offline; run is paid.

Three controlled parent-selection adaptations, not official paper reproductions.
"""
import argparse
import asyncio
import base64
from collections import Counter, defaultdict
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import random
import re
import sys
import time

from leakage_guard import assert_disjoint, components, normalize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_OUT = HERE / 'results/single_answer_v1'
BENCHES = ('bff', 'mtb')
METHODS = ('greedy', 'beam', 'pareto')
SEEDS = (11, 22, 33)
RATES = {'qwen3.5-9b': (.30, .807), 'gpt-oss-120b': (.33, .84)}
MODEL_IDS = {'qwen3.5-9b': 'Qwen/Qwen3.5-9B',
             'gpt-oss-120b': 'openai/gpt-oss-120b:peft:131072'}
PHASES = ('search', 'validation', 'test')


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    tmp.replace(path)


def append(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())


def readlines(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def paper_prompts():
    source = (HERE / 'sources/bff.html').read_text()
    result = {}
    for turn, section in [(1, 3), (2, 4)]:
        fragment = source.split(f'<section id="A11.SS{section}"')[1].split('</section>')[0]
        encoded = re.findall(r'href="data:text/plain;base64,([^\"]+)', fragment)
        if len(encoded) != 1:
            raise ValueError('Unexpected original paper template structure')
        template = base64.b64decode(encoded[0]).decode()
        if turn == 1:
            system = 'You are a helpful assistant.'
            instructions, body = template.split('\n\n[Question]', 1)
            body = '\n\n[Question]' + body
        else:
            # Preserve original spelling and punctuation in the system paragraph.
            paragraphs = [html.unescape(re.sub(r'<[^>]+>', '', p)).strip()
                          for p in re.findall(r'<p[^>]*>(.*?)</p>', fragment, re.S)]
            system = next(p for p in paragraphs if p.startswith('Please act as an impartial judge'))
            instructions, body = '', template
        if not all(t in (system + instructions) for t in ('[[Correct]]', '[[Incorrect]]')):
            raise ValueError('Original prompt extraction lost the verdict instructions')
        result[str(turn)] = dict(system=system, instructions=instructions, template=body)
    return result


def source_items():
    """Read pinned Arrow snapshots directly, avoiding any network/download mutation."""
    import pyarrow.ipc as ipc
    sys.path.insert(0, str(ROOT / 'experiments/jev_bff'))
    from run_jev_bff import build_items
    tables, provenance = {}, {}
    for name in ('verdicts', 'bff_bench', 'cmt_bench'):
        paths = sorted((Path.home() / '.cache/huggingface/datasets' / ('kensho___' + name)).rglob('*train.arrow'))
        if len(paths) != 1:
            raise ValueError(f'Expected exactly one pinned local snapshot for {name}')
        path = paths[0]
        tables[name] = ipc.open_stream(str(path)).read_all().to_pandas()
        provenance[name] = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    all_items = []
    excluded = Counter()
    for bench, table in [('bff', 'bff_bench'), ('mtb', 'cmt_bench')]:
        refs = tables[table]
        aliases = {str(r[k]): str(r['uid']) for _, r in refs.iterrows()
                   for k in ('uid', 'question_id') if r[k] is not None}
        raw, dropped = build_items(tables['verdicts'], refs, 'majority', bench)
        for x in raw:
            if x['n_annot'] != 3:
                raise ValueError('Expected exactly three expert votes')
            # Require >=2 agreeing binary votes, rather than one non-abstaining vote.
            rows = tables['verdicts']
            g = rows[(rows.qid.astype(str) == x['qid']) & (rows.cid.astype(str) == x['cid'])
                     & (rows.turn == x['turn']) & (rows.model.astype(str) == x['examinee'])]
            votes = Counter(g.label.astype(str).str.lower())
            label = 'correct' if x['human'] else 'incorrect'
            if votes[label] < 2:
                excluded[bench + '/insufficient_binary_consensus'] += 1
                continue
            if x['qid'] not in aliases:
                excluded[bench + '/unresolved_source_id'] += 1
                continue
            x.update(bench=bench, qid=aliases[x['qid']],
                     key=f'{bench}/{x["id"]}/{x["examinee"]}', gold=x['human'])
            all_items.append(x)
    if len({x['key'] for x in all_items}) != len(all_items):
        raise ValueError('Duplicate item IDs')
    provenance['excluded'] = dict(excluded)
    return all_items, provenance


def near_links(items):
    """Conservatively link high-overlap texts; exact links use leakage_guard.

    Token 3-gram Jaccard >=.80, or token-set Jaccard >=.92 with similar
    lengths. This is an additional surface-form screen, not a semantic proof.
    """
    texts = {}
    for i, x in enumerate(items):
        for m in x['conv']:
            if m['role'] in ('user', 'assistant'):
                texts.setdefault((m['role'], normalize(m['content'])), i)
        if x.get('ref'):
            texts.setdefault(('assistant', normalize(x['ref'])), i)
    records = []
    for (role, text), i in texts.items():
        tokens = text.split()
        grams = set(zip(tokens, tokens[1:], tokens[2:]))
        records.append((role, text, i, set(tokens), grams))
    index = defaultdict(list)
    links = []
    for j, (role, text, i, words, grams) in enumerate(records):
        candidates = set(k for w in words for k in index[(role, w)])
        for k in sorted(candidates):
            r, other, oi, ow, og = records[k]
            if i == oi or text == other or items[i]['qid'] == items[oi]['qid'] and items[i]['bench'] == items[oi]['bench']:
                continue
            length_ratio = min(len(text), len(other)) / max(len(text), len(other))
            if length_ratio < .75:
                continue
            word_j = len(words & ow) / max(1, len(words | ow))
            gram_j = len(grams & og) / max(1, len(grams | og))
            if gram_j >= .80 or word_j >= .92 and length_ratio >= .90:
                links.append(dict(left=i, right=oi, role=role, word_j=word_j,
                                  trigram_j=gram_j, left_hash=digest(text), right_hash=digest(other)))
        for w in words:
            index[(role, w)].append(j)
    return links


def grouped_split(items, seed=20261109):
    base_groups = components(items)
    parent = list(range(len(items)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for group in base_groups:
        for i in group[1:]:
            parent[root(i)] = root(group[0])
    links = near_links(items)
    for link in links:
        parent[root(link['left'])] = root(link['right'])
    groups = defaultdict(list)
    for i in range(len(items)):
        groups[root(i)].append(i)
    groups = list(groups.values())
    rng = random.Random(seed)
    rng.shuffle(groups)
    parts = {p: [] for p in (*PHASES, 'unused')}
    # Whole components, targets in response counts. Never sample rows within groups.
    counts = {b: Counter() for b in BENCHES}
    targets = {'search': 32, 'validation': 32, 'test': 64}
    assignments = []
    for group in groups:
        composition = Counter(items[i]['bench'] for i in group)
        eligible = [p for p in PHASES if any(counts[b][p] < targets[p] for b in composition)]
        phase = min(eligible, key=lambda p: sum((counts[b][p] + composition[b] - targets[p]) ** 2
                      - (counts[b][p] - targets[p]) ** 2 for b in composition)) if eligible else 'unused'
        cid = digest(sorted(items[i]['key'] for i in group))[:16]
        for i in group:
            items[i]['component'] = cid
            parts[phase].append(items[i])
            counts[items[i]['bench']][phase] += 1
        assignments.append(dict(component=cid, phase=phase, keys=[items[i]['key'] for i in group]))
    assert_disjoint(parts)
    for b in BENCHES:
        for p in PHASES:
            xs = [x for x in parts[p] if x['bench'] == b]
            if len(xs) < 20 or {x['gold'] for x in xs} != {0, 1}:
                raise ValueError(f'Inadequate split {b}/{p}: n={len(xs)}; revise grouping budget before running')
    return parts, assignments, links


def prepare(out):
    path = out / 'manifest.json'
    if path.exists():
        m = json.loads(path.read_text())
        assert_disjoint(m['parts'])
        return m
    items, provenance = source_items()
    parts, groups, links = grouped_split(items)
    m = dict(protocol='single-answer-v1', created=time.time(), methods=METHODS, seeds=SEEDS,
             attempts=24, beam_width=4, rounds=6, budget=30, split_seed=20261109,
             parts=parts, groups=groups, near_links=links, sources=provenance,
             original=paper_prompts(), label_rule='>=2 of 3 expert votes Correct/Incorrect; exclude other outcomes',
             metric='balanced_accuracy', rates=RATES, models=MODEL_IDS,
             code_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (HERE/'single_answer_search.py', HERE/'leakage_guard.py')},
             note='Exploratory; one data split, three search seeds; historical aggregate data exposure. '
                  'All duplicate/near-duplicate components are indivisible. No reference at inference.')
    m['integrity'] = digest(m)
    dump(path, m)
    audit = assert_disjoint(parts)
    audit.update(by_benchmark={b: {p: dict(n=len(xs := [x for x in parts[p] if x['bench'] == b]),
                     components=len({x['component'] for x in xs}),
                     positive=sum(x['gold'] for x in xs)) for p in parts} for b in BENCHES},
                 near_duplicate_links=len(links), original_prompts=m['original'])
    dump(out / 'split_audit.json', audit)
    return m


def candidate_hash(c):
    return digest({k: c[k] for k in ('turn1', 'turn2')})


def original(m):
    return dict(id='original', turn1=m['original']['1']['instructions'],
                turn2=m['original']['2']['system'], parent=None, attempt=0)


def messages(m, c, x):
    conv = x['conv']
    if x['turn'] == 1:
        body = m['original']['1']['template'].format(question=conv[0]['content'], answer=conv[1]['content'])
        return [dict(role='system', content=m['original']['1']['system']),
                dict(role='user', content=c['turn1'] + body)]
    if x['turn'] != 2 or len(conv) != 4:
        raise ValueError('Unexpected conversation structure')
    body = m['original']['2']['template'].format(question_1=conv[0]['content'], answer_1=conv[1]['content'],
                                               question_2=conv[2]['content'], answer_2=conv[3]['content'])
    return [dict(role='system', content=c['turn2']), dict(role='user', content=body)]


def parse_verdict(text):
    tokens = re.findall(r'\[\[(Correct|Incorrect)\]\]', text, re.I)
    valid = len(tokens) == 1
    return dict(valid=valid, pred=int(tokens[0].lower() == 'correct') if valid else None)


def score(rows):
    recalls = [sum(x['correct'] for x in rows if x['gold'] == g) / sum(x['gold'] == g for x in rows)
               for g in (0, 1)]
    return (sum(recalls) / 2, -sum(x['cost'] for x in rows) / len(rows))


def choose_parents(method, cs, val, rng, attempt):
    ranked = sorted(cs, key=lambda c: score(val[c['id']]), reverse=True)
    if method == 'greedy':
        return [ranked[0]]
    if method == 'beam':
        return ranked[:4]
    # Unique prompt representatives avoid duplicate-generated sampling weight.
    vectors = {c['id']: [int(r['correct']) for r in val[c['id']]] for c in cs}
    front = [c for c in cs if not any(
        all(a >= b for a, b in zip(vectors[d['id']], vectors[c['id']])) and
        any(a > b for a, b in zip(vectors[d['id']], vectors[c['id']])) for d in cs)]
    weights = [sum(vectors[c['id']][j] / sum(vectors[d['id']][j] for d in front)
                   for j in range(len(val[c['id']])) if vectors[c['id']][j]) for c in front]
    return rng.choices(front, weights=weights if sum(weights) else None, k=1)


def decode_mutation(text):
    clean = text.strip()
    if clean.startswith('```'):
        clean = re.sub(r'^```(?:json)?\s*|\s*```$', '', clean)
    obj = json.loads(clean)
    for key in ('turn1', 'turn2', 'change_rationale'):
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError('Missing string field ' + key)
    for key in ('turn1', 'turn2'):
        if len(obj[key]) > 6000 or not all(t in obj[key] for t in ('[[Correct]]', '[[Incorrect]]')):
            raise ValueError('Instruction length or verdict contract invalid')
        if re.search(r'\{(?:question|answer|ref)', obj[key]):
            raise ValueError('Unresolved prompt placeholder')
    return {k: obj[k] for k in ('turn1', 'turn2', 'change_rationale')}


class Engine:
    def __init__(self, out, budget=30):
        self.out, self.budget = out, budget
        self.saved = {r['hash']: r for r in readlines(out / 'calls.jsonl')}
        self.spent = sum(r['cost'] for r in self.saved.values())
        self.reserved = 0
        self.pending = {}
        self.sem = asyncio.Semaphore(32)
        self.lock = asyncio.Lock()
        self.clients = {}

    async def init(self):
        spec = importlib.util.spec_from_file_location('router_transport', ROOT / 'experiments/llm_mediated_router/run.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.load_env()
        if not os.environ.get('TINKER_API_KEY'):
            raise RuntimeError('TINKER_API_KEY not configured')
        import tinker
        service = tinker.ServiceClient()
        for key in MODEL_IDS:
            self.clients[key] = await asyncio.to_thread(module.RecordingChat, dict(model=MODEL_IDS[key]), service,
                                                       'on' if key == 'gpt-oss-120b' else 'off')
        dump(self.out / 'renderers.json', {k: c.renderer_name for k, c in self.clients.items()})

    async def call(self, model, msgs, meta, mutation_seed=None):
        config = dict(model=MODEL_IDS[model], renderer=self.clients[model].renderer_name,
                      messages=msgs, max_tokens=8192, temperature=.7 if mutation_seed is not None else 0,
                      seed=mutation_seed if mutation_seed is not None else 0)
        key = digest(config)
        if key in self.saved:
            return self.saved[key]
        if key not in self.pending:
            self.pending[key] = asyncio.create_task(self._call(key, model, config, meta))
        return await self.pending[key]

    async def _call(self, key, model, config, meta):
        async with self.sem:
            chat = self.clients[model]
            prompt = chat.renderer.build_generation_prompt(config['messages'])
            ni = prompt.length() if callable(prompt.length) else prompt.length
            if ni + config['max_tokens'] > (131072 if model == 'gpt-oss-120b' else 65536):
                raise RuntimeError('Context cap before dispatch')
            pin, pout = RATES[model]
            worst = (ni * pin + config['max_tokens'] * pout) / 1e6
            async with self.lock:
                if self.spent + self.reserved + worst > self.budget:
                    raise RuntimeError('Hard spending cap: dispatch refused')
                self.reserved += worst
                append(self.out / 'requests.jsonl', dict(hash=key, config=config, meta=meta, exact_input_tokens=ni))
            try:
                result = await chat.chat(config['messages'], max_tokens=config['max_tokens'],
                                         temperature=config['temperature'], seed=config['seed'])
                rec = dict(hash=key, model=model, response=result, meta=meta, timestamp=time.time(),
                           cost=(result['n_in'] * pin + result['n_out'] * pout) / 1e6)
                async with self.lock:
                    append(self.out / 'calls.jsonl', rec)
                    self.saved[key] = rec
                    self.spent += rec['cost']
                    if len(self.saved) % 100 == 0 or len(self.saved) == 1:
                        print(f'CALLS {len(self.saved)} cost=${self.spent:.4f}', flush=True)
                        dump(self.out / 'progress.json', dict(running=True, calls=len(self.saved),
                              cost=self.spent, reserved=self.reserved, updated=time.time()))
                return rec
            except Exception as e:
                detail = str(e).replace(os.environ.get('TINKER_API_KEY', '__absent__'), '[REDACTED]')[:800]
                append(self.out / 'failures.jsonl', dict(hash=key, error=type(e).__name__, detail=detail, meta=meta))
                raise
            finally:
                async with self.lock:
                    self.reserved -= worst


async def evaluate(engine, m, c, items, phase, run_id, model='qwen3.5-9b'):
    async def one(x):
        call = await engine.call(model, messages(m, c, x), dict(run=run_id, phase=phase, item=x['key'], candidate=c['id']))
        parsed = parse_verdict(call['response']['outputs'][0]['text'])
        return dict(item=x['key'], component=x['component'], gold=x['gold'], **parsed,
                    correct=parsed['valid'] and parsed['pred'] == x['gold'], hash=call['hash'], cost=call['cost'])
    rows = await asyncio.gather(*(one(x) for x in items))
    dump(engine.out / 'evaluations' / f'{run_id}_{c["id"]}_{phase}_{model}.json', rows)
    return rows


MUTATE = '''Improve a small model's single-answer correctness judging instructions.
Use only the provided SEARCH feedback. Keep substantive correctness as the objective,
not style or preference. Modify the judging criteria and reasoning instructions.
This is a SINGLE model call: no tools, retrieval, external verifier, additional calls,
or model-weight changes. Do not embed example questions, answers, reference solutions,
item IDs, or candidate model names in the instructions. Learn general procedures.
Turn 1 instructions precede a supplied question and answer in the USER message.
Turn 2 instructions are the SYSTEM message and judge ONLY the FINAL answer, using
the supplied full two-turn history. Preserve exactly one final [[Correct]] or
[[Incorrect]] marker after analysis. Each instruction field <=6000 characters.
Return JSON only: {"turn1":"instructions", "turn2":"instructions",
"change_rationale":"brief explanation of the general change"}.'''


def feedback_packet(parent, rows, items, engine, rng):
    lookup = {x['key']: x for x in items}
    wrong, right = [r for r in rows if not r['correct']], [r for r in rows if r['correct']]
    rng.shuffle(wrong)
    rng.shuffle(right)
    chosen, groups = [], set()
    # Up to 3 errors + 1 correct control from distinct source components.
    # Reserve a correct control first, so three error groups cannot crowd it out.
    for pool, cap in [(right, 1), (wrong, 3)]:
        count = 0
        for r in pool:
            if r['component'] in groups:
                continue
            groups.add(r['component'])
            x = lookup[r['item']]
            chosen.append(dict(conversation=x['conv'], target_turn=x['turn'],
                               human_label='Correct' if r['gold'] else 'Incorrect',
                               judge_output=engine.saved[r['hash']]['response']['outputs'][0]['text']))
            count += 1
            if count == cap:
                break
    return dict(parent={k: parent[k] for k in ('turn1', 'turn2')}, search_examples=chosen)


async def search_run(engine, m, bench, method, seed):
    run_id = f'{bench}_{method}_{seed}'
    path = engine.out / 'searches' / (run_id + '.json')
    rng = random.Random(seed)
    items = {p: [x for x in m['parts'][p] if x['bench'] == bench] for p in PHASES}
    state = json.loads(path.read_text()) if path.exists() else dict(candidates=[original(m)], attempts=[], frozen=None)
    if state['frozen']:
        return
    # Replay deterministic parent/example RNG draws from the beginning on resume.
    cs, val, training = [state['candidates'][0]], {}, {}
    initial = cs[0]
    training['original'] = await evaluate(engine, m, initial, items['search'], 'search', run_id)
    val['original'] = await evaluate(engine, m, initial, items['validation'], 'validation', run_id)
    beam_parents = [initial]
    for attempt in range(1, 25):
        if method == 'beam':
            if (attempt - 1) % 4 == 0:
                beam_parents = choose_parents(method, cs, val, rng, attempt)
            parent = beam_parents[(attempt - 1) % len(beam_parents)]
        else:
            parent = choose_parents(method, cs, val, rng, attempt)[0]
        packet = feedback_packet(parent, training[parent['id']], items['search'], engine, rng)
        mutation_seed = seed * 1000 + attempt
        result = await engine.call('gpt-oss-120b', [dict(role='system', content=MUTATE),
                  dict(role='user', content=json.dumps(packet, ensure_ascii=False))],
                  dict(run=run_id, phase='optimizer', attempt=attempt, parent=parent['id']), mutation_seed)
        entry = dict(attempt=attempt, parent=parent['id'], optimizer_hash=result['hash'])
        try:
            child = decode_mutation(result['response']['outputs'][0]['text'])
            child.update(id=f'a{attempt:02d}', parent=parent['id'], attempt=attempt)
            # Reject verbatim feedback reproduction; no held-out content is inspected here.
            for example in packet['search_examples']:
                for message in example['conversation']:
                    text = normalize(message['content'])
                    if len(text) >= 60 and any(text in normalize(child[k]) for k in ('turn1', 'turn2')):
                        raise ValueError('Candidate copies a search example')
            duplicate = next((c for c in cs if candidate_hash(c) == candidate_hash(child)), None)
            if duplicate:
                entry.update(status='duplicate', duplicate_of=duplicate['id'])
            else:
                training[child['id']] = await evaluate(engine, m, child, items['search'], 'search', run_id)
                val[child['id']] = await evaluate(engine, m, child, items['validation'], 'validation', run_id)
                cs.append(child)
                entry.update(status='evaluated', search=score(training[child['id']])[0],
                             validation=score(val[child['id']])[0])
        except (ValueError, KeyError, TypeError) as e:
            entry.update(status='invalid', error=str(e)[:400])
        # Persist all ancestry and decisions after every attempt. Cached API calls
        # make a crash between call and state save resumable without re-spending.
        state.update(candidates=cs, attempts=state['attempts'][:attempt-1] + [entry])
        dump(path, state)
        print(f'SEARCH {run_id} attempt={attempt}/24 {entry["status"]}', flush=True)
    winner = sorted(cs, key=lambda c: score(val[c['id']]), reverse=True)[0]
    state.update(frozen=winner, frozen_at=time.time(), validation_score=score(val[winner['id']])[0])
    dump(path, state)


def check_manifest(m):
    saved = dict(m)
    checksum = saved.pop('integrity')
    if digest(saved) != checksum:
        raise ValueError('Frozen manifest modified')
    for name, sha256 in m['code_sha256'].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != sha256:
            raise ValueError('Executor code changed after manifest freeze: ' + name)
    audit = assert_disjoint(m['parts'])
    for p in PHASES:
        for b in BENCHES:
            xs = [x for x in m['parts'][p] if x['bench'] == b]
            assert {x['gold'] for x in xs} == {0, 1}
            for x in xs:
                assert len(x['conv']) == 2 * x['turn']
                msgs = messages(m, original(m), x)
                assert x['conv'][-1]['content'] in msgs[-1]['content']
                assert all('ref' not in msg for msg in msgs)
    return audit


async def run(out, smoke=False):
    m = prepare(out)
    check_manifest(m)
    # Refuse ambiguous prior dispatches: timeout may have been billed. Do not
    # silently replay them or undercount money; operator must reconcile first.
    done = {r['hash'] for r in readlines(out / 'calls.jsonl')}
    unresolved = {r['hash'] for r in readlines(out / 'requests.jsonl')} - done
    if unresolved:
        raise RuntimeError(f'{len(unresolved)} prior dispatches lack responses; reconcile before resuming')
    engine = Engine(out, m['budget'])
    await engine.init()
    # Paid smoke is actual baseline work, cached for all subsequent searches.
    for b in BENCHES:
        xs = [x for x in m['parts']['search'] if x['bench'] == b]
        for turn in (1, 2):
            x = next(x for x in xs if x['turn'] == turn)
            rec = await engine.call('qwen3.5-9b', messages(m, original(m), x),
                                    dict(phase='smoke', bench=b, turn=turn))
            if not parse_verdict(rec['response']['outputs'][0]['text'])['valid']:
                raise RuntimeError('Smoke output violates published verdict contract')
    dump(out / 'smoke.json', dict(passed=True, calls=len(engine.saved), cost=engine.spent))
    if smoke:
        return
    # All searches freeze before ANY test scores are produced.
    await asyncio.gather(*(search_run(engine, m, b, method, seed)
                          for b in BENCHES for method in METHODS for seed in SEEDS))
    for b in BENCHES:
        test = [x for x in m['parts']['test'] if x['bench'] == b]
        for model in MODEL_IDS:
            await evaluate(engine, m, original(m), test, 'test', f'{b}_baseline', model)
        for method in METHODS:
            for seed in SEEDS:
                run_id = f'{b}_{method}_{seed}'
                state = json.loads((out / 'searches' / (run_id + '.json')).read_text())
                await evaluate(engine, m, state['frozen'], test, 'test', run_id)
    dump(out / 'run_status.json', dict(complete=True, calls=len(engine.saved), cost=engine.spent,
                                     finished=time.time(), searches=18))
    print(f'COMPLETE {len(engine.saved)} calls ${engine.spent:.4f}', flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=['prepare', 'check', 'smoke', 'run'])
    p.add_argument('--out', type=Path, default=DEFAULT_OUT)
    a = p.parse_args()
    if a.command in ('prepare', 'check'):
        m = prepare(a.out)
        print(json.dumps(check_manifest(m), indent=2))
    else:
        try:
            asyncio.run(run(a.out, smoke=a.command == 'smoke'))
        except Exception as e:
            dump(a.out / 'run_status.json', dict(complete=False, error=type(e).__name__,
                                               detail=str(e)[:400], stopped=time.time()))
            raise


if __name__ == '__main__':
    main()
