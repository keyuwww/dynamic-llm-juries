"""Offline cash-flow checks and a reusable verified-contrast curriculum scaffold.

No language-model calls or new accuracy claims. Standard numerical methods, not
an automatically discovered procedure. Examples from the primary set are post hoc.
"""
import json,math,random,hashlib,sys
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
from scipy.optimize import brentq
H=Path(__file__).parent;sys.path.insert(0,str(H))
from cashflow_operators import bond_yield,mortgage,discounted_payback,margin_call
O=H/'cashflow_operators';O.mkdir(exist_ok=True)
def serial(x):
    if isinstance(x,D):return str(x)
    raise TypeError(type(x).__name__)
def rounded(x):return D(str(x)).quantize(D('.01'),rounding=ROUND_HALF_UP)
def close(a,b,tol=1e-7):
    assert math.isclose(float(a),float(b),rel_tol=tol,abs_tol=tol),(a,b)
rng=random.Random(90261);checks=[];curriculum=[];rejected=0
def add(kind,i,facts,correct,wrong,error,question,assumptions):
    correct,wrong=rounded(correct),rounded(wrong)
    if correct==wrong:return
    curriculum.append(dict(id=f'{kind}-{i:03d}',concept_group=kind,question=question,facts=facts,correct=str(correct),distractor=str(wrong),distractor_error=error,assumptions=assumptions,source='Programmatically generated synthetic curriculum, not model-generated or trained on in this sprint',split_warning='Numeric cases do not constitute independent concept generalization. Split concepts/templates and real source groups separately.'))
for i in range(200):
    years=rng.randint(1,30);coupon=rng.randint(0,1200)/100;true_y=rng.randint(50,1800)/10000
    # Independent float cash-flow fixture supplies price, not the tested solver.
    p=sum(coupon/(1+true_y)**t for t in range(1,years+1))+100/(1+true_y)**years
    out=bond_yield(price=str(p),coupon_percent=coupon,years=years)
    other=brentq(lambda y:sum(coupon/(1+y)**t for t in range(1,years+1))+100/(1+y)**years-p,0,1,xtol=1e-14)
    close(out['yield_fraction'],true_y);close(out['yield_fraction'],other)
    # Reconstructed price and monotonic price sensitivity are separate invariants.
    lower_price=bond_yield(price=str(p*.99),coupon_percent=coupon,years=years)
    assert lower_price['yield_fraction']>out['yield_fraction']
    checks.append(dict(operator='bond_yield',case=i,independent_float_and_brentq=True,price_monotonic=True))
    add('annual_bond_yield',i,dict(price=p,coupon_percent=coupon,years=years,par=100),out['yield_percent'],coupon/p*100,'Confuses current yield with yield to maturity',f'For a bond with par100, annual coupon {coupon}%, maturity {years} years and clean price {p:.12f}, find annual yield to maturity as a percentage.','Annual fixed coupon and compounding; no optionality or accrued interest; use the unrounded fact value in structured execution.')

    principal=rng.randint(10000,1000000);apr=rng.randint(100,1000)/100;years=rng.randint(1,40)
    out=mortgage(principal=principal,annual_rate_percent=apr,years=years)
    r=apr/1200;n=years*12;float_payment=principal*r/(1-(1+r)**(-n));balance=float(principal);sum_interest=0
    for t in range(n):interest=balance*r;sum_interest+=interest;balance+=interest-float_payment
    close(out['payment'],float_payment);close(out['total_interest'],sum_interest);assert abs(balance)<1e-5
    close(out['first_principal']+out['first_interest'],out['payment'])
    checks.append(dict(operator='mortgage',case=i,independent_payment_and_balance_ledger=True))
    add('mortgage_first_principal',i,dict(principal=principal,annual_rate_percent=apr,years=years,payments_per_year=12),out['first_principal'],out['first_interest'],'Confuses interest with principal component',f'A fixed-rate {years}-year mortgage has principal {principal} and nominal APR {apr}%. Payments are monthly at period end. How much of the first payment reduces principal?','No fees, prepayment or interest-only period; monthly APR/12; distinguish balance reduction from interest.')

    first=rng.randint(20000,200000);g=rng.randint(0,1500)/100;discount=rng.randint(100,1200)/100;periods=rng.randint(5,15);initial=first*rng.randint(20,50)/10
    out=discounted_payback(initial=initial,first_cashflow=first,growth_percent=g,discount_percent=discount,periods=periods)
    floats=[first*(1+g/100)**t/(1+discount/100)**(t+1) for t in range(periods)]
    totals=[];s=0
    for z in floats:s+=z;totals.append(s)
    crossing=next((t for t,z in enumerate(totals,1) if z>=initial),None)
    assert out['whole_year']==crossing;close(out['flows'][-1]['cumulative'],s)
    if crossing is not None:
        previous=totals[crossing-2] if crossing>1 else 0
        fractional=crossing-1+(initial-previous)/floats[crossing-1]
        close(out['interpolated_years'],fractional)
        ordinary=discounted_payback(initial=initial,first_cashflow=first,growth_percent=g,discount_percent=0,periods=periods)
        assert ordinary['interpolated_years']<=out['interpolated_years']
        add('discounted_payback',i,dict(initial=initial,first_cashflow=first,growth_percent=g,discount_percent=discount,periods=periods),out['interpolated_years'],ordinary['interpolated_years'],'Ignores time value of money',f'An initial outlay of {initial} produces year-one cash flow {first}, growing {g}% annually for {periods} total years. Discount at {discount}%. Find discounted payback with linear interpolation in the recovery year.','End-year cash flows; first year is included in periods; linear fractional-year convention explicitly supplied.')
    checks.append(dict(operator='discounted_payback',case=i,independent_cashflow_sum_and_crossing=True))

    value=rng.randint(10000,1000000);im=rng.randint(40,80);mm=rng.randint(15,im-5)
    out=margin_call(initial_stock_value=value,initial_margin_percent=im,maintenance_margin_percent=mm)
    debt=value*(1-im/100);threshold=debt/(1-mm/100)
    close(out['threshold_stock_value'],threshold);close(out['maintenance_fraction'],mm/100)
    assert out['threshold_stock_value']<=D(value)
    checks.append(dict(operator='margin_call',case=i,independent_equity_equation=True))
    add('margin_call',i,dict(initial_stock_value=value,initial_margin_percent=im,maintenance_margin_percent=mm),out['threshold_stock_value'],value*mm/100,'Applies maintenance percentage to original stock value',f'Long stock originally worth {value} is bought with {im}% initial equity and fixed borrowing. With maintenance margin {mm}%, at what stock value is maintenance first reached?','No interest, dividends, fees, short positions or other collateral; equity fraction=(stock value-debt)/stock value.')

# Standard corner cases, including zero rates and unsupported inputs.
assert mortgage(principal=1200,annual_rate_percent=0,years=1)['payment']==100
assert bond_yield(price=100,coupon_percent=0,years=2)['yield_fraction']<D('1e-45')
assert not discounted_payback(initial=1000,first_cashflow=1,growth_percent=0,discount_percent=1,periods=5)['recovered']
bad=[(bond_yield,dict(price=-1,coupon_percent=5,years=3)),(bond_yield,dict(price=200,coupon_percent=5,years=3)),(bond_yield,dict(price=100,coupon_percent=5,years=3.5)),(mortgage,dict(principal=0,annual_rate_percent=5,years=30)),(mortgage,dict(principal=1000,annual_rate_percent='NaN',years=30)),(mortgage,dict(principal=1000,annual_rate_percent=5,years=30,payments_per_year=0)),(discounted_payback,dict(initial=100,first_cashflow=10,growth_percent=2,discount_percent=-100,periods=5)),(margin_call,dict(initial_stock_value=1000,initial_margin_percent=40,maintenance_margin_percent=50))]
for fn,args in bad:
    try:fn(**args)
    except ValueError:rejected+=1
    else:raise AssertionError('Unsupported contract accepted')
examples=[dict(source_group='630f8662',status='Already inspected primary source; post-hoc structured operator demonstration',manual_inputs=dict(price=102.55,coupon_percent=3.5,years=3),output=bond_yield(price=102.55,coupon_percent=3.5,years=3)),dict(source_group='630f8662',status='Already inspected primary source; post-hoc structured operator demonstration',manual_inputs=dict(price=122.4,coupon_percent=7.25,years=5),output=bond_yield(price=122.4,coupon_percent=7.25,years=5)),dict(source_group='87b3d75d',status='Already inspected primary source; manual 900000×70%=630000 principal extraction',manual_inputs=dict(principal=630000,annual_rate_percent=5.5,years=30),output=mortgage(principal=630000,annual_rate_percent=5.5,years=30)),dict(source_group='337b80f8',status='Already inspected primary source; assumes first year plus five subsequent growth years, six periods total',manual_inputs=dict(initial=500000,first_cashflow=100000,growth_percent=7,discount_percent=3,periods=6),output=discounted_payback(initial=500000,first_cashflow=100000,growth_percent=7,discount_percent=3,periods=6)),dict(source_group='3c770bd0',status='Already inspected primary source; post-hoc structured operator demonstration',manual_inputs=dict(initial_stock_value=200000,initial_margin_percent=40,maintenance_margin_percent=30),output=margin_call(initial_stock_value=200000,initial_margin_percent=40,maintenance_margin_percent=30))]
(O/'examples.json').write_text(json.dumps(examples,indent=2,default=serial))
(O/'curriculum.jsonl').write_text(''.join(json.dumps(x,default=serial)+'\n' for x in curriculum))
result=dict(numeric_fixture_cases=len(checks),supported_operators=4,independent_implementation='Float/brentq bond solve, float mortgage recurrence, explicit discounted-flow summation and independent margin-equity algebra',unsupported_contract_rejections=rejected,corner_cases=3,synthetic_verified_contrasts=len(curriculum),new_api_calls=0,new_api_cost=0,new_training_runs=0,model_accuracy_measured=False,native_extraction_measured=False,primary_unchanged=True,code_sha256=hashlib.sha256((H/'cashflow_operators.py').read_bytes()).hexdigest(),limits=['Manually structured inputs; no native extraction or answer-claim matching evaluated','Arithmetic fixtures do not test semantic interpretation, accounting standards or full response quality','Repeated numbers from four templates do not establish concept or source generalization','Counterfactual examples are a curriculum scaffold; no evidence yet that training on them improves a judge','Primary-source examples are post hoc and cannot be reused as untouched evaluation'])
(O/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
