#!/usr/bin/env python3
"""fetch.py URL [max_chars] [--offset=N] [--raw]
Readable text from a web page or PDF, cached in /Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/cache. arXiv tips:
  https://arxiv.org/abs/<id>      abstract + metadata
  https://arxiv.org/html/<id>     full text with tables (best when it exists)
  https://arxiv.org/pdf/<id>      PDF fallback
Prints [chars a..b of N] header so you can page with --offset.
"""
import hashlib, os, re, sys, time, io
import requests

CACHE = "/Users/isaac.chang/Downloads/llm-juries-research/interp_oct17/cache"
os.makedirs(CACHE, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research-fetch; contact: capstone team) AppleWebKit/537.36"}


def _get(url):
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    meta = os.path.join(CACHE, key + ".meta")
    body = os.path.join(CACHE, key + ".bin")
    if os.path.exists(body) and os.path.exists(meta):
        return open(meta).read().strip(), open(body, "rb").read()
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=45, allow_redirects=True)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(3 * (attempt + 1)); continue
            r.raise_for_status()
            ct = r.headers.get("content-type", "")
            open(body, "wb").write(r.content); open(meta, "w").write(ct)
            return ct, r.content
        except requests.RequestException as e:
            err = e; time.sleep(2 * (attempt + 1))
    sys.exit(f"fetch failed: {url}: {err}")


def pdf_text(data):
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(data))
    out = []
    for i, p in enumerate(rd.pages):
        t = p.extract_text() or ""
        out.append(f"\n\n=== page {i+1} ===\n{t}")
    return "".join(out)


def html_text(data):
    from bs4 import BeautifulSoup
    import html2text
    soup = BeautifulSoup(data, "html.parser")
    for t in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        t.decompose()
    h = html2text.HTML2Text(); h.ignore_links = False; h.ignore_images = True; h.body_width = 0
    h.ignore_emphasis = True
    txt = h.handle(str(soup))
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = [a for a in sys.argv[1:] if a.startswith("--")]
    if not args: sys.exit(__doc__)
    url = args[0]
    max_chars = int(args[1]) if len(args) > 1 else 12000
    offset = 0
    for o in opts:
        if o.startswith("--offset="): offset = int(o.split("=", 1)[1])
    ct, data = _get(url)
    if "pdf" in ct or url.lower().endswith(".pdf") or data[:5] == b"%PDF-":
        text = pdf_text(data)
    elif "--raw" in opts:
        text = data.decode("utf-8", "ignore")
    else:
        text = html_text(data)
    n = len(text)
    chunk = text[offset: offset + max_chars]
    print(f"[{url}] [chars {offset}..{min(offset+max_chars, n)} of {n}]" + (" (more: use --offset)" if offset + max_chars < n else ""))
    print(chunk)


if __name__ == "__main__":
    main()
