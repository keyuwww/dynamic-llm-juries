import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import fit_modal_engine as fm


class Batch:
    object_id='fake-call-1'
    def __init__(self,requests):self.requests=requests;self.get=SimpleNamespace(aio=self.result)
    async def result(self):
        return dict(rows=[dict(hash=r['hash'],text='[[Correct]]',token_ids=[10],prompt_token_ids=[1,2],
                               n_in=2,n_out=1,finish_reason='stop') for r in self.requests],
                    session_seconds=1.,seconds=.1,load_seconds=.2)


class ModalEngineTests(unittest.IsolatedAsyncioTestCase):
    async def test_coalescing_cache_and_separate_cost_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            e=fm.Engine(Path(d),15);e.model='qwen3.5-4b';e.spec=dict(model='Qwen/Qwen3.5-4B',revision='pinned');e.prior=None
            seen=[]
            async def spawn(requests):seen.extend(requests);return Batch(requests)
            e.worker=SimpleNamespace(generate=SimpleNamespace(spawn=SimpleNamespace(aio=spawn)))
            e.dispatcher=asyncio.create_task(e.dispatch())
            messages=[dict(role='user',content='example')]
            rows=await asyncio.gather(*(e.call(e.model,messages,dict(phase='train')) for _ in range(20)))
            self.assertEqual(len(seen),1);self.assertEqual(len({x['hash'] for x in rows}),1)
            self.assertEqual(e.spent,0);self.assertGreater(rows[0]['cost'],0)
            self.assertEqual(e.saved.db.execute('SELECT charged FROM calls').fetchone()[0],0)
            self.assertFalse(e.saved.unresolved());self.assertEqual(len(e.pending),0)
            await e.call(e.model,messages,dict(phase='test'));self.assertEqual(len(seen),1)
            await e.close();e.saved.db.close()

    async def test_checkpoint_revision_changes_request_identity(self):
        with tempfile.TemporaryDirectory() as d:
            e=fm.Engine(Path(d),15);e.model='qwen3.5-4b';e.spec=dict(model='Qwen/Qwen3.5-4B',revision='a')
            a=e.config(e.model,[],None);e.spec['revision']='b';b=e.config(e.model,[],None)
            self.assertNotEqual(a,b);self.assertEqual(a['temperature'],0);self.assertEqual(a['max_tokens'],8192)
            e.saved.db.close()

    async def test_optimizer_budget_blocks_before_sampling(self):
        with tempfile.TemporaryDirectory() as d:
            e=fm.Engine(Path(d),0);e.model='qwen3.5-4b';e.prior=None
            class Opt:
                renderer_name='gpt_oss_no_sysprompt'
                renderer=SimpleNamespace(build_generation_prompt=lambda _:SimpleNamespace(length=lambda:100))
                async def chat(self,*a,**kw):raise AssertionError('Budget should block this call')
            e.opt=Opt()
            with self.assertRaisesRegex(RuntimeError,'budget'):await e.call('gpt-oss-120b',[],dict(phase='optimizer'),seed=10)
            self.assertFalse(e.saved.unresolved());e.saved.db.close()


if __name__=='__main__':unittest.main()
