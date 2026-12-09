"""Combine immutable original and extension artifacts; rebuild the four-benchmark report offline."""
import json,shutil
from pathlib import Path
import build_report as report
import run
ROOT=run.HERE/'results';OUT=ROOT/'validation_combined_v1'
def read(p):return json.loads(p.read_text())
def main():
 OUT.mkdir(exist_ok=True);old=ROOT/'validation_v1';new=ROOT/'pairwise_extension_v1'
 assert read(new/'run_status.json')['complete'], 'Extension not complete'
 manifests=[read(x/'manifest.json') for x in [old,new]];m=manifests[0];assert m['config']['mapping']==manifests[1]['config']['mapping']
 m['config']['counts'].update(manifests[1]['config']['counts']);m['config']['source_sha256'].update(manifests[1]['config']['source_sha256']);m['cases']+=manifests[1]['cases'];m['splits']+=manifests[1]['splits'];m['extension_note']='JudgeBench and MT-Bench human: 0/2/4 demonstrations; same grouped three-split quarter-size design; MT-Bench includes complete conversations. Exploratory pre-existing cache subsets.'
 run.dump(OUT/'manifest.json',m);requests={};responses={}
 for source in [old,new]:
  requests.update(read(source/'requests.json'))
  for l in (source/'responses.jsonl').read_text().splitlines():
   r=json.loads(l);responses[r['request_hash']]=r
 run.dump(OUT/'requests.json',requests);(OUT/'responses.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in responses.values()));run.dump(OUT/'run_status.json',dict(complete=len(responses)==len(requests),completed=len(responses)))
 pre=[read(x/'preflight.json') for x in [old,new]];run.dump(OUT/'preflight.json',dict(max_input=max(x['max_input'] for x in pre)))
 run.PATHS.update({b:f'experiments/cross_benchmark/results/{b}/judgments.jsonl' for b in ['judgebench','mtbhuman']})
 report.TITLE.update({'judgebench':'JudgeBench','mtbhuman':'MT-Bench human'});report.OUT=OUT;report.main()
if __name__=='__main__':main()
