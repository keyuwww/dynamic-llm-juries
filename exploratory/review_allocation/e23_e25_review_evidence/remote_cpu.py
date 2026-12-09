import base64,hashlib,json,os,sys,time
from pathlib import Path
import modal
HERE=Path(__file__).resolve().parent
def auth():
    for l in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=l.partition('=');name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if name:os.environ.setdefault(name,v.strip().strip('"').strip("'"))
def main(bench):
    auth();out=HERE/(bench+'-traces.json.gz')
    if out.exists():return
    start=time.time();app=modal.App.lookup('e24-e25-code-executions',create_if_missing=True)
    bootstrap="""import sys,base64,subprocess,hashlib,time
from pathlib import Path
Path('/tmp/runner.py').write_bytes(base64.b64decode(sys.stdin.readline()))
Path('/tmp/jobs.gz').write_bytes(base64.b64decode(sys.stdin.readline()))
subprocess.run([sys.executable,'-I','/tmp/runner.py'],check=True,stdout=sys.stderr)
data=Path('/tmp/results.gz').read_bytes()
for i in range(0,len(data),1536):
    print('CHUNK',i,base64.b64encode(data[i:i+1536]).decode(),flush=True)
    time.sleep(.035)
print('DONE',len(data),hashlib.sha256(data).hexdigest(),flush=True)
sys.stdin.readline()
"""
    sb=modal.Sandbox.create('python','-I','-u','-c',bootstrap,app=app,image=modal.Image.debian_slim(python_version='3.12'),timeout=900,cpu=(1.,1.),memory=(1024,1024),block_network=True)
    try:
        payload=b'\n'.join(base64.b64encode(f.read_bytes()) for f in [HERE/'execute_isolated.py',HERE/(bench+'-source-inputs.json.gz')])+b'\n'
        for i in range(0,len(payload),32768):
            sb.stdin.write(payload[i:i+32768]);sb.stdin.drain()
        chunks={};info=None;buffer=''
        for output in sb.stdout:
            buffer+=output
            while '\n' in buffer:
                line,buffer=buffer.split('\n',1)
                if line.startswith('CHUNK '):
                    _,i,value=line.split();chunks[int(i)]=base64.b64decode(value,validate=True)
                if line.startswith('DONE '):
                    _,size,checksum=line.split();info=(int(size),checksum)
            if info:break
        if not info:raise RuntimeError(sb.stderr.read()[-800:])
        for i in range(0,info[0],1536):
            if i not in chunks:
                job=sb.exec('python','-c',"import sys,base64;from pathlib import Path;i=int(sys.argv[1]);print(base64.b64encode(Path('/tmp/results.gz').read_bytes()[i:i+1536]).decode())",str(i))
                chunks[i]=base64.b64decode(job.stdout.read().strip(),validate=True)
        data=b''.join(chunks[i] for i in range(0,info[0],1536))
        assert len(data)==info[0] and hashlib.sha256(data).hexdigest()==info[1]
        sb.stdin.write_eof();sb.stdin.drain()
        import gzip
        rows=json.loads(gzip.decompress(data));print('Completed',bench,len(rows),'functions')
        tmp=out.with_suffix('.part');tmp.write_bytes(data);tmp.replace(out)
    finally:
        sb.terminate()
        (HERE/(bench+'-cpu.json')).write_text(json.dumps(dict(sandbox_id=sb.object_id,seconds=time.time()-start,timeout=900,cpu=1,memory_gib=1),indent=2))
if __name__=='__main__':main(sys.argv[1])
