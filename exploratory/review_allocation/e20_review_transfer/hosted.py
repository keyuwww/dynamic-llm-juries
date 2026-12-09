"""Fresh hosted judge votes with persistent per-request debit reservations."""
import asyncio,fcntl,json,os,sqlite3,sys,time
from prepare import HERE,load,seq,DEADLINE
from common import load_env,POOL_BY_KEY,TinkerChat
CAP=19.95
LIGHT='nemotron-3.5-lightning'
SPECS={k:POOL_BY_KEY[k] for k in ['qwen3.5-4b','nemotron3-nano-30b']}
SPECS[LIGHT]=dict(key=LIGHT,model='nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16',price_in=.195,price_out=.495)
def charge(spec,n,m):return (n*spec['price_in']+m*spec['price_out'])/1e6
def dbopen():
    db=sqlite3.connect(HERE/'hosted.sqlite')
    db.executescript('PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS jobs(model TEXT, h TEXT, state TEXT, debit REAL, response TEXT, primary key(model,h));')
    return db
async def main(followup=False):
    import tinker
    lock=open(HERE/'hosted.lock','w');fcntl.flock(lock,fcntl.LOCK_EX)
    load_env();service=tinker.ServiceClient();db=dbopen()
    model=LIGHT if followup else 'nemotron3-nano-30b'
    if not followup:
        caps={m.model_name for m in (await asyncio.to_thread(service.get_server_capabilities)).supported_models}
        if SPECS[model]['model'] not in caps:
            try:await asyncio.to_thread(service.create_sampling_client,base_model=SPECS[model]['model'])
            except Exception as exc:
                (HERE/'availability.json').write_text(json.dumps({'nano_listed':False,'error':type(exc).__name__,'alternative':SPECS[LIGHT]['model']},indent=2))
                model=LIGHT
    pairs=load('pairs.json.gz');prompts=load('prompts.json.gz')
    async def drive(name,phase):
        spec=SPECS[name];chat=await asyncio.to_thread(TinkerChat,spec,service,'off')
        ledger=name if phase=="original" else name+"/"+phase
        existing={h for h, in db.execute('select h from jobs where model=?',(ledger,))}
        hashes={h for r in pairs for h,c in zip(r['hashes'],r['cached']) if (not c or name==LIGHT) and h not in existing}
        if phase=='revote':
            hashes={h for r in pairs for h in r['hashes'][2:] if h not in existing}
        if phase=='backfill':
            hashes={h for r in pairs for h,c in zip(r['hashes'],r['cached']) if c and h not in existing}
        order=sorted(hashes,key=lambda h:seq('dispatch|'+h))
        print(ledger,chat.renderer_name,'jobs',len(order),flush=True)
        sem=asyncio.Semaphore(32)
        async def run(h):
            async with sem:
                if time.time()>DEADLINE-170:return
                msgs=[dict(role='user',content=prompts[h])]
                tok=chat.renderer.build_generation_prompt(msgs)
                n=tok.length() if callable(tok.length) else tok.length
                if n+4096>65536:raise ValueError('unsupported prompt length')
                worst=charge(spec,n,4096)
                spend=db.execute('select coalesce(sum(debit),0) from jobs').fetchone()[0]
                if spend+worst>CAP:return
                db.execute('insert into jobs values(?,?,?,?,?)',(ledger,h,'dispatched',worst,None));db.commit()
                try:
                    reply=await asyncio.wait_for(chat.chat(msgs,max_tokens=4096,temperature=.7,seed=20201117 if phase=="revote" else 20201116),min(180,DEADLINE-time.time()-30))
                    assert reply['n_in']==n and reply['n_out']<=4096
                    db.execute('update jobs set state=?,debit=?,response=? where model=? and h=?',('done',charge(spec,n,reply['n_out']),json.dumps(reply),ledger,h));db.commit()
                except Exception as exc:
                    db.execute('update jobs set state=?,response=? where model=? and h=?',('unconfirmed',json.dumps(str(exc).replace(os.environ['TINKER_API_KEY'],'[redacted]')[:550]),ledger,h));db.commit()
        await asyncio.gather(*(run(h) for h in order))
    tasks=[('qwen3.5-4b','original'),(model,'original')] if not followup else [('qwen3.5-4b','backfill'),('qwen3.5-4b','revote'),(model,'revote')]
    outs=await asyncio.gather(*(drive(n,ph) for n,ph in tasks),return_exceptions=True)
    for out in outs:
        if isinstance(out,BaseException):print(type(out).__name__,str(out).replace(os.environ['TINKER_API_KEY'],'[redacted]')[:1000],flush=True)
    print(db.execute('select model,state,count(*),sum(debit) from jobs group by model,state').fetchall(),flush=True)
if __name__=='__main__':asyncio.run(main("--followup" in sys.argv))
