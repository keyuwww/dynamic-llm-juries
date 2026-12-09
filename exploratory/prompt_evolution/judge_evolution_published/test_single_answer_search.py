import asyncio
import copy
import json
from pathlib import Path
import random
import tempfile
import unittest

import single_answer_search as s


def candidate(name):
    return dict(id=name, turn1='Judge [[Correct]] or [[Incorrect]] ' + name,
                turn2='Judge final [[Correct]] or [[Incorrect]] ' + name)


def rows(bits, costs=1):
    return [dict(item=str(i), gold=i % 2, correct=bool(v), cost=costs,
                 component=str(i)) for i, v in enumerate(bits)]


class DesignTests(unittest.TestCase):
    def test_paper_prompt_extraction_and_full_histories(self):
        m = dict(original=s.paper_prompts())
        c = s.original(m)
        self.assertIn('second question', c['turn2'])
        self.assertIn('[[Correct]]', c['turn2'])
        self.assertNotEqual(c['turn2'], 'System Prompt:')
        x = dict(turn=2, conv=[dict(role=r, content=t) for r, t in
                 [('user', 'q1'), ('assistant', 'a1'), ('user', 'q2'), ('assistant', 'a2')]], ref='SECRET')
        msgs = s.messages(m, c, x)
        for t in ['q1', 'a1', 'q2', 'a2']:
            self.assertIn(t, msgs[-1]['content'])
        self.assertNotIn('SECRET', json.dumps(msgs))
        self.assertEqual(msgs[0]['content'], c['turn2'])

    def test_verdict_parser_no_substring_or_conflicting_markers(self):
        self.assertEqual(s.parse_verdict('analysis\n[[Incorrect]]')['pred'], 0)
        self.assertEqual(s.parse_verdict('[[Correct]]')['pred'], 1)
        for bad in ['Correct', '[[Correct]] [[Incorrect]]', '[[Correct]] [[Correct]]', '']:
            self.assertFalse(s.parse_verdict(bad)['valid'])

    def test_balanced_selection_and_stable_ties(self):
        # Same mean accuracy can have different balanced accuracy.
        a = [dict(gold=g, correct=v, cost=1) for g, v in [(0, 0), (1, 1), (1, 1), (1, 1)]]
        b = [dict(gold=g, correct=v, cost=1) for g, v in [(0, 1), (1, 1), (1, 1), (1, 0)]]
        cs = [candidate('original'), candidate('child')]
        val = {'original': a, 'child': b}
        self.assertEqual(s.choose_parents('greedy', cs, val, random.Random(1), 1)[0]['id'], 'child')
        val['original'] = b
        self.assertEqual(s.choose_parents('greedy', cs, val, random.Random(1), 1)[0]['id'], 'original')

    def test_beam_and_pareto_preserve_complementary_parents(self):
        cs = [candidate(k) for k in ['a', 'b', 'dominated', 'allwrong', 'extra']]
        val = dict(a=rows([1, 0, 1, 0]), b=rows([0, 1, 0, 1]),
                   dominated=rows([1, 0, 0, 0]), allwrong=rows([0, 0, 0, 0]), extra=rows([0, 0, 0, 0]))
        self.assertEqual(len(s.choose_parents('beam', cs, val, random.Random(0), 1)), 4)
        selected = {s.choose_parents('pareto', cs, val, random.Random(i), 1)[0]['id'] for i in range(30)}
        self.assertEqual(selected, {'a', 'b'})

    def test_mutation_schema_and_no_silent_fallback(self):
        c = candidate('x')
        c['change_rationale'] = 'Check the decisive calculation'
        self.assertEqual(s.decode_mutation(json.dumps(c))['turn1'], c['turn1'])
        for obj in [dict(turn1='foo', turn2='bar', change_rationale='x'), {},
                    dict(c, turn1=c['turn1'] + '{question}')]:
            with self.assertRaises(ValueError):
                s.decode_mutation(json.dumps(obj))

    def test_feedback_only_search_and_distinct_components(self):
        items = [dict(key=str(i), conv=[dict(role='user', content=f'SEARCH{i}')], turn=1) for i in range(6)]
        rr = rows([0, 0, 0, 0, 1, 1])
        for i, r in enumerate(rr):
            r['hash'] = str(i)
        engine = type('E', (), {'saved': {str(i): dict(response=dict(outputs=[dict(text='wrong' if i < 4 else 'right')])) for i in range(6)}})()
        p = s.feedback_packet(candidate('p'), rr, items, engine, random.Random(1))
        self.assertEqual(len(p['search_examples']), 4)
        self.assertEqual(sum(x['judge_output'] == 'wrong' for x in p['search_examples']), 3)
        self.assertEqual(sum(x['judge_output'] == 'right' for x in p['search_examples']), 1)
        self.assertNotIn('validation', json.dumps(p))

    def test_frozen_manifest_detects_edits(self):
        m = dict(parts={}, original={})
        m['integrity'] = s.digest(m)
        m['original']['bad'] = 'edit'
        with self.assertRaisesRegex(ValueError, 'modified'):
            s.check_manifest(m)


class FakePrompt:
    def length(self):
        return 50


class FakeChat:
    renderer_name = 'fake'
    renderer = type('R', (), {'build_generation_prompt': lambda self, msgs: FakePrompt()})()
    calls = 0

    async def chat(self, messages, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        await asyncio.sleep(.001)
        return dict(n_in=50, n_out=10, outputs=[dict(text='[[Correct]]')])


class EngineTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_three_searches_complete_and_resume_without_test_calls(self):
        class MockEngine:
            def __init__(self, out):
                self.out, self.saved = out, {}
                self.mutations = 0
            async def call(self, model, msgs, meta, mutation_seed=None):
                key = s.digest(dict(model=model, msgs=msgs, seed=mutation_seed))
                if key not in self.saved:
                    if mutation_seed is not None:
                        self.mutations += 1
                        obj = candidate(str(mutation_seed))
                        obj['change_rationale'] = 'General verification step'
                        text = json.dumps(obj)
                    else:
                        text = '[[Correct]]'
                    self.saved[key] = dict(hash=key, cost=.001, response=dict(outputs=[dict(text=text)]))
                return self.saved[key]
        with tempfile.TemporaryDirectory() as td:
            m = dict(original=s.paper_prompts(), parts={})
            for phase in s.PHASES:
                m['parts'][phase] = [dict(bench='bff', key=f'{phase}/{i}', component=str(i),
                    gold=i % 2, turn=1, conv=[dict(role='user', content=f'Question {i}'),
                    dict(role='assistant', content=f'Answer {i}')]) for i in range(4)]
            e = MockEngine(Path(td))
            for method in s.METHODS:
                await s.search_run(e, m, 'bff', method, 11)
                state = json.loads((e.out/'searches'/f'bff_{method}_11.json').read_text())
                self.assertEqual(len(state['attempts']), 24)
                self.assertIsNotNone(state['frozen'])
                self.assertTrue(all(x['status'] == 'evaluated' for x in state['attempts']))
                before = len(e.saved)
                await s.search_run(e, m, 'bff', method, 11)
                self.assertEqual(before, len(e.saved))
            self.assertFalse(list((e.out/'evaluations').glob('*_test_*.json')))

    async def test_exact_cache_dedup_and_mutation_sampling(self):
        with tempfile.TemporaryDirectory() as td:
            e = s.Engine(Path(td))
            chat = FakeChat()
            e.clients = {k: chat for k in s.MODEL_IDS}
            msgs = [dict(role='user', content='Q')]
            results = await asyncio.gather(*(e.call('qwen3.5-9b', msgs, {}) for _ in range(5)))
            self.assertEqual(chat.calls, 1)
            self.assertEqual(len({r['hash'] for r in results}), 1)
            await e.call('gpt-oss-120b', msgs, {}, mutation_seed=11001)
            self.assertEqual(chat.kwargs['temperature'], .7)
            self.assertEqual(chat.kwargs['seed'], 11001)
            e2 = s.Engine(Path(td))
            e2.clients = e.clients
            await e2.call('gpt-oss-120b', msgs, {}, mutation_seed=11001)
            self.assertEqual(chat.calls, 2)

    async def test_cap_blocks_before_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            e = s.Engine(Path(td), budget=.000001)
            c = FakeChat()
            e.clients = {'qwen3.5-9b': c}
            with self.assertRaisesRegex(RuntimeError, 'spending cap'):
                await e.call('qwen3.5-9b', [dict(role='user', content='Q')], {})
            self.assertEqual(c.calls, 0)
            self.assertFalse((Path(td) / 'requests.jsonl').exists())


if __name__ == '__main__':
    unittest.main()
