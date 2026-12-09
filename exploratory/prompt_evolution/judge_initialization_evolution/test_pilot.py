import asyncio,json,tempfile,unittest
from pathlib import Path
import run as r
class EngineMock:
 def __init__(self,capped=False):self.calls=[];self.capped=capped
 async def call(self,model,msgs,meta,**kw):
  self.calls.append((model,msgs,meta,kw))
  if meta.get('phase')=='optimizer':text=json.dumps(dict(turn1_rubric='Check assumptions.',turn2_rubric='Check context.',change_rationale='general'));n=20
  elif kw.get('max_tokens')==128:text='[[Correct]]';n=4
  else:text='Long unfinished reasoning' if self.capped else 'Analysis [[Correct]]';n=8192 if self.capped else 10
  return dict(hash=str(len(self.calls)),response=dict(outputs=[dict(text=text)],n_out=n),cost=.001)
class PilotTests(unittest.TestCase):
 def test_data(self):
  with tempfile.TemporaryDirectory() as d:
   old=r.OUT;r.OUT=Path(d)
   try:
    m=r.prepare();r.verify(m);self.assertEqual(len(m['items']),200);self.assertEqual(len(m['test_items']),407)
    self.assertTrue(set(m['screen_keys'])<={x['key'] for x in m['items']})
    self.assertEqual(m['optimizer_temperature'],1)
   finally:r.OUT=old
 def test_selector_and_decode(self):
  c=[dict(id='a',turn1_rubric='long',turn2_rubric='x',attempt=0),dict(id='b',turn1_rubric='',turn2_rubric='',attempt=1)]
  rows=[dict(gold=0,correct=True,pre_correct=True),dict(gold=1,correct=False,pre_correct=False)]
  self.assertEqual(r.select(c,{'a':rows,'b':rows},'bff')['id'],'b')
  with self.assertRaises(ValueError):r.decode('{"turn1_rubric":9}')
 def test_fallback(self):
  async def go():
   m=dict(contract='fixed',original={'1':dict(template='{question} {answer}')},judge_cap=8192,fallback_cap=128,fallback=r.FALLBACK)
   x=dict(key='k',component='g',category='finance',gold=1,turn=1,conv=[dict(content='q'),dict(content='a')]);c=dict(turn1_rubric='',turn2_rubric='')
   e=EngineMock(True);z=await r.judge(e,m,c,x,dict(phase='train'),'4b')
   self.assertFalse(z['pre_valid']);self.assertTrue(z['correct']);self.assertTrue(z['fallback_used']);self.assertEqual(len(e.calls),2)
   self.assertNotIn('gold',e.calls[1][2]);self.assertEqual(e.calls[1][3]['max_tokens'],128)
   e=EngineMock();z=await r.judge(e,m,c,x,dict(phase='train'),'4b');self.assertEqual(len(e.calls),1)
  asyncio.run(go())
 def test_search_siblings_and_slots(self):
  async def go():
   with tempfile.TemporaryDirectory() as d:
    old=r.OUT;r.OUT=Path(d)
    m=dict(rubrics={'A_empty':['','']},items=[dict(key='k0',bench='bff'),dict(key='k1',bench='bff')],mutate=r.MUTATE)
    oldeval,oldfeedback=r.evaluate,r.feedback
    async def evaluate(*args,**kwargs):return [dict(gold=0,correct=True,pre_correct=True),dict(gold=1,correct=True,pre_correct=True)]
    r.evaluate=evaluate;r.feedback=lambda *a: ([],[])
    try:
     e=EngineMock();await r.search(e,m,'4b','bff','A_empty',11)
     st=r.read(r.OUT/'searches/4b__bff__A_empty__seed11.json')
     self.assertEqual(len(st['attempts']),12);self.assertTrue(st['frozen'])
     for i in [0,4,8]:self.assertEqual(len({a['parent'] for a in st['attempts'][i:i+4]}),1)
     self.assertEqual(sum(a['status']=='duplicate' for a in st['attempts']),11)
    finally:r.OUT=old;r.evaluate=oldeval;r.feedback=oldfeedback
  asyncio.run(go())
 def test_engine_budget_cache_and_temperature(self):
  from types import SimpleNamespace
  from engine import Engine
  class Chat:
   renderer_name='fake'
   renderer=SimpleNamespace(build_generation_prompt=lambda msgs:SimpleNamespace(length=10))
   def __init__(self):self.count=0;self.kw=None
   async def chat(self,msgs,**kw):
    self.count+=1;self.kw=kw;await asyncio.sleep(.001)
    return dict(n_in=10,n_out=4,outputs=[dict(text='x')])
  async def go():
   with tempfile.TemporaryDirectory() as d:
    e=Engine(Path(d),1);chat=Chat();e.clients={'optimizer':chat}
    a,b=await asyncio.gather(*(e.call('optimizer',[dict(role='user',content='dummy')],{},seed=77) for _ in range(2)))
    self.assertEqual(a['hash'],b['hash']);self.assertEqual(chat.count,1);self.assertEqual(chat.kw['temperature'],1.0);self.assertFalse(e.pending)
   with tempfile.TemporaryDirectory() as d:
    e=Engine(Path(d),0);chat=Chat();e.clients={'optimizer':chat}
    with self.assertRaises(RuntimeError):await e.call('optimizer',[dict(role='user',content='dummy')],{},seed=77)
    self.assertEqual(chat.count,0);self.assertEqual(len(e.saved.unresolved()),0)
  asyncio.run(go())
if __name__=='__main__':unittest.main()
