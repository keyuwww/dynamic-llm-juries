import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e23_e25_review_evidence'))
from remote_cpu import auth
RATE=.001097+8*.0000131+32*.00000222

def main():
    auth()
    cli=str(Path(sys.executable).parent/'modal')
    apps={r['App ID']:r for r in json.loads(subprocess.check_output([cli,'app','list','--json']))}
    previous=json.loads((HERE.parent/'e26_disagreement_generalization/billing.json').read_text())['total_usd']
    runs={};spent=0
    for log in HERE.glob('*.log'):
        ids=set(re.findall(r'/main/(ap-[a-zA-Z0-9]+)',log.read_text()))
        for app_id in ids:
            app=apps[app_id]
            start=dt.datetime.fromisoformat(app['Created at'])
            end=dt.datetime.fromisoformat(app['Stopped at']) if app.get('Stopped at') else dt.datetime.now(start.tzinfo)
            seconds=(end-start).total_seconds()+5
            cost=RATE*seconds;spent+=cost
            runs[app_id]=dict(log=log.name,stopped=bool(app.get('Stopped at')),seconds=seconds,estimated_usd=cost)
    info=dict(previous_usd=previous,new_estimate_usd=spent,total_estimate_usd=previous+spent,
        limit_usd=20,remaining_usd=20-previous-spent,per_second_usd=RATE,
        checked=dt.datetime.now(dt.timezone.utc).isoformat(),runs=runs)
    (HERE/'billing.json').write_text(json.dumps(info,indent=2))
    print(json.dumps(info,indent=2))
    assert previous+spent<20

if __name__=='__main__':main()
