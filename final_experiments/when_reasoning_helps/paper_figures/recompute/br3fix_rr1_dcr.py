"""BR3RR1 check D (post hoc, $0): the noise-free 12-cue regex (the mock's cues without its noise term) run through JC's frozen
analysis as if it were Jev (inject mode). Same p_check from the noise-free logistic. Reports summary bars incl. D-cr, and M1/M2."""
import importlib.util, re, json
import numpy as np, pandas as pd
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
spec = importlib.util.spec_from_file_location("an", ROOT + "/overturn/freshroute/JC/code/analyze.py"); an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
Q = an.qmap(); T = pd.read_parquet(f"{an.JC}/data/questions.parquet", columns=["qkey", "text"]).set_index("qkey").text
CUE = re.compile(r"\d|calculat|comput|code|python|function|how many|solve|equation|exactly|format|json|true or false|which of", re.I)
def z(t): return 0.6 * min(len(CUE.findall(t[:2000])), 5) - (0.8 if len(t) < 400 else 0.0)
inj = []
for set_ in ("checkroute", "fresh"):
    U = Q[Q.set == set_].drop_duplicates("uid")[["uid", "qkey"]].copy()
    zz = U.qkey.map(lambda k: z(T[k]))
    L = pd.DataFrame(dict(uid=U.uid.values, label=np.where(zz > 0, "REASONING", "HOLISTIC")))
    P = pd.DataFrame(dict(uid=U.uid.values, p_check=1 / (1 + np.exp(-zz.values))))
    inj.append((L, P))
res, sets = an.run(inject=(inj[0][0], inj[1][0], inj[0][1], inj[1][1]), write=False)
print(json.dumps({s: res["summary"][s]["bars"] for s in ("checkroute", "fresh")}, indent=1, default=str))
for s, (S, P) in sets.items():
    for r in an.mechanism(S):
        if r["test"] in ("M1", "M2") and "minus" in str(r.get("klass")): print(s, r["test"], r["who"], r.get("gain"), r.get("benches"))
