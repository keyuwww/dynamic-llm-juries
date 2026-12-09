"""Runs inside a disposable, network-blocked CPU sandbox with no attached data volumes."""
import contextlib,copy,gzip,hashlib,io,json,math,multiprocessing as mp,resource,signal,sys,time,warnings
from pathlib import Path
warnings.filterwarnings('ignore')
def stable(obj):
    if obj is None:return ['none']
    if isinstance(obj,(int,bool,float)):
        if isinstance(obj,float) and not math.isfinite(obj):raise ValueError
        n,d=obj.as_integer_ratio() if isinstance(obj,float) else (int(obj),1)
        return ['num',str(n),str(d)]
    if isinstance(obj,str):return ['str',obj]
    if isinstance(obj,(list,tuple,set,dict)) and len(obj)<=300:
        if isinstance(obj,dict):return ['dict',sorted([stable(k),stable(v)] for k,v in obj.items())]
        vals=[stable(x) for x in obj]
        return [type(obj).__name__,sorted(vals) if isinstance(obj,set) else vals]
    raise ValueError
def has_float(v):
    if isinstance(v,float):return True
    if isinstance(v,(tuple,list,set)):return any(has_float(e) for e in v)
    if isinstance(v,dict):return any(has_float(e) for pair in v.items() for e in pair)
    return False
class Expired(BaseException):pass
def expire(*_):raise Expired()
def child(conn,code,entry,inputs,reference):
    try:
        resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
        resource.setrlimit(resource.RLIMIT_CPU,(2,2))
        signal.signal(signal.SIGALRM,expire)
        redirect=io.StringIO();answers=[]
        with contextlib.redirect_stdout(redirect),contextlib.redirect_stderr(redirect):
            namespace={}
            exec('from typing import *',namespace)
            exec(code,namespace)
            fn=namespace[entry]
            for arg in inputs:
                signal.setitimer(signal.ITIMER_REAL,.2)
                try:
                    result=fn(*copy.deepcopy(arg))
                    if reference and has_float(result):raise Expired()
                    normalized=json.dumps(stable(result),ensure_ascii=False,separators=(',',':'))
                    if len(normalized)>32768:raise Expired()
                    answers.append([hashlib.sha256(normalized.encode()).hexdigest(),repr(result)[:160]])
                except (MemoryError,RecursionError,Expired):raise
                except Exception as err:
                    if reference:raise
                    answers.append(['exception',type(err).__name__])
                finally:signal.setitimer(signal.ITIMER_REAL,0)
        conn.send(answers)
    except BaseException:pass
    finally:conn.close()
def evaluate(code,row,reference=False):
    ctx=mp.get_context('fork');reader,writer=ctx.Pipe(False)
    p=ctx.Process(target=child,args=(writer,code,row['entry'],row['probes']+row['hidden'],reference))
    p.start();writer.close()
    try:
        if reader.poll(2.5):return reader.recv()
    except EOFError:pass
    finally:
        reader.close();p.join(.05)
        if p.is_alive():p.kill();p.join()
    return None
def main():
    rows=json.loads(gzip.decompress(Path('/tmp/jobs.gz').read_bytes()));out=[]
    for row in rows:
        oracle=evaluate(row['ref'],row,True)
        if oracle is None:out.append(dict(id=row['id'],oracle=None,runs={}));continue
        runs={m:evaluate(c,row) for m,c in row['candidates'].items()}
        out.append(dict(id=row['id'],oracle=oracle,runs=runs))
    Path('/tmp/results.gz').write_bytes(gzip.compress(json.dumps(out).encode(),mtime=0))
    print('Complete:',len(out),'functions')
if __name__=='__main__':main()
