"""HA3HN (post hoc, $0): Track R's frozen pooled split and routing at full precision. Imports R/analysis/frozen.py unchanged, swaps its
2-decimal pt for 6 decimals, and calls frame, split_table and routing directly (nothing written to R/out)."""
import importlib.util, os
ROOT = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17"
os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("r_fz", "overturn/freshroute/R/analysis/frozen.py")
F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F); os.chdir(ROOT)
F.pt = lambda t, k=100: [round(k * v, 6) for v in t]
T = F.frame(F.read_labels())
print(F.split_table(T)[["group", "klass", "n_rows", "gain"]].to_string())
print(F.split_table(T, "juror")[["group", "klass", "n_rows", "gain"]].to_string())
r = F.routing(T, "pooled")
for k in ("CLAUDE-ROUTE_minus_ALWAYS", "METADATA_minus_ALWAYS", "RANDOM_minus_ALWAYS", "tokens_saved_CLAUDE", "tokens_saved_METADATA", "tokens_saved_RANDOM"):
    print(k, r[k])
print("rows", len(T), "meta diff rows", (T["ok_METADATA"] - T["ok_ALWAYS-R"]).sum())
