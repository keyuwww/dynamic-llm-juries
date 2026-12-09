"""Literature-motivated comparator: infer the expected output, with candidate code concealed."""
import csv,gzip,json,sys
from pairs import HERE,load,save,digest
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from policy import parse,canonical,decision
from analyze import boot
def inventories():
    rows=load('human-pairs.json.gz');sources={t['id']:t for t in load('human-source-inputs.json.gz')};traces={t['id']:t for t in load('human-traces.json.gz')}
    keys={};texts={}
    for r in rows:
        if not r['divergences']:continue
        id=r['id'];t=sources[id];j=r['active'];s=traces[id];outputs=[s['runs'][m][j] for m in r['generators']];keys[id]=[]
        for swap in [False,True]:
            vals=outputs[::-1] if swap else outputs
            parts=[('raised '+v if h=='exception' else v) for h,v in vals]
            msg=('Given the Python function specification and one legal input, infer which proposed result is most likely correct.\n\n[SPECIFICATION]\n'+t['spec'].strip()+
               '\n\n[INPUT ARGUMENTS]\n'+json.dumps(t['probes'][j],ensure_ascii=False)+
               '\n\n[RESULT A]\n'+parts[0]+'\n\n[RESULT B]\n'+parts[1]+
               '\n\nSelect the result that best satisfies the specification. Reason briefly. Finish with exactly one line: VERDICT: A or VERDICT: B.')
            h=digest(msg);keys[id].append(h);texts[h]=msg
    return keys,texts
def extra_jobs():
    keys,texts=inventories()
    return [(h,2502,t) for h,t in sorted(texts.items())]
def prepare():
    keys,texts=inventories();save('human-oracle-pairs.json.gz',keys);save('human-oracle-prompts.json.gz',texts)
def summarize():
    ids=load('human-oracle-pairs.json.gz');p={r['id']:r for r in load('human-pairs.json.gz')}
    df=list(csv.DictReader(gzip.open(HERE/'human-decisions.csv.gz','rt')));out={}
    for m in ['qwen','llama']:
        raw={(r['h'],r['seed']):parse(r['text']) for r in map(json.loads,(HERE/('human-'+m+'-oracle.jsonl')).open())}
        assert set(raw)=={(h,2502) for hh in ids.values() for h in hh}
        rows=[r for r in df if r['judge']==m];credit=[];reference=[]
        for r in rows:
            id=r['id']
            if id not in ids:credit.append(float(r['blind']));continue
            v=decision(canonical([raw[h,2502] for h in ids[id]]));g=p[id]['gold'];credit.append(v if g else 1-v)
            a,b=p[id]['match'][p[id]['active']]
            if a!=b:reference.append(v if a else 1-v)
        out[m]=dict(accuracy=sum(credit)/len(credit),distinct=len(ids),with_single_correct_output=len(reference),
            output_accuracy_on_resolvable=sum(reference)/len(reference),contrasts={key:boot([v-float(r[key]) for v,r in zip(credit,rows)]) for key in ['blind','active_output','active_mech','active_ref']})
    (HERE/'human-oracle-results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
    if '--score' in sys.argv:summarize()
    else:prepare()
