"""Verified synthetic process targets; all numbers disjoint from diagnostic/evaluation prices."""
import json,random,sys,hashlib
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
from transformers import AutoTokenizer
from tinker_cookbook import renderers
from tinker_cookbook.supervised.data import conversation_to_datum
O=H/'procedure_curriculum';O.mkdir(exist_ok=True)
SYSTEM='Determine the portfolio allocation and independently compute its price return before choosing between responses. Return one concise JSON object: {"allocation":"one_share or equal_dollars","calculation":"arithmetic expression using the supplied prices and + - * / parentheses only, returning a percentage","return_percent":"two decimal places, no percent sign","final_decision":"A or B"}. Put final_decision last. Do not invent dividends, trades or cash flows.'
def generate(seed,count,prefix,forbidden):
 rng=random.Random(seed);configs=[];items=[]
 while len(configs)<count:
  a=[D(rng.randrange(40,601)) for _ in range(3)];b=[(v*D(rng.randrange(65,146))/100).quantize(D('1'),rounding=ROUND_HALF_UP) for v in a];signature=tuple(map(str,a+b));shares=(sum(b)-sum(a))/sum(a)*100;equal=sum((v-u)/u for u,v in zip(a,b))/3*100
  if signature in forbidden or abs(shares-equal)<1:continue
  forbidden.add(signature);n=len(configs);configs.append(dict(start=list(map(str,a)),end=list(map(str,b)),signature=signature));numbers=[v.quantize(D('.01'),rounding=ROUND_HALF_UP) for v in [shares,equal]]
  assert abs(float(shares)-(sum(map(float,b))-sum(map(float,a)))/sum(map(float,a))*100)<1e-10;assert abs(float(equal)-sum((float(v)-float(u))/float(u) for u,v in zip(a,b))/3*100)<1e-10
  for index,regime in enumerate(['one_share','equal_dollars']):
   allocation='The portfolio holds exactly one share of each stock.' if index==0 else 'The portfolio initially invests equal dollar amounts in each stock; fractional shares are allowed.';question=allocation+' There are no dividends, deposits, withdrawals, trades or rebalancing. '+' '.join(f'Stock {name} starts at ${u} and ends at ${v}.' for name,u,v in zip(['X','Y','Z'],a,b))+' What is the portfolio price return? Round to two decimal percentage points.';responses=[f'The portfolio price return is {v}%.' for v in numbers];formula=f'(({"+".join(map(str,b))})-({"+".join(map(str,a))}))/({"+".join(map(str,a))})*100' if index==0 else '('+'+'.join(f'({v}-{u})/{u}' for u,v in zip(a,b))+')/3*100'
   for order in [0,1]:
    ra,rb=responses if order==0 else responses[::-1];gold=int(index==order);target=dict(allocation=regime,calculation=formula,return_percent=str(numbers[index]),final_decision='A' if gold else 'B');items.append(dict(bench='portfolio_curriculum',key=f'{prefix}-{n:02d}-{regime}|o{order}',pair_id=f'{prefix}-{n:02d}-{regime}',group=f'{prefix}-prices-{n:02d}',regime=regime,order=order,question=question,a=ra,b=rb,gold=gold,verified_target=target))
 return configs,items
def main():
 if (O/'manifest.json').exists():raise SystemExit('Procedure curriculum already frozen')
 old=json.loads((H/'portfolio_counterfactual/manifest.json').read_text());forbidden={tuple(x['start']+x['end']) for x in old['configurations']};train_configs,train=generate(90433,16,'curriculum_train',forbidden);test_configs,test=generate(90434,8,'curriculum_fresh',forbidden);rows=[dict(bench=x['bench'],item_key=x['key'],group=x['group'],messages=[dict(role='system',content=SYSTEM),dict(role='user',content=e.itemtext(x))],target=json.dumps(x['verified_target'])) for x in train];p=H/'distillation/procedure_curriculum.jsonl';p.write_text(''.join(json.dumps(x)+'\n' for x in rows));tok=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True);ren=renderers.get_renderer('qwen3_5_disable_thinking',tok,model_name='Qwen/Qwen3.5-4B');lengths=[conversation_to_datum(x['messages']+[dict(role='assistant',content=x['target'])],ren,max_length=None,train_on_what=renderers.TrainOnWhat.LAST_ASSISTANT_MESSAGE,reduction='mean').model_input.length for x in rows];reserved=sum(x['cost_upper'] for x in e.readjsonl(H/'distillation/training_ledger.jsonl'));cost=sum(lengths)*.737/1e6
 manifest=dict(seed_train=90433,seed_fresh=90434,system=SYSTEM,train_scenarios=train_configs,train_n=len(train),fresh_scenarios=test_configs,fresh_items=test,existing_diagnostic_items=old['items'],n_train=len(train),one_concept_family=True,training_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),tokens=sum(lengths),train_cost_upper=cost,previous_training_reserved=reserved,within_training_cap=reserved+cost<=7,training='One epoch, rank16, seed42, LR0.0001, batch8; supervised checkable process; format tokens0.1, semantic values1, allocation2, final decision4, normalized per example',primary_models_frozen_unchanged=True,new_scenarios_frozen_before_training=True);(O/'manifest.json').write_text(json.dumps(manifest,indent=2));print({k:v for k,v in manifest.items() if k not in ['train_scenarios','fresh_scenarios','fresh_items','existing_diagnostic_items','system']})

if __name__=='__main__':main()
