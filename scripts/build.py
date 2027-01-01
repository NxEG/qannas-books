# -*- coding: utf-8 -*-
import difflib, json, os, re, html, datetime, collections, sys, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Which data files this build actually READS. The stamp used to hash every .json
# in data/, including files that later gates rewrite (link_state.json, written by
# asset_check after the build), so the committed stamp never matched a fresh
# build: 31 Dec, run 114 failed on exactly that one file. Recording what was read
# needs no list to maintain.
_READ_DATA = set()


def _audit_open(event, args):
    if event != "open":
        return
    try:
        _rp = os.path.relpath(os.path.abspath(args[0]), os.path.join(ROOT, "data"))
    except Exception:  # noqa: BLE001
        return
    if not _rp.startswith("..") and _rp.endswith(".json"):
        _READ_DATA.add(_rp)


sys.addaudithook(_audit_open)
D = os.path.join(ROOT, "data")
books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))

# What the source said about each record's rights, asked on 30 Dec
# (scripts/rights_verify.py). The label is derived from this, not copied from
# whatever the record happened to store: the catalogue carried two labels for
# public_domain and one of them was never defined on the methodology page.
try:
    _RIGHTS_CHECK = json.load(open(os.path.join(D, "rights_check.json"), encoding="utf-8"))
except Exception:  # noqa: BLE001
    _RIGHTS_CHECK = {}
RIGHTS_LABEL = {"public_domain": "موثّق ملكية عامة", "open_license": "رخصة مفتوحة",
                "open_access": "وصول مفتوح", "undocumented": "بلا ترخيص موثّق",
                "unknown": "غير معروف"}
# A licence the source states is published under its own name (CC BY-NC-ND 4.0),
# never as "unknown" and never merged with CC0: one forbids commercial use and
# derivatives, the other has no conditions at all (31 Dec).

# ---- lastmod: a date only when the page really changed ---------------------
# A sitemap that says all 9,251 pages changed today says nothing, and Google
# stops trusting lastmod on the whole site. Each page gets a fingerprint of its
# content; a date appears only when that fingerprint differs from the one first
# recorded, and disappears again when the content goes back to it.
HASHES_P = os.path.join(D, "page_hashes.json")
BOOK_LASTMOD = {}
try:
    PAGE_HASHES = json.load(open(HASHES_P, encoding="utf-8"))
except Exception:
    PAGE_HASHES = {}


def _page_fingerprint(book, content):
    """A fingerprint of THIS book's own content, not of the whole page.

    Hashing the rendered HTML was wrong twice: the page carries an asset
    cache-buster and a date line (both change on their own), and it carries
    rails of other books, so adding one book changes the page of thousands.
    What lastmod should report is whether this record's content changed.
    """
    import hashlib
    keys = ("title", "about", "specs", "keywords", "faq", "read", "contents",
            "history", "audience", "kind", "title_ar")
    own = {k: (content or {}).get(k) for k in keys}
    own["_title"] = book.get("title")
    own["_author"] = book.get("author")
    own["_year"] = book.get("year")
    own["_desc"] = book.get("desc")
    return hashlib.sha1(json.dumps(own, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _lastmod_for(slug, book, content):
    """Return the date to publish for this page, or "" when it never changed."""
    fp = _page_fingerprint(book, content)
    rec = PAGE_HASHES.get(slug)
    if not rec:
        PAGE_HASHES[slug] = {"base": fp, "last": fp, "lastmod": ""}
        return ""
    if fp == rec.get("last"):
        return rec.get("lastmod") or ""
    rec["last"] = fp
    if fp == rec.get("base"):
        rec["lastmod"] = ""            # content came back to where it started
    else:
        rec["lastmod"] = datetime.date.today().isoformat()
    return rec["lastmod"]

_AR = re.compile(r"[\u0600-\u06FF]")
_LAT = re.compile(r"[A-Za-z]")
BACKLOG = set()
try:
    BACKLOG = set(json.load(open(os.path.join(D, "title_ar_backlog.json"), encoding="utf-8")))
except Exception:
    BACKLOG = set()
TITLE_AR = {}
try:
    TITLE_AR = json.load(open(os.path.join(D, "title_ar.json"), encoding="utf-8"))
except Exception:
    TITLE_AR = {}
TOC = {}
try:
    TOC = json.load(open(os.path.join(D, "toc.json"), encoding="utf-8"))
except Exception:
    TOC = {}
CONTENT = {}
try:
    CONTENT = json.load(open(os.path.join(D, "content.json"), encoding="utf-8"))
except Exception:
    CONTENT = {}
DESCS = {}
try:
    DESCS = json.load(open(os.path.join(D, "descriptions.json"), encoding="utf-8"))
except Exception:
    DESCS = {}
# A record's own title can be wrong: 28 Dec, a prep-school art note was titled
# "مذكرة الماث" (math). The page may not put a wrong claim in the largest type on
# it, so a corrected title is written down in data/title_fix.json, used as the
# H1 and the <title>, and the record's own title is shown under it as a note.
TITLE_FIX = {}
try:
    TITLE_FIX = json.load(open(os.path.join(D, "title_fix.json"), encoding="utf-8"))
except Exception:
    TITLE_FIX = {}
# ---- the halal rule on what we SAY, not on what the book is ----------------
# 28 Dec, the owner's decision: the filter removes a *record* only on the
# source's own fields. The words we generate are not evidence about the book, so
# a description that trips the filter is withheld (the page shows no
# description) instead of taking the book out of the catalogue with it. Both
# stores are covered, in one place: halal_withhold.withhold().
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import halal_withhold as _hw_mod
    _withheld = _hw_mod.withhold(books, CONTENT)
    if _withheld:
        print("descriptions withheld by the halal filter: %d (the record stays)"
              % len(_withheld))
        for _i, _w in _withheld[:5]:
            print("  - %s | %s" % (_i, _w))
except Exception as _e:
    print("halal display check not run: %s" % _e)
# A title that is Latin only and has no hand-written Arabic title may stay on
# the site only while it is on the backlog. Anything newer waits here until its
# title is written: a page never publishes with the source title standing in
# for an Arabic one.
# 27 Dec, the owner's decision: a record with a Latin title is published with
# that title and a visible line saying so, instead of being held out of the
# catalogue. 2,105 records with Latin titles were already published, so the old
# rule did not protect the catalogue from anything - it hid 224 books behind a
# rule nobody applied to their neighbours. The label is what makes it honest.
HOLD_LATIN_TITLES = False


def _needs_title(b):
    t = (b.get("title") or "").strip()
    return bool(t) and bool(_LAT.search(t)) and not _AR.search(t)


# The hold list is the only copy of those records: books.json does not carry
# them. With the hold rule off they come back into the catalogue here, with the
# Latin-title note on their pages.
if not HOLD_LATIN_TITLES:
    try:
        _hp0 = os.path.join(D, "held_records.json")
        _back = json.load(open(_hp0, encoding="utf-8")) or []
        _have0 = {b["id"] for b in books}
        _added0 = [b for b in _back if b.get("id") and b["id"] not in _have0]
        if _added0:
            books = books + _added0
            print("held records returned to the catalogue: %d" % len(_added0))
    except Exception as _e:
        print("held records not read back: %s" % _e)

# ---- the halal removals are permanent, and they happen here, not later ------
# 27 Dec, the owner's decision: a record the filter has ever removed does not
# come back, whatever its text says today. A cleaner description does not change
# what the book is, and a crawl must not decide it. The record is dropped before
# anything is written, so no page and no stub compete for the same address.
# Reversing a removal is an edit to data/halal_removed.json, not a side effect.
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import halal_filter as _hf
    _gone_ids = _hf.removed_ids()
    if _gone_ids:
        _before_gone = len(books)
        books = [b for b in books if b.get("id") not in _gone_ids]
        print("halal removals kept out of the catalogue: %d record(s) (%d -> %d)"
              % (_before_gone - len(books), _before_gone, len(books)))
except Exception as _e:
    print("halal_removed.json not read: %s" % _e)

_all_books = books          # every collected record, published or held back
# 27 Dec, the owner's decision: a record with a Latin title is published with
# that title and a visible line saying so, instead of being held out of the
# catalogue. 2,105 records with Latin titles were already published, so the old
# rule did not protect the catalogue from anything - it hid 224 books behind a
# rule nobody applied to their neighbours. The label is what makes it honest.
_held = [b["id"] for b in books
         if HOLD_LATIN_TITLES and _needs_title(b) and not (TITLE_AR.get(b["id"]) or "").strip()
         and b["id"] not in BACKLOG]
# A held record is not a rejected one: it is waiting for a hand-written Arabic
# title. books.json is rewritten without it, so without this file the record is
# gone from the store and only comes back if the source returns it again.
try:
    _held_records = [b for b in _all_books if b["id"] in set(_held)]
    # The hold is cumulative. A record the source did not return this run is
    # still a record we are holding back, and dropping it from this file would
    # erase the only copy of it we have (26 Dec: 6 left the hold this way).
    _hp = os.path.join(D, "held_records.json")
    try:
        _prev_held = json.load(open(_hp, encoding="utf-8")) or []
    except Exception:
        _prev_held = []
    _seen = {b["id"] for b in _held_records}
    # With the hold rule off, the queue is empty by design: the records are in
    # the catalogue now, and keeping them here would hold them a second time.
    _carried = [] if not HOLD_LATIN_TITLES else [
        b for b in _prev_held if b.get("id") and b["id"] not in _seen]
    _held_records = _held_records + _carried
    # A build run from an incomplete local copy must never erase the production
    # hold list. If the file has records and this build has none to offer, stop
    # and say so instead of writing an empty file (26 Dec: a local build wrote
    # zero over 218 records).
    if not HOLD_LATIN_TITLES:
        # Leave the file alone: it is the only copy of these records until
        # books.json is written with them in it. It is rewritten below, after
        # the catalogue is on disk (27 Dec: emptying it here and then failing
        # the build erased the whole queue).
        pass
    elif not _held_records and _prev_held:
        print("REFUSING to write held_records.json: would drop %d records" % len(_prev_held))
    elif HOLD_LATIN_TITLES:
        json.dump(_held_records, open(_hp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if _carried:
        print("held records carried from the previous run: %d" % len(_carried))
    if _held_records:
        print("held records kept for the title queue: %d" % len(_held_records))
except Exception as _e:
    print("held records not written: %s" % _e)
if _held:
    print("held back: %d new title(s) waiting for a hand-written Arabic title" % len(_held))
    books = [b for b in books if b["id"] not in set(_held)]
try:
    json.dump(sorted(_held), open(os.path.join(D, "held_titles.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
except Exception:
    pass

for _b in books:
    _d = (DESCS.get(_b["id"]) or {}).get("text")
    if _d:
        _b["desc"] = _d
        _b["desc_source"] = (DESCS.get(_b["id"]) or {}).get("source")
# A generated description that is no longer generated (it described nothing, so
# the generator stopped producing it) must leave the record: the text lives in
# descriptions.json, and books.json is rebuilt from it every run.
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import desc_echo as _de
except Exception as _e:  # noqa: BLE001
    raise SystemExit("desc_echo.py missing - cannot check descriptions: %s" % _e)

_orphan_desc = 0
_echo_desc = 0
for _b in books:
    # Only the descriptions this file produces. "source record" is the
    # archive's own text, inherited from the record, and clearing it here wiped
    # 1,391 honest descriptions on 27 Dec before the rule was narrowed.
    if (_b.get("desc") or "").strip() and _b["id"] not in DESCS \
            and _b.get("desc_source") in ("book text", "curated"):
        _b["desc"] = ""
        _b["desc_source"] = None
        _orphan_desc += 1
# An unlabelled description left over from an older build is held to the same
# rule as a labelled one: if it repeats the title, it goes.
for _b in books:
    if (_b.get("desc") or "").strip() \
            and _de.is_template(_b.get("title") or _b.get("original_title") or "",
                                _b.get("desc") or ""):
        _b["desc"] = ""
        _b["desc_source"] = None
        _echo_desc += 1
if _echo_desc:
    print("title-echo descriptions withdrawn by the build: %d" % _echo_desc)
if _orphan_desc:
    print("generated descriptions withdrawn (no longer produced): %d" % _orphan_desc)
# A label may not claim a description the record does not have. 3,159 records
# said "source record" with an empty description (27 Dec): the page claimed a
# source for text that was not there, which is worse than a visible blank.
# The boilerplate "the title is in Ottoman Turkish" notice is not a description
# either - it repeated 9 times and says in a sentence what the title already
# says; those records go back to "no description" with no label.
_BOILERPLATE = "عنوان السجل مكتوب بالتركية العثمانية"
_cleared = _boiler = 0
for _b in books:
    if (_b.get("desc") or "").startswith(_BOILERPLATE):
        _b["desc"] = ""
        _boiler += 1
    if not (_b.get("desc") or "").strip() and _b.get("desc_source"):
        _b["desc_source"] = None
        _cleared += 1
print("desc_source cleared where there is no description: %d (boilerplate notices dropped: %d)"
      % (_cleared, _boiler))

def dl_label(b, direct="تحميل", landing="صفحة التحميل على أرشيف الإنترنت"):
    """The button says what it does. 58% of records point at an archive.org
    details page, and a button that says "download" and lands on a page is a
    promise the click does not keep (27 Dec)."""
    return landing if "/details/" in (b.get("file_url") or "") else direct


def _has_desc(b, c):
    """The one rule for "this record has a description".

    about, else the record's own description when it passed the echo guard, else
    nothing. The page, the no-description file and the counters all ask this
    function, so the number in the report and the text on the page cannot drift
    apart - 27 Dec they were two different numbers because the page read `about`
    and the report read `about` + `desc`.
    """
    if (c.get("about") or "").strip():
        return "about"
    d = (b.get("desc") or "").strip()
    if d and not _de.is_template(b.get("title") or b.get("original_title") or "", d) \
            and not _de.is_physical(d):
        return "desc"
    return ""



# ---- a description must describe the book, or the build stops ----------------
# 27 Dec: 2,751 records carried "<العنوان>، من مطبوعات القرن التاسع عشر. ومن
# موضوعاته الا، وان، عله." and the pages showed the same shape from
# content.json's `about`. Both stores are checked here, and a hit stops the run:
# a gate that only warns is not a gate.
_bad_desc = [(b["id"], (b.get("desc") or "")[:90]) for b in books
             if _de.is_template(b.get("title") or b.get("original_title") or "",
                                b.get("desc") or "")]
# The owner's call, 27 Dec: "a description that repeats the title is not a
# description" - and that covers the source record too. 1,201 of the 1,391
# source-record descriptions were the title plus a year or a publisher, so they
# leave the catalogue like every other echo; the 190 that say something stay.
_bad_about = []
for _b in books:
    _ab = ((CONTENT.get(_b["id"]) or {}).get("about") or "") if CONTENT else ""
    if _de.is_template(_b.get("title") or "", _ab):
        _bad_about.append((_b["id"], _ab[:90]))
if _bad_desc or _bad_about:
    print("FAIL: descriptions that repeat the title instead of describing the book:")
    print("  desc: %d | about: %d" % (len(_bad_desc), len(_bad_about)))
    for _x in (_bad_desc + _bad_about)[:8]:
        print("   - %s | %r" % _x)
    raise SystemExit("refusing to build: a description must describe the book")
print("descriptions checked: none repeats the title (desc + about)")

# ---- the halal filter on descriptions, and no description twice -------------
# The owner's rule covers descriptions, the front page and the related shelves.
# It runs here, on the text itself, so it does not matter whether the sentence
# came from the source record or from the book's own text. A description that
# appears verbatim on more than one record is not a description of either book.
try:
    import halal_filter
except Exception:  # noqa: BLE001
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import halal_filter
_blocked = collections.Counter()
_removed_slugs = set()
_removed = []
_keep = []
for _b in books:
    _ev = halal_filter.blocked_evidence(_b)
    if _ev:
        _blocked[_ev["group"]] += 1
        _removed.append({"id": _b.get("id"), "title": _b.get("title"),
                         "reason": _ev["group"], "field": _ev["field"],
                         "matched": _ev["matched"], "text": _ev["text"],
                         "desc_source": _b.get("desc_source"),
                         "removed_at": datetime.date.today().isoformat()})
        continue
    _keep.append(_b)
if _removed:
    # The owner's rule is a hard limit: the record leaves the catalogue, not
    # just its description. Kept in one file so the rate is visible and nobody
    # has to remember which records were taken out.
    _hp = os.path.join(D, "halal_removed.json")
    try:
        _prev = json.load(open(_hp, encoding="utf-8"))
    except Exception:
        _prev = []
    _seen = {r.get("id") for r in _prev}
    _prev.extend(r for r in _removed if r["id"] not in _seen)
    json.dump(_prev, open(_hp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    books = _keep
_desc_counts = collections.Counter((_b.get("desc") or "").strip() for _b in books
                                   if (_b.get("desc") or "").strip())
_dupes = 0
for _b in books:
    _d = (_b.get("desc") or "").strip()
    if _d and _desc_counts[_d] > 1:
        _b["desc"] = ""
        _b["desc_source"] = None
        _dupes += 1
print("halal filter removed %d record(s) from the catalogue %s | duplicated descriptions removed: %d"
      % (sum(_blocked.values()), dict(_blocked), _dupes))
# ---- the day's numbers: published only, counted from the records ------------
# Two defects were fixed here on 26 Dec: collect.py counted the day from what
# it had just collected (before this build holds back records waiting for a
# hand-written Arabic title), and several runs a day rewrote the same day four
# times (215/73, 71/217, 222/72, 215/68) so a monitor saw movement that did not
# exist. The day's number is the count of PUBLISHED records carrying that date.
# 31 Dec: keeping the history by hand let it drift from the records (65 against
# 279 on 26 Dec, and an added_arabic larger than its own added), so the whole
# file is now derived from `books` on every build - see the block below.
# Records whose page shows fields instead of a description, and why. Same
# condition the page itself uses (CONTENT has specs), so the file and the site
# can never disagree: 4,232 pages, not the 4,089 that "ok is not true" counted -
# 143 records did read a little text, just under the 2,000-character floor.
try:
    _sig = json.load(open(os.path.join(D, "desc_signals.json"), encoding="utf-8"))
except Exception:
    _sig = {}
# The stored OCR verdict: share of Arabic words the lexicon does not know. It is
# a reason of its own - "the scan is rubble" is not the same as "there is no
# text", and the reader of the report needs to tell them apart.
try:
    _OCR = json.load(open(os.path.join(D, "ocr_quality.json"), encoding="utf-8"))
except Exception:
    _OCR = {}
if CONTENT:
    _nod = []
    for _b in books:
        # The page shows a description only when `about` is there (see the lede
        # below); a record can have specs and still show fields, and 27 Dec left
        # 6,477 of them. The file has to describe the page as it is.
        if _has_desc(_b, CONTENT.get(_b["id"]) or {}):
            continue
        _s = _sig.get(_b["id"]) or {}
        _reason = "no readable text at source"
        if _s.get("ok") is True:
            if (_OCR.get(_b["id"]) or 0) >= 0.3:
                _reason = "bad scan (garbled text)"
            elif (_s.get("chars") or 0) < 2000:
                _reason = "text too short to describe"
            else:
                # The text was read and the generator had something to read: it
                # still could not say what the book is about. 27 Dec: every
                # sentence it built was the title, the year and the four
                # commonest words in the scan - which are stopwords.
                _reason = "template only (no description from the text)"
        _nod.append({"id": _b["id"], "slug": _b.get("slug"),
                     "language": _b.get("language") or "",
                     "reason": _reason,
                     "chars": _s.get("chars") or 0})
    json.dump(_nod, open(os.path.join(D, "no-description.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    _thin = sum(1 for r in _nod if r["reason"].startswith("text too short"))
    print("no description available: %d record(s) - %d unreadable, %d too short"
          % (len(_nod), len(_nod) - _thin, _thin))
else:
    print("REFUSING to write no-description.json: content.json is empty or missing")

UPDATES_P = os.path.join(D, "updates.json")
# ---- the day's numbers are counted from the records, never kept by hand -----
# 31 Dec: the file said 65 added on 26 Dec while the catalogue held 279 records
# carrying that date, and 24 Dec said added_arabic 3217 beside added 467 - a
# number larger than its own total. A ledger kept by hand drifts away from the
# thing it describes, and a reader cannot tell which number is the site's.
# Every field is now counted from `books` in this same build, so the file cannot
# disagree with the catalogue it describes: sum(added) is len(books), the split
# adds up to added, and each day's total is the catalogue up to that day.
# scripts/updates_check.py is the gate that keeps it that way.
_TODAY = datetime.date.today().isoformat()
_day_added = collections.Counter()
_day_ar = collections.Counter()
_day_src = {}
for _b in books:
    _d = _b.get("added") or _TODAY   # a record with no date belongs to the day it appeared
    _day_added[_d] += 1
    if _b.get("language") == "ar":
        _day_ar[_d] += 1
    _s = _day_src.setdefault(_d, {})
    _s[_b["source"]] = _s.get(_b["source"], 0) + 1
_log = []
_running_total = 0
_running_src = {}
for _d in sorted(set(_day_added) | {_TODAY}):
    _n = _day_added.get(_d, 0)
    _ar = _day_ar.get(_d, 0)
    _running_total += _n
    for _k, _v in (_day_src.get(_d) or {}).items():
        _running_src[_k] = _running_src.get(_k, 0) + _v
    _log.append({"date": _d, "total": _running_total, "added": _n,
                 "added_arabic": _ar, "added_other": _n - _ar,
                 "by_source": dict(sorted(_running_src.items()))})
json.dump(_log, open(UPDATES_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
_today_row = _log[-1] if _log else {"added": 0, "added_arabic": 0, "added_other": 0}
print("days: %d | records %d = sum(added) %d | %s: added %s (ar %s / other %s)"
      % (len(_log), len(books), sum(e["added"] for e in _log), _TODAY,
         _today_row["added"], _today_row["added_arabic"], _today_row["added_other"]))

log = json.load(open(UPDATES_P, encoding="utf-8"))
CAT = {"heritage":"تراث عربي وإسلامي","literature":"أدب وشعر","history":"تاريخ وجغرافيا",
 "religion":"دين ودراسات إسلامية","philosophy":"فلسفة وعلم نفس","science":"علوم وطب",
 "language":"لغة وقواميس","children":"أطفال وناشئة","reference":"مراجع وموسوعات",
 "textbooks":"مناهج وكتب دراسية","research":"أبحاث ودراسات","forms":"نماذج وعقود"}
SRC = {"archive":"أرشيف الإنترنت","openstax":"OpenStax","arxiv":"arXiv"}
BASE = "/qannas-books"


_ROOTREF = re.compile(r'(href|src)="/(?!qannas-books(?:/|"))')


def fix(h):
    """Put the app's prefix on every root-relative ref, once.

    GitHub Pages serves this app from /qannas-books/, so `href="/assets/x"` asks
    nxeg.github.io for the file, not the app. 28 Dec: methodology.html and
    log.html were written without this and were served as bare HTML. Idempotent,
    so a template that already writes the prefix is not prefixed twice.
    """
    h = _ROOTREF.sub(lambda m: '%s="%s/' % (m.group(1), BASE), h)
    for a in ("href", "src"):
        h = h.replace('%s="book/' % a, '%s="%s/book/' % (a, BASE))
    return h



# A description that quotes the book's own opening line drags the scan's rubble
# into the page: watermarks, publisher lines, broken letters. Keep the rest of
# the description and drop the quote.
_QUOTE_RE = re.compile(r"[،.؛]?\s*(?:يبدأ|وينتهي)\s*بـ\s*«([^»]*)»?")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|net|org|info|cc|me|tv)\b", re.I)
_OCR_RE = re.compile(r"[*#|_\\\\]{2,}")
_BIDI_RE = re.compile("[\\u200e\\u200f\\u202a-\\u202e]")
_BOIL_RE = re.compile(r"جميع الحقوق محفوظة|حقوق النشر|الطبعة الأولى|الطبعة الاولى|رقم الإيداع|دار الكتب")
_AR = re.compile(r"[\u0621-\u064a]")
_DIGIT_MIX = re.compile(r"[\u0621-\u064a][0-9\u0660-\u0669]|[0-9\u0660-\u0669][\u0621-\u064a]")


_REP = re.compile(r"([\u0621-\u064a])\1{2,}")


def _quote_is_rubble(q):
    """A quote of the book's own first line is only removed when it is rubble.
    A readable Arabic sentence stays exactly as it is. A quote that opens with
    a clean Arabic sentence and only trails into publication data is borderline:
    it stays, and it is reported rather than decided here."""
    whole = q
    head = " ".join(q.split()[:4]) or q
    # A foreign site name or rights line anywhere in the quote disqualifies it.
    if _URL_RE.search(whole) or _OCR_RE.search(whole):
        return True
    if _BOIL_RE.search(head) or _DIGIT_MIX.search(head) or _REP.search(head):
        return True
    q = head
    letters = [c for c in q if c.isalpha()]
    if letters:
        latin = sum(1 for c in letters if c.isascii())
        if latin / len(letters) > 0.25:
            return True
    arabic = len(_AR.findall(q))
    if letters and arabic / len(letters) < 0.75:
        return True
    return False


try:
    _QR = json.load(open(os.path.join(D, "quote_review.json"), encoding="utf-8"))
except Exception:
    _QR = {"keep": [], "remove": []}
_QUOTE_KEEP = set(_QR.get("keep") or [])
_QUOTE_FORCE = set(_QR.get("remove") or [])


def clean_desc(s, bid=None):
    """Drop rubble quotes and foreign site names from a description, and leave
    everything else untouched. Quotes a human read and judged readable are kept
    exactly as they are."""
    s = s or ""
    m = _QUOTE_RE.search(s)
    if m and bid not in _QUOTE_KEEP:
        if bid in _QUOTE_FORCE or _quote_is_rubble(m.group(1)):
            s = s[:m.start()] + s[m.end():]
    s = _URL_RE.sub(" ", s)
    s = _BIDI_RE.sub("", s)
    return re.sub(r"\s{2,}", " ", s).strip(" ،.؛-")


# A source's own site name is not ours to show: it sends our reader to someone
# else's shop and it is not part of the book. Strip it from what we display and
# leave the id and the slug alone, so no URL moves.
_SITE = re.compile(r"(?:https?://)?(?:www\.)?[\w-]+(?:\.(?:com|net|org|info|cc|me|tv|ga|ly|io|co|app|xyz|link|online|site|blogspot|blog))\b\S*"
                   r"|\b(?:jadidpdf|foulabook|bookjuices)\b"
                   r"|\bwww\.\s*(?:[A-Za-z0-9().]{1,}\s*){0,4}"
                   r"|@[\w.-]+", re.I)
_PDFTOK = re.compile(r"^\s*pdf\s*[-–—:]*\s*|\s*[-–—:]*\s*pdf\s*$", re.I)


def strip_site(s):
    s = _PDFTOK.sub("", _SITE.sub(" ", s or ""))
    s = re.sub(r"\s{2,}", " ", s).strip(" -–—،.:|/")
    return s


def esc(s): return html.escape(str(s or ""), quote=True)

def _tag_list(b):
    """The source's subjects, minus anything that just repeats the title.

    A tag describes the subject ("تراث عربي وإسلامي"); a tag that is a piece of
    the record's own title is the title again, wearing a chip ("المجموعة 03").
    The owner's rule, 28 Dec: a chip that repeats the title is not a tag.
    """
    t = " ".join(str(b.get("title") or "").split())
    out = []
    for x in (b.get("subjects") or []):
        x = " ".join(str(x).split())
        if not x or _SITE.search(x):
            continue
        if t and (x in t or t in x):
            continue
        out.append(x)
    return out



# One slug rule, in scripts/slugs.py: the page writer and the removal stub must
# derive the same address from the same id, or they stop meeting.
try:
    from slugs import slugify
    from values import clean_val, split_authors, ar_group, ar_digits
    from values import looks_like_name as _looks_like_name
    from desclabel import source_for as _desc_source_for, label_for as _desc_label
except Exception:  # noqa: BLE001
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from slugs import slugify
    from values import clean_val, split_authors, ar_group, ar_digits
    from values import looks_like_name as _looks_like_name
# ---------------------------------------------------------------- designed covers
CAT_COLORS = {
 "heritage": ("#3b2a1e", "#8a5a2b"), "literature": ("#2a1f33", "#6b3f7a"),
 "history": ("#1f2f33", "#2f6b63"), "religion": ("#122b22", "#2f6b4a"),
 "philosophy": ("#1d2433", "#3f5a7a"), "science": ("#132430", "#2f6f8a"),
 "language": ("#2b2317", "#7a6a2b"), "children": ("#33231f", "#a05a3a"),
 "reference": ("#232733", "#4a5a7a"), "textbooks": ("#1f2a33", "#3a6a8a"),
 "research": ("#241f33", "#5a3f8a"), "forms": ("#2a2a2a", "#5a5a5a"),
}
LATIN = re.compile(r"[A-Za-z]")
COVERS = os.path.join(ROOT, "assets", "covers")


def _wrap(text, limit, max_lines=4):
    words, lines, cur = (text or "").split(), [], ""
    cut = False
    for i, w in enumerate(words):
        if len(cur) + len(w) + 1 <= limit:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
        if len(lines) == max_lines:
            cut = i < len(words) - 1
            break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if not lines:
        lines = [(text or "")[:limit]]
    if cut:
        lines[-1] = lines[-1].rstrip("،,;:.") + "…"
    return lines


def _short(text, n):
    """Cut at a word boundary, never mid-word."""
    text = (text or "").strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0]
    return (cut or text[:n]).rstrip("،,;:.") + "…"



def _author_svg(author):
    """Author line: two centred lines at a smaller size when it is long."""
    name = _short(author, 70) or "مؤلف غير محدد"
    if len(name) <= 34:
        return ('<text x="50%%" y="700" text-anchor="middle" fill="#ffffff" fill-opacity="0.9" '
                'font-family="Amiri, \'Noto Naskh Arabic\', serif" font-size="24">%s</text>'
                % html.escape(name))
    parts = _wrap(name, 34, max_lines=2)
    tspans = "".join('<tspan x="50%%" dy="%s">%s</tspan>' % ("0" if i == 0 else 26, html.escape(part))
                     for i, part in enumerate(parts))
    return ('<text x="50%%" y="682" text-anchor="middle" fill="#ffffff" fill-opacity="0.9" '
            'font-family="Amiri, \'Noto Naskh Arabic\', serif" font-size="20">%s</text>' % tspans)

def svg_cover(b):
    """A designed cover, unique per book: category palette, seeded geometry,
    the title set in Arabic, author/year, and the site wordmark."""
    c1, c2 = CAT_COLORS.get(b["category"], ("#1f2b36", "#3d566e"))
    # A seed that is the same in every process. Python's hash() is salted per
    # process, so the same id drew different geometry on every build and all
    # 9,544 covers were rewritten each run (31 Dec: every commit touched
    # ~19,000 files, and a diff could not show what really changed).
    seed = int(hashlib.sha256(b["id"].encode("utf-8")).hexdigest()[:8], 16) % 10000
    rot = seed % 60
    cx = 40 + seed % 220
    cy = 90 + (seed // 7) % 300
    r = 120 + seed % 160
    # The designed cover is our own drawing, so it may not repeat a title we know
    # is wrong (28 Dec: the card said "مذكرة الماث" over an art note, while the H1
    # above it said التربية الفنية). The scanned cover beside it still shows the
    # source as it is - that one is evidence, this one is us.
    title = ((TITLE_FIX.get(b["id"]) or {}).get("title") or b["title"] or "").strip()
    lines = _wrap(title, 22 if len(title) > 42 else 26, max_lines=5)
    size = {1: 46, 2: 44, 3: 36, 4: 30, 5: 25}.get(len(lines), 25)
    tspans = "".join(
        '<tspan x="50%%" dy="%s">%s</tspan>' % ("0" if i == 0 else size + 8, html.escape(l))
        for i, l in enumerate(lines))
    author = (b.get("author") or "").strip()
    author = _short(author, 60)
    year = str(b.get("year") or "")
    cat = CAT.get(b["category"], "")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 900" width="600" height="900" role="img" aria-label="{html.escape(title[:80])}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
<pattern id="p" width="60" height="60" patternUnits="userSpaceOnUse" patternTransform="rotate({rot})">
<path d="M30 4 L56 30 L30 56 L4 30 Z" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="1.4"/>
<circle cx="30" cy="30" r="3" fill="#ffffff" fill-opacity="0.06"/></pattern></defs>
<rect width="600" height="900" fill="url(#g)"/><rect width="600" height="900" fill="url(#p)"/>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="#ffffff" fill-opacity="0.05"/>
<circle cx="{600-cx}" cy="{900-cy}" r="{int(r*0.7)}" fill="#ffffff" fill-opacity="0.04"/>
<rect x="26" y="26" width="548" height="848" fill="none" stroke="#ffffff" stroke-opacity="0.22" stroke-width="2"/>
<text x="50%" y="96" text-anchor="middle" fill="#ffffff" fill-opacity="0.85" font-family="Amiri, 'Noto Naskh Arabic', serif" font-size="26">قناص الكتب</text>
<line x1="150" y1="122" x2="450" y2="122" stroke="#ffffff" stroke-opacity="0.35"/>
<text x="50%" y="430" text-anchor="middle" fill="#ffffff" font-family="Amiri, 'Noto Naskh Arabic', serif" font-size="{size}" font-weight="700">{tspans}</text>
<line x1="180" y1="640" x2="420" y2="640" stroke="#ffffff" stroke-opacity="0.35"/>
{_author_svg(author)}
<text x="50%" y="742" text-anchor="middle" fill="#ffffff" fill-opacity="0.7" font-family="Amiri, 'Noto Naskh Arabic', serif" font-size="20">{html.escape(cat)} · {year or "بلا تاريخ"}</text>
<text x="50%" y="836" text-anchor="middle" fill="#ffffff" fill-opacity="0.55" font-family="system-ui, sans-serif" font-size="16" letter-spacing="3">QANNAS-BOOKS</text>
</svg>"""


def write_cover(b):
    os.makedirs(COVERS, exist_ok=True)
    path = os.path.join(COVERS, b["slug"] + ".svg")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg_cover(b))
    return "/assets/covers/%s.svg" % b["slug"]   # fix() adds the base path once


CAT_SYN = {
 "textbooks": ["مناهج", "منهج", "كتاب مدرسي", "كتب دراسية", "مدرسة", "تعليم", "جامعي"],
 "research": ["بحث", "أبحاث", "ورقة علمية", "دراسة", "دراسات"],
 "heritage": ["تراث", "مخطوط", "مخطوطات", "مطبوع حجري"],
 "literature": ["أدب", "رواية", "روايات", "شعر", "قصص", "مسرح", "نثر"],
 "history": ["تاريخ", "جغرافيا", "رحلات", "تراجم"],
 "religion": ["دين", "إسلام", "فقه", "تفسير", "حديث", "عقيدة", "تصوف"],
 "philosophy": ["فلسفة", "علم نفس", "منطق", "أخلاق"],
 "science": ["علوم", "طب", "فيزياء", "كيمياء", "رياضيات", "فلك", "نبات", "حيوان"],
 "language": ["لغة", "قاموس", "معجم", "نحو", "صرف", "بلاغة"],
 "children": ["أطفال", "حكايات", "قصص أطفال", "ناشئة"],
 "reference": ["مرجع", "موسوعة", "فهرس", "دورية"],
 "forms": ["عقود", "نماذج", "عقد", "صك"],
}
# The source's own language field is the only authority on language. When it
# says nothing, the honest answer is "unspecified" - not a guess from the shape
# of the title. That guess is what put 30 of 100 sampled English-shelf records
# in the wrong language (27 Dec: French, German, Italian and Latin books all
# stored as "en"). The one thing the text itself can settle is whether it is
# Arabic, so that is the only inference left.
try:
    _sigs = json.load(open(os.path.join(D, "desc_signals.json"), encoding="utf-8"))
except Exception:
    _sigs = {}
_guess_ar = _guess_und = 0
seen = set()
for b in books:
    if b.get("language") in (None, "", "und"):
        _ar_ratio = ((_sigs.get(b["id"]) or {}).get("arabic_ratio") or 0)
        if _ar_ratio >= 0.5:
            b["language"], b["language_label"] = "ar", "العربية"
            _guess_ar += 1
        else:
            b["language"], b["language_label"] = "und", "غير محددة"
            _guess_und += 1
    b["cat_label"] = CAT.get(b["category"], b["category"])
    b["source_label"] = SRC.get(b["source"], b["source_label"])
    _rv = _RIGHTS_CHECK.get(b["id"]) if _RIGHTS_CHECK else None
    if _rv:
        if _rv.get("verdict") == "documented":
            b["rights"]["key"] = "public_domain"
            _f, _v = _rv.get("field") or "", _rv.get("value") or ""
            b["rights"]["evidence"] = (("المصدر نفسه: %s = %s (تحقق %s)"
                                        % (_f, _v, (_rv.get("at") or "")[:10])) if _f else
                                       ("المصدر نفسه يؤكد الملكية العامة (تحقق %s)"
                                        % (_rv.get("at") or "")[:10]))
        elif _rv.get("verdict") == "licensed":
            _name = _rv.get("value") or "رخصة"
            b["rights"]["key"] = "licensed"
            b["rights"]["label"] = _name
            b["rights"]["evidence"] = ("المصدر نفسه يذكر الترخيص: %s (تحقق %s)"
                                       % (_name, (_rv.get("at") or "")[:10]))
        elif _rv.get("verdict") == "unknown":
            b["rights"]["key"] = "unknown"
            b["rights"]["evidence"] = ("المصدر لا يذكر حالة الحقوق (تحقق %s): %s"
                                       % ((_rv.get("at") or "")[:10], _rv.get("value") or "لا شيء"))
    b["rights"]["label"] = (b["rights"].get("label")
                            if b["rights"].get("key") == "licensed"
                            else RIGHTS_LABEL.get(b["rights"].get("key"), b["rights"].get("label") or ""))
    b["rights_label"] = b["rights"]["label"]
    b["kw"] = (" ".join(CAT_SYN.get(b["category"], []) + [b["cat_label"], b["source_label"],
                       b["language_label"], b["title"], b.get("author") or "",
                       " ".join(b.get("subjects") or [])]))[:900]
    b["slug"] = slugify(b["id"])
    while b["slug"] in seen:
        b["slug"] += "-x"
    seen.add(b["slug"])
books.sort(key=lambda x: (-int(x.get("downloads") or 0), x["title"]))
# ---- when the catalogue last changed, not when it was built ----------------
# The footer used the last run's clock, so a commit that changed only a script
# still said "updated now" while the catalogue was byte-identical (31 Dec: four
# tool commits moved the stamp with the count still 9,548). The date follows the
# content: it moves when a record is added, removed or edited, and stays put
# when the build produces the same catalogue.
_STAMP_P = os.path.join(D, "catalogue_stamp.json")


def _catalogue_fingerprint(recs):
    h = hashlib.sha256()
    for _r in sorted(recs, key=lambda x: x["id"]):
        h.update(("%s|%s|%s|%s|%s|%s|%s\n" % (
            _r["id"], _r.get("title") or "", _r.get("author") or "", _r.get("year") or "",
            _r.get("slug") or "", _r.get("rights_label") or "",
            (_r.get("desc") or "")[:400])).encode("utf-8"))
    return h.hexdigest()[:16]


_fp = _catalogue_fingerprint(books)
try:
    _cat_stamp = json.load(open(_STAMP_P, encoding="utf-8")) or {}
except Exception:  # noqa: BLE001
    _cat_stamp = {}
if _cat_stamp.get("fingerprint") != _fp:
    _cat_stamp = {"fingerprint": _fp, "at": datetime.date.today().isoformat(),
                  "count": len(books)}
    json.dump(_cat_stamp, open(_STAMP_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("catalogue changed: stamp moved to %s" % _cat_stamp["at"])
else:
    print("catalogue unchanged: stamp stays at %s" % (_cat_stamp.get("at") or "?"))
catalogue_at = _cat_stamp.get("at") or ""
for _b in books:
    _b["design_cover"] = write_cover(_b)
today = datetime.date.today().isoformat()
try:
    _runs = json.load(open(os.path.join(D, "run_log.json"), encoding="utf-8"))
except Exception:
    _runs = []
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def stamp_date(d):
    """A date, in the site's own words: the day the catalogue last changed."""
    try:
        dtv = datetime.date.fromisoformat(d)
    except Exception:  # noqa: BLE001
        return "لا يوجد بعد"
    return "%s %s" % (ar_group(dtv.day), MONTHS_AR[dtv.month - 1])


def stamp(ts):
    if not ts:
        return "لا يوجد بعد"
    dtv = datetime.datetime.strptime(ts.replace("Z", ""), "%Y-%m-%dT%H:%M:%S")
    try:
        from zoneinfo import ZoneInfo
        dtv = dtv.replace(tzinfo=datetime.timezone.utc).astimezone(ZoneInfo("Africa/Cairo"))
    except Exception:
        dtv = dtv + datetime.timedelta(hours=2)
    # Interface numbers are one system (28 Dec): the day and the time too.
    return "%s %s %s:%s" % (ar_digits(dtv.day), MONTHS_AR[dtv.month - 1],
                            ar_digits("%02d" % dtv.hour), ar_digits("%02d" % dtv.minute))


# Every run used to be written down as "auto": the workflow hardcoded the word,
# so "was this the cron or a dispatch?" could not be answered from the log at all
# (27 Dec). The workflow now records github.event_name, and "auto" stays in the
# test for the entries written before that.
last_auto = next((r["ts"] for r in reversed(_runs)
                  if r.get("type") in ("auto", "schedule")), None)
last_manual = next((r["ts"] for r in reversed(_runs) if r.get("type") == "manual"), None)
def _asset_version():
    """Cache-buster from the asset's own bytes, not from the build clock.

    A timestamp here rewrote all 18,477 files on every build even when no asset
    had changed, so any diff or deploy comparison read as a full-site change
    (26 Dec: five pushes that looked like five whole-site rebuilds). The point
    of lastmod is that a page reports change only when its content changed;
    the same has to hold for the files that carry the pages.
    """
    import hashlib
    _h = hashlib.sha1()
    for _n in ("style.css", "app.js", "theme.js"):
        try:
            _h.update(open(os.path.join(ROOT, "assets", _n), "rb").read())
        except Exception:
            _h.update(_n.encode("utf-8"))
    return _h.hexdigest()[:10]


ASSET_V = _asset_version()
n = len(books)
langs = collections.Counter(b["language"] for b in books)
cats = collections.Counter(b["category"] for b in books)
last = log[-1]["date"] if log else today
n_ar = sum(1 for b in books if b["language"] == "ar")
n_tb = cats.get("textbooks", 0)
n_res = cats.get("research", 0)
n_forms = cats.get("forms", 0)

def img_tag(b, lazy=True):
    if not b.get("cover"):
        return ""
    return ('<img loading="lazy" referrerpolicy="no-referrer" src="' + esc(b["cover"]) +
            '" alt="' + esc(b["title"]) + '" onerror="this.style.display=\'none\'">')


HEAD_RE = re.compile(r"^(الباب|المبحث|الفصل|القسم|الجزء|الكتاب|البند)\s+[^:]{1,25}$")


OTHER_FAITH = re.compile(
    r"(العهد القديم|العهد الجديد|الكتاب المقدس|التوراة|الإنجيل|الانجيل|التلمود|"
    r"أسفار|الأسفار|bible|biblia|testament|torah|talmud|gospel|"
    r"البوذية|البوذيه|الهندوسية|السيخية|bhagavad|upanishad|tripitaka)", re.I)


def _other_faith(b):
    blob = " ".join([b.get("title") or "", " ".join(b.get("subjects") or [])])
    return bool(OTHER_FAITH.search(blob))


OTHER_FAITH_IDS = set()


def _clean_toc(items):
    """The index arrives already vetted by scripts/toc.py: keep it as it is,
    minus Latin lines, empties and repeats."""
    out = []
    for h in items:
        h = re.sub(r"\s+", " ", str(h)).strip(" .،-:|")
        if not h or len(h) < 3:
            continue
        if re.search(r"[A-Za-z]", h):
            continue
        if h in out:
            continue
        out.append(h)
    return out


ORD_RE = re.compile(r"(الباب|الفصل|المبحث|القسم|الدرس|الجزء|المطلب|الفن)\s+"
                    r"(?:ال)?(?:أول|ثاني|ثالث|رابع|خامس|سادس|سابع|ثامن|تاسع|عاشر|"
                    r"حادي|حاد|عشر|عشرون|عشرين)")


def _toc_html(b):
    items = _clean_toc(TOC.get(b["id"]) or [])
    if len(items) < 5:
        return ""
    strong = sum(1 for e in items if ORD_RE.search(e) or
                 (":" in e and len(e.split(":")[1].split()) >= 2))
    if strong < 0.35 * len(items):
        return ""
    return ('<h2>فهرس الكتاب</h2><ol class="toc-list">'
            + "".join("<li>" + esc(h) + "</li>" for h in items[:40]) + "</ol>")


def card(b):
    if b.get("no_detail"):
        return f'''<article class="card"><a href="book/{esc(b['slug'])}.html"><div class="cover">
<div class="fallback" style="--c1:#2f4858;--c2:#1d2b36"><b>{esc(b['title'][:62])}</b><span>PDF</span></div>
{img_tag(b)}
<span class="badge">{esc(b['format'])}</span><span class="badge lang">{esc(b['language_label'])}{(' · متعدد اللغات' if b.get('multi_language') else '')}</span></div></a>
<div class="body"><a href="book/{esc(b['slug'])}.html"><h3>{esc(b['title'])}</h3></a>
<div class="auth">{esc(b['author'] or 'مؤلف غير محدد')}</div>{('<div class="orig">'+esc(b['original_title'])+'</div>') if b.get('original_title') else ''}
<div class="meta"><span>{ar_digits(b['year']) if b['year'] else 'بلا تاريخ'}</span><span>·</span><span>{esc(b['cat_label'])}</span>{'<span>·</span><span class="undoc">بلا ترخيص موثّق</span>' if b.get('no_detail') else ''}</div>
<div class="actions">{'<a class="btn sm" href="' + esc(b['source_url']) + '" target="_blank" rel="noopener nofollow">رابط لصفحة المصدر</a><span class="undoc-note">المصدر: أرشيف الإنترنت — إحنا مش بنستضيف الملف'+(' · الترخيص غير موثّق' if b['rights']['key']=='undocumented' else '')+'</span>' if b.get('no_detail') else '<a class="btn sm" href="' + esc(b['file_url']) + '" target="_blank" rel="noopener nofollow">' + esc(dl_label(b, "تحميل " + (b['format'] or ""))) + '</a><a class="btn sm ghost" href="book/' + b['slug'] + '.html">التفاصيل</a>'}</div></div></article>'''
    return f'''<article class="card"><a href="book/{b['slug']}.html"><div class="cover">
<div class="fallback" style="--c1:#2f4858;--c2:#1d2b36"><b>{esc(b['title'][:62])}</b><span>PDF</span></div>
{img_tag(b)}
<span class="badge">{esc(b['format'])}</span><span class="badge lang">{esc(b['language_label'])}{(' · متعدد اللغات' if b.get('multi_language') else '')}</span></div></a>
<div class="body"><a href="book/{b['slug']}.html"><h3>{esc(b['title'])}</h3></a>
<div class="auth">{esc(b['author'] or 'مؤلف غير محدد')}</div>{('<div class="orig">'+esc(b['original_title'])+'</div>') if b.get('original_title') else ''}
<div class="meta"><span>{ar_digits(b['year']) if b['year'] else 'بلا تاريخ'}</span><span>·</span><span>{esc(b['cat_label'])}</span></div>
<div class="actions"><a class="btn sm" href="{esc(b['file_url'])}" target="_blank" rel="noopener nofollow">{esc(dl_label(b, "تحميل " + (b['format'] or "")))}</a>
<a class="btn sm ghost" href="book/{b['slug']}.html">التفاصيل</a></div></div></article>'''

def _person(author):
    """Author names as written, or nothing. A source row whose author is only
    digits is a data defect from the source, not a name."""
    names = " · ".join(split_authors(author or ""))
    return esc(names) if _looks_like_name(names) else ""


def _publisher(b):
    """The publisher name, or nothing. A source row whose publisher is only
    digits or punctuation is a data defect, not a name, so it is left out
    instead of printed as a bare number."""
    pub = (b.get("publisher") or "")[:60]
    return esc(pub) if _looks_like_name(pub) else ""


def _specs_block(c, b=None):
    """The record's own fields, when the book's text could not be read.

    Fields, not prose: a paragraph built from the same fields on thousands of
    pages is the same paragraph, and the similarity gate was right to call it a
    duplicate. An empty field is left out rather than shown as "غير محدد".
    """
    # A real description comes first. The fields table is the fallback for a
    # record whose text could not be read - but 48 records have a hand-written
    # description AND a fields table, and this branch returned the table before
    # looking, so their description never reached the page (27 Dec: 3 of them
    # were measured as "no lede" on the live site).
    _src = _has_desc(b or {}, c)
    if _src == "about":
        # Every lede carries its source. No page shows a description with no
        # label: an unlabelled copy of the record reads as if we wrote it.
        _src_key = "book text" if (c.get("about_source") or "") == "book text" else "record"
        _an = '<p class="title-note desc-source">' + _desc_label({"desc": c.get("about") or ""},
                                                     {"text": c.get("about") or "",
                                                      "source": _src_key}) + '</p>'
        return ('<h2 class="about-h">عن الكتاب</h2><p class="lede">'
                + esc(c.get("about") or "") + '</p>' + _an)
    if _src == "desc":
        _d = clean_desc(b.get("desc") or "", b.get("id") or "")
        # The label is decided by desclabel.source_for for every page, so a
        # record's own words are never presented as ours.
        _note = '<p class="title-note desc-source">' + _desc_label(b, DESCS.get(b.get("id"))) + '</p>'
        return '<h2 class="about-h">عن الكتاب</h2><p class="lede">' + esc(_d) + '</p>' + _note
    specs = c.get("specs") or []
    if specs:
        # A spec value that is a plain number is interface copy, not an
        # identifier, so it is written in Arabic-Indic digits like the rest of
        # the page (ISBNs and archive ids never match this shape).
        from values import ar_digits as _ad
        rows = "".join('<div class="spec"><dt>%s</dt><dd>%s</dd></div>'
                       % (esc(k), esc(_ad(v) if re.fullmatch(r"[0-9][0-9,]*", str(v).strip()) else v))
                       for k, v in specs if str(v or "").strip())
        return ('<h2 class="about-h">بيانات السجل</h2>'
                '<dl class="specs">' + rows + '</dl>'
                '<p class="note no-desc">الوصف غير متاح لهذا السجل: نصّه الممسوح لم يُقرأ آليًا.</p>')
    about = c.get("about") or ""
    if about:
        return '<h2 class="about-h">عن الكتاب</h2><p class="lede">' + esc(about) + '</p>'
    return ""


def head(title, desc, canonical, extra=""):
    return f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website"><meta name="theme-color" content="#f6f1e6">
<link rel="preload" href="/assets/fonts/ibm-plex-sans-arabic-400-arabic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{BASE}/assets/style.css?v={ASSET_V}"><link rel="icon" href="{BASE}/assets/logo.svg" type="image/svg+xml">
<script>try{{var t=localStorage.getItem("qk-theme");if(t)document.documentElement.setAttribute("data-theme",t)}}catch(e){{}}</script><script src="/assets/theme.js?v={ASSET_V}" defer></script>{extra}</head><body>'''

NAV = f'''<header class="topbar"><div class="wrap"><a class="brand" href="{BASE}/"><svg viewBox="0 0 48 48" fill="none"><circle cx="24" cy="24" r="15" stroke="#a97a2f" stroke-width="1.6"/><circle cx="24" cy="24" r="8" stroke="#a97a2f" stroke-width="1.2" opacity=".7"/><path d="M24 2v9M24 37v9M2 24h9M37 24h9" stroke="#a97a2f" stroke-width="1.6"/><path d="M18 20h12v11a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3z" fill="#7a2d2d"/><path d="M18 20h12" stroke="#7a2d2d" stroke-width="2"/></svg><span>قناص الكتب<small>KITAB SNIPER</small></span></a>
<nav class="nav"><a href="{BASE}/">الرئيسية</a><a href="{BASE}/#workspace">المكتبة</a><a href="{BASE}/methodology.html">المنهجية والحقوق</a><a href="{BASE}/log.html">سجل التحديثات</a></nav>
<button class="icon-btn" id="theme-toggle" aria-label="تبديل الوضع الليلي"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 0 0 17z" fill="currentColor" stroke="none"/></svg></button></div></header>'''

def foot():
    return f'''<footer><div class="wrap"><div class="foot">
<div><h4>قناص الكتب وال PDF</h4><p class="about">فهرس يومي للكتب والـPDF المتاحة قانونياً: ملكية عامة، مناهج مفتوحة، وأبحاث بوصول مفتوح. كل عنصر يحمل مصدره وأساس حقوقه ورابط تحميل مباشر.</p></div>
<div><h4>المكتبة</h4><ul><li><a href="{BASE}/#workspace">كل الكتب</a></li><li><a href="{BASE}/?cat=textbooks">مناهج وكتب دراسية</a></li><li><a href="{BASE}/?cat=research">أبحاث</a></li><li><a href="{BASE}/?lang=ar">كتب عربية</a></li></ul></div>
<div><h4>المصادر</h4><ul><li><a href="https://archive.org" rel="noopener">أرشيف الإنترنت</a></li><li><a href="https://openstax.org" rel="noopener">OpenStax</a></li><li><a href="https://arxiv.org" rel="noopener">arXiv</a></li></ul></div>
<div><h4>عن الموقع</h4><ul><li><a href="{BASE}/methodology.html">المنهجية والحقوق</a></li><li><a href="{BASE}/report.html">إبلاغ عن حقوق أو حذف رابط</a></li><li><a href="{BASE}/log.html">سجل التحديثات</a></li><li><a href="{BASE}/data/books.json">قاعدة البيانات (JSON)</a></li></ul></div>
</div><div class="copy"><span>آخر تحديث تلقائي: {stamp_date(catalogue_at)} · آخر تحديث يدوي: {stamp(last_manual)} · {ar_group(n)} عنصر</span><span>لا نستضيف أي ملف؛ نربط بالمصدر الأصلي فقط.</span></div></div></footer>'''

chips = "".join(f'<button class="chip" data-chip="{k}">{esc(v)} <b>{ar_group(cats.get(k,0))}</b></button>' for k,v in CAT.items() if cats.get(k))
front = [b for b in books if not b.get("off_front")]
top = front[:8]
textbooks = [b for b in front if b["category"]=="textbooks"][:4]
research = [b for b in front if b["category"]=="research"][:4]
ar = [b for b in front if b["language"]=="ar"][:4]
def rail(items, title):
    if not items: return ""
    return f'<div class="grid">{"".join(card(b) for b in items)}</div>'

# A crawlable path to every book: one page per shelf, paginated, linked from the
# homepage and from every book's breadcrumb. Buttons a crawler cannot follow are
# not navigation.
os.makedirs(os.path.join(ROOT, "cat"), exist_ok=True)
CAT_URLS = []
CAT_PAGES = {}          # category -> how many pages it is split into
PER_PAGE = 500
for _k, _lab in CAT.items():
    _sel = [b for b in books if b["category"] == _k]
    if not _sel:
        continue
    _chunks = [_sel[i:i + PER_PAGE] for i in range(0, len(_sel), PER_PAGE)]
    CAT_PAGES[_k] = len(_chunks)
    for _i, _chunk in enumerate(_chunks):
        _slug = _k if _i == 0 else "%s-%d" % (_k, _i + 1)
        _u = "https://nxeg.github.io/qannas-books/cat/%s.html" % _slug
        CAT_URLS.append(_u)
        _prev = ('<a class="btn ghost sm" href="' + BASE + '/cat/%s.html">الصفحة السابقة</a>' % (_k if _i == 1 else "%s-%d" % (_k, _i))) if _i else ""
        _next = ('<a class="btn ghost sm" href="' + BASE + '/cat/%s.html">الصفحة التالية</a>' % ("%s-%d" % (_k, _i + 2))) if _i + 1 < len(_chunks) else ""
        _p = head("%s — قناص الكتب وال PDF" % _lab,
                  "%s: %d كتاباً في رفّ %s، كل عنصر بمصدره وحالة حقوقه ورابط تحميله." % (_lab, len(_sel), _lab),
                  _u) + NAV + f'''<div class="wrap section"><nav class="breadcrumb"><a href="{BASE}/">الرئيسية</a> / {esc(_lab)}</nav>
<h1>{esc(_lab)}</h1><p class="lead">{ar_group(len(_sel))} كتاباً في هذا الرف{(" — الصفحة %d" % (_i + 1)) if _i else ""}. كل عنصر بمصدره وأساس حقوقه ورابط تحميله.</p>
<div class="grid">{"".join(card(b) for b in _chunk)}</div>
<div style="text-align:center;margin:26px 0">{_prev} {_next}</div></div>''' + foot()
        open(os.path.join(ROOT, "cat", _slug + ".html"), "w", encoding="utf-8").write(fix(_p))
print("category pages:", len(CAT_URLS))

index = head("قناص الكتب وال PDF — فهرس يومي للكتب المتاحة قانونياً",
  "فهرس عربي يومي يقتنص أفضل الكتب والـPDF المتاحة قانونياً: ملكية عامة، مناهج مفتوحة، أبحاث بوصول مفتوح. فلاتر وبحث وتحميل مباشر.",
  "https://nxeg.github.io/qannas-books/") + NAV + f'''
<section class="hero"><div class="wrap"><span class="kicker">تحديث يومي · <span dir="ltr" style="unicode-bidi:isolate">{last}</span></span>
<h1>قناص الكتب <em>والـPDF</em></h1>
<p class="lead">فهرس يقتنص يومياً أقوى الكتب والمراجع والأبحاث المتاحة قانونياً للتحميل: نسخ ملكية عامة من مكتبات جامعية، مناهج مفتوحة، وأبحاث بوصول مفتوح. كل عنصر بمصدره وأساس حقوقه ورابط تحميل مباشر.</p>
<form class="searchbar" id="search-form" role="search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
<input id="q" type="search" placeholder="ابحث باسم الكتاب أو المؤلف أو الموضوع… (اضغط /)" aria-label="بحث"><button class="btn" type="submit">اقتنص</button></form>
<div class="stats"><div class="stat"><b>{ar_group(n)}</b><span>عنصر مفهرس</span></div><div class="stat"><b>{ar_group(n_ar)}</b><span>كتاب عربي</span></div>
<div class="stat"><b>{ar_group(n_tb)}</b><span>كتب دراسية مفتوحة</span></div><div class="stat"><b>{ar_group(n_res)}</b><span>أبحاث مفتوحة</span></div><div class="stat"><b>{ar_group(n_forms)}</b><span>نماذج وعقود</span></div></div>
</div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>أرفف القناص</h2><p>اختر رفاً لعرض كتبه، أو استخدم الفلاتر الكاملة بالأسفل.</p></div></div>
<div class="chips">{"".join(
  f'<a class="chip" href="{BASE}/cat/{k}.html">{esc(v)} <b>{cats.get(k,0)}</b></a>'
  + ("".join(f'<a class="chip chip-p" href="{BASE}/cat/{k}-{j}.html">{j}</a>'
             for j in range(2, CAT_PAGES.get(k, 1) + 1)) if CAT_PAGES.get(k, 1) > 1 else "")
  for k, v in CAT.items() if cats.get(k))}</div>
<p class="note">كل رف مقسوم على صفحات؛ الأرقام بجانبه تفتح بقية كتبه مباشرة.</p></div></section>
<section class="section" id="workspace"><div class="wrap"><div class="section-head"><div><h2>المكتبة</h2><p>بحث فوري داخل {ar_group(n)} عنصر، مع فلاتر التصنيف واللغة والمصدر والحقوق والحقبة.</p></div><a class="more" href="{BASE}/methodology.html">كيف نختار؟</a></div>
<div class="workspace"><aside class="filters" id="facets" aria-label="الفلاتر"></aside>
<div><div class="toolbar"><span class="found" id="found">…</span><span class="grow"></span>
<button class="btn ghost sm mobile-only" id="filters-toggle">الفلاتر</button>
<select id="sort" aria-label="الترتيب"><option value="downloads">الأكثر تحميلاً</option><option value="title">أبجدياً</option><option value="year">الأحدث</option><option value="pages">الأطول</option></select>
<button class="btn ghost sm" id="clear">مسح الفلاتر</button></div>
<div class="grid" id="results">{"".join(card(b) for b in front[:24])}</div>
<div id="empty" class="empty" style="display:none">لا نتائج مطابقة. جرّب كلمة أقصر أو امسح الفلاتر.</div>
<div style="text-align:center;margin:26px 0"><button class="btn" id="more">عرض المزيد</button></div></div></div></div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>الأكثر تحميلاً</h2><p>ترتيب مبني على عدّاد التحميل الفعلي في المصدر، وليس على رأي.</p></div></div>
<div class="rank">{"".join(f'<a href="book/{b["slug"]}.html"><div><div class="t">{esc(b["title"])}</div><div class="s">{esc(b["author"] or "—")} · {b["year"] or ""} · {ar_group(b["downloads"] or 0)} تحميل</div></div></a>' for b in top)}</div></div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>كتب دراسية مفتوحة</h2><p>كتب جامعية مفتوحة برخص تسمح بالتحميل والمشاركة. لا نضمّن أي منهج رسمي حتى نتحقق من مصدر رسمي يسمح بالنشر.</p></div><a class="more" href="{BASE}/?cat=textbooks">الكل</a></div>{rail(textbooks,"t")}</div></section>
<section class="section"><div class="wrap"><div class="section-head"><div><h2>أبحاث مختارة</h2><p>أوراق بوصول مفتوح، نسخة PDF مباشرة.</p></div><a class="more" href="{BASE}/?cat=research">الكل</a></div>{rail(research,"r")}</div></section>
{f'<section class="section"><div class="wrap"><div class="section-head"><div><h2>من الرف العربي</h2><p>نسخ عربية من مكتبات جامعية، معظمها ملكية عامة.</p></div><a class="more" href="{BASE}/?lang=ar">الكل</a></div>{rail(ar,"a")}</div></section>' if ar else ''}
''' + foot() + '<script src="/assets/app.js?v=' + ASSET_V + '" defer></script></body></html>'
open(os.path.join(ROOT,"index.html"),"w",encoding="utf-8").write(fix(index))

OTHER_FAITH_IDS.update(x["id"] for x in books if _other_faith(x))
# A pair the similarity gate holds is a duplicate of the same record. Hiding it
# would drop a URL that is already public, and noindex on a duplicate can take
# the whole group out of the index. So it stays published and in the sitemap,
# and points its rel=canonical at the record it duplicates.
try:
    _q = json.load(open(os.path.join(D, "quarantine.json"), encoding="utf-8"))
except Exception:
    _q = {}
Q_RECORDS = _q.get("records") or []
CANON = {}
# An exact copy of another page keeps its URL (an indexed address is never
# deleted) but stops competing with it: noindex,follow, canonical on the copy
# that stays, and out of the sitemap. data/dup_exact.json is the written
# decision, so the gate does not have to re-litigate the same pair every run.
DUP_LOSERS = {}
try:
    for _d in json.load(open(os.path.join(D, "dup_exact.json"), encoding="utf-8")):
        if _d.get("loser") and _d.get("keeper"):
            DUP_LOSERS[_d["loser"]] = _d["keeper"]
            CANON[_d["loser"]] = _d["keeper"]
    if DUP_LOSERS:
        print("exact copies held out of the index: %d" % len(DUP_LOSERS))
except Exception:
    pass
try:
    CANON.update(json.load(open(os.path.join(D, "canonical_map.json"), encoding="utf-8")))
except Exception:
    pass
_DL = {b["id"]: (b.get("downloads") or 0) for b in books}
_BY_ID = {b["id"]: b for b in books}


def _norm_title(t):
    t = (t or "").lower()
    t = re.sub(r"[\u064B-\u0652\u0640\u0670]", "", t)
    return re.sub(r"[^\w\u0600-\u06FF]+", "", t)
_SLUG = {b["id"]: b["slug"] for b in books}
_VOL = {r.get("id"): (r.get("volume") or "") for r in Q_RECORDS}


def _volnum(s):
    t = (s or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    m = re.search(r"(\d+)", t)
    return int(m.group(1)) if m else None


_pairs = {}
for _r in Q_RECORDS:
    _a, _b = _r.get("id"), _r.get("matched")
    if _a and _b:
        _pairs.setdefault(tuple(sorted((_a, _b))), _r.get("score") or 0)
for (_a, _b), _sc in _pairs.items():
    _va, _vb = _volnum(_VOL.get(_a)), _volnum(_VOL.get(_b))
    if _va is not None and _vb is not None and _va != _vb:
        _orig, _other = (_a, _b) if _va < _vb else (_b, _a)
    elif _DL.get(_a, 0) != _DL.get(_b, 0):
        _orig, _other = (_a, _b) if _DL.get(_a, 0) > _DL.get(_b, 0) else (_b, _a)
    else:
        _orig, _other = (_a, _b) if _a < _b else (_b, _a)
    # A pair whose other half is no longer a published record must not point a
    # live page at a URL that does not exist: the canonical would send a reader
    # (and Google) to a 404. Only map when both sides are real pages.
    _ids = {b["id"] for b in books}
    if not (_orig in _ids and _other in _ids):
        print("  stale duplicate pair skipped:", _other, "->", _orig)
        continue
    # A similarity score is not proof. Two books whose titles are nothing alike
    # are two books, whatever the score said: pointing one page's canonical at the
    # other tells Google the page is a copy, and it quietly drops out of the
    # index while still answering 200. (Dec 2026: «التنوير في إسقاط التدبير»
    # was mapped to «ثلاثية غرناطة» on a 0.82 score.)
    _ra, _rb = _BY_ID.get(_other) or {}, _BY_ID.get(_orig) or {}
    _ta, _tb = _norm_title(_ra.get("title")), _norm_title(_rb.get("title"))
    _aa, _ab = (_ra.get("author") or "").strip().lower(), (_rb.get("author") or "").strip().lower()
    if _ta and _tb and difflib.SequenceMatcher(None, _ta, _tb).ratio() < 0.6:
        print("  different books, not a duplicate:", _other, "->", _orig)
        continue
    CANON[_other] = _orig
for _k in list(CANON):
    _seen = set()
    while CANON.get(CANON.get(_k)) and CANON[_k] not in _seen:
        _seen.add(CANON[_k])
        CANON[_k] = CANON[CANON[_k]]
QUARANTINE_IDS = set(CANON)
os.makedirs(os.path.join(ROOT,"book"),exist_ok=True)
for b in books:
    # Only books with a page of their own belong on a shelf: a card that leaves
    # the site is not an internal link.
    rel = [x for x in books if x["category"]==b["category"] and x["id"]!=b["id"]
           and not x.get("off_front") and not x.get("no_detail")
           and x["id"] not in OTHER_FAITH_IDS][:8]
    if len(rel) < 6:
        # A page with one link out is a dead end: top the shelf up so every book
        # page reaches at least six other books.
        _seen = {b["id"]} | {x["id"] for x in rel}
        for _x in books:
            if len(rel) >= 8:
                break
            if (_x["id"] in _seen or _x.get("off_front") or _x.get("no_detail")
                    or _x["id"] in OTHER_FAITH_IDS):
                continue
            rel.append(_x)
            _seen.add(_x["id"])
    same_author = []
    _au = (b.get("author") or "").strip()
    if len(_au) >= 4 and _au not in ("غير محدد", "مؤلف غير محدد"):
        same_author = [x for x in books if x["id"] != b["id"] and not x.get("off_front")
                       and not x.get("no_detail")
                       and x["id"] not in OTHER_FAITH_IDS
                       and (x.get("author") or "").strip() == _au][:6]
    same_era = []
    try:
        _y = int(b.get("year") or 0)
    except Exception:
        _y = 0
    if _y:
        same_era = [x for x in books if x["id"] != b["id"] and not x.get("off_front")
                    and not x.get("no_detail")
                    and x["id"] not in OTHER_FAITH_IDS
                    and x.get("year") and abs(int(x["year"]) - _y) <= 10
                    and x["category"] == b["category"]][:6]
    detail_img = ('<img referrerpolicy="no-referrer" src="' + esc(b["cover"]) + '" alt="' + esc(b["title"]) +
                  '" style="position:relative;width:100%;height:100%;object-fit:cover" onerror="this.style.display=\'none\'">') if b.get("cover") else ""
    _c = CONTENT.get(b["id"]) or {}
    _kind = (_c.get("kind") or "").strip()
    _ar_title = (TITLE_AR.get(b["id"]) or "").strip()
    _t = (b["title"] or "").strip()
    _td = strip_site(_t) or _t
    # A corrected title (data/title_fix.json) is the page's title everywhere it
    # is spoken: H1, breadcrumb, FAQ and the structured data. The record's own
    # title is shown under the H1 as a note, so nothing is hidden.
    _fix_t = (TITLE_FIX.get(b["id"]) or {}).get("title") or ""
    if _fix_t.strip():
        _td = _fix_t.strip()
    _pdf = "" if re.search(r"\bPDF\s*$", _t, re.I) else " PDF"
    _lead = "" if _td.startswith("كتاب") else "كتاب "
    _h1 = "%s%s%s%s%s" % (_lead, _td,
                                 (" — " + _ar_title) if _ar_title else "",
                                 (" — " + _kind) if _kind else "", _pdf)
    # The visible line that says the title is not Arabic. It reads the record's
    # own title, not content.json: a record that has no content entry yet still
    # has a Latin title, and the note must appear on its page from the first
    # build (27 Dec: 224 such records came in without it).
    _latin_title = bool(re.search(r"[A-Za-z]", _t)) and not re.search(r"[\u0600-\u06FF]", _t)
    _title_note = ""
    _fix = TITLE_FIX.get(b["id"]) or {}
    if (_fix.get("title") or "").strip():
        _title_note = ('<p class="title-note">العنوان كما فى السجل الأصلى: '
                       + esc(b.get("title") or "") + '</p>')
    if _latin_title:
        _title_note = ('<p class="title-note">العنوان مكتوب بحروف لاتينية فى السجل، والكتاب بالعربية.</p>'
                       if (b.get("language") == "ar") else
                       '<p class="title-note">الكتاب بلغة أخرى، والعنوان كما هو فى السجل.</p>')
    _desc = clean_desc(b.get("desc") or "", b["id"])

    # The keywords list is built from the record's own words, so it repeats a
    # wrong title in the <meta> description - the one place a search engine
    # quotes us. The description says what the page says; the keywords stay out.
    _meta = "%s. %s تحميل وقراءة نسخة PDF من %s، مع بيانات المؤلف والمصدر وأساس الحقوق." % (
        _h1, _desc[:110], b["source_label"])
    _faq_ld = ""
    if (_c.get("faq") or []):
        _faq_ld = '<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}}
                           for q, a in _c["faq"][:6] if q and a]},
            ensure_ascii=False) + '</script>'
    page = head(_h1[:120], _meta[:200], f'https://nxeg.github.io/qannas-books/book/{_SLUG.get(CANON.get(b["id"]), b["slug"])}.html',
      '<script type="application/ld+json">'+json.dumps({"@context":"https://schema.org","@type":"Book","name":_td,
      "author":{"@type":"Person","name":b["author"] or "غير محدد"},"datePublished":str(b["year"] or ""),
      "inLanguage":b["language"],"numberOfPages":b["pages"] or None,"url":b["source_url"],
      "description":(clean_desc(b.get("desc") or "", b["id"]))[:300]},ensure_ascii=False)+'</script>'
      '<script type="application/ld+json">'+json.dumps({"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
      {"@type":"ListItem","position":1,"name":"الرئيسية","item":"https://nxeg.github.io/qannas-books/"},
      {"@type":"ListItem","position":2,"name":CAT.get(b["category"],""),"item":"https://nxeg.github.io/qannas-books/?cat="+b["category"]},
      {"@type":"ListItem","position":3,"name":_td[:60],"item":"https://nxeg.github.io/qannas-books/book/"+b["slug"]+".html"}]},ensure_ascii=False)+'</script>'+_faq_ld) + NAV + f'''
<div class="wrap"><nav class="breadcrumb"><a href="{BASE}/">الرئيسية</a> / <a href="{BASE}/cat/{b['category']}.html">{esc(b['cat_label'])}</a> / {esc(_td[:60])}</nav>
<div class="detail"><div class="coverbox"><div class="cover">
<img src="{esc(b['design_cover'])}" alt="غلاف {esc(_td[:60])}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover">
</div>{('<div class="scan-cover"><div class="lbl">غلاف النسخة عند المصدر</div><img referrerpolicy="no-referrer" src="'+esc(b["cover"])+'" alt="غلاف النسخة الممسوحة من '+esc(_td[:40])+'" loading="lazy" onerror="this.remove()"></div>') if b.get("cover") else ''}</div><div>
<span class="rights-pill {b['rights']['key']}">{esc(b['rights']['label'])}</span>
{('<h1>كتاب <span lang="en" dir="ltr">'+esc(_td)+'</span>' + ((' — '+esc(TITLE_AR[b["id"]])) if TITLE_AR.get(b["id"]) else '') + ((' — '+esc(_kind)) if _kind else '') + ' PDF</h1>') if _c.get("is_latin") else '<h1>'+esc(_h1)+'</h1>'}{_title_note}
<div class="byline">{esc(" · ".join(split_authors(b.get("author"))) or 'مؤلف غير محدد')}{' · '+ar_digits(b['year']) if b['year'] else ''}</div>{('<div class="orig" style="margin:-10px 0 14px">العنوان الأصلي في المصدر: '+esc(b['original_title'])+'</div>') if b.get('original_title') else ''}
<div class="cta">{('<a class="btn" href="'+esc(b['source_url'])+'" target="_blank" rel="noopener nofollow">فتح صفحة المصدر</a>') if b.get('no_detail') else ('<a class="btn" href="'+esc(b['file_url'])+'" target="_blank" rel="noopener nofollow">'+esc(dl_label(b, "تحميل "+ (b['format'] or "") +" مباشرة"))+'</a><a class="btn ghost" href="'+esc(b['source_url'])+'" target="_blank" rel="noopener nofollow">صفحة المصدر</a>')}</div>{('<p class="undoc-note">المصدر: أرشيف الإنترنت — إحنا مش بنستضيف الملف'+(' · الترخيص غير موثّق' if b['rights']['key']=='undocumented' else '')+'</p>') if b.get('no_detail') else ''}
<dl class="facts">{''.join(
  '<div><dt>'+lbl+'</dt><dd>'+val+'</dd></div>' for lbl,val in [
    ("المؤلف", _person(b.get("author"))),
    ("السنة", ar_digits(b['year']) if b.get('year') else ""),
    ("الناشر", _publisher(b)),
    ("المصدر", esc(b['source_label'])), ("التصنيف", esc(b['cat_label'])),
    ("اللغة", esc(b['language_label'])),
    ("الصفحات", ar_digits(b['pages']) if b.get('pages') else ""),
    ("التحميلات", ar_group(b['downloads']) if b.get('downloads') else ""),
  ] if val)}</dl>
{_specs_block(_c, b)}
<div class="prose">
{('<h2>محتوى الكتاب</h2><p>'+esc(_c['contents'])+'</p>') if _c.get('contents') else ''}
{_toc_html(b)}
{('<h2>تاريخ الكتاب</h2><p>'+esc(_c['history'])+'</p>') if _c.get('history') else ''}
{('<h2>لمن هذا الكتاب</h2><p>'+esc(_c['audience'])+'</p>') if _c.get('audience') else ''}
{('<h2>قراءة وتحميل</h2><p>'+esc(_c['read'])+'</p>') if _c.get('read') else ''}
<h2>أساس الحقوق</h2><p>{esc(b['rights']['evidence'])}.</p>
{'<p><a href="'+esc(b["rights"]["url"])+'" target="_blank" rel="noopener nofollow">نص الرخصة</a></p>' if b['rights'].get('url') else ''}
{('<div class="orig-block"><h2>النص الأصلي</h2><p lang="en" dir="ltr">'+esc((b.get('desc') or b.get('original_description') or '')[:900])+'</p></div>') if (_c.get('is_latin') and re.search(r'[A-Za-z]{3,}', (b.get('desc') or b.get('original_description') or ''))) else ''}
{('<h2>أسئلة شائعة</h2>'+''.join('<h3>'+esc(q)+'</h3><p>'+esc(a)+'</p>' for q,a in _c.get('faq') or [])) if _c.get('faq') else ''}
<div class="note">الملف مستضاف عند المصدر الأصلي ({esc(b['source_label'])}). الموقع لا يستضيف أو يعيد نشر أي ملف.</div>
{f'<div class="pill-row">{"".join(f"<span class=tag>{esc(s)}</span>" for s in _tag_list(b)[:6])}</div>' if _tag_list(b) else ''}</div>
</div></div>
{f'<div class="section"><div class="section-head"><div><h2>كتب أخرى لنفس المؤلف</h2><p>من نفس الفهرس، للمؤلف نفسه.</p></div></div><div class="grid">{"".join(card(x) for x in same_author)}</div></div>' if same_author else ''}
{f'<div class="section"><div class="section-head"><div><h2>كتب ذات صلة</h2><p>من التصنيف نفسه.</p></div></div><div class="grid">{"".join(card(x) for x in rel)}</div></div>' if rel else ''}
{f'<div class="section"><div class="section-head"><div><h2>كتب من نفس الحقبة</h2><p>صدرت في غضون عشر سنوات من هذا الكتاب.</p></div></div><div class="grid">{"".join(card(x) for x in same_era)}</div></div>' if same_era else ''}
</div>''' + foot() + '</body></html>'
    # Say on the page itself which kind it is: a page with the book's own text,
    # or a page that shows the record's fields because the text could not be
    # read. Search and analytics can then tell the two apart from outside.
    _kind_cls = "pg-fields" if (_c.get("specs") or []) else "pg-text"
    page = page.replace("<body>", '<body class="%s">' % _kind_cls, 1)
    if b["id"] in DUP_LOSERS:
        # An exact copy stops competing with the page it copies, without losing
        # its URL: noindex,follow plus the canonical already set above.
        page = page.replace('<link rel="canonical"',
                            '<meta name="robots" content="noindex,follow"><link rel="canonical"', 1)
    page = fix(page)
    _lm = _lastmod_for(b["slug"], b, _c)
    if _lm:
        # The date has to be visible on the page, or it is a claim with nothing
        # behind it: a lastmod nobody can see on the page is not supported.
        page = page.replace("</body>",
            '<p class="note lastmod">آخر تحديث لبيانات الكتاب: <time datetime="%s">%s</time></p></body>' % (_lm, _lm), 1)
    BOOK_LASTMOD[b["slug"]] = _lm
    open(os.path.join(ROOT,"book",b["slug"]+".html"),"w",encoding="utf-8").write(page)

# log + methodology + misc
rows = "".join(f'<tr><td>{e["date"]}</td><td>{e.get("total",0)}</td><td>{e.get("added",0)}</td><td>{e.get("added_arabic","—")} / {e.get("added_other","—")}</td><td>{", ".join(f"{SRC.get(k,k)}: {v}" for k,v in (e.get("by_source") or {}).items())}</td></tr>' for e in reversed(log))
open(os.path.join(ROOT,"log.html"),"w",encoding="utf-8").write(fix(head("سجل التحديثات — قناص الكتب","سجل يومي لعمليات الفحص والجمع: عدد العناصر وما أُضيف كل يوم.","https://nxeg.github.io/qannas-books/log.html")+NAV+f'''<div class="wrap section"><h1>سجل التحديثات</h1><p class="lead">كل تشغيل يومي يفحص المصادر، يضيف الجديد، ويعيد بناء الصفحة. الأرقام هنا من قاعدة البيانات نفسها.</p>
<p class="note">السطور قبل ٢٧ ديسمبر من سجل التشغيل وقتها؛ من ٢٧ ديسمبر الأرقام من الكتالوج المنشور نفسه. وبعض الصفوف قبل ٢٧ ديسمبر تفصيلها أكبر من المضاف، لأن المضاف والتفصيل اتجمعوا من مصدرين مختلفين وقتها.</p><table class="table"><thead><tr><th>اليوم</th><th>إجمالي العناصر</th><th>المضاف</th><th>عربي / غير عربي</th><th>التوزيع</th></tr></thead><tbody>{rows}</tbody></table>
<p class="note">اليوم هنا هو يوم الجمع بتوقيت UTC، وهو اليوم الذي تنتمي إليه الأرقام. تشغيل يبدأ قبل منتصف الليل بتوقيت UTC وينتهي بعده تُسجَّل أرقامه على يوم الجمع، لا على يوم كتابة السجل. لذلك قد يظهر رقم أحدث تشغيل تحت يوم سابق له بيوم واحد. الرقم من غير يومه لا يُقرأ.</p></div>'''+foot()+'</body></html>'))

try:
    _bl = json.load(open(os.path.join(D, "blocked_sources.json"), encoding="utf-8"))
except Exception:
    _bl = []
blocked = "".join("<li><b>%s</b> — %s <span class=\"orig\">(%s)</span></li>" % (esc(x["name"]), esc(x["why"]), esc(x["checked"])) for x in _bl)
open(os.path.join(ROOT,"methodology.html"),"w",encoding="utf-8").write(fix(head("المنهجية والحقوق — قناص الكتب","كيف نختار الكتب، وما هي المصادر المسموح بها، وكيف نتعامل مع حقوق النشر.","https://nxeg.github.io/qannas-books/methodology.html")+NAV+f'''<div class="wrap section prose"><h1>المنهجية والحقوق</h1>
<p>الموقع فهرس، لا مكتبة. لا نستضيف أي ملف ولا نعيد نشره؛ كل رابط تحميل يفتح الملف من خادم المصدر الأصلي.</p>
<h2>ما الذي نقبله</h2><p>ثلاثة أنواع فقط: (١) ملكية عامة موثقة — نسخ مؤسسية من مكتبات جامعية لطبعات صدرت قبل ١٩٢٩، أو عناصر يحمل سجل الأرشيف لها وسم NOT_IN_COPYRIGHT. (٢) رخصة مفتوحة تسمح بالتحميل والمشاركة مثل رخص مشاع إبداعي على كتب OpenStax. (٣) أبحاث بوصول مفتوح من arXiv حيث يحتفظ المؤلف بحق النشر المفتوح.</p>
<h2>حالات الحقوق الخمس</h2><p>كل عنصر في الفهرس بيحمل حالة واحدة، بنفس الاسم في الكارت وصفحة الكتاب وفي قاعدة البيانات:</p>
<ul><li><b>موثّق ملكية عامة</b>: المصدر نفسه بيقولها — وسم <code>NOT_IN_COPYRIGHT</code> من الأرشيف، أو علامة ملكية عامة، أو رخصة ملكية عامة، أو نسخة مؤسسية لطبعة صدرت قبل ١٩٢٩. <b>والدليل مكتوب على صفحة الكتاب بالحقل والقيمة</b> («المصدر نفسه: possible-copyright-status = NOT_IN_COPYRIGHT»).</li>
<li><b>رخصة مفتوحة</b>: رخصة تسمح بالتحميل والمشاركة (مشاع إبداعي وغيرها).</li>
<li><b>وصول مفتوح</b>: بحث أو كتاب منشور بوصول مفتوح ويحتفظ مؤلفه بحق النشر المفتوح.</li>
<li><b>بلا ترخيص موثّق</b>: السجل نفسه لا يحمل أي توثيق للحقوق. بنعرضه كرابط لصفحة الكتاب عند المصدر الأصلي فقط، وما بنستضيفش الملف ولا بنقدّم تحميل مباشر، وما بنقولش عليه ملكية عامة.</li>
<li><b>غير معروف</b>: سجل سألنا عنه المصدر فماقالش. <b>وده مش «بلا ترخيص» ومش «ملكية عامة»</b> — الحياد لما منعرفش، والدليل مكتوب على الصفحه («المصدر لا يذكر حالة الحقوق»).</li></ul>
<p>والحالة بتتكتب من مصدر واحد: <code>rights.key</code> — مفتاح واحد ووسم واحد، مفيش وسطين لحالة واحدة.</p>
<h2>ما الذي نرفضه</h2><p>أي نسخة مقرصرة أو مرفوعة بغير حق لكتاب ما زال تحت حقوق النشر. عند الشك نستبعد العنصر، ونكتفي برابط المصدر الرسمي أو المكتبة التي تبيعه. لا نستخدم محركات تحميل غير قانونية ولا مواقع قرصنة.</p>
<h2>كيف نجمع</h2><p>عبر واجهات API الرسمية لكل مصدر فقط (Archive.org Advanced Search وMetadata، OpenStax CMS API، arXiv API)، بوتيرة بطيئة ومعرّف واضح للبوت، احتراماً لشروط كل موقع وملف robots.txt. لا كشط لصفحات البحث.</p>
<h2>الاختيار</h2><p>الترتيب يعتمد على إشارات موضوعية: عدد التحميلات الفعلي في المصدر، اكتمال البيانات (وصف، صفحات، مؤلف، تاريخ)، وتنوع التصنيفات واللغات. لا ننشر حكماً على جودة المحتوى لم نقرأه.</p>
<h2>مصادر مقفولة</h2>
<p>جُرّبت المصادر دي ولم تُستخدم، ومسجّلة هنا عشان ما تتكررش المحاولة من غير سبب جديد:</p>
<ul>{blocked}</ul>
<h2>تصحيح أو إزالة</h2><p>إن كان عنصر لا يجب أن يكون هنا، أبلغنا عبر صفحة المصدر أو افتح ملاحظة في مستودع الموقع وسيُزال في التحديث التالي.</p>
<p class="note">آخر تحديث للفهرس: {last} · عدد العناصر: {n:,}.</p></div>'''+foot()+'</body></html>'))

open(os.path.join(ROOT,"report.html"),"w",encoding="utf-8").write(fix(head("إبلاغ عن حقوق أو حذف رابط — قناص الكتب","الموقع فهرس روابط لمصادر خارجية. أي اعتراض حقوقي على رابط بيتم حذفه فورًا.","https://nxeg.github.io/qannas-books/report.html")+NAV+'''<div class="wrap section prose"><h1>إبلاغ عن حقوق أو طلب حذف رابط</h1>
<p>«قناص الكتب وال PDF» فهرس روابط، وليس مكتبة. لا نستضيف أي ملف ولا نرفع نسخًا ولا نقدّم مرايا تحميل؛ كل زر بيوجّه لصفحة العنصر عند مصدره الأصلي (أرشيف الإنترنت، OpenStax، arXiv).</p>
<h2>لو عندك اعتراض حقوقي</h2><p>لو كتاب أو ملف بتعتبره تحت حقوقك وموجود في الفهرس، ابعتلنا رابط الصفحة عندنا أو معرّف العنصر على أرشيف الإنترنت، وهنشيل الرابط من الفهرس في التحديث التالي — من غير شروط ومن غير جدال.</p>
<h2>وسيلة التواصل</h2><p>افتح Issue في مستودع الموقع: <a href="https://github.com/NxEG/qannas-books/issues" target="_blank" rel="noopener">github.com/NxEG/qannas-books/issues</a> واكتب في العنوان «حذف رابط». ولو مفيش حساب، اكتب الاعتراض على صفحة العنصر نفسها عند المصدر الأصلي، وأرشيف الإنترنت بيستجيب لطلبات إزالة الحقوق.</p>
<h2>سياستنا</h2><p>العناصر المكتوب عليها «موثّق ملكية عامة» لها توثيق فعلي في السجل. والعناصر المكتوب عليها «بلا ترخيص موثّق» بتظهر كروابط لصفحة المصدر فقط، وما بنستضيفش ملفاتها ولا بنقدّم تحميل مباشر منها، وما بنقولش عليها ملكية عامة.</p></div>'''+foot()+'</body></html>'))
# A record that merged into another keeps a way to reach it: GitHub Pages has no
# 301, so the 404 page carries the map and sends the reader to the live page.
try:
    REDIR = json.load(open(os.path.join(D, "url_redirects.json"), encoding="utf-8"))
except Exception:
    REDIR = {}
_rmap = {k: "/qannas-books/book/%s.html" % v for k, v in REDIR.items()}
open(os.path.join(ROOT,"404.html"),"w",encoding="utf-8").write(fix(
  head("غير موجود — قناص الكتب","الصفحة غير موجودة.","https://nxeg.github.io/qannas-books/")
  + '<script>var R=' + json.dumps(_rmap, ensure_ascii=False) + ';'
    '(function(){var p=location.pathname.split("/book/")[1]||"";p=p.replace(/\.html$/,"");'
    'if(R[p]){location.replace(R[p]);}})();</script>'
  + NAV+'<div class="wrap section"><h1>الصفحة غير موجودة</h1><p class="lead">الرابط قديم أو خاطئ. <a href="' + BASE + '">ارجع للمكتبة</a>.</p></div>'+foot()+'</body></html>'))

# Remember every id that has ever been published: an id that disappears must
# have a redirect, and the build refuses to publish without one.
try:
    _pub = json.load(open(os.path.join(D, "published_ids.json"), encoding="utf-8"))
except Exception:
    _pub = {}
for _b in books:
    _pub.setdefault(_b["id"], _b.get("slug") or re.sub(r"[^a-z0-9]+", "-", _b["id"].lower()).strip("-"))
json.dump(_pub, open(os.path.join(D, "published_ids.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=0)
# A record that left the catalogue must not leave a live page behind: a page
# nobody links to, that the sitemap does not list and that carries no noindex,
# is worse than no page at all.
# Every record the halal filter has ever removed keeps a page at its old
# address: the owner's rule is that an indexed URL is never deleted, and the
# stub says the record was removed without repeating what it was about. Written
# here, after fix() and slugify() exist, so it covers this run and every earlier
# one from data/halal_removed.json.
_removed_slugs = set()
try:
    for _r in json.load(open(os.path.join(D, "halal_removed.json"), encoding="utf-8")):
        _sl = slugify(_r["id"])
        open(os.path.join(ROOT, "book", _sl + ".html"), "w", encoding="utf-8").write(fix(
            '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="robots" content="noindex,follow">'
            '<link rel="canonical" href="https://nxeg.github.io/qannas-books/book/%s.html">'
            '<title>سجل أُزيل من الكتالوج — قناص الكتب</title></head><body>'
            '<p>هذا السجل أُزيل من الكتالوج ولا يُعرض. '
            '<a href="/qannas-books/">ارجع للمكتبة</a>.</p></body></html>' % _sl))
        _removed_slugs.add(_sl + ".html")
    if _removed_slugs:
        print("removed-record stubs kept alive: %d" % len(_removed_slugs))
except Exception as _e:
    print("halal_removed.json not read: %s" % _e)
_written = {b["slug"] + ".html" for b in books} | _removed_slugs
# A moved page must stay reachable. 404.html redirects with JavaScript, which a
# crawler does not run: at the HTTP level the old address is a 404. Write a real
# page there instead, so the old link answers 200 and points at the new one.
_redir_pages = 0
for _old, _new in (REDIR or {}).items():
    _f = _old + ".html"
    if _f in _written or not _new or _new == _old:
        continue
    if (_new + ".html") not in _written:
        continue
    _url = "https://nxeg.github.io/qannas-books/book/%s.html" % _new
    open(os.path.join(ROOT, "book", _f), "w", encoding="utf-8").write(
        '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
        '<title>انتقلت الصفحة — قناص الكتب</title>'
        '<link rel="canonical" href="%s">'
        '<meta http-equiv="refresh" content="0; url=%s">'
        '<meta name="robots" content="noindex,follow">'
        '</head><body><p>هذه الصفحة انتقلت إلى <a href="%s">%s</a>.</p></body></html>'
        % (_url, _url, _url, _url))
    _written.add(_f)
    _redir_pages += 1
print("redirect pages written:", _redir_pages)
# An id that was ever published and is no longer in the catalogue keeps its old
# address, whatever took it out: a merge, the halal filter, or a reason nobody
# has met yet. One mechanism for all of them, and it says nothing about the
# record: no title, no description, no snippet. 28 Dec: a halal-removed record's
# stub was written at its current slug while the address readers had was its
# old one, so an indexed URL went 404 and the redirect gate failed after publish.
_now_ids = {b["id"] for b in books}
_orphans = 0
try:
    for _id, _sl in (_pub or {}).items():
        if _id in _now_ids:
            continue
        _f = (_sl or "") + ".html"
        if not _sl or _f in _written:
            continue
        open(os.path.join(ROOT, "book", _f), "w", encoding="utf-8").write(
            '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="robots" content="noindex,follow">'
            '<title>سجل غير متاح — قناص الكتب</title></head><body>'
            '<p>هذا السجل لم يبقَ في الكتالوج ولا يُعرض. '
            '<a href="' + BASE + '/">ارجع للمكتبة</a>.</p></body></html>')
        _written.add(_f)
        _removed_slugs.add(_f)
        _orphans += 1
    print("stubs for records that left the catalogue: %d" % _orphans)
except Exception as _e:
    print("published_ids.json not read for stubs: %s" % _e)
for _f in os.listdir(os.path.join(ROOT, "book")):
    if _f.endswith(".html") and _f not in _written:
        os.remove(os.path.join(ROOT, "book", _f))

open(os.path.join(ROOT,"robots.txt"),"w").write(fix("User-agent: *\nAllow: /\nSitemap: https://nxeg.github.io/qannas-books/sitemap.xml\n"))
urls = ["https://nxeg.github.io/qannas-books/","https://nxeg.github.io/qannas-books/log.html","https://nxeg.github.io/qannas-books/methodology.html"]+CAT_URLS+[f'https://nxeg.github.io/qannas-books/book/{b["slug"]}.html' for b in books if b["id"] not in DUP_LOSERS]
# Pages that must never be advertised in the sitemap, and why, in one file. A
# decision taken once and written down: without it the five redirect stubs went
# into the sitemap in two builds and out again in the next (9,253 <-> 9,248
# URLs), and nobody could tell from the repo which number was the intended one.
_EXC_P = os.path.join(D, "sitemap-exceptions.json")
try:
    _exc = json.load(open(_EXC_P, encoding="utf-8"))
    _exc = _exc.get("exceptions", []) if isinstance(_exc, dict) else _exc
    _exc_slugs = {(e.get("slug") if isinstance(e, dict) else e) for e in _exc}
    _exc_slugs.discard(None)
except Exception as _e:
    _exc_slugs = set()
    print("sitemap-exceptions.json not read: %s" % _e)
# A removed record's stub must not be advertised: a noindex URL in the sitemap
# is a contradictory signal to a crawler, and the removal is a decision, not a
# page state that a crawl can flip back.
try:
    _before_rm = len(urls)
    urls = [u for u in urls if u.rsplit("/", 1)[-1] not in _removed_slugs]
    if _before_rm != len(urls):
        print("sitemap: %d removed-record stub(s) kept out" % (_before_rm - len(urls)))
except NameError:
    pass
if _exc_slugs:
    _before_exc = len(urls)
    urls = [u for u in urls if u.rsplit("/", 1)[-1][:-5] not in _exc_slugs]
    print("sitemap: %d page(s) held out by sitemap-exceptions.json" % (_before_exc - len(urls)))
    _gone = sorted(s for s in _exc_slugs if not os.path.exists(os.path.join(ROOT, "book", s + ".html")))
    if _gone:
        print("sitemap-exceptions: %d slug(s) no longer have a page: %s"
              % (len(_gone), ", ".join(_gone[:5])))
def _sm(u):
    # No lastmod unless the page carries its own change date. A wrong date is
    # worse than no date: it teaches the crawler to ignore the field.
    _s = u.rsplit("/", 1)[-1][:-5]
    _d = BOOK_LASTMOD.get(_s) if "/book/" in u else ""
    return "<url><loc>%s</loc>%s</url>" % (esc(u), ("<lastmod>%s</lastmod>" % _d) if _d else "")
open(os.path.join(ROOT,"sitemap.xml"),"w",encoding="utf-8").write(fix('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+ "".join(_sm(u) for u in urls)+"</urlset>"))
# Same rule for the fingerprint baselines: a partial build (a handful of pages)
# must not replace the baselines of the whole catalogue, or every page it did not
# see loses its history and gets a fresh date next run.
try:
    _prev_h = json.load(open(HASHES_P, encoding="utf-8"))
except Exception:
    _prev_h = {}
if _prev_h and len(PAGE_HASHES) < len(_prev_h) * 0.5:
    print("REFUSING to write page_hashes.json: %d entries would replace %d"
          % (len(PAGE_HASHES), len(_prev_h)))
else:
    json.dump(PAGE_HASHES, open(HASHES_P, "w", encoding="utf-8"), ensure_ascii=False)
open(os.path.join(ROOT,".nojekyll"),"w").write(fix(""))
json.dump(books, open(os.path.join(ROOT,"data","books.json"),"w",encoding="utf-8"), ensure_ascii=False)
if not HOLD_LATIN_TITLES:
    # Now that the catalogue is on disk, the hold list keeps only what is not in
    # it. With the rule off that is nothing, and the file says so.
    try:
        _hp2 = os.path.join(D, "held_records.json")
        _still = [b for b in (json.load(open(_hp2, encoding="utf-8")) or [])
                  if b.get("id") not in {x["id"] for x in books}]
        json.dump(_still, open(_hp2, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("hold list after the build: %d record(s) still held" % len(_still))
    except Exception as _e:
        print("hold list not rewritten: %s" % _e)
# A stamp of what produced these pages: the code, the data, and a hash of every
# page file. check_build_reproduces.py compares against it, so "the published
# pages came from this code" stops being an assumption (26 Dec: a run rebuilt
# with old code and committed the pages beside the new code).
try:
    import build_stamp as _bs
    _pages = {}
    for _f in sorted(os.listdir(os.path.join(ROOT, "book"))):
        if _f.endswith(".html"):
            _pages[_f] = _bs.page_hash(os.path.join(ROOT, "book", _f))
    _names = sorted(n for n in _READ_DATA if n != "build_stamp.json")
    _code, _data = _bs.code_hash(), _bs.data_hash(_names)
    # No wall clock in the stamp: a timestamp made the file differ between two
    # builds of the same tree, so "nothing changed" could never be shown.
    json.dump({"code": _code, "data": _data, "pages": _pages, "count": len(_pages),
               "files": _bs.file_hashes(_names)},
              open(os.path.join(D, "build_stamp.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    # Say what the number is: "pages 9455" alone reads as "9455 compared".
    print("build stamp written: code %s | data %s | pages stamped %d (compared later by "
          "check_build_reproduces.py)" % (_code, _data, len(_pages)))
except Exception as _e:
    print("build stamp not written: %s" % _e)
print("built", n, "books;", len(urls), "urls")
