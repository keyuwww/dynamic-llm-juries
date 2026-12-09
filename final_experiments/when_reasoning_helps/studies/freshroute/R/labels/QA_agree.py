import json,glob,collections
qa={}
for l in open('labels/QA.jsonl'):
    d=json.loads(l); qa[d['uid']]=d
first={}; dup=0; bad=0
for f in sorted(glob.glob('labels/B*.jsonl')):
    for l in open(f):
        l=l.strip()
        if not l: continue
        try: d=json.loads(l)
        except Exception: bad+=1; continue
        if d.get('uid') in first: dup+=1
        first[d.get('uid')]=d
print('first labels',len(first),'dup',dup,'bad',bad)
shared=[u for u in qa if u in first]
print('shared',len(shared),'missing',[u for u in qa if u not in first])
def kappa(a,b):
    n=len(a); cats=sorted(set(a)|set(b))
    po=sum(x==y for x,y in zip(a,b))/n
    ca=collections.Counter(a); cb=collections.Counter(b)
    pe=sum(ca[c]*cb[c] for c in cats)/n/n
    return po,(po-pe)/(1-pe) if pe<1 else float('nan')
A=[first[u]['label'] for u in shared]; B=[qa[u]['label'] for u in shared]
fold=lambda x:'HOLISTIC' if x=='HOLISTIC' else 'REASONING'
print('3way',kappa(A,B)); print('2way',kappa([fold(x) for x in A],[fold(x) for x in B]))
cats=['REASONING','MIXED','HOLISTIC']
print('rows=first, cols=QA'); 
for r in cats: print(r,[sum(1 for x,y in zip(A,B) if x==r and y==c) for c in cats])
print('first dist',collections.Counter(A)); print('qa dist',collections.Counter(B))
# bootstrap CI on kappa (units, B=2000, seed 0)
import random; random.seed(0); ks2=[];ks3=[]
idx=list(range(len(shared)))
for _ in range(2000):
    s=[random.choice(idx) for _ in idx]
    a=[A[i] for i in s]; b=[B[i] for i in s]
    ks3.append(kappa(a,b)[1]); ks2.append(kappa([fold(x) for x in a],[fold(x) for x in b])[1])
for nm,k in (('2way',ks2),('3way',ks3)):
    k=sorted(x for x in k if x==x); print(nm,'CI',round(k[int(.025*len(k))],3),round(k[int(.975*len(k))-1],3))
for u in shared:
    if A[shared.index(u)]!=qa[u]['label']:
        print('DIS',u,'first',first[u]['label'],'|',first[u].get('why'),'|| QA',qa[u]['label'],'|',qa[u]['why'])
