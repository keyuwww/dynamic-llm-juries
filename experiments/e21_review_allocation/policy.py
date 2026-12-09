"""Policies see verdicts and a fixed tie-break hash. Gold is used only for scoring."""
import hashlib,re
from collections import Counter
PAIR=re.compile(r'VERDICT:\s*\**\s*(A|B)\b',re.I)
SINGLE=re.compile(r'VERDICT:\s*\**\s*(CORRECT|INCORRECT)\b',re.I)
STATES=['split-first','split-second','missing','agree']
def parse(text,single=False,strict=False):
    if strict:
        end=text.strip().splitlines()
        if not end:return None
        clean=end[-1].strip().replace('**','').strip()
        pat=SINGLE if single else PAIR
        m=pat.fullmatch(clean);res=m.group(1) if m else None
    else:
        hits=(SINGLE if single else PAIR).findall(text);res=hits[-1] if hits else None
    return None if not res else int(res.upper() in ('A','CORRECT'))
def canonical(two):
    a,b=two
    return [v for v in (a,None if b is None else 1-b) if v is not None]
def state(two):
    a,b=two
    if None in two:return 'missing'
    if a!=b:return 'agree'
    return 'split-first' if a else 'split-second'
def decision(votes):
    s=2*sum(votes)-len(votes)
    return .5 if s==0 else float(s>0)
def outcomes(first,second,singles,gold):
    v=canonical(first);w=canonical(second);a,b=singles
    switch=[a,a] if a is not None and b is not None and a!=b else []
    decisions=[decision(v),decision(v+w),decision(v+switch),decision(switch)]
    return [x if gold else 1-x for x in decisions]
def key(id):return hashlib.sha256(('E21-priority|'+id).encode()).hexdigest()
def group_order(s):return 0 if s.startswith('split') else 1 if s=='missing' else 2
def test():
    assert state([1,1])=='split-first' and state([1,0])=='agree'
    assert outcomes([1,1],[1,0],[0,1],1)==[.5,1,0,0]
    assert outcomes([None,None],[None,None],[1,1],0)==[.5]*4
    from itertools import product
    for a,b,c,d,e,f in product([None,0,1],repeat=6):
        assert outcomes([a,b],[c,d],[e,f],1)==outcomes([b,a],[d,c],[f,e],0)
    assert parse('text\n**VERDICT: A**',strict=True)==1 and parse('VERDICT: B\nmore',strict=True) is None
