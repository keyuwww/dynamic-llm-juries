"""Offline text features and independent-draw outcomes for E28; no inference clients."""
import collections
import gzip
import hashlib
import itertools
import importlib.util
import json
import re
import sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
EX=HERE.parent
_original_path=sys.path[:]
_spec=importlib.util.spec_from_file_location('e27_analysis',EX/'e27_surprising_patterns'/'analyze.py')
_e27=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_e27)
sys.path[:]=_original_path
parse,choice,score,ensemble_scores,readgz,digest=(_e27.parse,_e27.choice,_e27.score,_e27.ensemble_scores,_e27.readgz,_e27.digest)

MODELS=['qwen','llama','nano']
WORD=re.compile(r"\b\w+(?:['’]\w+)?\b",re.UNICODE)
NUM=re.compile(r'(?<!\w)[+-]?\d+(?:[.,]\d+)*(?:%|\b)')
LIST=re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+',re.M)
URL=re.compile(r'https?://\S+|www\.\S+',re.I)
STOP=set('a an the and or of to in on at for from by with as is are was were be been being this that these those it its they their them you your we our i he she his her not but if then than so can could would should may will do does did have has had also response responses answer answers a b'.split())
NEG=set(["not","no","never","without","except","unless","neither","nor","cannot","can't","don't","doesn't","isn't","aren't","mustn't","avoid","exclude"])
HEDGE=set('perhaps possibly possible probably likely unlikely seems seem appears appear uncertain unclear maybe might may suggests suggest'.split())
CERT=set('clearly obviously certainly definitely undoubtedly unquestionably unequivocally undoubtedly indisputably certain obvious clear'.split())
CONTRAST=set('however but although whereas nevertheless nonetheless yet despite'.split())


def words(s):return WORD.findall(s.lower().replace('’',"'"))
def content(s):return {w for w in words(s) if w not in STOP and not w.isdigit()}
def jac(a,b):return len(a&b)/len(a|b) if a|b else 0.
def grams(s):
    w=words(s)
    return [tuple(w[i:i+4]) for i in range(max(0,len(w)-3))]
def number_set(s):return set(NUM.findall(s.lower()))
def explanation(text):
    # Remove verdict-bearing lines, not the candidate mentions elsewhere in a rationale.
    return '\n'.join(l for l in text.splitlines() if not re.search(r'\bVERDICT\s*:',l,re.I))
def ratio(num,den):
    with np.errstate(divide='ignore',invalid='ignore'):
        return np.where(den>0,num/den,np.nan)


def extract_prompt(text):
    prefix="You are comparing two AI assistants' responses to the same user request.\n\n[USER REQUEST]\n"
    assert text.startswith(prefix)
    q,rest=text[len(prefix):].split('\n\n[RESPONSE A]\n',1)
    a,rest=rest.split('\n\n[RESPONSE B]\n',1)
    b,tail=rest.rsplit('\n\nWhich response is better?',1)
    assert text==prefix+q+'\n\n[RESPONSE A]\n'+a+'\n\n[RESPONSE B]\n'+b+'\n\nWhich response is better?'+tail
    return q,a,b


def input_features(q,a,b):
    qw,aw,bw=words(q),words(a),words(b);nq,na,nb=max(1,len(qw)),max(1,len(aw)),max(1,len(bw))
    qc,ac,bc=content(q),content(a),content(b)
    asym=abs(np.log(na/nb))
    return dict(q_digits=len(NUM.findall(q))/nq,q_neg=sum(w in NEG for w in qw)/nq,
        q_lists=len(LIST.findall(q))/nq,q_caps=sum(bool(re.fullmatch(r'[A-Z]{2,}',w)) for w in WORD.findall(q))/nq,
        q_backticks=q.count('`')/nq,answer_similarity=jac(ac,bc),answer_length_asym=asym,
        answer_list_asym=abs(len(LIST.findall(a))/na-len(LIST.findall(b))/nb),
        answer_urls=len(URL.findall(a+'\n'+b))/(na+nb),
        question_echo_asym=abs(len(qc&ac)-len(qc&bc))/max(1,len(qc)),
        hash_suffix=int(hashlib.sha256(q.encode()).hexdigest()[-4:],16)/65535,
        q_length=np.log1p(nq),answer_length=np.log1p(na+nb))


def output_features(text,q,a,b):
    body=explanation(text);w=words(body);den=max(1,len(w))
    a_count=len(re.findall(r'\b(?:response|answer|assistant)\s*\**\s*A\b',body,re.I))
    b_count=len(re.findall(r'\b(?:response|answer|assistant)\s*\**\s*B\b',body,re.I))
    gg=grams(body);source=(set(grams(a))|set(grams(b)))-set(grams(q))
    new_numbers=[x for x in NUM.findall(body.lower()) if x not in number_set(q+'\n'+a+'\n'+b)]
    clean=text.strip().replace('**','')
    return dict(hedge=sum(x in HEDGE for x in w)/den,certainty=sum(x in CERT for x in w)/den,
        mention_balance=min(a_count,b_count)/max(1,max(a_count,b_count)),
        contrast=sum(x in CONTRAST for x in w)/den,copy=sum(g in source for g in gg)/max(1,len(gg)),
        new_numbers=len(new_numbers)/den,direct=float(bool(re.fullmatch(r'VERDICT:\s*[AB]',clean,re.I)))),body


def human_refs(items):
    source=HERE/'source-helpsteer2-preferences.jsonl.gz'
    if not source.exists():source=Path('/private/tmp/e21-pref.gz')
    by_q=collections.defaultdict(list)
    for r in map(json.loads,gzip.open(source,'rt')):
        by_q[hashlib.sha256(r['prompt'].encode()).hexdigest()].append(r)
    out=[]
    for p,q,a,b in items:
        if p['bench']!='helpsteer':out.append(np.nan);continue
        rr=[r for r in by_q[hashlib.sha256(q.encode()).hexdigest()] if {r['response_1'],r['response_2']}=={a,b}]
        assert len(rr)==1
        r=rr[0];winner=r['response_2'] if r['preference_strength']>0 else r['response_1']
        assert winner==(a if p['gold'] else b)
        out.append(float(np.mean([.5+.5*np.sign(x['strength'])*np.sign(r['preference_strength']) for x in r['all_preferences_unprocessed']])))
    return np.array(out),digest(source)


def build(study):
    names={'E26':'e26_disagreement_generalization','E22':'e22_review_confirmation','E21':'e21_review_allocation'}
    root=EX/names[study];models=MODELS[:2] if study=='E22' else MODELS
    seeds={'E26':[2601,2602,2603],'E22':[2201,2202,2203],'E21':[2101,2102,2103]}[study]
    offset=2 if study=='E21' else 0
    pairs=readgz(root/'pairs.json.gz');prompts=readgz(root/'prompts.json.gz');items=[];features=[]
    for p in pairs:
        hs=p['hashes'][offset:offset+2];q,a,b=extract_prompt(prompts[hs[0]])
        qq,bb,aa=extract_prompt(prompts[hs[1]])
        assert q==qq and a==aa and b==bb
        if study=='E26':assert q==p['question'] and (a if p['gold'] else b)==p['winner']
        items.append((p,q,a,b));features.append(input_features(q,a,b))
    n=len(pairs);shape=(n,len(models),3,2)
    v=np.full(shape,np.nan);length=np.zeros(shape);stopped=np.zeros(shape,bool)
    numeric_keys=['hedge','certainty','mention_balance','contrast','copy','new_numbers','direct']
    of={k:np.zeros(shape) for k in numeric_keys};similarity=np.zeros(shape[:3])
    hashes={f:digest(root/f) for f in ['pairs.json.gz','prompts.json.gz']}
    for m,name in enumerate(models):
        path=root/(name+'.jsonl');rows=list(map(json.loads,path.open()));raw={(r['h'],r['seed']):r for r in rows}
        assert len(raw)==len(rows);hashes[path.name]=digest(path)
        for i,(p,q,a,b) in enumerate(items):
            hs=p['hashes'][offset:offset+2]
            for s,seed in enumerate(seeds):
                bodies=[]
                for o,h in enumerate(hs):
                    r=raw[h,seed];xx=parse(r['text']);v[i,m,s,o]=np.nan if xx is None else xx if o==0 else 1-xx
                    length[i,m,s,o]=r['n_out'];stopped[i,m,s,o]=r['finish']=='stop'
                    stats,body=output_features(r['text'],q,a,b);bodies.append(content(body))
                    for k in numeric_keys:of[k][i,m,s,o]=stats[k]
                similarity[i,m,s]=jac(*bodies)
    gold=np.array([p['gold'] for p in pairs]);d=ensemble_scores(v,length,gold)
    support,sha=human_refs(items);hashes['human_preferences']=sha
    meta=dict(ids=[p['id'] for p in pairs],bench=[p['bench'] for p in pairs],
        category=[p['bench']+'/'+p.get('category','preference') for p in pairs],models=models,seeds=seeds,
        source_sha256=hashes,n_questions=n,calls_used=n*len(models)*6)
    base={k:np.array([f[k] for f in features]) for k in features[0]}
    base.update(gold=gold,human_support=support)
    frames={}
    for m,name in enumerate(models):
        qv=v[:,m];readable=np.isfinite(qv);pair_readable=readable.all(-1)
        swapped=(qv[:,:,0]!=qv[:,:,1])&pair_readable
        display=qv.copy();display[:,:,1]=1-display[:,:,1]
        frame={k:x.copy() for k,x in base.items()}
        frame.update(flip=ratio(swapped.sum(1),pair_readable.sum(1)),
            gain=d['four'][:,m]-d['two'][:,m],direct=of['direct'][:,m].mean((1,2)),
            first_position=ratio(np.nansum(display,axis=(1,2)),readable.sum((1,2))),
            nontruncated_parse_error=ratio(((~readable)&stopped[:,m]).sum((1,2)),stopped[:,m].sum((1,2))),
            certainty_all=of['certainty'][:,m].mean((1,2)),output_length=np.log1p(length[:,m]).mean((1,2)),
            complete=readable.all((1,2))&stopped[:,m].all((1,2)))
        for signal in range(3):
            other=[j for j in range(3) if j!=signal]
            votes=qv[:,other,:].reshape(n,4)
            outcome=score(choice(votes),gold)
            baseline=np.mean([score(choice(qv[:,j,:]),gold) for j in other],axis=0)
            for k in ['hedge','certainty','mention_balance','contrast','copy','new_numbers']:
                frame[f'{k}_s{signal}']=of[k][:,m,signal,:].mean(1)
            frame[f'rationale_similarity_s{signal}']=similarity[:,m,signal]
            frame[f'length_asym_s{signal}']=abs(np.log1p(length[:,m,signal,0])-np.log1p(length[:,m,signal,1]))
            frame[f'future_accuracy_s{signal}']=outcome
            frame[f'future_gain_s{signal}']=outcome-baseline
            frame[f'future_flip_s{signal}']=ratio(swapped[:,other].sum(1),pair_readable[:,other].sum(1))
            frame[f'signal_length_s{signal}']=np.log1p(length[:,m,signal,:]).mean(1)
            frame[f'signal_readable_s{signal}']=readable[:,signal,:].mean(1)
            frame[f'signal_stopped_s{signal}']=stopped[:,m,signal,:].mean(1)
        frames[name]=frame
    if len(models)==3:
        num=np.zeros(n);den=np.zeros(n)
        for aa,bb in itertools.combinations(range(3),2):
            for sa,sb in itertools.product(range(3),repeat=2):
                for o in range(2):
                    a,b=v[:,aa,sa,o],v[:,bb,sb,o];valid=np.isfinite(a)&np.isfinite(b)
                    num+=valid&(a!=b);den+=valid
        frames['jury']={k:x.copy() for k,x in base.items()}
        frames['jury'].update(cross_disagreement=ratio(num,den),jury_gain=d['jury']-d['mixed3'][:,0],complete=np.isfinite(v).all((1,2,3))&stopped.all((1,2,3)))
    target=HERE/(study+'-features.npz')
    np.savez_compressed(target,**{model+'__'+k:x for model,frame in frames.items() for k,x in frame.items()})
    (HERE/(study+'-metadata.json')).write_text(json.dumps(meta,indent=2))
    print(study,'features built',n,'questions,',meta['calls_used'],'calls',flush=True)
    return meta


def check():
    assert jac({'a'},{'b'})==0 and jac({'a'},{'a'})==1
    q='DO NOT pick 13. Use `code`.';a='- A fact\n- More';b='An answer.'
    x=input_features(q,a,b);y=input_features(q,b,a)
    assert all(np.isclose(x[k],y[k],rtol=1e-12,atol=1e-12) for k in x)
    assert x['q_caps']>0 and x['q_digits']>0 and x['q_neg']>0
    o,body=output_features('Perhaps Response A is correct, but Response B is not.\nVERDICT: A',q,a,b)
    assert o['hedge']>0 and o['contrast']>0 and o['mention_balance']==1 and 'VERDICT' not in body
    assert output_features('**VERDICT: B**',q,a,b)[0]['direct']==1
    assert output_features('VERDICT: B',q,a,b)[0]['certainty']==0
    print('Text features, verdict removal and candidate-order invariance checks passed.',flush=True)


if __name__=='__main__':
    check();meta=[build(s) for s in ['E26','E21','E22']]
    sets=[set(x['ids']) for x in meta]
    assert all(not a&b for a,b in itertools.combinations(sets,2))
    (HERE/'source-audit.json').write_text(json.dumps(dict(question_ids_disjoint=True,total_questions=sum(x['n_questions'] for x in meta),total_cached_calls=sum(x['calls_used'] for x in meta),source_hashes={s:m['source_sha256'] for s,m in zip(['E26','E21','E22'],meta)},feature_code_sha256=digest(Path(__file__))),indent=2))
