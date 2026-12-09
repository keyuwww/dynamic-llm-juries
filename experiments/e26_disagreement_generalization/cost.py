"""Read only our app lifetimes; conservative all-resource lifecycle accounting."""
import datetime as dt,json,re,subprocess,sys
from run_e26 import HERE,LIMITS,RATE,auth

def main():
    auth();modal=__import__('pathlib').Path(sys.executable).parent/'modal'
    apps={r['App ID']:r for r in json.loads(subprocess.check_output([str(modal),'app','list','--json']))}
    previous=json.loads((HERE.parent/'e23_e25_review_evidence/billing.json').read_text())['total_usd']
    records={};new=.25
    for model in LIMITS:
        log=HERE/(model+'.log');ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',log.read_text())) if log.exists() else set()
        assert len(ids)<=1
        id=next(iter(ids),None);app=apps.get(id,{})
        seconds=LIMITS[model]+120;status='reserved'
        if app.get('Stopped at'):
            seconds=(dt.datetime.fromisoformat(app['Stopped at'])-dt.datetime.fromisoformat(app['Created at'])).total_seconds()+5;status='stopped'
        elif app.get('Created at'):
            actual=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(app['Created at'])).total_seconds()+5
            seconds=max(seconds,actual)
        records[model]=dict(app=id,status=status,seconds=seconds,cost=seconds*RATE);new+=seconds*RATE
    for manifest in HERE.glob('*-recovery-*-manifest.json'):
        config=json.loads(manifest.read_text());tag=manifest.name.removesuffix('-manifest.json')
        log=HERE/(tag+'.log');ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',log.read_text())) if log.exists() else set()
        assert len(ids)<=1
        id=next(iter(ids),None);app=apps.get(id,{});seconds=config['timeout']+config['startup_seconds'];status='reserved'
        if app.get('Stopped at'):
            seconds=(dt.datetime.fromisoformat(app['Stopped at'])-dt.datetime.fromisoformat(app['Created at'])).total_seconds()+5;status='stopped'
        records[tag]=dict(app=id,status=status,seconds=seconds,cost=seconds*RATE);new+=seconds*RATE
    out=dict(previous_usd=previous,new_usd=new,total_usd=previous+new,limit_usd=20,buffer_usd=.25,rate_per_second=RATE,runs=records,checked_at=dt.datetime.now(dt.timezone.utc).isoformat())
    (HERE/'billing.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));assert previous+new<=20
if __name__=='__main__':main()
