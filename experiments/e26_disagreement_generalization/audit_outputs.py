"""Independent raw-record and label-direction audit. No inference or paid requests."""
import collections,gzip,hashlib,json,re,sys,unicodedata
from pathlib import Path
HERE=Path(__file__).resolve().parent

def main():
    load=lambda p:json.loads(gzip.decompress(p.read_bytes()))
    pairs=load(HERE/'pairs.json.gz');prompts=load(HERE/'prompts.json.gz')
    def norm(t):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',t).casefold()))
    questions=[norm(p['question']) for p in pairs];answers=[norm(p[k]) for p in pairs for k in ['winner','loser']]
    assert len(questions)==len(set(questions)) and len(answers)==len(set(answers))
    assert not(set(questions)&set(answers))
    source_jb={r['pair_id']:r for r in [json.loads(l) for l in (HERE/'source-judgebench-claude-00000-of-00001.jsonl').open()]}
    import pandas as pd
    # Publisher IDs are unique only within categories (1,825 IDs across 1,865 rows).
    rb_rows=pd.read_parquet(HERE/'source-rb2-test-00000-of-00001.parquet').to_dict('records')
    source_rb={(r['subset'],r['id']):r for r in rb_rows};assert len(source_rb)==len(rb_rows)
    source_hs={hashlib.sha256((r['prompt']+'|'+r['response_1']).encode()).hexdigest():r for r in [json.loads(l) for l in gzip.open('/private/tmp/e21-pref.gz','rt')]}
    for p in pairs:
        q=p['question'];w=p['winner'];l=p['loser'];b=p['bench']
        if b=='helpsteer':
            s=source_hs[p['source_id']];assert s['prompt']==q
            assert w==s['response_2' if s['preference_strength']>0 else 'response_1']
            assert l==s['response_1' if s['preference_strength']>0 else 'response_2']
        elif b=='rb2':
            s=source_rb[p['category'],p['source_id']];assert q==s['prompt'] and w in s['chosen'] and l in s['rejected']
        else:
            s=source_jb[p['source_id']];assert q==s['question']
            assert w==s['response_A' if s['label']=='A>B' else 'response_B']
            assert l==s['response_B' if s['label']=='A>B' else 'response_A']
        for order,h in enumerate(p['hashes']):
            t=prompts[h];assert hashlib.sha256(t.encode()).hexdigest()==h
            a,z=(w,l) if bool(p['gold']) != bool(order) else (l,w)
            assert '[RESPONSE A]\n'+a+'\n\n[RESPONSE B]\n'+z in t
    files=['PROTOCOL.md','pairs.json.gz','prompts.json.gz','run_e26.py','resume_e26.py','score.py','human_sensitivity.py']
    hashes={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in files}
    for model in ['qwen','llama','nano']:
        manifest=json.loads((HERE/(model+'-manifest.json')).read_text())
        assert manifest['protocol_sha256']==hashes['PROTOCOL.md'] and manifest['prompt_sha256']==hashes['prompts.json.gz']
    out=dict(pairs=len(pairs),unique_questions=len(set(questions)),unique_answers=len(set(answers)),all_source_labels_verified=True,all_order_directions_verified=True,protocol_unchanged_since_collection=True,reproduction_file_hashes=hashes,models={})
    expected={(h,s) for h in prompts for s in [2601,2602,2603]}
    sys.path.insert(0,str(HERE));import run_e26
    for m in ['qwen','llama','nano']:
        f=HERE/(m+'.jsonl');rows=[json.loads(l) for l in f.open()];keys={(r['h'],r['seed']) for r in rows}
        assert len(keys)==len(rows) and keys<=expected
        assert all(r['revision']==run_e26.SPECS[m][1] and r['max_tokens']==4096 and r['n_out']<=4096 and r['n_in']+4096<=32768 for r in rows)
        out['models'][m]=dict(calls=len(rows),complete=keys==expected,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),finish_counts=dict(collections.Counter(r['finish'] for r in rows)),tokens=dict(input=sum(r['n_in'] for r in rows),output=sum(r['n_out'] for r in rows)))
    (HERE/'output-audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
