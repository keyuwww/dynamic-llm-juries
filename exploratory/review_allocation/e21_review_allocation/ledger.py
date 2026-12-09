"""Conservative spending estimates from Modal app lifetimes; records IDs without credentials."""
import datetime as dt,json,os,re,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
RATE=.001097+8*.0000131+32*.00000222
LIMITS={'qwen':4200,'llama':4200,'qwen-headers':2100,'llama-headers':2100,'long-cap':2100}
def snapshot(include_nano,include_confirmation=False):
    for l in (HERE.parents[1]/'.env').read_text().splitlines():
        k,_,v=l.partition('=');name={'token_id':'MODAL_TOKEN_ID','token_secret':'MODAL_TOKEN_SECRET','MODAL_TOKEN_ID':'MODAL_TOKEN_ID','MODAL_TOKEN_SECRET':'MODAL_TOKEN_SECRET'}.get(k.strip())
        if name:os.environ.setdefault(name,v.strip().strip('"').strip("'"))
    cli=Path(sys.executable).parent/'modal'
    listed=json.loads(subprocess.check_output([str(cli),'app','list','--json']))
    apps={r['App ID']:r for r in listed}
    limits=dict(LIMITS)
    if include_nano:limits['nano']=4200
    if include_confirmation:limits.update({'e22-qwen':2500,'e22-llama':1500})
    records={}
    for key,limit in limits.items():
        log=(HERE.parent/'e22_review_confirmation'/(key[4:]+'-run.log')) if key.startswith('e22-') else HERE/(key+'-run.log')
        ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',log.read_text())) if log.exists() else set()
        if len(ids)>1:raise RuntimeError('multiple launches: reconcile before spending')
        app_id=next(iter(ids),None);r=apps.get(app_id,{})
        if r.get('Stopped at') and r.get('Created at'):
            seconds=(dt.datetime.fromisoformat(r['Stopped at'])-dt.datetime.fromisoformat(r['Created at'])).total_seconds()
            state='stopped';reserve=(seconds+5)*RATE
        else:
            seconds=None;state=r.get('State','reserved')
            reserve=(limit+120)*RATE
        records[key]=dict(app=app_id,state=state,app_seconds=seconds,reserve_usd=reserve)
    total=.25+sum(r['reserve_usd'] for r in records.values())
    obj=dict(timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),allowance=20,rate_per_sec=RATE,records=records,
        upper_estimate_usd=total,additional_buffer_usd=.25,
        basis='Full application lifetime at one H100, eight requested physical CPU cores and 32 GiB per worker, plus five seconds per completed app and a shared buffer. Estimates gross resources before credits. CPU or memory bursts can change billing. This is not an invoice.')
    (HERE/'billing.json').write_text(json.dumps(obj,indent=2))
    print(json.dumps(obj,indent=2))
    return total
if __name__=='__main__':snapshot('--nano' in sys.argv,'--confirmation' in sys.argv)
