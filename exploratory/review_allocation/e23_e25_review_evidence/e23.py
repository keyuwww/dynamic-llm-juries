import gzip,itertools,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
E22=HERE.parent/'e22_review_confirmation'
sys.path.insert(0,str(E22))
from score import SEEDS,estimate,score_votes
from policy import parse,state,canonical

def main():
    pairs=json.loads(gzip.decompress((E22/'pairs.json.gz').read_bytes()));out={}
    for model in ['qwen','llama']:
        raw={(r['h'],r['seed']):parse(r['text']) for r in map(json.loads,(E22/(model+'.jsonl')).open())}
        rows=[]
        for p in pairs:
            rounds=[[raw[h,s] for h in p['hashes']] for s in SEEDS];row=np.zeros(6)
            for i,j,k in itertools.permutations(range(3)):
                sig=state(rounds[i])
                if sig=='missing':continue
                base=score_votes(canonical(rounds[j]),p['gold'])
                end=score_votes(canonical(rounds[j])+canonical(rounds[k]),p['gold'])
                ix=3 if sig=='agree' else 0
                row[ix:ix+3]+=[1,max(0,end-base),max(0,base-end)]
            rows.append(row)
        estimates=estimate(rows)
        out[model]={'recovered':estimates['risk'],'lost':estimates['value']}
        original=json.loads((E22/'results.json').read_text())[model]['all']['value']
        for k in ['split','agree','mean']:
            assert abs(out[model]['recovered'][k]-out[model]['lost'][k]-original[k])<1e-10
    (HERE/'e23-results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=1))
if __name__=='__main__':main()
