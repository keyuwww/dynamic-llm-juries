#!/usr/bin/env python3
"""X2 SE pull: anonymous Stack Exchange API v2.3, questions posted Jul 1 to Oct 31, 2026 with >= 2 answers.
Checkpoints every page to X2/se_raw/<site>/p###.json and X2/se_raw/state.json. Resumable. Stops at a quota reserve.
Usage: se_pull.py [--sites a,b] [--reserve N] [--dry]"""
import json, os, sys, time, gzip, argparse, urllib.request, urllib.parse, fcntl

D = os.path.dirname(os.path.abspath(__file__))
RAW = f"{D}/se_raw"; os.makedirs(RAW, exist_ok=True)
FILTER = "!tmlrJq5LhTV1uF)_dj2p-v_1Mm8dBD6"   # default + bodies (markdown), answers, vote counts, closed_reason, .total
FROM, TO = 1782864000, 1793491199              # 2026-07-01 00:00:00 UTC to 2026-10-31 23:59:59 UTC

# site -> (prior class, max pages). Prior class is a prior only; blind Claude labels decide the type.
SITES = {
    # checkable-leaning (C2's five, then technical sites the plan names)
    "math": ("chk", 20), "physics": ("chk", 10), "puzzling": ("chk", 5), "electronics": ("chk", 10), "stats": ("chk", 8),
    "stackoverflow": ("chk", 10), "superuser": ("chk", 8), "unix": ("chk", 8), "askubuntu": ("chk", 8), "serverfault": ("chk", 5),
    "tex": ("chk", 6), "cs": ("chk", 4), "chemistry": ("chk", 4), "dba": ("chk", 4), "gis": ("chk", 4), "mathematica": ("chk", 4),
    "codereview": ("chk", 4), "crypto": ("chk", 3), "security": ("chk", 4), "biology": ("chk", 3), "astronomy": ("chk", 3),
    "engineering": ("chk", 3), "datascience": ("chk", 3), "ell": ("chk", 6),
    # holistic-leaning (C2's eleven, then advice, judgment and taste sites)
    "philosophy": ("hol", 8), "academia": ("hol", 6), "worldbuilding": ("hol", 8), "english": ("hol", 6), "diy": ("hol", 6),
    "rpg": ("hol", 6), "workplace": ("hol", 4), "writing": ("hol", 4), "cooking": ("hol", 4), "travel": ("hol", 5),
    "money": ("hol", 4), "interpersonal": ("hol", 3), "parenting": ("hol", 3), "softwareengineering": ("hol", 4),
    "gardening": ("hol", 3), "pets": ("hol", 3), "outdoors": ("hol", 3), "bicycles": ("hol", 3), "photo": ("hol", 3),
    "music": ("hol", 3), "graphicdesign": ("hol", 3), "ux": ("hol", 3), "literature": ("hol", 3), "hermeneutics": ("hol", 3),
    "christianity": ("hol", 3), "judaism": ("hol", 3), "buddhism": ("hol", 3), "politics": ("hol", 3), "law": ("hol", 4),
    "history": ("hol", 3), "scifi": ("hol", 4), "movies": ("hol", 3), "pm": ("hol", 2), "freelancing": ("hol", 2),
    "expatriates": ("hol", 2), "lifehacks": ("hol", 2), "boardgames": ("hol", 3), "gamedev": ("hol", 3),
    # second wave (Nov 30): more holistic-leaning sites, since HOL is the scarcer class; a few technical ones
    "languagelearning": ("hol", 2), "linguistics": ("hol", 2), "fitness": ("hol", 2), "sustainability": ("hol", 2), "woodworking": ("hol", 2),
    "homebrew": ("hol", 2), "coffee": ("hol", 2), "islam": ("hol", 2), "hinduism": ("hol", 2), "mythology": ("hol", 2), "hsm": ("hol", 2),
    "matheducators": ("hol", 2), "cseducators": ("hol", 2), "sports": ("hol", 2), "anime": ("hol", 2), "genealogy": ("hol", 2),
    "german": ("hol", 2), "french": ("hol", 2), "spanish": ("hol", 2), "latin": ("hol", 2), "japanese": ("hol", 2), "russian": ("hol", 2),
    "chinese": ("hol", 2), "vegetarianism": ("hol", 2), "musicfans": ("hol", 2), "opensource": ("hol", 2), "softwarerecs": ("hol", 2),
    "gaming": ("hol", 2),
    "aviation": ("chk", 2), "space": ("chk", 2), "retrocomputing": ("chk", 2), "skeptics": ("chk", 2), "economics": ("chk", 2),
    "cogsci": ("chk", 2), "medicalsciences": ("chk", 2), "earthscience": ("chk", 2), "mechanics": ("chk", 2),
}

def get(path, params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"https://api.stackexchange.com/2.3/{path}?{q}", headers={"Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read(); b = gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
    except urllib.error.HTTPError as e:
        b = e.read(); b = gzip.decompress(b) if e.headers.get("Content-Encoding") == "gzip" else b
    return json.loads(b)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sites", default=""); ap.add_argument("--reserve", type=int, default=40)
    ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    lock = open(f"{RAW}/.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    sp = f"{RAW}/state.json"; st = json.load(open(sp)) if os.path.exists(sp) else {"sites": {}, "requests": 0, "log": []}
    sites = a.sites.split(",") if a.sites else [k for k in SITES if SITES[k][0] == "hol"] + [k for k in SITES if SITES[k][0] == "chk"]  # holistic first: the scarcer class
    for s in sites:
        cls, cap = SITES[s]; ss = st["sites"].setdefault(s, {"pages": 0, "done": False, "total": None, "class": cls})
        while not ss["done"] and ss["pages"] < cap:
            if st.get("quota_remaining", 999) <= a.reserve:
                print(f"stop: quota_remaining {st['quota_remaining']} <= reserve {a.reserve}"); json.dump(st, open(sp, "w"), indent=1); return
            p = ss["pages"] + 1
            if a.dry: print("would get", s, p); break
            r = get("search/advanced", {"site": s, "fromdate": FROM, "todate": TO, "answers": 2, "sort": "votes", "order": "desc",
                                         "pagesize": 100, "page": p, "filter": FILTER})
            st["requests"] += 1
            if "error_id" in r:
                print("error", s, p, r.get("error_id"), r.get("error_name"), r.get("error_message"))
                st["log"].append([time.time(), s, p, r.get("error_name")]); json.dump(st, open(sp, "w"), indent=1)
                if r.get("error_id") in (502, 503) or r.get("error_name") == "throttle_violation": return
                ss["done"] = True; ss["error"] = r.get("error_name"); break
            os.makedirs(f"{RAW}/{s}", exist_ok=True)
            json.dump(r, open(f"{RAW}/{s}/p{p:03d}.json", "w"))
            ss["pages"] = p; ss["total"] = r.get("total"); ss["done"] = not r.get("has_more", False)
            st["quota_remaining"] = r.get("quota_remaining"); json.dump(st, open(sp, "w"), indent=1)
            print(f"{s} p{p} items {len(r.get('items', []))} total {r.get('total')} more {r.get('has_more')} quota {r.get('quota_remaining')}", flush=True)
            time.sleep(max(1.0, float(r.get("backoff", 0)) + 0.5))
        if ss["pages"] >= cap and not ss["done"]: ss["capped"] = True
        json.dump(st, open(sp, "w"), indent=1)
    print("finished", st["requests"], "requests, quota", st.get("quota_remaining"))

if __name__ == "__main__":
    main()
