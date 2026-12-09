"""Local small-judge BFF replay. Use with --model, --weights and --server for Llama."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import gzip
import json
from pathlib import Path
import subprocess
import time
import urllib.request

from score import DATA, HERE, ROOT, finance, interval, np, pd

OUT = HERE / 'small_finance'
OUT.mkdir(exist_ok=True)
TEMPLATE = ROOT / 'experiments/tinker_pool/run_judges.py'

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def build_requests():
    # Read the two original templates without loading the hosted inference SDK.
    defs = ast.parse(TEMPLATE.read_text()).body
    templates = {d.targets[0].id: ast.literal_eval(d.value).split('Reason briefly, then')[0]
                 for d in defs if isinstance(d, ast.Assign) and isinstance(d.targets[0], ast.Name)
                 and d.targets[0].id in ('BFF_JUDGE','PAIR_JUDGE')}
    folder = Path.home()/'.cache/huggingface/hub/datasets--kensho--VERDICTSPairwise/snapshots/6d64d210b4de1d2cd9d99eef57a4829393026096'
    records = pd.read_parquet(folder/'data/train-00000-of-00001.parquet')
    pairs = pd.read_pickle(DATA/'bffpair_items.pkl').query('order==0').set_index('pair_id')
    requests, mapping = {}, {}
    def register(text,kind):
        key = digest(kind+'\n'+text)
        requests[key] = (kind,text)
        return key
    for r in records.query("dataset=='bffbench'").itertuples():
        pid=f'{r.qid}-t{r.turn}-{r.model_a}-vs-{r.model_b}'
        item=pairs.loc[pid]
        assert r.model_a_conv[-1]['content']==item.resp_a and r.model_b_conv[-1]['content']==item.resp_b
        assert (r.winner==r.model_a)==bool(item.gold)
        convs=['\n\n'.join(f"[{m['role'].upper()}]\n{m['content']}" for m in conv)
               for conv in (r.model_a_conv,r.model_b_conv)]
        keys=[register(templates['BFF_JUDGE'].format(conversation=c,reference='')+
                       'Answer YES if correct or NO if incorrect. Return only YES or NO.','single') for c in convs]
        for a,b in [convs,convs[::-1]]:
            keys.append(register(templates['PAIR_JUDGE'].format(conv_a=a,conv_b=b,reference='')+
                                 'Return only A or B.','pair'))
        mapping[pid]=keys
    assert set(mapping)==set(pairs.index) and len(pairs)==442
    # Retain the actual inputs and pair-to-request links so a future replay needs no model calls.
    snapshot=OUT/'llama-prompts.json.gz'
    archive={'requests':requests,'pairs':mapping}
    encoded=json.dumps(archive,sort_keys=True,ensure_ascii=False).encode()
    if snapshot.exists():
        assert gzip.decompress(snapshot.read_bytes())==encoded
    else:
        snapshot.write_bytes(gzip.compress(encoded,mtime=0))
    return pairs,requests,mapping

def ask(url,kind,text):
    options=['YES','NO'] if kind=='single' else ['A','B']
    payload={'messages':[{'role':'user','content':text}], 'temperature':0, 'seed':1901,
             'grammar':'root ::= '+' | '.join(json.dumps(v) for v in options),'max_tokens':6}
    req=urllib.request.Request(url+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=360) as res:
        result=json.load(res)
    decision=result['choices'][0]['message']['content'].strip()
    assert decision in options
    return {'answer':decision,'tokens':result['usage']}

def llama(args):
    pairs,requests,mapping=build_requests()
    url=f'http://127.0.0.1:{args.port}'
    cache_file=OUT/(args.model+'.jsonl')
    cache={r['key']:r for r in map(json.loads,cache_file.read_text().splitlines())} if cache_file.exists() else {}
    todo=[key for key in requests if key not in cache]
    if todo:
        weights_hash=hashlib.file_digest(open(args.weights,'rb'),'sha256').hexdigest()
        meta=OUT/(args.model+'-settings.json')
        cmd=[args.server,'-m',args.weights,'-c','32768','--cache-ram','512','-np','4','--host','127.0.0.1','--port',str(args.port),'--no-context-shift']
        spec=dict(sha256=weights_hash,command=cmd,version='llama.cpp b12444',seed=1901,temperature=0,
                  source_commit='6d64d210b4de1d2cd9d99eef57a4829393026096',prompt_keys=digest('\n'.join(sorted(requests))))
        if meta.exists(): assert json.loads(meta.read_text())==spec
        meta.write_text(json.dumps(spec,indent=2))
        with open('/private/tmp/bff-'+args.model+'-server.log','a') as log:
            process=subprocess.Popen(cmd,stdout=log,stderr=log)
            try:
                for _ in range(180):
                    if process.poll() is not None:raise RuntimeError('Local llama-server exited. See '+log.name)
                    try:
                        with urllib.request.urlopen(url+'/health',timeout=2) as res:
                            if res.status==200:break
                    except OSError: time.sleep(1)
                def evaluate(key):
                    return dict(key=key,**ask(url,*requests[key]))
                with cache_file.open('a') as handle, ThreadPoolExecutor(4) as pool:
                    for i,row in enumerate(pool.map(evaluate,todo),1):
                        handle.write(json.dumps(row)+'\n');handle.flush();cache[row['key']]=row
                        if i%100==0: print(args.model,len(cache),'/',len(requests),flush=True)
            finally:
                process.terminate();process.wait(timeout=60)
    assert set(requests)<=set(cache)
    rows=[]
    for pid,keys in mapping.items():
        a,b,ab,ba=[cache[key]['answer'] for key in keys]
        item=pairs.loc[pid]
        review=a==b
        scalar=.5 if review else float((a=='YES')==bool(item.gold))
        direct=((int((ab=='A')==bool(item.gold))+int((ba=='B')==bool(item.gold)))/2)
        rows.append(dict(pair_id=pid,group=item.group,category=item.category,review=review,scalar=scalar,
                         direct=direct,hybrid=direct if review else scalar,ab=ab,ba=ba))
    return pd.DataFrame(rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--model',choices=['llama-3.2-1b','llama-3.2-3b','nemotron3-nano-30b'],required=True)
    parser.add_argument('--server');parser.add_argument('--weights');parser.add_argument('--port',type=int,default=18541)
    args=parser.parse_args()
    rows=finance(args.model) if args.model.startswith('nemotron') else llama(args)
    reference=pd.read_csv(HERE/'finance_4b_pairs.csv')
    assert set(rows.pair_id)==set(reference.pair_id) and len(rows)==442
    rows.to_csv(OUT/(args.model+'-pairs.csv'),index=False)
    summary=dict(model=args.model,n=len(rows),reviewed=int(rows.review.sum()),**rows[['scalar','direct','hybrid']].mean().to_dict())
    if 'ab' in rows:
        summary['position_conflicts']=int(rows.ab.eq(rows.ba).sum())
        summary['fraction_choose_first']=(rows.ab.eq('A').sum()+rows.ba.eq('A').sum())/(2*len(rows))
    for base in ['scalar','direct']:
        delta=rows.hybrid-rows[base]
        summary['vs_'+base]=dict(delta=delta.mean(),ci=interval(rows,delta))
    print(json.dumps(summary),flush=True)
    (OUT/(args.model+'-summary.json')).write_text(json.dumps(summary,indent=2))
