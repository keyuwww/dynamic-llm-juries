# BRIEF46: run the full contamination and frontier plan

Nov 29, 2026. Root `overturn/robustrun/`.

**The plan binds:** `overturn/robustplan/plan/PLAN.md`, with D.md, RT.md, C1.md, C2.md and F1.md as its support. Run the **full** set: X0,
X1, X2, X3, X4 (Terra, Sonnet 5.5 and the Opus 5.5 ceiling) and X5, with the designs, bars, power and stop rules exactly as written,
except for the changes below.

## Isaac's decisions (Nov 29)

1. **Proxy:** yes. The Shopify proxy is approved for the frontier judges, with a $90 cap: ledger teams RBX4P 4, RBX4T 18, RBX4S 32
   and RBX4O 36. Add catalog prices to `PROXY_PRICE` before any call, as F1 §8 says.
2. **Full set:** yes.
3. **Licenses:** the SmallMath license is fine.
4. **infini-gram mini:** yes, for the X0 exposure terciles.
5. **No Tinker.** Tinker is disabled, so:
   - **The X3 plant:** a LoRA rank-8 on gpt-oss-20b, trained and served on **Modal** (a training function on an H100 using the
     `hf-weights` volume; serve the merged model or the adapter with vLLM). If gpt-oss-20b LoRA does not work on Modal within $8, fall
     back to J09's Qwen3-8B plant, and log it in DEVIATIONS.md.
   - **The X5 generator:** Nemotron 3 Nano 30B served on **Modal** (add it to `tools/modal_serve.py` as a new function, without
     changing the others). Or justify a substitute from a different family to every judge.
6. **No hand check.** Replace Isaac's 20-twin check with automated checks:
   - **Every twin** is checked by two independent blind Claude checkers. Neither sees the other's work or which side won. A twin is kept
     only if both agree the preferred side is unchanged and the meaning is preserved. Report the agreement rates.
   - **Keep the code checks.**
   - **Report this** in the paper as "two independent model checkers", with 5 example pairs.
7. **Plan defaults:**
   - **Effort:** `medium` for Terra and Sonnet, `high` for Opus.
   - **Stack Exchange:** there is no Stack Apps key, so use the anonymous quota (300 requests a day) and plan the pull to fit. If it
     truly cannot, notify Isaac with the exact steps, and run everything else meanwhile.
   - **Wording fix (item 9):** record it in `FOR_PAPER.md` and do not edit `paper/`.

## Budget

| Item | Budget | How it is enforced |
|---|---|---|
| Modal real spend | $60 window (plan $35, plus Modal training and the generator) | `budget.json` and `guard()` before each Modal stage |
| Global hard cap | $300 | `tools/modal_meter.py` still applies |
| modalj ledger | teams RBX1, RBX2, RBX3, RBX3P, RBX5, RBX5G, RBPIL | already set in `tools/ledger.py` |
| Claude work through `pi` | about $50, uncounted | count it by hand in `COSTS.md` |

## Rules

- **Freeze:** freeze the protocol and `analyze.py` before any judge read on test items, then run a fake-data check. The frozen analysis
  runs once. Pilots use only the pilot items the plan names.
- **Robustness:** BRIEF27's R1 to R12 where relevant. Keep `DEVIATIONS.md`.
- **Folders:** do not touch `notebooks/`, `exports/`, `share/` or `paper/`. Never print keys. Keep bash calls under 5 minutes. Detach
  long jobs with nohup and a lock, and poll them.
- **Writing:** Isaac's style, plain words, no dashes as punctuation. Every deliverable ends with `<!-- done -->`.
