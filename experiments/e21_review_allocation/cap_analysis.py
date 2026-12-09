import json
import numpy as np
from analyze import HERE,SEEDS,read,load_model,make_rows,summarize
from policy import parse
from long_cap import plan
from risk import independent_risk
def main():
    pairs=read('pairs.json.gz');orig=load_model('qwen',pairs);copy=orig.copy();raw={'qwen':copy,'llama':load_model('llama',pairs)}
    strength=json.loads((HERE/'strength.json').read_text())
    ref={(h,s) for h,s,_ in plan()}
    extra=[json.loads(l) for l in (HERE/'long-cap.jsonl').open()]
    assert len(extra)==len(ref) and {(r['h'],r['seed']) for r in extra}==ref
    control=[];target=[]
    for r in extra:
        k=(r['h'],r['seed']);old=orig[k]
        if old['finish']=='length':
            target.append((parse(old['text']),parse(r['text']),r['finish']))
            copy[k]=r
        else:control.append((parse(old['text']),parse(r['text'])))
    stats=dict(capped=len(target),still_capped=sum(stop=='length' for a,b,stop in target),missing_before=sum(a is None for a,b,t in target),missing_after=sum(b is None for a,b,t in target),
        control_n=len(control),control_both_valid=sum(a is not None and b is not None for a,b in control),control_agree=sum(a==b and a is not None for a,b in control),cells={})
    for rot in range(3):
        df=make_rows(pairs,raw,'qwen',False,rot,strength)
        for b,g in df.groupby('bench'):stats['cells'][f'{b}/{rot}']=summarize(g,detail=True)
    stats['risk']=independent_risk(pairs,copy)
    (HERE/'cap-sensitivity.json').write_text(json.dumps(stats,indent=2,allow_nan=False))
if __name__=='__main__':main()
