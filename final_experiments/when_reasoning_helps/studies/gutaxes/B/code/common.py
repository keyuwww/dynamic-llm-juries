"""Stage B shared code (BRIEF34 PROTOCOL.md section 3). Prompts, cells, item loading, spend reads. Run from interp_oct17/.

Prompts: the no-reference prompt is K.prompt(juror, it, read) from the kit, unchanged (asserted byte-identical in the self-test and
by cache keys against the saved SW2 and B2 reads). The reference prompt inserts REF_BLOCK (share/gut_check/lib/prompts.py line 61,
OX02 arm B) once, immediately before the user text's final line. The instruction is unchanged."""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "overturn/sweep/kit"))
import kit as K                     # noqa: E402
from kit import S, P, R, ledger     # noqa: E402

B = "overturn/gutaxes/B"
ITEMS = f"{B}/data/items.jsonl"
RAW = f"{B}/raw"
OUT = f"{B}/out"
TEAM = "GXB"
BASELINE = 56.071                    # budget.json baseline; program spend = meter `spend` - BASELINE
HARD_STOP = 38.0                     # PROTOCOL 3.7
LEDGER_NEED = 26.0                   # GXB ledger cap the pilot needs (PROTOCOL 3.7, G0)
SEED, SEED_DUP, T_DUP = 341, 342, 0.7
MAXT_RSN = 8192                      # Isaac, Nov 25 (DEVIATIONS.md): every new reasoned read, all families (was kit 4,096 / 6,144)
JURORS = ["oss20", "oss120", "q36"]

_line = open(os.path.join(ROOT, "../share/gut_check/lib/prompts.py")).read().splitlines()[60]
assert _line.startswith("REF_BLOCK = ") and P.REF_BLOCK == json.loads(_line.split(" = ", 1)[1]), "REF_BLOCK is not line 61"
REF_BLOCK = P.REF_BLOCK
REF_HEAD = "EXPERT REFERENCE ANSWER for the final question"

# cell -> (read, reference shown, temperature, seed). Duplicates: reasoned at T 0.7 seed 342, gut at T 0 seed 342.
CELLS = {"G0": ("gut", None, 0.0, SEED), "R0": ("rsn", None, 0.0, SEED),
         "G1": ("gut", "ref", 0.0, SEED), "R1": ("rsn", "ref", 0.0, SEED),
         "Gpl": ("gut", "pl", 0.0, SEED), "Rpl": ("rsn", "pl", 0.0, SEED),
         "G0d": ("gut", None, 0.0, SEED_DUP), "R0d": ("rsn", None, T_DUP, SEED_DUP),
         "G1d": ("gut", "ref", 0.0, SEED_DUP), "R1d": ("rsn", "ref", T_DUP, SEED_DUP)}
ARM_OF = {c: ("0" if v[1] is None else "1" if v[1] == "ref" else "pl") for c, v in CELLS.items()}


def h(s): return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def load_items(path=ITEMS):
    return K.load_items([json.loads(l) for l in open(path)])


def cell_items(items, cell, stage):
    """Items a cell reads in a stage (PROTOCOL 3.5, 3.7). pilot: 150 cal items, 6 cells. dev: dev items, 6 cells.
    conf: conf items, G0 R0 G1 R1 Gpl all, Rpl on the placebo third, duplicates on the 10% dup set. lite: conf, no Rpl, dup 5%.
    Placebo cells skip items whose placebo string equals the true reference (dropped and counted)."""
    sp = {"pilot": "cal", "dev": "dev", "conf": "conf", "lite": "conf"}[stage]
    xs = [x for x in items if x["bsplit"] == sp]
    if cell.endswith("d"):
        if stage not in ("conf", "lite"): return []
        return [x for x in xs if (x["dup"] if stage == "conf" else x["dup5"])]
    if ARM_OF[cell] == "pl":
        xs = [x for x in xs if not x["pl_same"]]
        if cell == "Rpl":
            if stage == "lite": return []
            if stage == "conf": xs = [x for x in xs if x["pl_third"]]
    return xs


def stage_cells(stage):
    return {"pilot": ["G0", "G1", "Gpl", "R0", "R1", "Rpl"], "dev": ["G0", "G1", "Gpl", "R0", "R1", "Rpl"],
            "conf": ["G0", "G1", "Gpl", "G0d", "G1d", "R0", "R1", "Rpl", "R0d", "R1d"],
            "lite": ["G0", "G1", "Gpl", "G0d", "G1d", "R0", "R1", "R0d", "R1d"]}[stage]


def shown_ref(it, cell):
    a = ARM_OF[cell]
    return None if a == "0" else it["ref"] if a == "1" else it["pl_ref"]


def user_text(it, ref=None):
    """Kit user text; with ref, REF_BLOCK inserted once immediately before the final line."""
    u = R.user_text(K._ov07(it))
    if ref is None: return u
    cut = u.rfind("\n") + 1
    fin = u[cut:]
    assert fin in (R.POINT_FINAL, R.PAIR_FINAL) and u[:cut].endswith("\n\n"), "unexpected user text tail"
    v = u[:cut] + REF_BLOCK.format(ref=ref) + fin
    return v


def prompt(juror, it, read, ref=None, tokenizer=None):
    """K.prompt with the user text from user_text(it, ref). ref=None gives K.prompt byte for byte (self-test)."""
    m = S.model_of(juror); f = P.family(m); I = K.instruction(it); u = user_text(it, ref); gut = read == "gut"
    assert read in ("gut", "reasoned"), read
    if f == "oss": return P.oss(I, u, fast=gut)
    tk = tokenizer or S.tok(juror); msgs = [{"role": "system", "content": I}, {"role": "user", "content": u}]
    if gut:
        s = P.chat_text(tk, msgs, think=False); assert s.endswith(P.GUT_TAIL[f]), s[-40:]; return s + "VERDICT:"
    s = P.chat_text(tk, msgs); assert s.endswith(P.THINK_TAIL[f]), s[-40:]; return s


def check_block(p, it, ref):
    """One reference block per reference prompt, none in no-reference prompts; the block sits right before the final line."""
    n = p.count(REF_HEAD)
    base = sum(c["content"].count(REF_HEAD) for c in it.get("conv") or []) + sum(
        (it.get(k) or "").count(REF_HEAD) for k in ("question", "response_a", "response_b"))
    assert base == 0, f"{it['id']}: item text holds the reference header"
    if ref is None:
        assert n == 0, f"{it['id']}: reference header in a no-reference prompt"; return 0
    blk = REF_BLOCK.format(ref=ref)
    fin = R.PAIR_FINAL if it["format"] == "pairwise" else R.POINT_FINAL
    assert n == 1 and p.count(blk) == 1 and (blk + fin) in p, f"{it['id']}: reference block not once before the final line"
    return 1


def meter():
    st = json.load(open("ledger/modal_meter.json"))
    return float(st["spend"])


# BCON, Nov 25 (DEVIATIONS.md): GXB attribution, as PROTOCOL 3.7 says. meter - BASELINE counted every team's Modal use since Nov 24
# ($30.79 at 15:50, GXB at most $10.73). Program spend = GXB's pilot ($3.19, GXB-only window) + dev upper bound ($7.54, shared
# meter delta) + the shared meter delta since the confirmation launch (an upper bound: it includes other teams).
GXB_PRIOR_REAL = 3.19 + 7.54


def program_spend():
    f = f"{OUT}/meter_start_conf.json"
    d = meter() - json.load(open(f))["spend"] if os.path.exists(f) else 0.0
    return GXB_PRIOR_REAL + d


def ledger_cap(team=TEAM):
    return ledger.SPECIAL["tinker"].get(team, ledger.CAPS["modalj"]["team"])


def ledger_spent(team=TEAM): return ledger.spent("tinker", team)


def raw(j, cell, suffix=""): return os.path.join(RAW, f"{j}__{cell}{suffix}.jsonl")
