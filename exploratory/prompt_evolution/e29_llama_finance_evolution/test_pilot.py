import asyncio,copy,json,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import run as r
from prepare import HERE,read,execute,digest
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.m=read(HERE/'manifest.json')
 def test_manifest_and_disjoint(self):
  m=self.m;self.assertEqual(m['integrity'],digest({k:v for k,v in m.items() if k!='integrity'}))
  for parts in m['parts'].values():
   gs=[{x['group'] for x in xs} for xs in parts.values()]
   for i in range(3):
    for j in range(i):self.assertFalse(gs[i]&gs[j])
 def test_official_execution(self):
  self.assertEqual(execute('subtract(200, 100), divide(#0, 100)',[]),(0,1.0))
  self.assertEqual(execute('divide(50, 0)',[])[0],1)
  self.assertEqual(execute('__import__(os)',[])[0],1)
  self.assertEqual(execute('exp(2, 99999)',[])[0],1)
  self.assertEqual(execute('table_sum(revenue, none)',[['revenue','20','30']]),(0,50.0))
  for xs in self.m['parts']['convfinqa'].values():
   for x in xs:self.assertEqual(execute(x['program'],x['table']),(0,x['gold']))
 def test_score(self):
  x=dict(bench='bff',gold=1)
  self.assertTrue(r.score('Analysis. [[Correct]]',x)['correct'])
  self.assertFalse(r.score('Correct',x)['valid'])
  self.assertFalse(r.score('[[Correct]] then [[Incorrect]]',x)['correct'])
  x=dict(bench='convfinqa',table=[],gold=.5)
  self.assertTrue(r.score('{"Formula":"divide(1, 2)","Answer":999}',x)['correct'])
  self.assertFalse(r.score('{"Formula":"divide(1, 4)","Answer":0.5}',x)['correct'])
 def test_nested_json(self):
  obj={'children':[{'turn1':'a','turn2':'b'},{'turn1':'c','turn2':'d'}]}
  self.assertEqual(r.parse_json('```json\n'+json.dumps(obj)+'\n```'),obj)
  self.assertEqual(r.parse_json('Earlier {"x":0}\nFinal '+json.dumps(obj)),obj)
 def test_metrics(self):
  rows=[dict(gold=0,correct=True)]*3+[dict(gold=1,correct=False)]
  self.assertEqual(r.metric(rows,'bff'),.5);self.assertEqual(r.metric(rows,'convfinqa'),.75)
 def test_resume_budget(self):
  old=r.HERE
  try:
   with tempfile.TemporaryDirectory() as d:
    r.HERE=Path(d)
    (r.HERE/'budget_reconciliation.json').write_text(json.dumps({'prior_modal_estimate':14.24,'optimizer_total_cap':.5,'reserve_seconds':1200}))
    runner=r.Runner(self.m,None)
    with patch.object(r.time,'time',return_value=runner.started+100):runner.guard()
    with patch.object(r.time,'time',return_value=runner.started+3000):
     with self.assertRaises(RuntimeError):runner.guard()
    runner.replay_only=True
    with self.assertRaisesRegex(RuntimeError,'uncached'):runner.calls([dict(messages=[],max_tokens=1,temperature=0,seed=0)])
  finally:r.HERE=old
 def test_prompt_gold_isolation(self):
  m=self.m
  for b,parts in m['parts'].items():
   by={x['id']:x for xs in parts.values() for x in xs};c=r.base(m,b)
   for x in parts['test']:
    original=r.messages(m,c,x,by);xx=copy.deepcopy(x);xx['gold']='SECRET_GOLD';xx['ref']='SECRET_REFERENCE';xx['program']='SECRET_PROGRAM'
    self.assertEqual(original,r.messages(m,c,xx,by))
 def test_no_test_before_freeze(self):
  old=r.HERE
  with tempfile.TemporaryDirectory() as d:
   r.HERE=Path(d)
   class Mock(r.Runner):
    def __init__(self,m):self.m=m
    async def search(self,b,method,seed):return dict(run=f'{b}-{method}-{seed}',bench=b,frozen=r.base(self.m,b))
    def evaluate(self,c,xs,phase,run):
     assert (r.HERE/'freeze.json').exists();assert phase=='final-test'
   asyncio.run(Mock(self.m).all());self.assertEqual(len(read(r.HERE/'freeze.json')['searches']),6)
  r.HERE=old
if __name__=='__main__':unittest.main()
