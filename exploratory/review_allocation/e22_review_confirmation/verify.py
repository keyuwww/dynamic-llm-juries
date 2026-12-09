"""Independently reconstruct E22 risk and review effects from original labels and text."""
import collections
import gzip
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def compressed(path):return json.loads(gzip.decompress(path.read_bytes()))
def check(inputs_only=False):
    for line in (HERE/'freeze.sha256').read_text().splitlines():
        sha,path=line.split('  ')
        assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==sha,path
    pairs=compressed(HERE/'pairs.json.gz');prompts=compressed(HERE/'prompts.json.gz')
    earlier=compressed(HERE.parent/'e21_review_allocation/pairs.json.gz')
    earlier_hashes={h for p in earlier for h in p['hashes']}
    assert {p['id'] for p in earlier}.isdisjoint(p['id'] for p in pairs)
    assert earlier_hashes.isdisjoint(prompts)
    originals=collections.defaultdict(list)
    for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
        r=json.loads(line);originals[hashlib.sha256(r['prompt'].encode()).hexdigest()].append(r)
    for p in pairs:
        left,right=[prompts[h] for h in p['hashes']]
        matches=[]
        for r in originals[p['id']]:
            a,b=r['response_1'],r['response_2']
            for first,second,first_is_second in [(a,b,False),(b,a,True)]:
                def body(x,y):
                    return f"[USER REQUEST]\n{r['prompt']}\n\n[RESPONSE A]\n{x}\n\n[RESPONSE B]\n{y}\n\nWhich response is better?"
                if body(first,second) in left and body(second,first) in right:
                    matches.append((r['preference_strength']>0)==first_is_second)
        assert matches and all(v==bool(p['gold']) for v in matches),p['id']
    if inputs_only:
        print('Verified 1,200 label joins, both display orders, E21 disjointness and the frozen checksums.')
        return
    results=json.loads((HERE/'results.json').read_text())
    for name in results:
        votes={}
        for raw in map(json.loads,(HERE/(name+'.jsonl')).open()):
            k=(raw['h'],raw['seed']);assert k not in votes
            hits=re.findall(r'VERDICT:\s*\**\s*(A|B)\b',raw['text'].upper())
            votes[k]=hits[-1] if hits else None
        assert len(votes)==len(pairs)*6
        sums=collections.defaultdict(lambda:[0.,0.,0])
        def credit(v):
            margin=2*sum(v)-len(v)
            return .5 if margin==0 else float(margin>0)
        for p in pairs:
            rounds=[]
            for s in (2201,2202,2203):
                letters=[votes[h,s] for h in p['hashes']]
                rounds.append([((x=='A')!=bool(i))==bool(p['gold']) for i,x in enumerate(letters) if x])
            for a,b,c in itertools.permutations(rounds):
                if len(a)<2:continue
                group='agree' if a[0]==a[1] else 'split'
                base=credit(b);sums[group][0]+=1-base;sums[group][1]+=credit(b+c)-base;sums[group][2]+=1
        for j,metric in enumerate(('risk','value')):
            for group in sums:
                assert abs(sums[group][j]/sums[group][2]-results[name]['all'][metric][group])<1e-12
    print('Verified frozen files, external labels and orientations, disjoint E21 hashes, and E22 contrasts independently.')
if __name__=='__main__':check('--only-inputs' in sys.argv)
