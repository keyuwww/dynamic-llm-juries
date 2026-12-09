"""Shared spend ledger. Every paid call is checked against per-team and global caps before it runs, then charged.
    python -m tools.ledger            # print spend by provider and team
"""
import fcntl, json, os, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "ledger"); os.makedirs(DIR, exist_ok=True)
TOT, LOG, LOCK = os.path.join(DIR, "totals.json"), os.path.join(DIR, "log.jsonl"), os.path.join(DIR, ".lock")
CAPS = {  # USD. global cap per provider, and default per team cap (orchestrator ORCH has its own)
    "openrouter": {"global": 0.00, "team": 0.00},   # disabled again Nov 30, 2026: Isaac skipped the Jev classifier ($0.116 used). Was 2.00 for Jev only
      # DISABLED for this fleet (user instruction Oct 17)
    "proxy":      {"global": 110.0, "team": 1.50},   # raised Nov 29, 2026: Isaac approved about $90 for BRIEF46 frontier judges (was 20.0)
      # OpenAI models via proxy.shopify.ai (OPENAI_API_KEY)
    "modal":      {"global": 0.0, "team": 0.0},   # DISABLED Nov 30, 2026: Isaac, no Modal (credits ran out, key deleted)   # mini tests only
    "tinker":     {"global": 0.0, "team": 0.00},
    "modalj":     {"global": 0.0, "team": 0.0},   # DISABLED Nov 30, 2026: Isaac, no Modal (credits ran out, key deleted)   # judge sampling on Modal vLLM from Nov 23 (token estimate at Tinker prices; real $ guard is tools/modal_meter.py)   # DISABLED Nov 23, 2026: Isaac asked to stop using the Tinker key (was 760; spent about $704)
}
SPECIAL = {"modal": {"I0": 12.0, "T1": 4.0, **{f"M{i:02d}": 3.0 for i in range(0, 20)}, **{f"Q{i:02d}": 4.0 for i in range(1, 41)}, "Q07": 5.5, "Q03": 5.0, "Q21": 8.0, **{f"B{i:02d}": 10.0 for i in range(0, 20)}, "B05": 12.0, **{f"J{i:02d}": 8.0 for i in range(0, 20)}, "J05": 6.5, "J06": 8.5, "J07": 4.0, "J08": 8.0, "J09": 3.0}, "tinker": {"T1": 35.0, **{f"U{i:02d}": 10.0 for i in range(1, 13)}, **{f"M{i:02d}": 2.0 for i in range(0, 20)}, "P1X": 25.0, "P2X": 22.0, "AUD": 2.0, **{f"OV{i:02d}": 4.0 for i in range(1, 13)}, **{f"OX{i:02d}": 25.0 for i in range(1, 7)}, **{f"OY{i:02d}": 12.0 for i in range(1, 7)}, "V2H": 1.0, "V2A": 22.0, "V2B": 32.0, "V2C": 38.0, "V2R": 1.5, "V2U": 3.0, "V2F": 0.5, **{f"WL{i}": 0.5 for i in range(1, 9)}, "WB": 1.5, **{f"WK{i:02d}": 2.5 for i in range(1, 13)}, **{f"WC{i:02d}": 12.0 for i in range(1, 5)}, "WU": 2.0, "WM": 0.5, "NXB": 16.0, "NK1": 8.0, "NK2": 12.0, "NK3": 6.0, "NR": 1.5, "NU": 2.0, "RS1": 12.0, "RS2": 20.0, "RR": 1.0, "RU": 1.5, "RF": 0.5, "NB1": 15.0, "NB2": 15.0, "NB3": 12.0, "NBR": 1.0, "NBU": 1.5, "NBF": 0.5, **{f"I2L{i}": 0.5 for i in range(1, 7)}, "I2WB": 1.0, "SWK": 1.0, **{f"SWS{i}": 0.5 for i in range(1, 5)}, "SWC": 0.5, "SWR": 0.5, **{f"SW{i}": 8.0 for i in range(1, 9)}, "SWU": 1.0, "KI1": 0.5, "KI2": 0.6, "KI3": 0.3, "KI4": 0.1, "KI5": 0.2, "OG1": 9.0, "OGR": 0.5, "OGU": 0.5, **{f"GN{i}": 0.5 for i in range(0, 7)}, **{f"PV{i}": 0.5 for i in range(0, 9)}, "PVF1": 0.5, "PVF2": 0.5, "PVR": 0.5, "PVC": 0.1, "PVP1": 0.1, "PVP2": 0.1, "PVP3": 0.45, "PVP4": 0.48, "PVU": 0.1, **{f"FGR{i}": 0.5 for i in range(1, 7)}, "FGG": 1.0, "FGM": 0.1, **{f"FGH{i}": 0.5 for i in range(1, 4)}, "FGN": 0.3, "FGD": 0.1, "FGA": 0.2, "FGC": 0.1, "BG0": 0.3, **{f"BG{i}": 0.8 for i in range(1, 7)}, "BGA": 0.1, "BGU": 0.1, "SU1": 0.2, "SU2": 3.0, "SU3": 0.2, "SU4": 3.0, "SU5": 1.0, "SU6": 2.2, "SU7": 1.5, "SUA": 0.1, "SU7b": 1.5, "SU7c": 2.0, "PFW": 0.1, "PFF": 0.1, "PFV": 0.1, "CNR": 2.5, "CNU": 0.1, "SUT": 1.0, **{f"G7S{i}": 0.5 for i in range(1, 9)}, "G7M1": 0.2, "G7M2": 0.2, "G7L": 0.1, **{f"G7F{i}": 0.5 for i in range(1, 7)}, "G7G3": 0.5, "GHP": 1.0, **{f"GH{x}{k}": 5.0 for x in ("H", "E") for k in range(1, 7)}, "GPR": 2.0, **{f"GPG{k:02d}": 4.0 for k in range(1, 16)}, **{f"GPC{k}": 13.0 for k in range(1, 4)}, "GX": 0.3, "GXB": 35.0, "INJT": 6.5, "INJR": 4.5, "INJ": 12.5, "DRF": 0.3, "DRK": 4.0, **{f"DRT{k}{x}": c for k in range(1, 8) for x, c in (("P", 2.0), ("D", 6.0), ("S", 1.0), ("C", 8.0))}, "RGF": 0.3, "RGP": 3.0, "RGD": 12.0, "RGS": 1.0, "RGC": 14.0, "RGA": 0.3, "RGX1": 8.0, "RGX2": 8.0, **{f"L{n}{x}{k:02d}": c for n in range(1, 6) for x, c in (("D", 1.0), ("S", 0.2), ("C", 1.5)) for k in range(1, 6)}, **{f"R{r}{x}{k:02d}": c for r in range(21, 34) for x, c in (("D", 1.0), ("S", 0.2), ("C", 1.5)) for k in range(1, 21)}, **{f"RR{r}K{k:02d}": 1.5 for r in range(21, 34) for k in range(1, 21)}, **{f"H1{x}{k:02d}": c for x, c in (("D", 1.0), ("S", 0.2), ("C", 1.5)) for k in range(1, 6)}, **{f"DX{i}": 5.0 for i in range(1, 21)}, **{f"DL{i}": 0.4 for i in range(1, 21)}, **{f"RT{n}C{k:02d}": 1.5 for n in range(1, 15) for k in range(1, 5)}, **{f"RR{r}K{k:02d}": 1.5 for r in range(1, 21) for k in range(1, 21)}, **{f"R{r}D{k:02d}": 1.0 for r in range(13, 21) for k in range(1, 21)}, **{f"R{r}S{k:02d}": 0.2 for r in range(13, 21) for k in range(1, 21)}, **{f"R{r}C{k:02d}": 1.5 for r in range(13, 21) for k in range(1, 21)}, "G7N1": 0.2, "G7N2": 0.2, "G7D": 0.1, "G7G1": 0.5, "G7G2": 0.5, "G7A": 0.3, "G7C": 0.1, "G7NF": 0.2, "G7Z": 0.1, **{f"R{r}D{k:02d}": 1.0 for r in range(7, 13) for k in range(1, 21)}, **{f"R{r}S{k:02d}": 0.2 for r in range(7, 13) for k in range(1, 21)}, **{f"R{r}C{k:02d}": 1.5 for r in range(7, 13) for k in range(1, 21)}, **{f"R{r}D{k:02d}": (0.5 if r <= 2 else 1.0) for r in range(1, 7) for k in range(1, 21)}, **{f"R{r}S{k:02d}": 0.2 for r in range(1, 7) for k in range(1, 21)}, **{f"R{r}C{k:02d}": 1.5 for r in range(1, 7) for k in range(1, 21)}, **{f"R{r}T{k:02d}": 0.5 for r in range(1, 9) for k in range(1, 17)}, "FA2": 1.5, **{f"Q{i:02d}": 20.0 for i in range(1, 41)}, "Q01": 25.0, "Q26": 60.0, "Q21": 1.0, **{f"B{i:02d}": 6.0 for i in range(0, 20)}, **{f"J{i:02d}": 8.0 for i in range(0, 20)}, "J09": 8.5}}   # infra agent builds and smoke-tests the interp runner
SPECIAL["proxy"] = {"RGP": 1.0, "RGD": 3.0, "RGC": 2.5, "RGX1": 1.0, "RGX2": 1.0}
SPECIAL["proxy"].update({f"GH{x}{k}": 1.5 for x in ("H", "E") for k in range(1, 7)}); SPECIAL["proxy"].update({"GPR": 1.0, **{f"GPG{k:02d}": 0.5 for k in range(1, 16)}}); SPECIAL["proxy"].update({"DRK": 0.3, **{f"DRT{k}{x}": c for k in range(1, 8) for x, c in (("P", 0.2), ("D", 0.4), ("C", 0.4))}})   # BRIEF32 frontier slice (<= $4 total)   # BRIEF29 optional OpenAI answer systems (<= $5 total; RGD 2.0 -> 3.0 Nov 23, EV1 fix 3)
SPECIAL["proxy"].update({"JCRUN": 2.0})   # BRIEF45 Jev classifier via Shopify /vendors/typesafe (Isaac, Nov 30)
SPECIAL["proxy"].update({"RBX4P": 4.0, "RBX4T": 18.0, "RBX4S": 32.0, "RBX4O": 36.0})   # BRIEF46, $90 total (Isaac, Nov 29)
SPECIAL["tinker"].update({"RBX1": 7.0, "RBX2": 24.0, "RBX3": 15.0, "RBX3P": 6.0, "RBX5": 18.0, "RBX5G": 6.0, "RBPIL": 6.0})   # BRIEF46 modalj estimates; RBX2 15 -> 24 Nov 30 (RUNMA: FRZA read set 2,563 items, pilot projects $20.5 ledger); RBX5 12 -> 18 and RBX1 4 -> 7 Nov 30 (RUNMB: X5 and X1 pilots project about $14 and $4.5 ledger)

SPECIAL["openrouter"] = {"JCRUN": 2.0}   # BRIEF45 Jev classifier through OpenRouter (Isaac, Nov 30)

class BudgetExceeded(RuntimeError): pass

def _rw(fn):
    with open(LOCK, "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        tot = json.load(open(TOT)) if os.path.exists(TOT) else {}
        out = fn(tot)
        json.dump(tot, open(TOT, "w"), indent=1)
        fcntl.flock(lk, fcntl.LOCK_UN)
        return out

def spent(provider, team=None):
    tot = json.load(open(TOT)) if os.path.exists(TOT) else {}
    if provider in ("tinker", "modalj") and team is not None:   # a team's cap counts its judge spend on both backends (switch Nov 23)
        return tot.get("tinker", {}).get(team, 0.0) + tot.get("modalj", {}).get(team, 0.0)
    p = tot.get(provider, {})
    return sum(p.values()) if team is None else p.get(team, 0.0)

def check(provider, team, est=0.0):
    cap = CAPS[provider]
    tcap = cap["team"] * (4 if team == "ORCH" else 1)
    if team in SPECIAL.get("tinker" if provider == "modalj" else provider, {}): tcap = SPECIAL["tinker" if provider == "modalj" else provider][team]
    if spent(provider) + est > cap["global"]:
        raise BudgetExceeded(f"{provider} global cap ${cap['global']:.2f} reached (spent ${spent(provider):.2f})")
    if spent(provider, team) + est > tcap:
        raise BudgetExceeded(f"{provider} cap for {team} is ${tcap:.2f}; spent ${spent(provider, team):.3f}. Stop spending and report what you have.")

def charge(provider, team, cost, note=""):
    def f(tot):
        tot.setdefault(provider, {}); tot[provider][team] = tot[provider].get(team, 0.0) + float(cost or 0)
    _rw(f)
    with open(LOG, "a") as fh:
        fh.write(json.dumps(dict(t=round(time.time()), provider=provider, team=team, cost=round(float(cost or 0), 6), note=note[:120])) + "\n")

if __name__ == "__main__":
    tot = json.load(open(TOT)) if os.path.exists(TOT) else {}
    for p, teams in tot.items():
        print(f"{p:10s} total ${sum(teams.values()):.3f} / cap ${CAPS[p]['global']:.2f}")
        for t, v in sorted(teams.items()): print(f"   {t:6s} ${v:.4f}")
