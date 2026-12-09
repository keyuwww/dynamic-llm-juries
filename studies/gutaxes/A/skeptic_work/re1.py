import sys, itertools, numpy as np, pandas as pd
sys.argv=[sys.argv[0]]; sys.path.insert(0,"overturn/gutaxes/A/code")
import frozen_a as FA
T=pd.read_pickle("overturn/gutaxes/A/skeptic_work/T.pkl")
Dv=T[T.half=="dev"].reset_index(drop=True); H=T[T.half=="held"].reset_index(drop=True)
pt=FA.pt
# R1 reproduce
R=FA.all_routers(Dv,H,parts=("C","D","CD"))
q=H.qcluster.values
print("A2b",pt(FA.boot(R["CD"]["ok"]-R["C"]["ok"],q)),"A2c",pt(FA.boot(R["D"]["ok"]-R["C"]["ok"],q)))
chk=H[H.chk]
print("A1",pt(FA.a1(chk)[0]))
# R2 A1 drop each benchmark, with CI
for b in sorted(chk.bench.unique()):
    print(" A1 without",b,pt(FA.a1(chk[chk.bench!=b])[0]))
print(" A1 FB+PPE only",pt(FA.a1(chk[chk.bench.isin(["financebench","ppe"])])[0]))
print(" A1 equal-weight w/o LB", end=" "); print(pt(FA.a1(chk[chk.bench!="legalbench"],weights="eq")[0]))
# HARD-MEDIUM and MEDIUM-EASY (inverted U?)
print(" MEDIUM-EASY",pt(FA.a1(chk,hi="MEDIUM",lo="EASY")[0])," HARD-MEDIUM",pt(FA.a1(chk,hi="HARD",lo="MEDIUM")[0]))
print(" MEDIUM-EASY w/o LB",pt(FA.a1(chk[chk.bench!="legalbench"],hi="MEDIUM",lo="EASY")[0])," HARD-MEDIUM w/o LB",pt(FA.a1(chk[chk.bench!="legalbench"],hi="HARD",lo="MEDIUM")[0]))
# dev pooled A1 + dev without processbench etc
dchk=Dv[Dv.chk]; print("dev A1",pt(FA.a1(dchk)[0]))
# R3 every order for D and C on held-out (in-sample oracle), tokens and calls
def route_order(Hh,col,order,unit="tok"):
    rk={c:i for i,c in enumerate(order)}
    rat=({c:float(rk[c]) for c in order},{}, 0.0)
    return FA.route_at(Hh,col,rat,unit=unit)
okR=H["ok_ALWAYS-R"].values
for col,levels in (("D",FA.LEVELS),("C",("HOLISTIC","MIXED","REASONING"))):
    for o in itertools.permutations(levels):
        ok,sk,s=route_order(H,col,list(o))
        print(f" {col} order {o}: minus ALWAYS {100*(ok-okR).mean():.2f}  saved {100*s:.1f}")
