"""HA3HN (post hoc, $0): card C's difficulty cells at full precision. Imports gutaxes/A/code/frozen_a.py unchanged, swaps its
2-decimal pt for 6 decimals, rebuilds the held-out half as its __main__ does and calls shape() only (nothing written)."""
import importlib.util, os, sys
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
os.chdir(ROOT); sys.path.insert(0, "overturn/gutaxes/A/code")
spec = importlib.util.spec_from_file_location("fa", "overturn/gutaxes/A/code/frozen_a.py")
FA = importlib.util.module_from_spec(spec); spec.loader.exec_module(FA); os.chdir(ROOT)
FA.pt = lambda t: [round(100 * float(v), 6) for v in t]
Ld, info = FA.labels_io.read_diff("primary"); T = FA.with_diff(FA.base(), Ld)
H = T[T.half == "held"].reset_index(drop=True)
sh = FA.shape(H)
print(sh[sh.klass.isin(["HOLISTIC", "CHECKABLE"])][["klass", "diff", "n_rows", "n_items", "tuned", "reasoned", "gain"]].to_string())
