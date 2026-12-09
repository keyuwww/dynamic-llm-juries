"""JAUD3 a01: own sha256 of every FREEZE.json file, frozen client copy, prompt texts in live vs frozen client, v113 move."""
import hashlib, json, os, re, ast
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
JC = "overturn/freshroute/JC"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
F = json.load(open(f"{JC}/FREEZE.json"))
diff = [p for p, h in F["sha256"].items() if (sha(p) if os.path.exists(p) else "missing") != h]
print("frozen_at", F["frozen_at"], "files", len(F["sha256"]), "differ", diff)
print("jev_dir_at_freeze", F["jev_dir_at_freeze"])
fz = F["sha256"][f"{JC}/code/run_jev_classify.py"]
for p in (f"{JC}/run_work/run_jev_classify.frozen.py", f"{JC}/run_work/run_jev_classify.openrouter.py", f"{JC}/code/run_jev_classify.py"):
    print(p.split("/")[-1], "== frozen client:", sha(p) == fz)
def consts(p):
    t = ast.parse(open(p).read()); out = {}
    for n in t.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("CHOICE_INSTR", "CHOICE_CRIT", "NOUL_INSTR", "NOUL_CRIT"):
            out[n.targets[0].id] = ast.literal_eval(n.value)
    return out
a = consts(f"{JC}/run_work/run_jev_classify.frozen.py"); b = consts(f"{JC}/code/run_jev_classify.py")
print("prompt constants found", sorted(a), "identical live vs frozen:", a == b and len(a) == 4)
P = open(f"{JC}/PROTOCOL.md").read()
for k, v in b.items():
    vals = [v] if isinstance(v, str) else list(v.values())
    print(k, "every text appears verbatim in PROTOCOL.md:", all(x in P for x in vals))
# v113 move
for f in ("choice.jsonl", "noul.jsonl"):
    print("jev_v113", f, sha(f"{JC}/jev_v113/{f}"))
print(open(f"{JC}/run_work/v113_sha_before.txt").read().strip())
# what in jev/ is real, and its snapshot
for f in sorted(os.listdir(f"{JC}/jev")):
    if f.endswith("_mock.jsonl"): continue
    L = [json.loads(l) for l in open(f"{JC}/jev/{f}") if l.strip()]
    print(f, len(L), "unique qkeys", len({x['qkey'] for x in L}), "models", sorted({x.get('jev_model') for x in L}), "via", sorted({x.get('via') for x in L}),
          "first t", min(x['t'] for x in L), "last t", max(x['t'] for x in L))
norm = lambda s: re.sub(r"\s+", " ", s)
print("NOUL_CRIT verbatim after whitespace normalisation:", all(norm(x) in norm(P) for x in b["NOUL_CRIT"].values()))
