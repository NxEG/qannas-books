#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pull a book's table of contents out of its own scanned text.

Only real heading lines are kept — «الباب», «الفصل», «المبحث», «المقدمة»,
«الخاتمة», «تمهيد», a numbered line, or a short standalone line. Page numbers,
running heads and OCR noise are dropped. A book whose text does not yield at
least five clean headings gets no contents section at all.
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
OUT = os.path.join(DATA, "toc.json")
UA = "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/; catalogue maintenance)"
AR = re.compile(r"[\u0600-\u06FF]")
HEAD_START = re.compile(
    r"^\s*(?:الباب|باب|الفصل|فصل|المبحث|مبحث|المطلب|مطلب|القسم|قسم|الفن|فن|"
    r"المقدمة|مقدمة|الخاتمة|خاتمة|تمهيد|التمهيد|المدخل|مدخل|الجزء|كتاب)\b")
NUMBERED = re.compile(r"^\s*(?:[\(\[]?[\u0660-\u0669\d]{1,3}[\)\].\-–]?\s+)?(\S.*)$")


def fetch(url, limit, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit).decode("utf-8", "replace")


def text_file(src_id):
    meta = json.loads(fetch("https://archive.org/metadata/" + urllib.parse.quote(src_id, safe=""), 400000))
    for f in meta.get("files", []):
        if f.get("name", "").endswith("_djvu.txt"):
            return f["name"]
    return None


def clean(line):
    s = re.sub(r"\s+", " ", line).strip(" .·•-–—|_")
    s = re.sub(r"[\.\u0660-\u0669\d]{1,3}\s*$", "", s).strip()      # trailing page numbers
    s = re.sub(r"^[\u0660-\u0669\d\W]{1,4}", "", s).strip()
    return s


def headings_from(text):
    import difflib
    out, seen = [], []
    lines = [l.strip() for l in text.splitlines()]
    for i, raw in enumerate(lines):
        if not raw or len(raw) < 6 or len(raw) > 110:
            continue
        probe = re.sub(r"^[\s\u0660-\u0669\d\.\)\(\-–—•_|]{0,6}", "", raw)
        if not HEAD_START.match(probe):
            continue
        raw = probe
        s = clean(raw)
        if len(s) < 5:
            continue
        ar = len(AR.findall(s)) / max(1, len(s))
        if ar < 0.55:
            continue
        if re.fullmatch(r"[\u0600-\u06FF\s]{0,4}", s):
            continue
        # a heading is a short label, not a sentence
        words = s.split()
        if len(words) > 12:
            continue
        if re.search(r"[»«\"\u201c\u201d]", s):
            continue
        if len(re.findall(r"[A-Za-z]", s)) > 0.25 * len(s):
            continue
        if s.count(":") and len(s.split(":")[-1].split()) > 6:
            continue
        if difflib.SequenceMatcher(None, s[:40], (seen[-1] if seen else "")).ratio() > 0.86 and seen:
            continue
        if s in seen:
            continue
        seen.append(s)
        out.append(s)
        if len(out) >= 40:
            break
    return out


def work(book):
    src = book.get("src_id")
    if not src or book.get("source") != "archive":
        return book["id"], []
    try:
        name = text_file(src)
        if not name:
            return book["id"], []
        raw = fetch("https://archive.org/download/%s/%s"
                    % (urllib.parse.quote(src, safe=""), urllib.parse.quote(name, safe="")), 220000)
    except Exception:
        return book["id"], []
    return book["id"], headings_from(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=400)
    args = ap.parse_args()
    books = json.load(open(BOOKS, encoding="utf-8"))
    done = {}
    if os.path.exists(OUT):
        try:
            done = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            done = {}
    todo = [b for b in books if b["id"] not in done]
    todo.sort(key=lambda b: (0 if b["language"] == "ar" else 1, -int(b.get("downloads") or 0)))
    todo = todo[: args.limit]
    print("toc: cached %d, fetching %d" % (len(done), len(todo)))
    got = ok = 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for bid, heads in ex.map(work, todo):
            done[bid] = heads
            got += 1
            if len(heads) >= 5:
                ok += 1
            if got % 50 == 0:
                print("  %d/%d with-toc=%d" % (got, len(todo), ok), flush=True)
                json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("toc stored: %d books | with 5+ headings: %d" % (len(done), sum(1 for v in done.values() if len(v) >= 5)))


if __name__ == "__main__":
    main()
