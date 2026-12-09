"""Reconcile only these studies' resource lifetimes and retain the previous ledger intact."""
import datetime as dt,json,re,subprocess,sys
from remote_cpu import auth,HERE
RATE=.001097+8*.0000131+32*.00000222
def run():
    auth();modal=__import__('pathlib').Path(sys.executable).parent/'modal'
    apps={r['App ID']:r for r in json.loads(subprocess.check_output([str(modal),'app','list','--json']))}
    prior=json.loads((HERE.parent/'e21_review_allocation/billing.json').read_text())['upper_estimate_usd']
    out={};new=.25
    for bench in ['mbpp','human','stress']:
        for model,ordinary_limit in [('qwen',1500),('llama',1000)]:
            limit=900 if bench=='stress' else ordinary_limit
            log=HERE/(bench+'-'+model+'.log');ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',log.read_text())) if log.exists() else set()
            assert len(ids)<=1
            id=next(iter(ids),None);r=apps.get(id,{})
            secs=limit+120;state='reserved'
            if r.get('Stopped at'):
                secs=(dt.datetime.fromisoformat(r['Stopped at'])-dt.datetime.fromisoformat(r['Created at'])).total_seconds()+5;state='stopped'
            out[bench+'-'+model]=dict(app=id,status=state,seconds=secs,cost=secs*RATE);new+=secs*RATE
    for f in sorted(HERE.glob('*-startup.log')):
        ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',f.read_text()))
        for id in ids:
            r=apps[id];start=dt.datetime.fromisoformat(r['Created at'])
            end=dt.datetime.fromisoformat(r['Stopped at']) if r.get('Stopped at') else dt.datetime.now(start.tzinfo)
            secs=(end-start).total_seconds()+5
            out[f.stem]=dict(app=id,status='stopped' if r.get('Stopped at') else 'terminating',seconds=secs,cost=secs*RATE);new+=secs*RATE
    for f in sorted(HERE.glob('*-cpu*.json')):
        o=json.loads(f.read_text());o['cost']=(o['seconds']+5)*(.0000131+.00000222);new+=o['cost'];out[f.stem]=o
    # Reserve missing CPU jobs before they finish when checking dispatch.
    new+=sum(.04 for b in ['mbpp','human'] if not (HERE/(b+'-cpu.json')).exists())
    obj=dict(previous_usd=prior,new_usd=new,total_usd=prior+new,limit_usd=20,checked=dt.datetime.now(dt.timezone.utc).isoformat(),buffer=.25,runs=out)
    (HERE/'billing.json').write_text(json.dumps(obj,indent=2));print('New/reserved',round(new,3),'cumulative',round(new+prior,3))
    assert new+prior<=20
if __name__=='__main__':run()
