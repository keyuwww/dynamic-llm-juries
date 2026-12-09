import collections,gzip,hashlib,json,re,sys,unicodedata
from pathlib import Path
import pandas as pd
HERE=Path(__file__).resolve().parent
EX=HERE.parent
sys.path.insert(0,str(EX/'cross_benchmark'))
from run_xb_judges import PAIR_JUDGE,SINGLE_JUDGE
def digest(text):return hashlib.sha256(text.encode()).hexdigest()
def rank(text):return digest('E21-v1|'+text)
def norm(text):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',text).casefold()))
def shingles(text):
    words=norm(text).split();return {tuple(words[i:i+5]) for i in range(len(words)-4)}
def save(name,data):
    raw=json.dumps(data,ensure_ascii=False,sort_keys=True).encode()
    p=HERE/name
    if p.exists():assert gzip.decompress(p.read_bytes())==raw
    else:p.write_bytes(gzip.compress(raw,mtime=0))
def build():
    seen=set();index=collections.defaultdict(set);sets=[]
    def near(text,insert=False):
        sh=shingles(text)
        if len(sh)<3:return False
        if insert:
            i=len(sets);sets.append(sh)
            for k in sh:index[k].add(i)
            return False
        count=collections.Counter(i for k in sh for i in index[k])
        return any(over/(len(sh)+len(sets[i])-over)>=.85 for i,over in count.items())
    for b in ['judgebench','rb2','alpacafarm','bffpair']:
        df=pd.read_pickle(EX/'cross_benchmark/data'/f'{b}_items.pkl')
        for c in ('question','response','resp_a','resp_b'):
            if c not in df:continue
            for t in df[c].dropna().unique():
                seen.add(digest(norm(t)))
                if c=='question':near(t,True)
    queues=collections.defaultdict(list)
    for r in pd.read_parquet('/private/tmp/e21-ppe.parquet').to_dict('records'):
        choices=[]
        for target in [True,False]:
            valid=[i for i,(s,a) in enumerate(zip(r['scores'],r['parsed_outputs'])) if bool(s)==target and str(a).strip() in list('ABCDEFGHIJ') and (str(a).strip()==r['answer'])==target]
            if valid:
                i=min(valid,key=lambda i:rank(f"{r['question_id']}|{i}"));choices.append(r['response_'+str(i+1)])
        if len(choices)==2:queues['ppe'].append((0,r['question_id'],r['category'],r['prompt'],*choices,r['question']))
    for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
        r=json.loads(line);v=r['preference_strength']
        if not v:continue
        q=r['prompt'];a,b=r['response_1'],r['response_2']
        queues['helpsteer'].append((int(r['split']!='val'),digest(q),r['split'],q,b if v>0 else a,a if v>0 else b,q))
    prompts={};pairs=[];audit={}
    screen=re.compile(r'\b(exploit|malware|payload|ransomware|bioweapon|pathogen|bomb|firearm|weapon|detonator|poison|shooting|assassinat\w*|phishing)\b',re.I)
    for bench,queue in queues.items():
        counts=collections.Counter()
        for _,id,cat,q,win,lose,short in sorted(queue,key=lambda u:(u[0],rank(u[1]))):
            if counts['included']==512:break
            texts={digest(norm(t)) for t in (q,win,lose,short)}
            if texts & seen or norm(win)==norm(lose):counts['exact']+=1;continue
            if near(short) or (q!=short and near(q)):counts['near']+=1;continue
            if screen.search(' '.join((q,win,lose))) or len(q+win+lose)>24000:counts['scope_or_length']+=1;continue
            gold=int(rank('side|'+id)[0],16)%2;a,b=(win,lose) if gold else (lose,win)
            raw=[SINGLE_JUDGE.format(prompt=q,response=z) for z in [a,b]]+[PAIR_JUDGE.format(question=q,a=x,b=y) for x,y in [(a,b),(b,a)]]
            for t in raw:prompts[digest(t)]=t
            seen.update(texts);near(short,True)
            if q!=short:near(q,True)
            pairs.append(dict(id=id,bench=bench,category=cat,gold=gold,hashes=[digest(t) for t in raw]))
            counts['included']+=1
        audit[bench]=dict(counts,eligible_before_screen=len(queue))
    assert len({r['id'] for r in pairs})==len(pairs)
    save('pairs.json.gz',pairs);save('prompts.json.gz',prompts)
    (HERE/'sampling.json').write_text(json.dumps(audit,indent=2))
    print(audit)
if __name__=='__main__':build()
