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
    """Drop bidi marks, page numbers and the punctuation that trails a contents line."""
    line = re.sub(r"[\u200e\u200f\u061c\u202a-\u202e]", "", line)
    s = re.sub(r"\s+", " ", line).strip()
    for _ in range(3):
        s = s.strip(" .·•-–—|_:،")
        s = re.sub(r"[\u0660-\u0669\u06F0-\u06F9\d]{1,4}$", "", s).strip()
    return s


URDU = set("ھےںپچژگکیٹڈڑۃ")

FUNC = {"في", "من", "على", "إلى", "عن", "أن", "هل", "ثم", "وقد", "كان", "هذا",
        "هذه", "التي", "الذي", "مع", "بعد", "قبل", "بين", "كما", "لا", "ما",
        "هو", "هي", "لكن", "حتى", "إذا", "قد", "وكان", "ولا", "وما", "وهو",
        "وهي", "إن", "أنا", "أنت", "كل", "بعض", "عند", "لدى", "هنا", "هناك"}


def coherent(s):
    """Reject OCR rubble and narrative fragments: they are not headings."""
    toks = s.split()
    if len(toks) < 2 or toks[0] in FUNC:
        return False
    real = [t for t in toks if len(t) >= 3]
    if len(real) < 0.7 * len(toks):
        return False
    if any(len(t) == 1 for t in toks):
        return False
    if re.search(r"[\u00ab\u00bb\"\u201c\u201d()]", s) or re.search(r"[،؛.؟!]$", s):
        return False
    if any(c in URDU for c in s):
        return False
    if re.search(r"([\u0600-\u06FF])\1", s):
        return False
    return True


def headings_from(text):
    """Headings from a book's own text: a structural line or a numbered contents
    line. Running heads, page numbers and OCR rubble are dropped; a book whose
    lines are mostly unstructured gets no contents section at all."""
    import difflib
    out, seen = [], []
    lines = [l.strip() for l in text.splitlines()]
    counts = {}
    for l in lines:
        if l:
            k = clean(l)
            counts[k] = counts.get(k, 0) + 1
    STOP_AT = re.compile(r"(المراجع|المصادر|قائمة المصادر|قائمة المراجع|ثبت|"
                         r"فهرس الأعلام|الفهرس العام|المخطوطات|المطبوعات)")
    for raw in lines:
        if not raw:
            continue
        if STOP_AT.search(raw) and len(raw.split()) <= 6 and len(out) >= 5:
            break
        probe = re.sub(r"^[\s\u0660-\u0669\d\.\)\(\-\u2013\u2014\u2022_|]{0,6}", "", raw)
        head = bool(HEAD_START.match(probe))
        s = clean(probe)
        if not s or len(s) < 6 or len(s) > 80:
            continue
        if len(s.split()) > (14 if head else 10):
            continue
        if len(AR.findall(s)) / max(1, len(s)) < 0.75:
            continue
        if not coherent(s):
            continue
        if counts.get(s, 0) > 3:
            continue
        if not head and not re.search(r"[\u0660-\u0669\u06F0-\u06F9\d]{1,3}\s*$", raw):
            continue
        if seen and difflib.SequenceMatcher(None, s[:40], seen[-1][:40]).ratio() > 0.9:
            continue
        if s in seen:
            continue
        seen.append(s)
        out.append(s)
        if len(out) >= 40:
            break
    if out:
        ORD = re.compile(r"(الباب|الفصل|المبحث|القسم|الدرس|الجزء|المطلب|الفن)\s+"
                         r"(?:ال)?(?:أول|ثاني|ثالث|رابع|خامس|سادس|سابع|ثامن|تاسع|عاشر|"
                         r"حادي|حاد|عشر|عشرون|عشرين)")
        structural = sum(1 for e in out if HEAD_START.match(e))
        if structural < 3 and len(out) < 8:
            return []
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
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    books = json.load(open(BOOKS, encoding="utf-8"))
    done = {}
    if os.path.exists(OUT):
        try:
            done = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            done = {}
    todo = [b for b in books if b["id"] not in done
            or (args.refresh and len(done.get(b["id"]) or []) < 5)]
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
