"""Bounded cash-flow operators. Structured inputs only; no natural-language claim parsing.

Post-primary engineering prototype: examples use already-inspected finance questions.
It is not a new model evaluation or a replacement for source-label agreement.
"""
from decimal import Decimal as D, localcontext

def dec(x):
    z=D(str(x))
    if not z.is_finite() or abs(z)>D('1e15'):
        raise ValueError('Non-finite or out-of-range input')
    return z

def bond_yield(*,price,coupon_percent,years,par=100):
    """Annual fixed coupon, annual compounding, no optionality, no accrued interest.

    Supports nonnegative yields up to 100% only. A refusal is not a bad bond.
    """
    p,c,f=map(dec,[price,coupon_percent,par])
    if type(years) is not int or not 1<=years<=100 or not p>0 or not f>0 or not 0<=c<=100:
        raise ValueError('Unsupported bond contract')
    with localcontext() as ctx:
        ctx.prec=50
        cash=c*f/100
        def pv(y):
            return sum((cash/(1+y)**t for t in range(1,years+1)),D(0))+f/(1+y)**years
        lo,hi=D(0),D(1)
        if pv(lo)<p or pv(hi)>p:
            raise ValueError('Yield outside the supported bracket')
        for _ in range(180):
            mid=(lo+hi)/2
            if pv(mid)>p:lo=mid
            else:hi=mid
        y=(lo+hi)/2
        if abs(pv(y)-p)>D('1e-30'):
            raise ArithmeticError('Price reconstruction failed')
        return dict(yield_fraction=y,yield_percent=y*100,price_reconstructed=pv(y),bracket=(lo,hi))

def mortgage(*,principal,annual_rate_percent,years,payments_per_year=12):
    """Fixed rate, level end-period payments, no fees/prepayment, nominal APR/m."""
    principal,apr=map(dec,[principal,annual_rate_percent])
    if not principal>0 or not 0<=apr<=100 or type(years) is not int or not 1<=years<=100 or type(payments_per_year) is not int or not 1<=payments_per_year<=366:
        raise ValueError('Unsupported mortgage contract')
    with localcontext() as ctx:
        ctx.prec=50;n=years*payments_per_year;r=apr/100/payments_per_year
        payment=principal/n if r==0 else principal*r/(1-(1+r)**(-n))
        interest=principal*r
        return dict(payment=payment,first_interest=interest,first_principal=payment-interest,total_interest=payment*n-principal,periods=n,period_rate=r)

def discounted_payback(*,initial,first_cashflow,growth_percent,discount_percent,periods):
    """End-year flows; linear interpolation in the recovery year is an explicit convention.

    `periods` counts the first cash flow, rather than subsequent growth years.
    """
    initial,first,g,r=map(dec,[initial,first_cashflow,growth_percent,discount_percent])
    if not initial>0 or not first>0 or not -100<g<=100 or not -100<r<=100 or type(periods) is not int or not 1<=periods<=100:
        raise ValueError('Unsupported payback contract')
    with localcontext() as ctx:
        ctx.prec=50;flows=[];cumulative=D(0);fractional=None;whole=None
        for t in range(1,periods+1):
            nominal=first*(1+g/100)**(t-1);discounted=nominal/(1+r/100)**t;previous=cumulative;cumulative+=discounted
            flows.append(dict(year=t,nominal=nominal,discounted=discounted,cumulative=cumulative))
            if whole is None and cumulative>=initial:
                whole=t;fractional=D(t-1)+(initial-previous)/discounted
        return dict(recovered=whole is not None,whole_year=whole,interpolated_years=fractional,flows=flows,initial=initial)

def margin_call(*,initial_stock_value,initial_margin_percent,maintenance_margin_percent):
    """Long stock, fixed debt, no interest, no fees, no other collateral."""
    value,initial,maintenance=map(dec,[initial_stock_value,initial_margin_percent,maintenance_margin_percent])
    if not value>0 or not 0<maintenance<initial<=100:
        raise ValueError('Unsupported margin contract')
    with localcontext() as ctx:
        ctx.prec=50;debt=value*(1-initial/100);threshold=debt/(1-maintenance/100)
        return dict(debt=debt,threshold_stock_value=threshold,equity_at_threshold=threshold-debt,maintenance_fraction=(threshold-debt)/threshold)
