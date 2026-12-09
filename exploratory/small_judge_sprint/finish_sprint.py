"""Close the authorized ten-hour sprint after its deadline; offline artifacts only.

Never dispatches model calls or training. Notion/goal completion are separate
explicit final handoff actions by the research agent.
"""
import json,datetime,hashlib,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent;ROOT=H.parents[1]
s=json.loads((H/'sprint.json').read_text())
if s['status']=='complete':raise SystemExit('Sprint already closed; use report_all.py or package_reports.py for offline rebuilding')
now=datetime.datetime.now(datetime.timezone.utc);deadline=datetime.datetime.fromisoformat(s['deadline_utc'].replace('Z','+00:00'))
if now<deadline:raise SystemExit('Ten-hour research window has not ended; no completion state changed')
assert hashlib.sha256((H/'primary/freeze.json').read_bytes()).hexdigest()=='da6b3b8a1e68a44da0305d85cc2e9c9555c9b6de6fe92137471db128bc936ffc'
for name in ['primary','finqa_transfer']:assert json.loads((H/name/'status.json').read_text())['complete']
for name in ['render_metrics.json','link_audit.json']:assert not json.loads((H/'qa'/name).read_text())['failures']
def run(name):
    subprocess.run([sys.executable,str(H/name)],cwd=ROOT,check=True)
run('budget_audit.py');run('budget_breakdown.py')
b=json.loads((H/'final_budget_audit.json').read_text());assert b['total_finish_forecast']<20 and b['unique_new_successful_calls']==26603 and b['completed_training_runs']==18
assert b['request_ledger_integrity']['requests_without_success_or_recorded_failure']==0
s.update(status='complete',finished_utc=now.isoformat().replace('+00:00','Z'),elapsed_wall_seconds=(now-datetime.datetime.fromisoformat(s['start_utc'].replace('Z','+00:00'))).total_seconds(),
         conservative_new_total_forecast_usd=b['total_finish_forecast'],spent_recorded=b['total_finish_forecast'],
         last_checkpoint='Ten-hour sprint completed: all planned paid work finished and saved; $19.9318 conservative total, 26603 resolved successful requests,18 completed training runs,17 local adapter checkpoint archives and four hosted-only finance samplers. Frozen primary remains unchanged.56 publication records,38 HTML pages,33 child Notion directions. No broad large-model parity established. Final recommendation is verified procedures, source-held-out evaluation and bottleneck-specific learning; preference first replicates both-order bias control. No future spending committed.')
(H/'sprint.json').write_text(json.dumps(s,indent=2)+'\n')
try:
    for script in ['reproducibility_report.py','report_hub.py','finalize_html.py','audit_report_links.py','package_reports.py']:run(script)
except Exception:
    s['status']='active';s['last_checkpoint']='Research window ended, but final offline packaging failed; repair before completion.'
    (H/'sprint.json').write_text(json.dumps(s,indent=2)+'\n')
    raise
print(json.dumps(dict(status='complete',research_finished_utc=s['finished_utc'],elapsed_wall_seconds=s['elapsed_wall_seconds'],conservative_cost_usd=b['total_finish_forecast']),indent=2))
