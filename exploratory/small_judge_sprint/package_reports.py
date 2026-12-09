"""Package static HTML/compact evidence only. No API calls, raw weights or secrets."""
import json,hashlib,datetime,zipfile,re
from pathlib import Path
H=Path(__file__).resolve().parent;ROOT=H.parents[1];R=ROOT/'reports/small-judge-sprint';E=R/'evidence'
s=json.loads((H/'sprint.json').read_text());b=json.loads((H/'final_budget_audit.json').read_text())
freeze=hashlib.sha256((H/'primary/freeze.json').read_bytes()).hexdigest()
assert freeze=='da6b3b8a1e68a44da0305d85cc2e9c9555c9b6de6fe92137471db128bc936ffc'
assert b['total_finish_forecast']<=20
children=json.loads((H/'notion_children.json').read_text());assert len(children)==33
E.mkdir(exist_ok=True);(E/'notion_direction_pages.json').write_text(json.dumps(children,indent=2)+'\n')
receipt=dict(status=s['status'],generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
             research_start_utc=s['start_utc'],scheduled_ten_hour_finish_utc=s['deadline_utc'],research_finished_utc=s.get('finished_utc'),
             budget_cap_usd=20,conservative_new_experimental_total_usd=b['total_finish_forecast'],cost_is_invoice=False,
             unique_saved_successful_new_requests=b['unique_new_successful_calls'],completed_training_runs=b['completed_training_runs'],
             local_adapter_checkpoint_archives=b['locally_archived_adapters'],hosted_only_finance_sampler_checkpoints=4,
             verified_method_publication_records=len(json.loads((H/'literature/verified_methods.json').read_text())),html_pages=len(list(R.glob('*.html'))),notion_child_directions=len(children),
             centralized_notion_url='https://app.notion.com/p/4130d7b14b7381968271d871a2ac5b8c',primary_freeze_sha256=freeze,
             local_full_evidence_directory='experiments/small_judge_sprint',
             scope='Static reports and compact metrics only; full prompts/responses, public dataset snapshots, training ledgers and local adapter files remain in the workspace. No API keys, signed download URLs, full paper PDFs or pretrained model weights are included.')
(E/'run_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
readme=f'''SMALL-JUDGE RESEARCH SPRINT — ARTIFACT GUIDE

Start with index.html. It links every detailed report and the central Notion log.
These static HTML pages and SVG/PNG figures render without Python or network access.
External paper and Notion links require network access.

Status: {s['status']}
Research began: {s['start_utc']}; scheduled ten-hour finish: {s['deadline_utc']}
Recorded research finish: {s.get('finished_utc','Not yet marked complete')}
Conservative new experimental estimate: ${b['total_finish_forecast']:.5f} / $20.
This includes inference, conservative training reservations, bounded retained storage
and explicit failed-attempt reserve. It is not an invoice. Previous experiments,
researcher time, source-label creation and engineering are excluded.

READING ORDER
1. index.html — succinct recommendation and headline findings.
2. 19-reserved-evaluation.html — unchanged frozen primary results and limitations.
3. 29-next-study.html — proposed source-held-out study, controls, costs and precision.
4. 26-finqa-transfer.html — informative external probe and post-hoc tool repair.
5. 24-matched-process-control.html — learning programs versus choosing answers.
6. 35-student-corrections.html — reusable checked correction corpus; no new training.
7. 00-research-map.html — {receipt['verified_method_publication_records']} publication records, mechanisms and limits.
8. 30-reproducibility.html — evidence registry, preservation, invalids and cost ledger.
All other directions and negative findings remain linked from the home page.

KEY BOUNDARIES
- Finance improves 66.7% to78.3%; selected cached expert79.0%. Parity is unestablished.
- Preference primary training ties its base. Both-order base78.0% is secondary.
- Small synthetic/tool probes are not broad judge parity or official FinQA scores.
- Benchmark agreement, factual correctness, valid serialization and useful coverage
  are different outcomes. Public aggregate/pretraining exposure remains possible.
- Proposed future experiments and generated curricula are not trained-model gains.
- Publication status is verified; replication, correctness and domain transfer are
  separate questions. Unconfirmed venue records are excluded from the core list.

WHAT IS SAVED
The portable bundle contains {receipt['html_pages']} HTML pages, figures, compact metrics,
publication/source links, run receipt, checksums and Notion page index.
The full workspace evidence remains under experiments/small_judge_sprint/:
  inference/requests.jsonl, calls.jsonl, failures.jsonl — prompts, raw outputs,
    tokens/log probabilities, termination metadata, configuration hashes and prices.
  distillation/ — training datasets/masks, optimizer outputs, ledgers and archives.
  primary/ — immutable protocol, source eligibility and all primary predictions.
  finqa_transfer/data/ — pinned public train/dev/test snapshots and source receipts.
  correction_corpus/ —192 verified repair records and curation-audit results.
  cashflow_operators/ —795 verified synthetic contrasts (not used for new training).
  literature/ — verified bibliography, locally read PDFs/text and status exclusions.
  sprint.json, final_budget_audit.json — timing, Notion IDs and reconciled forecast.

There are18 completed training runs and17 local PEFT adapter checkpoint archives;
these are checkpoint versions, not a one-to-one run count. Base model weights must
be obtained separately for a compatible local PEFT runtime. Four finance samplers
are hosted-only: three CV samplers retain30 days, final finance refit180 days.
Their complete saved call/training outputs remain local after expiration. Most
other full optimizer states retain21 days, samplers30 days; exported local adapters
do not expire. Hosted external-adapter import was unavailable for this organization.

OFFLINE REPORT REBUILD
Use a Python environment with evidence/environment.json package versions.
This session used /tmp/jury-router-env/bin/python.
Run only:
  python experiments/small_judge_sprint/report_all.py
The whitelist rebuilds analyses/reports from local cached data, without inference
or training. The ZIP alone is not the full raw-data/weight workspace.
Do not indiscriminately execute every Python file: separate paid experiment drivers
exist for future authorized work. Their exact outputs are already saved.

INTEGRITY AND REUSE
SHA256SUMS.txt lists every portable artifact except itself. The full local registry
and adapter checksums are in evidence/. Exact cached-request reuse saves API costs;
new questions, model revisions or modified prompts require a new experiment.
The original primary freeze hash is {freeze}.
Notion overview: {receipt['centralized_notion_url']}
All33 child directions are listed in evidence/notion_direction_pages.json.
'''
for a,c in [('to78.3%','to 78.3%'),('expert79.0%','expert 79.0%'),('base78.0%','base 78.0%'),('—192','— 192'),('—795','— 795'),('are18','are 18'),('and17','and 17'),('retain30','retain 30'),('refit180','refit 180'),('retain21','retain 21'),('samplers30','samplers 30'),('All33','All 33')]:readme=readme.replace(a,c)
(R/'README.txt').write_text(readme)
paths=sorted(p for p in R.rglob('*') if p.is_file() and not any(x.startswith('.') for x in p.relative_to(R).parts) and p.name!='SHA256SUMS.txt')
for p in paths:
    assert not p.is_symlink()
    if p.suffix in ['.html','.json','.txt','.csv','.svg']:
        assert not re.search(r'X-Amz-Signature=|X-Goog-Signature=|Authorization:\s*Bearer\s+[^<\s]+',p.read_text(),re.I),p
checksums=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(R))+'\n' for p in paths)
(R/'SHA256SUMS.txt').write_text(checksums)
archive=R.parent/'small-judge-sprint.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in paths+[R/'SHA256SUMS.txt']:z.write(p,'small-judge-sprint/'+str(p.relative_to(R)))
digest=hashlib.sha256(archive.read_bytes()).hexdigest();archive.with_suffix('.zip.sha256').write_text(digest+'  '+archive.name+'\n')
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for line in z.read('small-judge-sprint/SHA256SUMS.txt').decode().splitlines():
        expected,name=line.split('  ',1)
        assert hashlib.sha256(z.read('small-judge-sprint/'+name)).hexdigest()==expected,name
print(json.dumps(dict(status=s['status'],html_pages=receipt['html_pages'],portable_files=len(paths)+1,archive_bytes=archive.stat().st_size,archive_sha256=digest,archive=str(archive.relative_to(ROOT))),indent=2))
