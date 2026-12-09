"""Frozen local Llama transfer and label-order control. Only loopback HTTP."""
import json,sys,subprocess,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from prepare import HERE,EX,load,sha,seq,DEADLINE
sys.path.insert(0,str(EX/'e19_benchmark_scorecard'))
from small_finance import ask
def request(t,kind,flip=False):
    head=t.rsplit('Reason briefly, then',1)[0]
    if flip:head=head.replace('[RESPONSE A]','[SWAP]').replace('[RESPONSE B]','[RESPONSE A]').replace('[SWAP]','[RESPONSE B]')
    return head+('Answer YES if correct or NO if incorrect. Return only YES or NO.' if kind=='single' else 'Return only A or B.')
def local_plan():
    prompts=load('prompts.json.gz');jobs={};mapping={}
    for r in sorted((r for r in load('pairs.json.gz') if r['local']),key=lambda r:seq('order|'+r['id'])):
        ks=[]
        for i,h in enumerate(r['hashes']+(r['hashes'][2:] if r['alias'] else [])):
            kind='single' if i<2 else 'pair';t=request(prompts[h],kind,i>=4);k=sha(t);ks.append(k);jobs[k]=(kind,t)
        mapping[r['id']]=ks
    return jobs,mapping
def main():
    size=sys.argv[1] if len(sys.argv)>1 else '1b'
    if size not in ('1b','3b'):raise ValueError(size)
    stem='llama' if size=='1b' else 'llama3b'
    jobs,mapping=local_plan();path=HERE/(stem+'.jsonl')
    cache={r['k'] for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    todo=[k for k in jobs if k not in cache]
    cmd=['/private/tmp/llama-b12444/llama-server','-m',f'/private/tmp/bff-llama-{size}.gguf','-c','65536','--cache-ram','512','-np','4','--host','127.0.0.1','--port','18543','--no-context-shift']
    url='http://127.0.0.1:18543'
    with (HERE/(stem+'-server.log')).open('a') as log:
        p=subprocess.Popen(cmd,stdout=log,stderr=log)
        try:
            for _ in range(100):
                if p.poll() is not None:raise RuntimeError('server stopped')
                try:
                    with urllib.request.urlopen(url+'/health',timeout=2) as res:
                        if res.status==200:break
                except OSError:time.sleep(1)
            def run(k):
                if time.time()>DEADLINE-120:return None
                try:return dict(k=k,**ask(url,*jobs[k]))
                except Exception as exc:return dict(k=k,error=type(exc).__name__+': '+str(exc))
            with path.open('a') as f, ThreadPoolExecutor(4) as pool:
                for result in pool.map(run,todo):
                    if result:
                        f.write(json.dumps(result)+'\n');f.flush()
        finally:p.terminate();p.wait(timeout=60)
if __name__=='__main__':main()
