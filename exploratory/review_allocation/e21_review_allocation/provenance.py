import collections,hashlib,json,sys
from importlib.metadata import version
from pathlib import Path
HERE=Path(__file__).resolve().parent
def main():
    names=['qwen','llama','qwen-headers','llama-headers','long-cap','nano','nano-e20-repeat']
    runs={}
    for name in names:
        p=HERE/(name+'.jsonl')
        if not p.exists() or p.stat().st_size==0:continue
        rows=[json.loads(l) for l in p.open()]
        keys={(v['h'],v['seed']) for v in rows};assert len(rows)==len(keys)
        runs[name]=dict(requests=len(rows),inputs=sum(v['n_in'] for v in rows),outputs=sum(v['n_out'] for v in rows),
            capped=sum(v['finish']=='length' for v in rows),worker_seconds=max(v['elapsed'] for v in rows),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),revisions=sorted({v['revision'] for v in rows}))
    out=dict(runs=runs,total_requests=sum(r['requests'] for r in runs.values()),python=sys.version,packages={k:version(k) for k in ['modal','numpy','pandas','pyarrow','matplotlib']})
    (HERE/'provenance.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
