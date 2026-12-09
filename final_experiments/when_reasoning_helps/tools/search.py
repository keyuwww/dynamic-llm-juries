#!/usr/bin/env python3
"""search.py "query" [n]
Web search (DuckDuckGo HTML, Bing fallback). Shared rate limiter: at most one query every 4 s across ALL agents.
Also supports arXiv listing search:  search.py --arxiv "query" [n]   (uses arxiv.org/a/ search page, not the export API)
"""
import fcntl, hashlib, json, os, re, sys, time, urllib.parse
import requests
from bs4 import BeautifulSoup

LOCK = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/cache/search.lock"
CACHE = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/cache/search"
os.makedirs(CACHE, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def throttle(min_gap=4.0):
    with open(LOCK, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try: last = float(f.read().strip() or 0)
        except ValueError: last = 0
        wait = last + min_gap - time.time()
        if wait > 0: time.sleep(wait)
        f.seek(0); f.truncate(); f.write(str(time.time())); f.flush()
        fcntl.flock(f, fcntl.LOCK_UN)


def ddg(q, n):
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": q}, headers=UA, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for res in soup.select(".result"):
        a = res.select_one("a.result__a")
        if not a: continue
        href = a.get("href", "")
        m = re.search(r"uddg=([^&]+)", href)
        if m: href = urllib.parse.unquote(m.group(1))
        sn = res.select_one(".result__snippet")
        out.append({"title": a.get_text(" ", strip=True), "url": href, "snippet": sn.get_text(" ", strip=True) if sn else ""})
        if len(out) >= n: break
    return out


def bing(q, n):
    r = requests.get("https://www.bing.com/search", params={"q": q, "count": n}, headers=UA, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for li in soup.select("li.b_algo"):
        a = li.select_one("h2 a")
        if not a: continue
        p = li.select_one("p")
        out.append({"title": a.get_text(" ", strip=True), "url": a.get("href", ""), "snippet": p.get_text(" ", strip=True) if p else ""})
        if len(out) >= n: break
    return out


def arxiv_list(q, n):
    url = "https://arxiv.org/a/"  # placeholder; use the public search page instead
    r = requests.get("https://arxiv.org/search/", params={"query": q, "searchtype": "all", "order": "-announced_date_first", "size": 50}, headers=UA, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for li in soup.select("li.arxiv-result"):
        t = li.select_one("p.title"); ab = li.select_one("span.abstract-full") or li.select_one("p.abstract")
        idl = li.select_one("p.list-title a")
        date = li.select_one("p.is-size-7")
        out.append({"title": t.get_text(" ", strip=True) if t else "", "url": idl.get("href") if idl else "",
                    "snippet": (ab.get_text(" ", strip=True)[:400] if ab else ""), "date": date.get_text(" ", strip=True)[:80] if date else ""})
        if len(out) >= n: break
    return out


def main():
    args = sys.argv[1:]
    mode = "web"
    if args and args[0] == "--arxiv": mode = "arxiv"; args = args[1:]
    if not args: sys.exit(__doc__)
    q = args[0]; n = int(args[1]) if len(args) > 1 else 8
    key = hashlib.sha1(f"{mode}|{q}|{n}".encode()).hexdigest()[:16]
    cf = os.path.join(CACHE, key + ".json")
    if os.path.exists(cf):
        res = json.load(open(cf))
    else:
        throttle()
        res = []
        try:
            res = arxiv_list(q, n) if mode == "arxiv" else ddg(q, n)
        except Exception as e:
            res = []
        if not res and mode == "web":
            try: res = bing(q, n)
            except Exception: res = []
        json.dump(res, open(cf, "w"))
    if not res:
        print("no results (try rephrasing, or use --arxiv)"); return
    for i, r in enumerate(res, 1):
        print(f"{i}. {r['title']}\n   {r['url']}\n   {r.get('date','')} {r['snippet'][:300]}\n")


if __name__ == "__main__":
    main()
