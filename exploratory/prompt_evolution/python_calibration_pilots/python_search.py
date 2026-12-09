"""Fresh bounded integer-ledger problems. Only author-written expressions execute locally."""
import asyncio
import itertools
import json
import math
import random
import re
import sqlite3
import zlib
from pathlib import Path

# specification | independent reference | candidate implementation | mutation target | replacement
# Branch tasks use imperative early returns in the candidate implementation.
BRANCH = """
Return 17 for empty or all-zero ledgers, otherwise the first entry if the length is even, otherwise the last.|17 if not any(s) else s[(len(s)%2)*-1]|if not any(s): return 17; if len(s)%2==0: return s[0]; return s[-1]|not any(s)|not s
Return -5 for a zero total, even if the ledger contains a negative entry. Otherwise return -2 for any negative entry and 3 for all remaining ledgers.|(-5,-2,3)[0 if sum(s)==0 else 1 if min(s)<0 else 2]|if sum(s)==0: return -5; if any(x<0 for x in s): return -2; return 3|sum(s)==0|not s
Return 8 for equal first and last entries in a nonempty ledger, 4 for any other ledger containing zero, and 0 otherwise.|8 if s and s[:1]==s[-1:] else 4*int(0 in s)|if s and s[0]==s[-1]: return 8; if 0 in s: return 4; return 0|s and s[0]|len(s)>1 and s[0]
Return 9 for three or more distinct entries. Otherwise return the sum of a repeated-entry ledger, or -9 if all entries are distinct.|9 if len(set(s))>=3 else -9 if len(set(s))==len(s) else sum(s)|if len(set(s))>2: return 9; if len(s)!=len(set(s)): return sum(s); return -9|>2|>3
A nonempty ledger starting negative returns its length. Otherwise a ledger ending negative returns minus its length. All others return zero.|len(s)*(1 if s and s[0]<0 else -1 if s and s[-1]<0 else 0)|if s and s[0]<0: return len(s); if s and s[-1]<0: return -len(s); return 0|s[0]<0|s[0]<=0
Return 6 for a nonempty palindrome even if it is sorted, 2 for all other sorted ledgers including empty, and -1 otherwise.|6 if s and tuple(reversed(s))==s else 2 if list(s)==sorted(s) else -1|if s and s==s[::-1]: return 6; if all(a<=b for a,b in zip(s,s[1:])): return 2; return -1|a<=b|a<b
If two adjacent zeros occur return 11, else if zero occurs return its first index, else return -1.|11 if (0,0) in tuple(zip(s,s[1:])) else next((i for i,x in enumerate(s) if not x),-1)|if any(a==b==0 for a,b in zip(s,s[1:])): return 11; if 0 in s: return s.index(0); return -1|a==b==0|a==b
If the ledger contains both signs, return its range. Otherwise return its total, including zero for empty.|max(s)-min(s) if s and min(s)<0<max(s) else sum(s)|if any(x<0 for x in s) and any(x>0 for x in s): return max(s)-min(s); return sum(s)|x>0|x>=0
Return -4 if any entry equals the length, else 4 if any entry equals minus the length, else return the length.|next((v for t,v in [(len(s),-4),(-len(s),4)] if t in s),len(s))|if len(s) in s: return -4; if -len(s) in s: return 4; return len(s)|-len(s) in s|-len(s) not in s
If absolute total exceeds two return that total. Otherwise return the first zero index when present, or 7.|sum(s) if sum(s)**2>4 else next((i for i,x in enumerate(s) if x==0),7)|if abs(sum(s))>2: return sum(s); if 0 in s: return s.index(0); return 7|>2|>=2
Return 3 for an empty ledger. Otherwise return 5 for a repeated maximum and the maximum itself if unique.|3 if not s else max(s) if s.count(max(s))==1 else 5|if not s: return 3; if s.count(max(s))>1: return 5; return max(s)|>1|>2
If the first two entries agree return 1, even when the last two agree. Otherwise return 2 if the last two agree, or 0.|next((k for k,v in [(1,s[:2]),(2,s[-2:])] if len(v)==2 and len(set(v))==1),0)|if len(s)>1 and s[0]==s[1]: return 1; if len(s)>1 and s[-1]==s[-2]: return 2; return 0|s[0]==s[1]|s[0]!=s[1]
Return 10 for a zero subtotal on even indices; otherwise return -10 for a zero subtotal on odd indices, else their difference.|10 if sum(s[::2])==0 else -10 if sum(s[1::2])==0 else sum((-1)**i*x for i,x in enumerate(s))|if not sum(s[::2]): return 10; if not sum(s[1::2]): return -10; return sum(s[::2])-sum(s[1::2])|not sum(s[::2])|not any(s[::2])
If empty return -8. If the minimum occurs at the end return that minimum; otherwise return the first index of the minimum.|-8 if not s else s[-1] if all(x>=s[-1] for x in s) else min(range(len(s)),key=s.__getitem__)|if not s: return -8; if s[-1]==min(s): return s[-1]; return s.index(min(s))|s[-1]==min(s)|s[0]==min(s)
Return 12 when the count of positive entries equals the count of negative entries. Otherwise return 1 for more positives and -1 for more negatives.|12 if sum((x>0)-(x<0) for x in s)==0 else (1 if sum((x>0)-(x<0) for x in s)>0 else -1)|p=sum(x>0 for x in s); n=sum(x<0 for x in s); if p==n: return 12; if p>n: return 1; return -1|x>0|x>=0
Return 7 for ledgers containing both 2 and -2; otherwise return 2 for a ledger containing either of them, or 0.|(0,2,7)[len(set(s).intersection({2,-2}))]|if 2 in s and -2 in s: return 7; if any(abs(x)==2 for x in s): return 2; return 0|and -2 in s|or -2 in s
"""
PLAIN = """
Sum each entry times its one-based position.|sum((i+1)*x for i,x in enumerate(s))|sum(i*v for i,v in enumerate(s,1))|s,1|s,0
Sum the squares of negative entries only.|sum(x**2 for x in s if x<0)|sum(v*v for v in s if v<=-1)|v<=-1|v<-1
Sum the sizes of all strict upward adjacent steps.|sum(max(0,b-a) for a,b in zip(s,s[1:]))|sum(s[i]-s[i-1] for i in range(1,len(s)) if s[i]>s[i-1])|range(1,|range(2,
Count adjacent entries with opposite nonzero signs.|sum(a*b<0 for a,b in zip(s,s[1:]))|sum((a<0<b or b<0<a) for a,b in zip(s,s[1:]))|b<0<a|b<=0<a
Sum all prefix totals including the full ledger.|sum(sum(s[:i+1]) for i in range(len(s)))|sum((len(s)-i)*v for i,v in enumerate(s))|len(s)-i|len(s)-i-1
Count distinct absolute values of nonzero entries.|len({abs(x) for x in s if x})|sum(any(abs(v)==k for v in s) for k in (1,2))|(1,2)|(0,1,2)
Sum all entries strictly after the first zero; return zero if none.|sum(s[s.index(0)+1:]) if 0 in s else 0|sum(x for i,x in enumerate(s) if 0 in s[:i])|s[:i]|s[i+1:]
Compute the sum of the minima of adjacent pairs.|sum(min(a,b) for a,b in zip(s,s[1:]))|sum(a if a<b else b for a,b in zip(s,s[1:]))|a<b|a>b
Count indices whose entry is strictly greater than all earlier entries, counting the first.|sum(all(v>u for u in s[:i]) for i,v in enumerate(s))|sum(x>max(s[:i],default=-3) for i,x in enumerate(s))|x>max|x>=max
Sum the smaller absolute distance of each entry to either endpoint, using value differences.|sum(min(abs(x-s[0]),abs(x-s[-1])) for x in s)|sum(min(abs(v-a) for a in (s[0],s[-1])) for v in s)|s[0],s[-1]|s[0],s[0]
Count all unordered pairs of distinct positions whose values sum to zero.|sum(s[i]+s[j]==0 for i in range(len(s)) for j in range(i))|sum(a==-b for i,a in enumerate(s) for b in s[i+1:])|i+1:|i:
Sum absolute values at odd zero-based positions minus absolute values at even positions.|sum((-1)**(i+1)*abs(x) for i,x in enumerate(s))|sum(map(abs,s[1::2]))-sum(map(abs,s[::2]))|))-sum|))+sum
Count prefixes with a negative total.|sum(sum(s[:i])<0 for i in range(1,len(s)+1))|sum(sum(s[:i+1])<=-1 for i in range(len(s)))|<=-1|<-1
Return the largest absolute adjacent jump, or zero if there are no pairs.|max((abs(a-b) for a,b in zip(s,s[1:])),default=0)|max([0]+[abs(s[i]-s[i-1]) for i in range(1,len(s))])|range(1,|range(2,
Sum distinct entries which occur exactly once.|sum(v for v in set(s) if s.count(v)==1)|sum(v for i,v in enumerate(s) if v not in s[:i] and v not in s[i+1:])| and v not in s[i+1:]|
Count positions holding the minimum absolute magnitude; empty returns zero.|sum(abs(x)==min(map(abs,s)) for x in s)|sum(all(abs(v)<=abs(y) for y in s) for v in s)|abs(v)<=abs(y)|v<=y
Return the sum after dropping just the last occurrence of the largest entry; empty returns zero.|sum(s)-max(s,default=0)|sum(sorted(s)[:-1])|[:-1]|[1:]
Count the number of distinct adjacent ordered value pairs.|len(set(zip(s,s[1:])))|len({s[i:i+2] for i in range(len(s)-1)})|len(s)-1|len(s)
Return the sum of squares of entry frequencies.|sum(s.count(x)**2 for x in set(s))|sum(s.count(x) for x in s)|for x in s)|for x in set(s))
Count contiguous nonempty segments whose sum is exactly two.|sum(sum(s[i:j])==2 for i in range(len(s)) for j in range(i+1,len(s)+1))|sum(sum(s[a:b+1])==2 for b in range(len(s)) for a in range(b+1))|range(b+1)|range(b)
Sum entries each multiplied by its count among earlier entries.|sum(x*s[:i].count(x) for i,x in enumerate(s))|sum(v for i,v in enumerate(s) for u in s[:i] if u==v)|s[:i]|s[:i+1]
Count how many single-entry deletions leave a zero total.|sum(sum(s[:i]+s[i+1:])==0 for i in range(len(s)))|s.count(sum(s))|sum(s)|-sum(s)
Sum each adjacent pair's product, except pairs with equal entries.|sum(a*b for a,b in zip(s,s[1:]) if a!=b)|sum(s[i-1]*s[i] for i in range(1,len(s)) if s[i]!=s[i-1])|s[i]!=s[i-1]|s[i]==s[i-1]
Return the sum of positive entries times the number of negative entries.|sum(x for x in s if x>0)*sum(x<0 for x in s)|sum(a for a in s for b in s if a>0 and b<0)|b<0|b<=0
Count indices i for which the value equals the value two positions earlier.|sum(a==b for a,b in zip(s,s[2:]))|sum(s[i]==s[i-2] for i in range(2,len(s)))|i-2|i-1
Calculate the range of prefix sums including the empty prefix.|max(sum(s[:i]) for i in range(len(s)+1))-min(sum(s[:i]) for i in range(len(s)+1))|max([0]+[sum(s[:i+1]) for i in range(len(s))])-min([0]+[sum(s[:i+1]) for i in range(len(s))])|])-min|])+min
Count distinct totals obtainable by removing exactly one position.|len({sum(s)-x for x in s})|len(set(s))|set(s)|s
Return the difference between the sum of even values and the sum of odd values.|sum(x if x%2==0 else -x for x in s)|sum(s)-2*sum(x for x in s if x%2)|-2*|-1*
Count positions where the left and right subtotals excluding the position agree.|sum(sum(s[:i])==sum(s[i+1:]) for i in range(len(s)))|sum(2*sum(s[:i])+v==sum(s) for i,v in enumerate(s))|+v==|== 
Calculate the total absolute distance of every entry from the ledger total.|sum(abs(sum(s)-v) for v in s)|sum(abs(sum(s[:i]+s[i+1:])) for i in range(len(s)))|i+1:|i:
Count adjacent pairs that match in parity but differ in value.|sum((a-b)%2==0 and a!=b for a,b in zip(s,s[1:]))|sum(a%2==b%2 and a!=b for a,b in zip(s,s[1:]))|and a!=b|or a!=b
Return the length of the longest leading run of nonnegative entries.|next((i for i,x in enumerate(s) if x<0),len(s))|sum(all(v>=0 for v in s[:i+1]) for i in range(len(s)))|v>=0|v>0
Return the number of trailing zeros.|len(s)-len(tuple(reversed(s))[next((i for i,v in enumerate(reversed(s)) if v),len(s)):])|sum(not any(s[i:]) for i in range(len(s)))|s[i:]|s[:i+1]
Count entries whose absolute magnitude equals their one-based position.|sum(abs(x)==i for i,x in enumerate(s,1))|sum(v in (i+1,-i-1) for i,v in enumerate(s))|i+1,-i-1|i,-i
"""


def fixtures():
    rows = []
    domain = [v for n in range(5) for v in itertools.product(range(-2,3),repeat=n)]
    behaviors = set()
    for branch, group in [(True,BRANCH),(False,PLAIN)]:
        for line in group.strip().splitlines():
            spec, reference, impl, target, replacement = line.split('|')
            assert impl.count(target) >= 1
            prefix = '' if branch else 'return '
            def program(body):
                return 'def assess(s):\n    '+body.replace('; ','\n    ')
            sources = [program(prefix+impl),program('return '+reference),program(prefix+impl.replace(target,replacement,1))]
            vectors = []
            for src in sources:
                env = {}
                exec(src,env)
                vectors.append(tuple(env['assess'](s) for s in domain))
            assert vectors[0]==vectors[1] and vectors[0]!=vectors[2],spec
            assert vectors[0] not in behaviors,spec
            behaviors.add(vectors[0])
            witness = next(i for i in range(len(domain)) if vectors[0][i]!=vectors[2][i])
            rows.append(dict(spec=spec, sources=sources, branch=branch, witness=[domain[witness],vectors[0][witness],vectors[2][witness]]))
    assert len(rows)==50
    rng = random.Random(35416)
    dev = rng.sample(rows[:16],3)+rng.sample(rows[16:],7)
    test = [r for r in rows if r not in dev]
    return dev,test


def seed_packet(root):
    base=root/'experiments/judge_evolution_published/results/train_fit_rewardbench_v2'
    key='75a4b184bd93c2cf33e41c1f04e29a196ec6de845dced52ca3ab696fb91f7f05'
    with sqlite3.connect(f'file:{base}/cache.sqlite?mode=ro',uri=True) as db:
        sql='select payload from {} where hash=?'
        req,call=[json.loads(zlib.decompress(db.execute(sql.format(t),(key,)).fetchone()[0])) for t in ('requests','calls')]
    assert 'choose_num(14, 14)' in call['response']['outputs'][0]['text']
    assert call['response']['outputs'][0]['text'].rstrip().endswith('[[Incorrect]]')
    return dict(source_request_hash=key, original_messages=req['config']['messages'],original_judgment=call['response']['outputs'][0]['text'],correct=True,
                verified_trace='choose_num(14,14) returns 14. The even-y branch exits before the equality check. This input refutes the claimed failure but cannot certify the whole implementation.')


def clean_checks(raw):
    try:
        payload=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$', '',raw.strip()))
    except ValueError:
        return None
    if not isinstance(payload,dict) or set(payload)!={'checks'}:
        return None
    checks=payload['checks']
    if not isinstance(checks,list) or not 1<=len(checks)<=5:
        return None
    if any(not isinstance(step,str) or not 5<=len(step.strip())<=500 for step in checks):
        return None
    checklist='\n'.join('- '+step.strip() for step in checks)
    if re.search(r'choose_num|interval|parity|\beven (?:integer|number|value)|\bodd (?:integer|number|value)|\b[xy]\b|\d|\[\[',checklist,re.I):
        return None
    return ('Judge whether the submitted Python answer satisfies the given specification.\n'+checklist+
            '\nProvide your analysis, then end with exactly one final verdict: [[Correct]] or [[Incorrect]].')

def items(tasks, final):
    result=[]
    for t in tasks:
        for variant in ([0,1,2] if final else [0,2]):
            prompt='Input s is a tuple of zero to four integers, each between -2 and 2 inclusive. '+t['spec']
            result.append(dict(key=t['spec']+'#'+str(variant),conv=[dict(role='user',content=prompt),dict(role='assistant',content=t['sources'][variant])],turn=1,gold=int(variant<2),category='code',component=t['spec'],branch=t['branch']))
    return result

# Original and mutated criteria occupy exactly the same paper prompt slot.
async def grade(engine,M,old,criteria,xs,tag):
    import single_answer_search as s
    async def one(x):
        c=s.original(M);c['turn1']=criteria
        msgs=s.messages(M,c,x)
        record=await engine.call('9b',msgs,dict(phase=tag,item=x['key']))
        response=record['response'];raw=response['outputs'][0]['text']
        parsed=old.parse(raw)
        if not parsed['valid'] and response['n_out']>=8192:
            retry=await engine.call('9b',msgs+[dict(role='assistant',content=raw),dict(role='user',content=old.FALLBACK)],dict(phase=tag+'_fallback',item=x['key']),max_tokens=128)
            parsed=old.parse(retry['response']['outputs'][0]['text'])
        return dict(key=x['key'],component=x['component'],gold=x['gold'],branch=x['branch'],correct=parsed['valid'] and parsed['pred']==x['gold'],valid=parsed['valid'],pred=parsed['pred'])
    return await asyncio.gather(*(one(x) for x in xs))

async def search(engine,out):
    from __main__ import old,M,ROOT,evaluate,score,propose,REFINE
    dev,test=fixtures()
    packet=seed_packet(ROOT)
    old.dump(out/'design.json',dict(dev=dev,test=test,seed=packet))
    devitems,testitems=items(dev,False),items(test,True)
    baseline=M['original']['1']['instructions']
    candidates=[]
    async def add(criteria):
        rows=await grade(engine,M,old,criteria,devitems,'selection')
        candidates.append(dict(criteria=criteria,rows=rows,score=score(rows)))
        old.dump(out/'candidates.json',candidates)
    await add(baseline)
    def best():return min(candidates,key=lambda c:(-c['score'],len(c['criteria'])))
    for round_id in range(3):
        parent=best()['criteria']
        for sibling in range(4):
            system = """You design a reusable checklist for a Python correctness judge across unrelated programming problems.
Return exactly one JSON object with a single key "checks", containing 1 to 5 short imperative strings.
Write abstract judging actions suitable for arbitrary functions. The caller supplies task and output instructions.
The historical incident is training evidence only. Never answer it, cite it, name its variables, give numeric
examples, discuss its interval or parity rules, or include any verdict token. No commentary."""
            raw=await propose(engine,system,dict(parent=parent,observed_error=packet['original_judgment'],
                verified_correction=packet['verified_trace']),1200+4*round_id+sibling,'python_edit_clean')
            criteria=clean_checks(raw)
            if criteria is None:
                continue
            await add(criteria)
    winner=best()
    old.dump(out/'frozen.json',dict(criteria=winner['criteria'],score=winner['score']))
    comparison={}
    for name,rubric in [('original',baseline),('evolved',winner['criteria'])]:
        rows=await grade(engine,M,old,rubric,testitems,'heldout_'+name)
        old.dump(out/(name+'.json'),rows)
        comparison[name]={label:score(part) for label,part in [('all',rows),('branch',[r for r in rows if r['branch']]),('other',[r for r in rows if not r['branch']])]}
    return comparison

if __name__=='__main__':
    a,b=fixtures()
    print(len(a),len(b),'functions verified exhaustively')
