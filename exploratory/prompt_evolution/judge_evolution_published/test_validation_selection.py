"""Offline protocol tests. Synthetic fixtures never enter experiment output caches."""
import asyncio,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import run_validation_selection as r

class SelectionProtocolTests(unittest.TestCase):
 def test_parent_and_final_selection_use_validation_for_both_benchmarks(self):
  for bench in ['bffpair','alpacafarm']:
   with self.subTest(benchmark=bench), tempfile.TemporaryDirectory() as td:
    out=Path(td);events=[]
    def items(label):return [dict(key=f'{label}{i}',pair_id=f'{label}{i}',body=f'{label}_SECRET_{i}',turn=1,gold=1) for i in range(4)]
    search,validation=items('search'),items('validation')
    count={'search':{'original':4,'g1_single':1,'g1_workflow':2,'g2_single':4,'g2_workflow':4},'validation':{'original':2,'g1_single':4,'g1_workflow':3,'g2_single':3,'g2_workflow':1}}
    class FakeEngine:
     def __init__(self):self.saved={};self.calls=[]
     async def call(self,model,messages,max_tokens,meta):
      assert meta['phase']=='optimizer';payload=json.loads(messages[1]['content']);gen=meta['generation'];parents={p['family_to_improve']:p['parent']['id'] for p in payload['feedback']};self.calls.append(parents)
      for p in payload['feedback']:
       assert ('validation',p['parent']['id']) in events
       for e in p['examples']:assert e['input'].startswith('search_SECRET_')
      assert 'validation_SECRET_' not in json.dumps(messages)
      assert 'validation_scores' not in payload and 'test' not in payload
      final='Choose the better answer: [[A]] or [[B]].' if bench=='bffpair' else 'Choose the preferred answer; output only Output (a) or Output (b).'
      children=[dict(family=fam,flow='single' if fam=='single' else 'pair_first',final_turn_one=final,final_turn_two=final,user_guidelines='',evidence_instructions='' if fam=='single' else 'Analyze the input and both answers to produce fallible evidence.',change_rationale='Synthetic test fixture') for fam in ['single','workflow']]
      return dict(hash=f'optimizer{gen}',response=dict(outputs=[dict(text=json.dumps(dict(candidates=children)))]))
    async def fake_evaluate(engine,c,xs,model,phase):
     assert phase in ['search','validation'];assert model=='qwen3.5-9b';assert xs is (search if phase=='search' else validation);events.append((phase,c['id']));rows=[]
     for i,x in enumerate(xs):
      h=f'{phase}/{c["id"]}/{x["key"]}';engine.saved[h]=dict(response=dict(outputs=[dict(text='Synthetic judge fixture')]))
      rows.append(dict(item_key=x['key'],pair_id=x['pair_id'],gold=x['gold'],correct=i<count[phase][c['id']],cost=.001,call_hashes=[h]))
     return rows
    engine=FakeEngine();m=dict(generations=2,parts={bench+'/search':search,bench+'/validation':validation})
    with patch.object(r,'OUT',out),patch.object(r,'evaluate',fake_evaluate):winners=asyncio.run(r.evolve(engine,m,bench))
    self.assertEqual(engine.calls,[{'single':'original','workflow':'original'},{'single':'g1_single','workflow':'g1_workflow'}])
    self.assertEqual({k:v['id'] for k,v in winners.items()},{'single':'g1_single','workflow':'g1_workflow'})
    self.assertEqual(set(events),{(phase,cid) for phase in ['search','validation'] for cid in ['original','g1_single','g1_workflow','g2_single','g2_workflow']})
    self.assertEqual(len(events),10)
    history=r.readjsonl(out/f'selection_history_{bench}.jsonl');self.assertEqual(len(history),2)
 def test_accuracy_precedes_cost_and_original_remains_eligible(self):
  cs=[dict(id='original',family='single'),dict(id='child',family='workflow')]
  val={'original':[dict(correct=True,cost=10.)],'child':[dict(correct=False,cost=.001)]}
  self.assertEqual(r.validation_winner(cs,val,'workflow')['id'],'original')
  val['child']=[dict(correct=True,cost=.001)]
  self.assertEqual(r.validation_winner(cs,val,'workflow')['id'],'child')
 def test_missing_validation_is_not_silently_shortlisted_out(self):
  with self.assertRaises(RuntimeError):r.validation_winner([dict(id='original',family='single'),dict(id='child',family='single')],{'original':[dict(correct=True,cost=1.)]},'single')
 def test_historical_output_directory_cannot_change_policy(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);(p/'manifest.json').write_text(json.dumps(dict(version='historical')))
   with patch.object(r,'OUT',p),self.assertRaises(RuntimeError):r.prepare()
if __name__=='__main__':unittest.main()
