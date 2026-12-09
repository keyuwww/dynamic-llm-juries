"""C2 exploratory checks ($0, after the frozen analysis; not part of the verdict). Reads out/test_scored.parquet and out/ok_t30.npy."""
import hashlib, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa
W = "overturn/gutpaper/promote/C2"; T = pd.read_parquet(f"{W}/out/test_scored.parquet"); OK = np.load(f"{W}/out/ok_t30.npy")
F = pd.read_parquet(f"{W}/out/frame.parquet")
fmt = lambda p: "%+.2f [%+.2f, %+.2f]" % tuple(100 * v for v in p)
b = lambda d, a, c: K.boot((d[a] - d[c]).values, d.qcluster.values)
print("## Leave one benchmark out, SWAVG - mean T30")
for bn in sorted(T.bench.unique()):
    d = T[T.bench != bn]; print(f"  without {bn}: {fmt(b(d, 'ok_SWAVG', 'ok_T30'))}; " + "; ".join(f"{j} {fmt(b(e, 'ok_SWAVG', 'ok_T30'))}" for j, e in d.groupby('juror')))
d = T[T.cell != "rmbench|safety-response"]; print(f"  without rmbench|safety-response: {fmt(b(d, 'ok_SWAVG', 'ok_T30'))}")
print("## One-order label-free cuts (skeptic alternative 3): median / mean of unlabelled cal-pool margins per juror x cell")
cal = F[F.split == "cal"]
for name, fn in (("median", np.nanmedian), ("mean", np.nanmean)):
    c = {k: fn(g.m) for k, g in cal.groupby(["juror", "cell"])}
    t = np.array([c[(j, s)] for j, s in zip(T.juror, T.cell)]); T[f"ok_{name}"] = ((T.m.values > t).astype(int) == T.gold.values).astype(float)
    print(f"  SWAVG - {name} cut: {fmt(b(T, 'ok_SWAVG', 'ok_' + name))}; {name} - mean T30: {fmt(b(T, 'ok_' + name, 'ok_T30'))}")
print("## Per-draw share of draws with D_k > 0, by juror x benchmark")
for (j, bn), d in T.groupby(["juror", "bench"]):
    ix = d.index.values; Dk = (d.ok_SWAVG.values[:, None] - OK[ix]).mean(0); print(f"  {j} {bn}: mean {100 * Dk.mean():+.2f}, share > 0 {np.mean(Dk > 0):.2f}")
print("## Swap consistency and SWAVG gain")
T["cons"] = np.sign(T.m) == np.sign(T.m_sw)
for (j, c), d in T.groupby(["juror", "cons"]):
    print(f"  {j} consistent={c}: n {len(d)}, acc SWAVG {100 * d.ok_SWAVG.mean():.1f}, RAW {100 * d.ok_RAW.mean():.1f}, T30 {100 * d.ok_T30.mean():.1f}")
