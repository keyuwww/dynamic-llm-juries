import sys, numpy as np, pandas as pd
sys.argv=[sys.argv[0]]; sys.path.insert(0,"overturn/gutaxes/A/code")
import frozen_a as FA
T=pd.read_pickle("overturn/gutaxes/A/skeptic_work/T.pkl")
H=T[T.half=="held"].reset_index(drop=True); chk=H[H.chk]
pd.set_option("display.width",200)
# base rate, gold prevalence, tokens, accuracies by bench x D (checkable)
g=chk.groupby(["bench","D"]).agg(n=("d","size"),gold1=("gold","mean"),gut=("ok_TUNED-GUT","mean"),rsn=("ok_ALWAYS-R","mean"),gain=("d","mean"),tok=("tok","mean"),raw=("ok_RAW-GUT","mean"))
g["maj"]=np.maximum(g.gold1,1-g.gold1); print((g*[1,100,100,100,100,1,100]).round(1) if False else g.round(3))
print(chk.groupby("D").agg(n=("d","size"),gold1=("gold","mean"),gut=("ok_TUNED-GUT","mean"),rsn=("ok_ALWAYS-R","mean"),tok=("tok","mean")).round(3))
# gain conditional on gold
print(chk.groupby(["D","gold"]).agg(n=("d","size"),gut=("ok_TUNED-GUT","mean"),rsn=("ok_ALWAYS-R","mean"),gain=("d","mean")).round(3))
# A1 within gold class, CI, with and without LB
for gv in (0,1):
    for nm,S in (("all",chk),("noLB",chk[chk.bench!="legalbench"])):
        print("A1 gold",gv,nm,FA.pt(FA.a1(S[S.gold==gv])[0]))
# A2b drop each bench (refill) and family split
Dv=T[T.half=="dev"].reset_index(drop=True)
for b in sorted(H.bench.unique()):
    Hx=H[H.bench!=b].reset_index(drop=True); R=FA.all_routers(Dv,Hx,parts=("C","D","CD"))
    q=Hx.qcluster.values
    print("without",b,"A2b",FA.pt(FA.boot(R["CD"]["ok"]-R["C"]["ok"],q)),"A2c",FA.pt(FA.boot(R["D"]["ok"]-R["C"]["ok"],q)))
R=FA.all_routers(Dv,H,parts=("C","D","CD"))
for fam,js in (("oss",FA.OSS),("qwen",FA.QWEN)):
    m=H.juror.isin(js).values; print(fam,"A2b",FA.pt(FA.boot((R["CD"]["ok"]-R["C"]["ok"])[m],H.qcluster.values[m])),"A2c",FA.pt(FA.boot((R["D"]["ok"]-R["C"]["ok"])[m],H.qcluster.values[m])))
# which cells CD skips vs C: share of skipped rows by bench
for p in ("C","CD","D"):
    sk=R[p]["skip"]; print(p,"skipped rows by bench", H[sk].bench.value_counts().to_dict(), "cells", H[sk][p].value_counts().to_dict())
