import sys, itertools, numpy as np, pandas as pd
sys.argv=[sys.argv[0]]; sys.path.insert(0,"overturn/gutaxes/A/code")
import frozen_a as FA
T=pd.read_pickle("overturn/gutaxes/A/skeptic_work/T.pkl")
H=T[T.half=="held"].reset_index(drop=True)
def route_order(Hh,col,order):
    rk={c:i for i,c in enumerate(order)}; return FA.route_at(Hh,col,({c:float(rk[c]) for c in order},{},0.0))
for nm,Hx in (("noLB",H[H.bench!="legalbench"].reset_index(drop=True)),("noLB_noFB",H[~H.bench.isin(["legalbench","financebench"])].reset_index(drop=True))):
    okR=Hx["ok_ALWAYS-R"].values
    bd=max((100*(route_order(Hx,"D",list(o))[0]-okR).mean(),o) for o in itertools.permutations(FA.LEVELS))
    bc=max((100*(route_order(Hx,"C",list(o))[0]-okR).mean(),o) for o in itertools.permutations(("HOLISTIC","MIXED","REASONING")))
    print(nm,"best D",bd,"best C",bc)
# per benchmark best orders
for b,G in H.groupby("bench"):
    G=G.reset_index(drop=True); okR=G["ok_ALWAYS-R"].values
    bd=max((round(100*(route_order(G,"D",list(o))[0]-okR).mean(),2),o) for o in itertools.permutations(FA.LEVELS))
    cl=[c for c in ("HOLISTIC","MIXED","REASONING") if c in set(G.C)]
    bc=max((round(100*(route_order(G,"C",list(o))[0]-okR).mean(),2),o) for o in itertools.permutations(cl))
    print(b,"best D",bd,"best C",bc)
# gold-noise proxy: items where all 3 jurors' reasoned verdicts agree and contradict gold
chk=H[H.chk]
g=chk.groupby(["bench","D","item_key"]).agg(nj=("juror","nunique"),okr=("ok_ALWAYS-R","mean"))
g=g[g.nj==3]
u=g.groupby(["bench","D"]).agg(items=("okr","size"),all_wrong=("okr",lambda s:(s==0).mean()),all_right=("okr",lambda s:(s==1).mean()))
print(u.round(3))
print(g.groupby("D").agg(items=("okr","size"),all_wrong=("okr",lambda s:(s==0).mean())).round(3))
