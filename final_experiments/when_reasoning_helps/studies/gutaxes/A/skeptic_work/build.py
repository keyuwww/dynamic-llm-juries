import sys, os
sys.argv=[sys.argv[0]]
sys.path.insert(0,"overturn/gutaxes/A/code")
import frozen_a as FA, labels_io
Ld,info=labels_io.read_diff("primary")
T=FA.with_diff(FA.base(),Ld)
T.to_pickle("overturn/gutaxes/A/skeptic_work/T.pkl")
Lq,_=labels_io.read_diff("qa"); Lq.to_pickle("overturn/gutaxes/A/skeptic_work/Lq.pkl")
print(T.shape, list(T.columns))
