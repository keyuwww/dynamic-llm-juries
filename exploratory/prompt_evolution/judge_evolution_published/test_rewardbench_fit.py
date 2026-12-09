import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import single_answer_search as s
import prepare_rewardbench_fit as prep
import run_rewardbench_fit as r
from fit_engine import Cache,Engine


def rows(bits,cat='finance'):
    return [dict(item=str(i),gold=i%2,correct=bool(v),cost=.001,category=cat) for i,v in enumerate(bits)]


class LogicTests(unittest.TestCase):
    def test_rewardbench_macro_does_not_weight_by_category_size(self):
        x=rows([1,1,1,1],'math')*20+rows([0,0,0,0],'code')
        self.assertEqual(r.metric(x,'rewardbench_reasoning'),.5)

    def test_batch_parent_is_frozen_for_four_siblings(self):
        root=dict(id='original');child=dict(id='a01')
        state=dict(candidates=[root,child],attempts=[dict(parent='original')]*4)
        result={'original':rows([1,0,1,0]),'a01':rows([1,1,1,1])}
        self.assertEqual(r.parent_for_attempt(state,result,'bff','guided_batch_4x3',2)['id'],'original')
        self.assertEqual(r.parent_for_attempt(state,result,'bff','guided_batch_4x3',5)['id'],'a01')
        self.assertEqual(r.parent_for_attempt(state,result,'bff','guided_sequential_12',2)['id'],'a01')

    def test_feedback_membership_blocks_test_and_other_benchmark(self):
        m=dict(items=[dict(key='train',bench='bff'),dict(key='test',bench='bff'),dict(key='foreign',bench='rewardbench_reasoning')],
               folds=[dict(parts={'train':['train','foreign'],'test':['test']})])
        r.assert_feedback(m,0,'bff',['train'])
        for key in ['test','foreign','unknown']:
            with self.assertRaises(ValueError):r.assert_feedback(m,0,'bff',[key])

    def test_missing_training_evaluation_blocks_selection(self):
        with self.assertRaises(RuntimeError):r.select([dict(id='original')],{},'bff')

    def test_disk_cache_is_lossless_and_borrowed_cost_not_recharged(self):
        with tempfile.TemporaryDirectory() as td:
            c=Cache(Path(td));obj=dict(hash='a',model='qwen3.5-9b',cost=.5,response={'raw':[1,2,3]})
            c.request('a',{'config':{'messages':['exact text']}},.6);self.assertEqual(len(c.unresolved()),1)
            c.save('a',obj,charged=0);self.assertEqual(c['a'],obj);self.assertEqual(c.totals(),(1,0))
            c.request('b',{},.7);c.save('b',dict(obj,hash='b'),charged=1)
            self.assertEqual(c.totals(),(2,.5));self.assertEqual(c.unresolved(),[])
            c.db.close();again=Cache(Path(td));self.assertEqual(again['a'],obj)

    def test_actual_folds_all_groups_and_both_labels(self):
        m=json.loads((prep.OUT/'manifest.json').read_text())
        a=prep.audit_folds(m);self.assertTrue(a['passed']);self.assertEqual(a['items'],2021)


class FakeChat:
    renderer_name='test'
    renderer=type('R',(),{'build_generation_prompt':lambda self,m:type('P',(),{'length':lambda self:50})()})()
    def __init__(self):self.calls=0
    async def chat(self,messages,**kw):
        self.calls+=1;self.kw=kw;await asyncio.sleep(.001)
        return dict(n_in=50,n_out=10,outputs=[dict(text='[[Correct]]')])


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_coalescing_sampling_budget_and_bounded_pending(self):
        with tempfile.TemporaryDirectory() as td,patch.object(Cache,'import_originals',lambda self:None):
            e=Engine(Path(td),budget=1);chat=FakeChat();e.clients={k:chat for k in s.MODEL_IDS}
            msg=[dict(role='user',content='Q')]
            await asyncio.gather(*(e.call('qwen3.5-9b',msg,{}) for _ in range(10)))
            self.assertEqual(chat.calls,1);self.assertEqual(e.pending,{})
            await e.call('gpt-oss-120b',msg,{},seed=7)
            self.assertEqual(chat.kw['temperature'],.7);self.assertEqual(chat.kw['seed'],7)
            e.budget=e.spent
            with self.assertRaisesRegex(RuntimeError,'spending cap'):await e.call('qwen3.5-9b',[dict(role='user',content='other')],{})
            self.assertEqual(chat.calls,2);self.assertEqual(e.pending,{})

    async def test_all_four_schedules_and_invalid_proposals(self):
        original=s.paper_prompts();items=[dict(key=str(i),bench='bff',category='finance',component=str(i),gold=i%2,turn=1,
                      conv=[dict(role='user',content=f'Training question {i}'),dict(role='assistant',content=f'Training answer {i}')]) for i in range(4)]
        m=dict(original=original,items=items,folds=[dict(parts={'train':[str(i) for i in range(4)],'test':[]})])
        class MockEngine:
            def __init__(self,bad=False):self.saved={};self.requests=[];self.bad=bad
            async def call(self,model,msg,meta,seed=None):
                self.requests.append((model,msg,meta));h=s.digest([model,msg,seed])
                if model==r.OPT:
                    text='bad json' if self.bad else json.dumps(dict(turn1=f'Check {seed} [[Correct]] [[Incorrect]]',turn2=f'Final answer {seed} [[Correct]] [[Incorrect]]',change_rationale='General check'))
                else:text='[[Correct]]'
                obj=dict(hash=h,cost=.001,response=dict(outputs=[dict(text=text)]));self.saved[h]=obj;return obj
        with tempfile.TemporaryDirectory() as td,patch.object(r,'OUT',Path(td)):
            for arm in prep.ARMS:
                engine=MockEngine();await r.search(engine,m,'bff',0,arm)
                f=Path(td)/'searches'/f'bff__fold0__{arm}.json';state=json.loads(f.read_text())
                self.assertEqual(len(state['attempts']),12);self.assertTrue(state['frozen'])
                optimizer=[x for x in engine.requests if x[0]==r.OPT]
                self.assertEqual(len(optimizer),12)
                for _,msg,meta in optimizer:
                    payload=json.loads(msg[1]['content'])
                    self.assertEqual('training_examples' in payload,arm.startswith('guided_'))
                    self.assertTrue(set(meta['feedback_keys'])<={str(i) for i in range(4)})
                if arm.endswith('batch_4x3'):
                    for i in (0,4,8):self.assertEqual(len({x['parent'] for x in state['attempts'][i:i+4]}),1)
            # Invalid generations consume all slots, keep original, and do not retry.
            import shutil
            shutil.rmtree(Path(td)/'searches');shutil.rmtree(Path(td)/'evaluations')
            engine=MockEngine(bad=True);await r.search(engine,m,'bff',0,'guided_sequential_12')
            state=json.loads((Path(td)/'searches/bff__fold0__guided_sequential_12.json').read_text())
            self.assertEqual(len(state['attempts']),12);self.assertEqual(state['frozen']['id'],'original')
            self.assertTrue(all(a['status']=='invalid' for a in state['attempts']))


if __name__=='__main__':unittest.main()
