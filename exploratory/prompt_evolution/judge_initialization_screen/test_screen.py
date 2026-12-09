import copy,json,tempfile,unittest
from pathlib import Path
import run as r
class ScreenTests(unittest.TestCase):
 def test_parser(self):
  p=r.parse('{"verdict":"Incorrect","reason":"Bad unit."}');self.assertTrue(p['valid']);self.assertEqual(p['pred'],0)
  for text in ['{"verdict":"correct","reason":"x"}','{"reason":"x","verdict":"Correct"}','{"verdict":"Correct","verdict":"Incorrect","reason":"x"}','The verdict is Correct','{"verdict":"Correct","reason":null}']:
   self.assertFalse(r.parse(text)['valid'],text)
 def test_truncation(self):
  text='{"verdict":"Correct","reason":"An unfinished'
  self.assertFalse(r.parse(text)['valid']);p=r.parse(text,truncated=True);self.assertTrue(p['recovered']);self.assertEqual(p['pred'],1)
  self.assertFalse(r.parse('{"verdict":"Cor',truncated=True)['valid'])
 def test_reference(self):
  self.assertTrue(r.parse('Explanation [[Correct]]',True)['valid'])
  self.assertFalse(r.parse('[[Correct]] [[Incorrect]]',True)['valid'])
 def test_manifest_and_contract(self):
  with tempfile.TemporaryDirectory() as d:
   m=r.prepare(Path(d));r.verify(m);self.assertEqual(len(m['items']),160)
   self.assertEqual(m['planned'],len(m['items'])*len(m['conditions'])*len(m['models']))
   hashes=[]
   for x in m['items']:
    for condition in m['conditions']:
     msgs=r.request_messages(m,x,condition)
     self.assertNotIn('gold',msgs[0]['content'])
     if condition!='original_reference':self.assertEqual(msgs[0]['content'],r.CONTRACT)
     else:self.assertEqual(msgs,r.s.messages(m,r.s.original(m),x))
     for model in m['models']:hashes.append(r.s.digest([model,msgs]))
   self.assertEqual(len(hashes),len(set(hashes)))
   self.assertEqual(r.prepare(Path(d))['integrity'],m['integrity'])
 def test_leakage_block(self):
  with tempfile.TemporaryDirectory() as d:
   m=r.prepare(Path(d));m['test_keys'].append(m['items'][0]['key']);m['integrity']=r.s.digest({k:v for k,v in m.items() if k!='integrity'})
   with self.assertRaises(AssertionError):r.verify(m)
 def test_balanced_accuracy_invalids(self):
  rs=[{'gold':0,'correct':True},{'gold':1,'correct':False},{'gold':1,'correct':True}]
  self.assertEqual(r.ba(rs),.75)
if __name__=='__main__':unittest.main()
