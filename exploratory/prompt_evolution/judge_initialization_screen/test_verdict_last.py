import json,tempfile,unittest
from pathlib import Path
import run_verdict_last as r
class VerdictLastTests(unittest.TestCase):
 def test_parser(self):
  self.assertTrue(r.parse('Reasoning\n[[Correct]]')['valid'])
  self.assertEqual(r.parse('Reasoning [[Incorrect]]')['pred'],0)
  for t in ['[[Correct]] more reasoning','No verdict','[[Correct]] then [[Incorrect]]','{"verdict":"Correct"}']:
   self.assertFalse(r.parse(t)['valid'])
 def test_matched_items_and_scope(self):
  with tempfile.TemporaryDirectory() as d:
   m=r.prepare(Path(d));old=json.loads((Path(r.__file__).parent/'results/v1/manifest.json').read_text())
   self.assertEqual(m['items'],old['items']);self.assertEqual(m['max_tokens'],8192)
   self.assertTrue(m['continuation_gate']['specified_before_calls'])
   hashes=[]
   for x in m['items']:
    for c in m['conditions']:
     msgs=r.request_messages(m,x,c)
     if c=='original_reference':self.assertEqual(msgs,r.s.messages(m,r.s.original(m),x))
     else:self.assertEqual(msgs[0]['content'],r.CONTRACT)
     for model in m['models']:hashes.append(r.s.digest([model,msgs]))
   self.assertEqual(len(hashes),2240);self.assertEqual(len(set(hashes)),2240)
 def test_full_paper_seed(self):
  with tempfile.TemporaryDirectory() as d:
   m=r.prepare(Path(d));self.assertEqual(m['rubrics']['D_published'][0],m['original']['1']['instructions']);self.assertEqual(m['rubrics']['D_published'][1],m['original']['2']['system'])
if __name__=='__main__':unittest.main()
