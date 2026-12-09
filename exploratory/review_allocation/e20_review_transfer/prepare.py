"""Build the frozen input manifest without reading answer accuracy."""
import gzip, hashlib, json, sys, unicodedata
from pathlib import Path
import pandas as pd

HERE=Path(__file__).resolve().parent
EX=HERE.parent
DATA=EX/'cross_benchmark/data'
sys.path.insert(0,str(EX/'cross_benchmark'))
import run_xb_judges as xb
MODELS=['nemotron3-nano-30b','qwen3.5-4b']
KEYS=['sa','sb','ab','ba']
DEADLINE=1794872160  # overwritten below from the explicit UTC cutoff
from datetime import datetime
DEADLINE=datetime.fromisoformat('2026-11-16T23:36:00+00:00').timestamp()
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def seq(x):return sha('E20-v1|'+x)
def norm(x):return ' '.join(unicodedata.normalize('NFKC',str(x)).lower().split())
def items(b):return pd.read_pickle(DATA/f'{b}_items.pkl')
def save(name,obj):
    b=json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()
    p=HERE/name
    if p.exists():assert gzip.decompress(p.read_bytes())==b
    else:p.write_bytes(gzip.compress(b,mtime=0))
def load(name):return json.loads(gzip.decompress((HERE/name).read_bytes()))
def build():
    rows=[]; allprompts={}
    def register(t): k=sha(t);allprompts[k]=t;return k
    def mk(q,a,b):
        return [xb.SINGLE_JUDGE.format(prompt=q,response=r) for r in (a,b)]+[xb.PAIR_JUDGE.format(question=q,a=l,b=r) for l,r in ((a,b),(b,a))]
    bff=items('bffpair').query('order==0')
    used={norm(v) for r in bff.itertuples() for v in [r.question,r.resp_a,r.resp_b]}
    audit={}
    for bench in ['judgebench','rb2','alpacafarm']:
        original=items(bench); raw=[]
        if bench=='rb2':
            for group,sub in original.groupby('group'):
                assert len(sub)==4 and sub.gold.sum()==1
                win=sub[sub.gold==1].iloc[0];los=min(sub[sub.gold==0].itertuples(),key=lambda v:seq(v.key))
                a,b=(win,los) if int(seq(group)[-1],16)%2==0 else (los,win)
                raw.append((group,group,a.category,a.question,a.response,b.response,int(a.gold),[a.key,b.key,None,None]))
        else:
            for r in original[(original.order==0)&original.gold.notna()].itertuples():
                raw.append((r.pair_id,r.group,r.category,r.question,r.resp_a,r.resp_b,int(r.gold),[None,None,r.key,r.pair_id+'|o1']))
        accepted=[];flagged=0
        for pid,group,cat,q,a,b,gold,cached in sorted(raw,key=lambda x:seq(bench+'|'+x[0])):
            texts={norm(v) for v in (q,a,b)}
            if texts & used or len(texts)<3:flagged+=1;continue
            accepted.append((pid,group,cat,q,a,b,gold,cached))
        if bench=='alpacafarm':accepted=accepted[:160]
        parents={}
        def root(k):
            while parents.setdefault(k,k)!=k:k=parents[k]
            return k
        index={}
        for pid,group,cat,q,a,b,gold,cached in accepted:
            for v in [norm(q),norm(a),norm(b),'GROUP:'+str(group)]:
                if v in index:parents[root(pid)]=root(index[v])
                else:index[v]=pid
        for i,(pid,group,cat,q,a,b,gold,cached) in enumerate(accepted):
            pp=mk(q,a,b)
            rows.append(dict(bench=bench,id=pid,group=root(pid),cat=cat,gold=gold,cached=cached,
                             hashes=[register(t) for t in pp],local=i<64,alias=i<32))
            used.update(norm(x) for x in [q,a,b])
        audit[bench]=dict(input=len(raw),collisions=flagged,n=len(accepted),groups=len({root(x[0]) for x in accepted}))
    old=json.loads(gzip.decompress((EX/'e19_benchmark_scorecard/small_finance/llama-prompts.json.gz').read_bytes()))
    for r in sorted(bff.itertuples(),key=lambda x:seq('bff|'+x.pair_id))[:64]:
        pp=[]
        for k in old['pairs'][r.pair_id]:
            kind,t=old['requests'][k]
            marker='Answer YES if correct' if kind=='single' else 'Return only A or B.'
            tail='Reason briefly, then end with exactly one line: '+ ('"VERDICT: CORRECT" or "VERDICT: INCORRECT".' if kind=='single' else '"VERDICT: A" or "VERDICT: B".')
            pp.append(t.rsplit(marker,1)[0]+tail)
        rows.append(dict(bench='bff_repeat',id=r.pair_id,group=r.group,cat=r.category,gold=int(r.gold),cached=[None]*4,hashes=[register(t) for t in pp],local=False,alias=False))
    save('pairs.json.gz',rows);save('prompts.json.gz',allprompts)
    assert len({(r['bench'],r['id']) for r in rows})==len(rows)
    print(audit,len(rows),len(allprompts))
    (HERE/'sample-audit.json').write_text(json.dumps(audit,indent=2))
if __name__=='__main__':build()
