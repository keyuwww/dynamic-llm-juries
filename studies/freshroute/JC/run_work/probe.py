import sys, time; sys.path.insert(0, "overturn/freshroute/JC/code"); sys.path.insert(0, ".")
import run_jev_classify as R
from tools import ledger
k = R.load_or_key(); j = R.Jev(R.OR_MODEL, "openrouter", k)
j.b.client  # built
R.ledger_do(ledger.check, "openrouter", "JCRUN")
t=time.time()
try:
    r = j("noul", "What is 2 + 2?"); print("ok", round(time.time()-t,2), r)
    R.ledger_do(ledger.charge, "openrouter", "JCRUN", r["in_tok"]*R.OR_PRICE, note="BRIEF45 probe during stall")
except Exception as e:
    print("ERR", round(time.time()-t,2), type(e).__name__, R.scrub(e))
