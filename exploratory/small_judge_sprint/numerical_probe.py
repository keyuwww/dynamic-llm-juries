"""Controlled numerical judging probe. Explicit formulas; new numbers; no financial-rule claims.
Development transfer probe, not a substitute for human-labeled BFF or locked test.
"""
import json,random,math,sys
from decimal import Decimal,localcontext,ROUND_HALF_EVEN
from pathlib import Path
H=Path(__file__).parent;sys.path.insert(0,str(H));from calculator import arithmetic
D=Decimal
TEMPLATES=[
 ('compound_value','p*(1+r)**n',lambda v:v['p']*(1+v['r'])**v['n']),
 ('annuity_value','c*(1-(1+r)**(-n))/r',lambda v:v['c']*(1-(1+v['r'])**(-v['n']))/v['r']),
 ('loan_payment','p*r/(1-(1+r)**(-n))',lambda v:v['p']*v['r']/(1-(1+v['r'])**(-v['n']))),
 ('basic_eps','(income-dividend)/shares',lambda v:(v['income']-v['dividend'])/v['shares']),
 ('total_return','(sale-purchase+dividend)/purchase*100',lambda v:(v['sale']-v['purchase']+v['dividend'])/v['purchase']*100),
 ('weighted_return','wone*rone+wtwo*rtwo+(1-wone-wtwo)*rthree',lambda v:v['wone']*v['rone']+v['wtwo']*v['rtwo']+(1-v['wone']-v['wtwo'])*v['rthree']),
 ('coverage_rate','cashflow/(debt*coverage)*100',lambda v:v['cashflow']/(v['debt']*v['coverage'])*100),
 ('bond_value','coupon*(1-(1+r)**(-n))/r+face/(1+r)**n',lambda v:v['coupon']*(1-(1+v['r'])**(-v['n']))/v['r']+v['face']/(1+v['r'])**v['n']),
 ('risk_ratio','(portfolio-riskfree)/sigma',lambda v:(v['portfolio']-v['riskfree'])/v['sigma']),
 ('profitability_product','margin*turnover*leverage*100',lambda v:v['margin']*v['turnover']*v['leverage']*100)]
def prepare():
 out=H/'numerical_probe';out.mkdir(exist_ok=True);path=out/'manifest.json'
 if path.exists():print('Frozen numerical probe already exists');return
 rng=random.Random(19783);pairs=[]
 for name,expression,fn in TEMPLATES:
  for i in range(8):
   def dec(lo,hi,scale=100):return D(rng.randint(lo,hi))/scale
   v=dict(p=D(rng.randint(10000,200000)),r=dec(225,1150,10000),n=D(rng.randint(8,35)),c=D(rng.randint(1000,15000)),income=D(rng.randint(1000000,7000000)),dividend=D(rng.randint(10000,90000)),shares=D(rng.randint(100000,1000000)),sale=dec(10000,30000),purchase=dec(10000,20000),wone=dec(10,40),wtwo=dec(10,40),rone=dec(200,2000),rtwo=dec(200,2000),rthree=dec(200,2000),cashflow=D(rng.randint(1000000,9000000)),debt=D(rng.randint(50000000,200000000)),coverage=dec(115,160),coupon=D(rng.randint(25,90)),face=D(1000),portfolio=dec(900,2600,10000),riskfree=dec(100,500,10000),sigma=dec(800,2400,10000),margin=dec(500,2000,10000),turnover=dec(50,250),leverage=dec(120,400))
   names=sorted({n.id for n in __import__('ast').walk(__import__('ast').parse(expression,mode='eval')) if isinstance(n,__import__('ast').Name)});v={k:v[k] for k in names}
   with localcontext() as ctx:
    ctx.prec=50;value=fn(v);rounded=value.quantize(D('.01'),rounding=ROUND_HALF_EVEN)
   result=arithmetic(expression,{k:float(x) for k,x in v.items()});assert abs(result-float(value))<max(1e-6,abs(float(value))*1e-9);assert round(result,2)==float(rounded)
   shift=max(D('.01'),abs(rounded)*D(rng.choice(['.01','.025','.05']))).quantize(D('.01'));wrong=rounded+shift*(1 if i%2 else -1);assert wrong!=rounded
   question='This is a numerical checking task. Use ONLY the supplied formula and inputs; all variables are already in the units used by the formula. Compute result, rounding to exactly two decimal places.\nFormula: result = '+expression+'\nInputs:\n'+'\n'.join(k+' = '+str(x) for k,x in v.items())
   a=f'Applying the supplied formula to the stated inputs, the result rounded to two decimal places is {rounded:.2f}.';b=f'Applying the supplied formula to the stated inputs, the result rounded to two decimal places is {wrong:.2f}.'
   if rng.random()<.5:a,b=b,a;gold=0
   else:gold=1
   pid=f'{name}-{i:02d}'
   for order in [0,1]:pairs.append(dict(bench='numerical_probe',key=pid+('|ab' if order==0 else '|ba'),pair_id=pid,group=name,order=order,question=question,a=a if order==0 else b,b=b if order==0 else a,gold=gold if order==0 else 1-gold,formula=expression,bindings={k:str(x) for k,x in v.items()},exact_result=str(value),correct_rounded=str(rounded),perturbation=str(shift)))
 path.write_text(json.dumps(dict(seed=19783,items=pairs,template_count=len(TEMPLATES),pair_count=80,part='development_transfer_probe',grounding='Explicit formula in every question; Decimal calculation cross-checked by bounded float AST. Not an independent finance-knowledge benchmark.',tool_baseline='A structured parser applying the supplied expression solves this construction without an LLM; this does not generalize automatically to free-form finance questions.'),indent=2));print('Saved',len(pairs),'presentations /',len(TEMPLATES),'formula families')
if __name__=='__main__':prepare()
