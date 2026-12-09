"""JAUD: frozen request texts in the live client vs PROTOCOL section 1 and vs the frozen client copy."""
import importlib.util, os, re
os.chdir(os.path.expanduser("~/Downloads/llm-juries-research/interp_oct17"))
JC = "overturn/freshroute/JC"
def load(p, name):
    s = importlib.util.spec_from_file_location(name, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
live, frozen = load(f"{JC}/code/run_jev_classify.py", "live"), load(f"{JC}/run_work/run_jev_classify.frozen.py", "frozen")
for k in ("CHOICE_INSTR", "CHOICE_CRIT", "NOUL_INSTR", "NOUL_CRIT"):
    print(k, "live == frozen:", getattr(live, k) == getattr(frozen, k))
P = open(f"{JC}/PROTOCOL.md").read()
quote = re.search(r"> (Label this question.*?MIXED = both\.)", P).group(1)
print("CHOICE_INSTR == protocol quote:", live.CHOICE_INSTR == quote)
rows = dict(re.findall(r"\| `(REASONING|HOLISTIC|MIXED)` \| (.*?) \|", P))
print("CHOICE_CRIT == protocol table:", {k: live.CHOICE_CRIT.get(k) == v for k, v in rows.items()})
print("NOUL_INSTR in protocol:", f'"{live.NOUL_INSTR}"' in P)
flat = re.sub(r"\s+", " ", P)
print("NOUL_CRIT in protocol:", {k: v in flat for k, v in live.NOUL_CRIT.items()})
