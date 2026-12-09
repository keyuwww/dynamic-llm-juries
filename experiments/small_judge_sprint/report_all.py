"""Rebuild only offline reports. Never invokes sampling or training drivers."""
import subprocess,sys,datetime
from pathlib import Path
H=Path(__file__).resolve().parent
scripts=['audit.py','report_development.py','report_pilots.py','report_objectives.py','report_live.py','report_research_map.py','report_replication.py','report_transfer.py','report_geometry.py','report_retrieval.py','report_source_audit.py','report_supplemental.py','report_primary.py','report_scope.py','oracle_headroom.py','procedure_consistency_audit.py','report_procedure_control.py','report_native_operators.py','finqa_company_sensitivity.py','report_finqa_transfer.py','risk_target_audit.py','temperature_control.py','position_offset.py','report_position_offset.py','planning_precision.py','planning_inventory.py','official_split_audit.py','report_next_study.py','native_claim_audit.py','report_failure_curriculum.py','report_coevolution.py','diversity_identifiability.py','legacy_invalid_audit.py','near_duplicate_audit.py','audit_correction_certificate.py','report_correction_corpus.py','crowd_reliability.py','report_crowd_reliability.py','budget_breakdown.py','reproducibility_report.py','report_hub.py','finalize_html.py','audit_report_links.py']
def main():
 with (H/'report_build.log').open('w') as log:
  log.write('Offline report build '+datetime.datetime.now(datetime.timezone.utc).isoformat()+'\n')
  for name in scripts:
   log.write('\n'+name+'\n');log.flush();result=subprocess.run([sys.executable,str(H/name)],cwd=H.parents[1],stdout=log,stderr=subprocess.STDOUT)
   if result.returncode:raise SystemExit(f'Offline build failed in {name}; see report_build.log')
 print('All offline reports rebuilt; hub generated after its supporting reports, then finalized and link-checked')
if __name__=='__main__':main()
