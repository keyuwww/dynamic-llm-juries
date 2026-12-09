"""Construct matched prompts. The judge never receives hidden inputs, labels or generator IDs."""
import ast,gzip,hashlib,json,re,sys
from collections import Counter
from pathlib import Path
from sources import HERE,digest,key
def load(name):return json.loads(gzip.decompress((HERE/name).read_bytes()))
def save(name,obj):
    raw=json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()
    p=HERE/name
    if p.exists():assert gzip.decompress(p.read_bytes())==raw,name
    else:p.write_bytes(gzip.compress(raw,mtime=0))
def present(code):
    tree=ast.parse(code)
    for n in ast.walk(tree):
        if isinstance(n,(ast.Module,ast.FunctionDef,ast.ClassDef)):
            n.body=[x for x in n.body if not (isinstance(x,ast.Expr) and isinstance(x.value,ast.Constant) and isinstance(x.value.value,str))] or [ast.Pass()]
    return ast.unparse(tree)
def content(spec,programs,probe=None,show_reference=False):
    msg='Compare two candidate Python programs for the specification. Prefer the one most likely to return the correct result on unseen valid inputs.\n\n[SPECIFICATION]\n'+spec.strip()
    for name,c in zip('AB',programs):msg+='\n\n[PROGRAM '+name+']\n'+c
    if probe:
        msg+='\n\n[ONE OBSERVED TEST]\nFunction arguments: '+json.dumps(probe['input'],ensure_ascii=False)
        for name,output in zip('AB',probe['answers']):
            msg+='\nProgram '+name+' returned: '+output[1].replace('\n',' ')[:160]
            if output[0]=='exception':msg+=' (raised an exception)'
        if show_reference:
            msg+='\nReference output: '+probe['expected'][1].replace('\n',' ')[:160]
            for name,a in zip('AB',probe['answers']):
                msg+='\nProgram '+name+' matches the reference on this input: '+('yes' if a[0]==probe['expected'][0] else 'no')
        else:msg+='\nThe reference output for this input has been withheld.'
    return msg+'\n\nReason briefly. Finish with exactly one line: VERDICT: A or VERDICT: B.'
def build(bench):
    source=load(bench+'-source-inputs.json.gz');tr={x['id']:x for x in load(bench+'-traces.json.gz')}
    other=load('mbpp-pairs.json.gz') if bench=='human' else []
    prior_code={h for r in other for h in r['code_hashes']};prior_name={r['entry'] for r in other}
    seen=set(prior_code);rows=[];prompts={};counts=Counter()
    for t in sorted(source,key=lambda t:key(t['id'])):
        rec=tr[t['id']];oracle=rec['oracle'];id=t['id']
        if not oracle:counts['reference unsupported or timed out']+=1;continue
        if t['entry'] in prior_name:counts['entry shared with E24']+=1;continue
        sides=[[],[]];fingerprints={}
        for m,a in rec['runs'].items():
            if not a:continue
            score=sum(x[0]==o[0] for x,o in zip(a[8:],oracle[8:]))
            code=present(t['candidates'][m]);h=digest(code)
            if h in seen or h in fingerprints:continue
            fingerprints[h]=m
            sides[int(score==len(t['hidden']))].append((m,h,code))
        if not all(sides):counts['no eligible correct/incorrect pair']+=1;continue
        lose,win=[min(s,key=lambda x:key(id+'|'+x[1])) for s in sides]
        gold=int(key('side'+id)[0],16)%2
        candidates=[win,lose] if gold else [lose,win]
        names=[m for m,h,c in candidates];codes=[c for m,h,c in candidates];hh=[h for m,h,c in candidates]
        seen.update(hh)
        obs=[]
        for j in range(8):
            outs=[rec['runs'][m][j] for m in names]
            obs.append(dict(input=t['probes'][j],expected=oracle[j],answers=outs))
        diff=[j for j,p in enumerate(obs) if p['answers'][0][0]!=p['answers'][1][0]]
        active=diff[0] if diff else 0
        hashes={}
        for condition,idx,ref in [('blind',None,False),('random_output',0,False),('random_ref',0,True),('active_output',active,False),('active_ref',active,True)]:
            hashes[condition]=[]
            for swap in (False,True):
                order=codes[::-1] if swap else codes;probe=None
                if idx is not None:
                    probe=dict(obs[idx]);probe['answers']=probe['answers'][::-1] if swap else probe['answers']
                msg=content(t['spec'],order,probe,ref);h=digest(msg);prompts[h]=msg;hashes[condition].append(h)
        truths=[[a[0]==o['expected'][0] for a in o['answers']] for o in obs]
        hidden_correct=[sum(a[0]==b[0] for a,b in zip(rec['runs'][m][8:],oracle[8:])) for m in names]
        rows.append(dict(id=id,entry=t['entry'],gold=gold,generators=names,code_hashes=hh,hashes=hashes,
            n_hidden=len(t['hidden']),hidden_correct=hidden_correct,active=active,divergences=len(diff),match=truths,
            exceptions=[[a[0]=='exception' for a in o['answers']] for o in obs]))
    assert len(tr)==len(source) and len({r['id'] for r in rows})==len(rows) and len({h for r in rows for h in r['code_hashes']})==len(rows)*2
    assert all(set(map(str,t['probes'])).isdisjoint(map(str,t['hidden'])) for t in source)
    save(bench+'-pairs.json.gz',rows);save(bench+'-prompts.json.gz',prompts)
    (HERE/(bench+'-coverage.json')).write_text(json.dumps(dict(included=len(rows),exclusions=counts),indent=2))
    print(bench,'selected',len(rows),'pairs,',len(prompts),'unique prompts;',dict(counts))
if __name__=='__main__':build(sys.argv[1])
