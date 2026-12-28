# -*- coding: utf-8 -*-
"""How well does each planned record's own text read?

The curated plan says which books to describe from their own text, in order. The
order is by downloads, which says nothing about whether the text we would read
is legible. This measures the text itself, on a passage from the middle of the
book (the first pages of a scan are the title page and rubble), using the same
three measures the catalogue already trusts: Arabic share, Latin share, and the
share of Arabic words the library's lexicon never uses, plus lone-letter and
word-length checks.

A fetch that fails is recorded as a fetch failure with its HTTP status, never as
"no text": the two are different facts and only one of them is about the book.

Length is part of legibility: a 1,200-character file (one page, sometimes the
same page twice) reads cleanly and describes nothing. It is recorded as
`too-short`, not as usable - 28 Dec, after the first pass put a one-page file at
the top of the queue because its Arabic was clean.
"""
import argparse
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import text_quality  # noqa: E402

DATA = os.path.join(ROOT, "data")
UA = "qannas-books/1.0 (catalogue description audit; contact via site)"
MIN_CHARS = 2000  # the plan's own rule: a description needs a book, not a page


def _get(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _text_file(src):
    meta = json.loads(_get("https://archive.org/metadata/%s" % src, timeout=40).decode("utf-8"))
    files = meta.get("files") or []
    for f in files:
        if (f.get("format") or "").lower().startswith("djvu") and f["name"].endswith(".txt"):
            return f["name"]
    for f in files:
        if f["name"].endswith("_djvu.txt"):
            return f["name"]
    return None


def _middle(text, share=0.25, size=40000):
    if len(text) <= size:
        return text
    start = int(len(text) * 0.4)
    return text[start:start + size]


def measure_one(rid):
    src = rid[3:] if rid.startswith("ia-") else rid
    rec = {"id": rid}
    try:
        fn = _text_file(src)
        if not fn:
            rec.update(status="no-text-file")
            return rec
        url = "https://archive.org/download/%s/%s" % (src, urllib.parse.quote(fn, safe=""))
        raw = _get(url, timeout=120).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        rec.update(status="fetch-failed:%s" % e.code)
        return rec
    except Exception as e:  # noqa: BLE001
        rec.update(status="fetch-failed:%s" % type(e).__name__)
        return rec
    passage = _middle(raw)
    ok, m = text_quality.usable(passage)
    status = "read" if len(raw) >= MIN_CHARS else "too-short"
    rec.update(status=status, chars=len(raw), passage_chars=len(passage),
               usable=bool(ok and len(raw) >= MIN_CHARS), **m)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out", default=os.path.join(DATA, "curated_metric.json"))
    a = ap.parse_args()
    plan = json.load(open(os.path.join(DATA, "curated_plan.json"), encoding="utf-8"))
    entries = plan.get("entries") if isinstance(plan, dict) else plan
    ids = [e.get("id") if isinstance(e, dict) else e for e in entries]
    ids = [i for i in ids if i][a.offset:a.offset + a.limit]
    print("measuring %d record(s), %d threads" % (len(ids), a.threads), flush=True)
    lock = threading.Lock()
    out = []

    def work(i):
        r = measure_one(i)
        with lock:
            out.append(r)
            print("  %-40s %-18s %s" % (r["id"], r.get("status"),
                                        ("usable" if r.get("usable") else "rubble") if r.get("status") == "read" else ""),
                  flush=True)

    with ThreadPoolExecutor(max_workers=a.threads) as ex:
        list(ex.map(work, ids))
    order = {i: n for n, i in enumerate(ids)}
    out.sort(key=lambda r: order.get(r["id"], 999))
    read = [r for r in out if r["status"] == "read"]
    usable = [r for r in read if r.get("usable")]
    failed = [r for r in out if r["status"].startswith("fetch-failed")]
    short = [r for r in out if r["status"] == "too-short"]
    summary = {"measured": len(out), "read": len(read), "usable": len(usable),
               "fetch_failed": len(failed),
               "no_text_file": sum(1 for r in out if r["status"] == "no-text-file"),
               "too_short": len(short), "min_chars": MIN_CHARS,
               "sample": "curated_plan.json entries %d-%d (order = downloads desc)"
                         % (a.offset, a.offset + len(ids))}
    prev = {}
    try:
        prev = json.load(open(a.out, encoding="utf-8"))
    except Exception:
        pass
    by_id = {r.get("id"): r for r in (prev.get("records") or [])}
    by_id.update({r["id"]: r for r in out})
    merged = [by_id[i] for i in ids if i in by_id] + [r for i, r in by_id.items() if i not in set(ids)]
    json.dump({"summary": summary, "records": merged},
              open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    if usable:
        print("usable share of what was read: %d/%d" % (len(usable), len(read)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
