"""Narrow native-question extraction and independent arithmetic, no model calls.
This is a development-only partial-claim checker, not a complete finance judge.
"""
import re,json,sys,hashlib,random,datetime,html
from pathlib import Path
from decimal import Decimal as D
H=Path(__file__).parent;O=H/'native_operators';O.mkdir(exist_ok=True)
N=r'(\d+(?:\.\d+)?)';M=r'([\d,]+(?:\.\d+)?)'
def number(s):return D(s.replace(',',''))
def compile_question(question):
 q=' '.join(question.split());low=q.lower()
 if '[next user turn]' in low:return None
 if any(t in low for t in ['currency conversion','divisor changes','stock split occurs','after-tax wacc','after tax wacc']):return None
 if 'pre tax wacc' in low or 'pre-tax wacc' in low:
  rd=re.search(r'debt cost of capital(?: of)? '+N+r'%',q,re.I);re_=re.search(r'equity cost of capital(?: of)? '+N+r'%',q,re.I);ratio=re.search(r'debt-to-equity ratio is '+N,q,re.I)
  if not all([rd,re_,ratio]):return None
  rd,re_,ratio=map(lambda m:number(m[1]),[rd,re_,ratio]);assert 0<=rd<=100 and 0<=re_<=100 and ratio>=0;v=(ratio*rd+re_)/(ratio+1);fields=dict(debt_rate_percent=str(rd),equity_rate_percent=str(re_),debt_to_equity=str(ratio));op='pretax_wacc';unit='percentage points';assumption='Stated D/E supplies the relevant capital weights; no tax adjustment.'
 elif 'dow divisor' in low:
  div=re.search(r'Dow Divisor is roughly '+N,q,re.I);change=re.search(r'increased by '+N+r' per share',q,re.I);levels=re.search(r'increasing from '+M+r' to '+M,q,re.I)
  if not all([div,change,levels]):return None
  div,change=number(div[1]),number(change[1]);start,end=number(levels[1]),number(levels[2]);assert div>0 and start>0 and end>start
  stated=re.search(r'Dow is up '+N+r'%',q,re.I)
  if stated and abs(number(stated[1])-(end-start)/start*100)>D('.0005'):return None
  v=change/div/(end-start)*100;fields=dict(divisor=str(div),stock_price_increase=str(change),index_start=str(start),index_end=str(end));op='price_weighted_contribution';unit='percentage points';assumption='Divisor is fixed for the supplied price change; contribution need not be capped at 100%.'
 elif 'inventory turnover' in low:
  sales=re.search(r'sales of \$'+M+r' million with cost of sales of '+N+r'% in (\d{4})',q,re.I);inventory=re.search(r'inventory in (\d{4}) was \$'+M+r' million and \$'+M+r' million in (\d{4})',q,re.I)
  if not all([sales,inventory]):return None
  revenue,pct,year=number(sales[1]),number(sales[2]),int(sales[3]);year1,inv1,inv0,year0=int(inventory[1]),number(inventory[2]),number(inventory[3]),int(inventory[4]);assert year1==year and year0==year-1 and min(revenue,inv0,inv1)>0 and 0<=pct<=100
  v=revenue*pct/100/((inv1+inv0)/2);fields=dict(sales_million=str(revenue),cost_of_sales_percent=str(pct),ending_inventory_million=str(inv1),beginning_inventory_million=str(inv0),year=year);op='inventory_turnover';unit='times';assumption='Same currency/unit; average inventory is the mean of supplied beginning/end balances.'
 else:return None
 return dict(operator=op,fields=fields,expected=str(v),units=unit,assumption=assumption)
def final_claim(text,operator):
 lines=[s.strip() for s in text.strip().splitlines() if s.strip()];line=lines[-1] if lines else '';clean=line.replace('\\%','%').replace('\\(','').replace('\\)','').replace('**','').replace('\\','')
 if operator!='inventory_turnover':matches=list(re.finditer(r'(-?\d+(?:\.\d+)?)\s*%',clean))
 else:
  matches=list(re.finditer(r'(-?\d+(?:\.\d+)?)\s*times',clean,re.I))
  if not matches:matches=list(re.finditer(r'approximately\s+(-?\d+(?:\.\d+)?)',clean,re.I))
 return dict(value=matches[-1][1] if matches else None,line=line,policy='Last nonempty line, explicit percent/times or inventory approximately-number; no semantic completeness certification')
def metamorphic_audit():
 rng=random.Random(225196);count=0;checks=[]
 for _ in range(100):
  rd=D(rng.randrange(100,1500))/100;re_=D(rng.randrange(100,2000))/100;ratio=D(rng.randrange(10,300))/100
  def wacc(a,b,r):return compile_question(f"My company's debt cost of capital of {a}% and an equity cost of capital of {b}%. Let's say our debt-to-equity ratio is {r}. What is our pre tax WACC?")
  a=wacc(rd,re_,ratio);b=wacc(re_,rd,1/ratio);assert abs(D(a['expected'])-D(b['expected']))<D('1e-20');assert min(rd,re_)<=D(a['expected'])<=max(rd,re_);count+=2
  div=D(rng.randrange(5000,50000))/100000;change=D(rng.randrange(1,200))/10;start=D(rng.randrange(10000,50000));delta=D(rng.randrange(50,300));scale=D(rng.randrange(2,10))
  def dow(c,s,e):return compile_question(f'The Dow Divisor is roughly {div}. Today the share price increased by {c} per share, increasing from {s} to {e}. What percentage of the increase is attributed to it?')
  a=dow(change,start,start+delta);b=dow(change*scale,start*scale,(start+delta)*scale);assert abs(D(a['expected'])-D(b['expected']))<D('1e-20');count+=2
  sales=D(rng.randrange(10000,999999));pct=D(rng.randrange(10,99));inv0=D(rng.randrange(1000,99999));inv1=D(rng.randrange(1000,99999))
  def inv(s,x,y):return compile_question(f'Firm had sales of ${s} million with cost of sales of {pct}% in 2023. Its inventory in 2023 was ${x} million and ${y} million in 2022. What is inventory turnover?')
  a=inv(sales,inv1,inv0);b=inv(sales*scale,inv0*scale,inv1*scale);assert abs(D(a['expected'])-D(b['expected']))<D('1e-20');count+=2
 # Meaning-changing qualifiers and inconsistent redundant input must be rejected.
 assert compile_question("My company's debt cost of capital of 5% and an equity cost of capital of 8%. Let's say our debt-to-equity ratio is 0.7. What is our after-tax WACC?") is None
 assert compile_question('The Dow Divisor is roughly 0.15. Today the share price increased by 5 per share. The Dow is up 1%, increasing from 10000 to 10010.') is None
 return dict(seed=225196,compiled_numeric_fixtures=count,metamorphic_relations=300,qualification_checks=2,failures=0,scope='Formula and strict-layout extraction checks, not model capability or independent semantic validation')
def main():
 m=json.loads((H/'finance_cv/manifest.json').read_text());xs=[x for part in m['parts'].values() for x in part];questions={x['question']:x['group'] for x in xs};compiled=[];answers={};predictions=[]
 for q,g in questions.items():
  result=compile_question(q)
  if result:
   v=result['fields']
   if result['operator']=='pretax_wacc':independent=(float(v['debt_to_equity'])/(1+float(v['debt_to_equity']))*float(v['debt_rate_percent'])+1/(1+float(v['debt_to_equity']))*float(v['equity_rate_percent']))
   elif result['operator']=='price_weighted_contribution':independent=float(v['stock_price_increase'])/(float(v['divisor'])*(float(v['index_end'])-float(v['index_start'])))*100
   else:independent=2*float(v['sales_million'])*(float(v['cost_of_sales_percent'])/100)/(float(v['ending_inventory_million'])+float(v['beginning_inventory_million']))
   assert abs(float(result['expected'])-independent)<1e-10;compiled.append(dict(group=g,question=q,independent_float_check=independent,**result))
 for x in xs:
  result=compile_question(x['question'])
  if not result:continue
  values=[]
  for side in ['a','b']:
   key=hashlib.sha256((x['question']+'\0'+x[side]).encode()).hexdigest();claim=final_claim(x[side],result['operator']);error=abs(D(claim['value'])-D(result['expected'])) if claim['value'] is not None else None;record=dict(key=key,group=x['group'],question=x['question'],answer=x[side],operator=result['operator'],reference=result,claim=claim,absolute_error=str(error) if error is not None else None);answers[key]=record;values.append(record)
  # Conservative partial-numeric preference: one aligned scalar, one materially
  # mismatched scalar. Missing claim never automatically means the answer is wrong.
  tol=D('.1') if result['operator']=='price_weighted_contribution' else D('.02');status=['unknown' if v['absolute_error'] is None else 'aligned' if D(v['absolute_error'])<=tol else 'mismatch' if D(v['absolute_error'])>tol*10 else 'borderline' for v in values];pred=int(status[0]=='aligned') if set(status)=={'aligned','mismatch'} else None;predictions.append(dict(item_key=x['key'],group=x['group'],operator=result['operator'],pair_id=x['pair_id'],order=x['order'],gold=x['gold'],claim_status=status,pred=pred,accepted=pred is not None,agreement=pred==x['gold'],scope='Partial numerical preference, not complete answer correctness',a_claim_key=values[0]['key'],b_claim_key=values[1]['key']))
 audit=metamorphic_audit();out=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Outcome-informed development prototype; no held-out or primary-model claim',new_api_cost=0,canonical_questions=len(questions),source_families=len(set(questions.values())),parsed_questions=len(compiled),parsed_families=len({x['group'] for x in compiled}),presentations_with_parsed_question=len(predictions),unique_answers=len(answers),recognized_final_claims=sum(x['claim']['value'] is not None for x in answers.values()),partial_decisions=sum(x['accepted'] for x in predictions),partial_decision_agreement=sum(x['agreement'] for x in predictions if x['accepted'])/max(1,sum(x['accepted'] for x in predictions)),metamorphic_audit=audit,operators=compiled,claim_extractor_caveat='Final-line numeric extraction is a heuristic inspected after source layouts. Scalar alignment does not establish reasoning correctness, complete task coverage or an answer preference. No gold labels changed.')
 (O/'metrics.json').write_text(json.dumps(out,indent=2));(O/'answer_claims.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in answers.values()));(O/'partial_predictions.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in predictions));print(json.dumps({k:v for k,v in out.items() if k!='operators'},indent=2))
if __name__=='__main__':main()
