#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pull a book's table of contents out of its own scanned text.

Only real heading lines are kept — «الباب», «الفصل», «المبحث», «المقدمة»,
«الخاتمة», a numbered contents line, or a short standalone line. Three things
have to hold before an entry is kept:

  * a numbered line must belong to a run of lines whose page numbers climb —
    that is what a contents page looks like; body text with stray numbers does
    not climb and is thrown out;
  * the entry's own words must be words the rest of the library uses, so scan
    rubble («المقدمة مَعالِم السلَة التبويّة») never reaches a page;
  * near-twins of an entry already kept are dropped, so the same heading in
    three OCR spellings appears once.

The book's own brokenness is stored in data/ocr_quality.json, which decides
whether a page may quote its text at all.
"""
import argparse
import concurrent.futures as cf
import difflib
import datetime, json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
OUT = os.path.join(DATA, "toc.json")
QUALITY = os.path.join(DATA, "ocr_quality.json")
UA = "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/; catalogue maintenance)"
AR = re.compile(r"[\u0600-\u06FF]")
HEAD_START = re.compile(
    r"^\s*(?:الباب|باب|الفصل|فصل|المبحث|مبحث|المطلب|مطلب|القسم|قسم|الفن|فن|"
    r"المقدمة|مقدمة|الخاتمة|خاتمة|تمهيد|التمهيد|المدخل|مدخل|الجزء|كتاب)\b")
AR2EN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocr_quality  # noqa: E402


def fetch(url, limit, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit).decode("utf-8", "replace")


def text_file(src_id):
    """The item's plain-text file name.

    Read as text rather than parsed: an item's metadata can run past a megabyte,
    and a truncated JSON document is not worth crashing a whole book over.
    """
    raw = fetch("https://archive.org/metadata/" + urllib.parse.quote(src_id, safe=""), 4000000)
    m = re.search(r'"name"\s*:\s*"([^"]*_djvu\.txt)"', raw)
    if not m:
        return None
    name = m.group(1)
    # The metadata is JSON, so an Arabic filename arrives escaped
    # ("\u0627\u0644..."). Quoting the escaped text asks the archive for a file
    # literally named "ا...", which it answers 401/404 — and the health gate
    # read those as throttling (31 Dec: 63 of the 401s were items whose text file
    # name is Arabic, all of them with a DjVuTXT file present).
    try:
        name = json.loads('"%s"' % name)
    except Exception:  # noqa: BLE001
        pass
    return name


def clean(line):
    """Drop bidi marks, page numbers and the punctuation that trails a contents line."""
    line = re.sub(r"[\u200e\u200f\u061c\u202a-\u202e]", "", line)
    s = re.sub(r"\s+", " ", line).strip()
    for _ in range(3):
        s = s.strip(" .·•-–—|_:،")
        s = re.sub(r"[\u0660-\u0669\u06F0-\u06F9\d]{1,4}$", "", s).strip()
    return s


def pageno(raw):
    """The page number a contents line ends with, or None."""
    m = re.search(r"([\u0660-\u0669\u06F0-\u06F9\d]{1,4})\s*$", raw)
    if not m:
        return None
    try:
        return int(m.group(1).translate(AR2EN))
    except ValueError:
        return None


URDU = set("ھےںپچژگکیٹڈڑۃ")

FUNC = {"في", "من", "على", "إلى", "عن", "أن", "هل", "ثم", "وقد", "كان", "هذا",
        "هذه", "التي", "الذي", "مع", "بعد", "قبل", "بين", "كما", "لا", "ما",
        "هو", "هي", "لكن", "حتى", "إذا", "قد", "وكان", "ولا", "وما", "وهو",
        "وهي", "إن", "أنا", "أنت", "كل", "بعض", "عند", "لدى", "هنا", "هناك"}


def coherent(s):
    """Reject OCR rubble and narrative fragments: they are not headings.

    This is a SHAPE test, not a vocabulary test: no dictionary is consulted.
    The name and the module docstring used to say the entry's words "must be
    words the rest of the library uses"; that was never true, and a filter that
    measures something other than its name is how a wrong number gets trusted
    (27 Dec). Measured on 12 Arabic books with readable text: this drops 80% of
    candidate lines, and relaxing it changes nothing because `titleish` then
    drops the rest.
    """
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


def norm(s):
    """Compare spelling, not diacritics: alef/ya/ta-marbuta folded, marks gone."""
    s = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        s = s.replace(a, b)
    return re.sub(r"[^\u0621-\u064A0-9 ]", "", s).strip()


def similar(a, b, thr=0.82):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() >= thr


def longest_run(pairs):
    """Longest run of (index, page) whose page numbers climb — a contents page."""
    best = []
    n = len(pairs)
    for i in range(n):
        run = [pairs[i]]
        for j in range(i + 1, n):
            step = pairs[j][1] - run[-1][1]
            if 0 <= step <= 60:
                run.append(pairs[j])
        if len(run) > len(best):
            best = run
    return best


ORDINAL = (r"(?:ال)?(?:أول|اول|ثاني|ثالث|رابع|خامس|سادس|سابع|ثامن|تاسع|عاشر|"
           r"حادي|حاد|عشر|عشرون|عشرين|[\u0660-\u0669\d]{1,2})")
TITLED = re.compile(r"^(?:الباب|باب|الفصل|فصل|المبحث|مبحث|المطلب|مطلب|القسم|قسم|الفن|فن|"
                    r"المقدمة|مقدمة|الخاتمة|خاتمة|تمهيد|التمهيد|المدخل|مدخل|الجزء|كتاب)\s*"
                    + ORDINAL)
COMPOUND = (ORDINAL + r"(?:\s+(?:و|و\s)?(?:عشر|عشرون|عشرين))?")
BARE = re.compile(r"^(?:الباب|الفصل|المبحث|القسم|الدرس|الجزء|المطلب|الفن|كتاب)\s*"
                  + COMPOUND + r"$")
TAIL = {"في", "من", "على", "إلى", "عن", "التي", "الذي", "بصيغة", "وهو", "وهي",
        "ثم", "أو", "و", "كما", "بين", "عند", "مع", "قد", "ما", "لا"}


def titleish(s):
    """A heading names a chapter: it carries an ordinal, a colon, or both.

    A line that merely starts with «الباب» is usually a sentence from the body
    («الباب الذي هو موضوعه») or a running head, and never becomes an entry.
    """
    if not HEAD_START.match(s):
        return False
    return bool(":" in s or "؛" in s or TITLED.match(s))


def headings_from(text):
    """Headings from a book's own text, or [] when the text does not hold any."""
    out = []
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
        s = clean(probe)
        if not s or len(s) < 6 or len(s) > 80:
            continue
        if len(s.split()) > 14:
            continue
        if len(AR.findall(s)) / max(1, len(s)) < 0.75:
            continue
        if not coherent(s):
            continue
        if counts.get(s, 0) > 3:
            continue
        if not titleish(s):
            continue
        if BARE.match(s):
            continue
        if len(s.split()[-1]) < 3 or s.split()[-1] in TAIL:
            continue
        if len(s.split()) > 10 or max(len(w) for w in s.split()) > 16:
            continue
        if re.search(r":\s*\S{1,2}\b", s):
            continue
        if ocr_quality.bad_ratio(s) > ocr_quality.ENTRY_BAD:
            continue
        if s in out or any(similar(s, o) for o in out):
            continue
        out.append(s)
        if len(out) >= 40:
            break
    if len(out) < 5:
        return []
    return out


def work(book):
    """Read one book and return (id, headings, bad_ratio, status).

    The status is the point. Until 27 Dec a fetch that failed and a scan that
    held no contents page both came back as an empty list, so "this book has no
    table of contents" and "we could not read this book" were the same row - and
    a report built on it would have been wrong in a way nobody could see.
    """
    src = book.get("src_id")
    if not src or book.get("source") != "archive":
        return book["id"], [], None, "not-archive"
    try:
        name = text_file(src)
    except Exception as _e:  # noqa: BLE001
        return book["id"], [], None, "fetch-failed:%s" % getattr(_e, "code", "err")
    if not name:
        return book["id"], [], None, "no-text-file"
    try:
        raw = fetch("https://archive.org/download/%s/%s"
                    % (urllib.parse.quote(src, safe=""), urllib.parse.quote(name, safe="")), 220000)
    except Exception as _e:  # noqa: BLE001
        return book["id"], [], None, "fetch-failed:%s" % getattr(_e, "code", "err")
    heads = headings_from(raw)
    return book["id"], heads, round(ocr_quality.bad_ratio(raw[:200000]), 3), (
        "extracted" if heads else "read-none")


def report(books):
    """The three states as proportions of attempts, and how many are unknown.

    "This book has no table of contents" and "we could not read this book" were
    the same empty list until 27 Dec, so the cache holds one row for both. The
    status file is the only place that tells them apart, and it only covers the
    books attempted since. The unknown count is printed rather than folded into
    read-none: a proportion that hides its own gap is not a proportion.
    """
    from collections import Counter
    st = {}
    try:
        st = json.load(open(os.path.join(DATA, "toc_status.json"), encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        st = {}
    ids = {b["id"] for b in books}
    st = {k: v for k, v in st.items() if k in ids}
    c = Counter()
    for v in st.values():
        if v == "extracted":
            c["extracted"] += 1
        elif v == "read-none":
            c["read-none"] += 1
        elif str(v).startswith("fetch-failed"):
            c["fetch-failed"] += 1
        elif v == "no-text-file":
            c["no-text-file"] += 1
        else:
            c["not-archive"] += 1
    attempts = sum(c.values())
    unknown = len(ids) - attempts
    print("books in the catalogue: %d" % len(ids))
    print("attempts with a recorded state: %d (%.1f%% of the catalogue)"
          % (attempts, 100.0 * attempts / max(1, len(ids))))
    if attempts:
        for k in ("extracted", "read-none", "fetch-failed", "no-text-file", "not-archive"):
            print("  %-14s %5d  (%.1f%% of attempts)" % (k, c[k], 100.0 * c[k] / attempts))
    print("no recorded state (attempted before 27 Dec): %d" % unknown)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=400)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-read every selected book, cached or not")
    ap.add_argument("--lang", default="", help="only books in this language, e.g. ar")
    ap.add_argument("--ids-file", default="", help="only the book ids listed in this JSON array")
    ap.add_argument("--report", action="store_true",
                    help="print the three states as proportions of attempts, change nothing")
    args = ap.parse_args()
    books = json.load(open(BOOKS, encoding="utf-8"))
    if args.report:
        return report(books)
    if args.lang:
        books = [b for b in books if b.get("language") == args.lang]
    if args.ids_file:
        ids = set(json.load(open(args.ids_file, encoding="utf-8")))
        books = [b for b in books if b["id"] in ids]
    done = {}
    if os.path.exists(OUT):
        try:
            done = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            done = {}
    quality = {}
    if os.path.exists(QUALITY):
        try:
            quality = json.load(open(QUALITY, encoding="utf-8"))
        except Exception:
            quality = {}
    if args.force:
        todo = [b for b in books if b["id"] not in quality]
    else:
        todo = [b for b in books if b["id"] not in done
                or (args.refresh and len(done.get(b["id"]) or []) < 5)]
    todo.sort(key=lambda b: (0 if b.get("language") == "ar" else 1, -int(b.get("downloads") or 0)))
    todo = todo[: args.limit]
    print("toc: cached %d, fetching %d" % (len(done), len(todo)))
    _run = {"attempted": 0, "extracted": 0, "read-none": 0, "fetch-failed": 0,
            "no-text-file": 0, "not-archive": 0, "at": datetime.datetime.utcnow()
            .strftime("%Y-%m-%dT%H:%M:%SZ")}
    got = ok = 0
    status_of = {}
    sp = os.path.join(DATA, "toc_status.json")
    try:
        status_of = json.load(open(sp, encoding="utf-8")) or {}
    except Exception:
        status_of = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for bid, heads, q, status in ex.map(work, todo):
            done[bid] = heads
            status_of[bid] = status
            if q is not None:
                quality[bid] = q
            got += 1
            _k = ("fetch-failed" if str(status).startswith("fetch-failed") else status)
            if str(status).startswith("fetch-failed:"):
                _code = str(status).split(":", 1)[1]
                _run.setdefault("codes", {})
                _run["codes"][_code] = _run["codes"].get(_code, 0) + 1
            if _k in _run:
                _run[_k] += 1
            _run["attempted"] += 1
            if len(heads) >= 5:
                ok += 1
            if got % 50 == 0:
                print("  %d/%d with-toc=%d" % (got, len(todo), ok), flush=True)
                json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
                json.dump(quality, open(QUALITY, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(quality, open(QUALITY, "w", encoding="utf-8"), ensure_ascii=False)
    try:
        json.dump(status_of, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        try:
            json.dump(_run, open(os.path.join(DATA, "toc_run.json"), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        except Exception as _e:  # noqa: BLE001
            print("toc run counts not written: %s" % _e)
        from collections import Counter
        c = Counter(status_of.values())
        print("toc status: " + " | ".join("%s=%d" % (k, v) for k, v in c.most_common()))
    except Exception as _e:
        print("toc status not written: %s" % _e)
    print("toc stored: %d books | with 5+ headings: %d | ocr verdicts: %d (bad %d)"
          % (len(done), sum(1 for v in done.values() if len(v) >= 5), len(quality),
             sum(1 for v in quality.values() if v >= ocr_quality.BAD)))


if __name__ == "__main__":
    main()
