"""Local-only report build; inference jobs must have completed."""
from report import main as base
from selective import main as selective
from tie_report import main as ties
from triage import main as triage
from paper_control import main as paper
from external_report import main as transfer
from case_report import main as memory
from expert_report import main as expert
from procedure_report import main as procedures
from robustness import main as robustness
from serving_cost import main as cost
from agreement import main as agreement
from audit_results import main as audit
from publish import main as publish

if __name__=='__main__':
    audit();base();selective();ties();triage();paper();transfer();memory();expert();cost();procedures();robustness();agreement();publish()
