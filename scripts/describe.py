#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read a book's own text and keep the signals a description can be built from.

Nothing here copies a description from anywhere: it reads the first pages of the
scanned text at the source (Internet Archive `_djvu.txt`) and stores what it
finds — opening lines, chapter/heading lines, and the words the book itself
repeats. `write_descriptions.py` turns those signals into prose.

Usage:
  python3 scripts/describe.py --limit 600        # fetch signals for the next batch
  python3 scripts/describe.py --limit 5 --verbose
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
SIGNALS = os.path.join(DATA, "desc_signals.json")
UA = "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/; catalogue maintenance)"
AR = re.compile(r"[\u0600-\u06FF]")
STOP = set("""في من على إلى عن أن إن ما لا هذا هذه ذلك التي الذي هو هي هم كان كانت قد وقد ثم
مع بين كل بعض غير حيث كما أو أم لكن إذا حتى منذ خلال بعد قبل حول نحو دون سوى عند لدى
the of and to in a is for on that with as by from his her their this was are be or an at it""".split())
HEAD_RE = re.compile(r"^(الباب|الفصل|القسم|المقدمة|الخاتمة|باب|فصل|مقدمة|خاتمة|الجزء|كتاب)\b")


def fetch(url, limit=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if limit:
            return r.read(limit).decode("utf-8", "replace")
        return r.read().decode("utf-8", "replace")


def text_file(src_id):
    """Find the plain-text OCR file for an item, whatever its name."""
    meta = json.loads(fetch("https://archive.org/metadata/" + urllib.parse.quote(src_id, safe="")))
    for f in meta.get("files", []):
        n = f.get("name", "")
        if n.endswith("_djvu.txt"):
            return n
    return None


def signals_for(book):
    src = book.get("src_id")
    if not src or book.get("source") != "archive":
        return book["id"], {"ok": False, "why": "no source text"}
    try:
        name = text_file(src)
        if not name:
            return book["id"], {"ok": False, "why": "no text file at source"}
        raw = fetch("https://archive.org/download/%s/%s"
                    % (urllib.parse.quote(src, safe=""), urllib.parse.quote(name, safe="")),
                    limit=20000)
    except Exception as e:  # noqa: BLE001
        return book["id"], {"ok": False, "why": "fetch failed: %s" % str(e)[:60]}
    # A long text is not a readable one: measure it before calling it ok.
    try:
        import text_quality
        _ok, _m = text_quality.usable(raw[:20000])
        if not _ok:
            return book["id"], {"ok": False, "why": "text not readable %s" % _m,
                                "chars": len(raw)}
    except Exception:
        pass
    lines = [re.sub(r"\s+", " ", l).strip() for l in raw.splitlines()]
    lines = [l for l in lines if len(l) > 3]
    good = [l for l in lines if len(AR.findall(l)) + len(re.findall(r"[A-Za-z]", l)) > 0.5 * len(l)]
    head = " ".join(good[:12])[:700]
    heads = [l for l in good if HEAD_RE.match(l)][:8]
    words = re.findall(r"[\u0600-\u06FF]{3,}", " ".join(good[:400]))
    freq = {}
    for w in words:
        if w in STOP:
            continue
        freq[w] = freq.get(w, 0) + 1
    topics = [w for w, c in sorted(freq.items(), key=lambda x: -x[1])[:14] if c > 1]
    ratio = round(len(AR.findall(head)) / max(1, len(head)), 2)
    if book.get("language") == "ar" and ratio < 0.45:
        return book["id"], {"ok": False, "why": "OCR unusable (arabic ratio %.2f)" % ratio,
                            "chars": len(raw), "arabic_ratio": ratio}
    return book["id"], {"ok": bool(head), "chars": len(raw), "head": head,
                        "headings": heads, "topics": topics, "arabic_ratio": ratio}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=600)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    books = json.load(open(BOOKS, encoding="utf-8"))
    done = {}
    if os.path.exists(SIGNALS):
        try:
            done = json.load(open(SIGNALS, encoding="utf-8"))
        except Exception:
            done = {}
    todo = [b for b in books if b["id"] not in done]
    todo.sort(key=lambda b: (0 if b["language"] == "ar" else 1, -int(b.get("downloads") or 0)))
    todo = todo[: args.limit]
    print("signals: have %d, fetching %d of %d remaining" % (len(done), len(todo), len(todo)))
    if not todo:
        return
    got = ok = 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for bid, sig in ex.map(signals_for, todo):
            done[bid] = sig
            got += 1
            if sig.get("ok"):
                ok += 1
            if args.verbose or got % 50 == 0:
                print("  %d/%d ok=%d" % (got, len(todo), ok), flush=True)
            if got % 100 == 0:
                json.dump(done, open(SIGNALS, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(done, open(SIGNALS, "w", encoding="utf-8"), ensure_ascii=False)
    print("stored signals: %d (readable text: %d, no text: %d)" % (len(done), ok, got - ok))


if __name__ == "__main__":
    main()
