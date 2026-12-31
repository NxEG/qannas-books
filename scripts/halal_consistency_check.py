# -*- coding: utf-8 -*-
"""A record the halal filter removed must be gone from the catalogue, for good.

The owner's decision, 27 Dec: the removal is a decision, not a text match. It is
enforced at collection, so the record is never published again by a crawl, and
the page it once had keeps answering as a noindex stub. This gate is what makes
that true instead of hoped for. It fails on:

  1. a removed id that is back in data/books.json;
  2. a removed record's address that is advertised in sitemap.xml;
  3. a removed record's page that is missing, or is not the removal stub
     (a page that still carries content, or one without noindex);
  4. a removal with no evidence behind it (the field and the text), because a
     removal nobody can review is a black box.

Exits 1 and names every offender. Run it after the build.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slugs import slugify  # noqa: E402


def check(removed, books, sm, book_dir, review):
    """Every problem with the removals, from the four things that can disagree."""
    ids = {e.get("id") for e in removed if isinstance(e, dict)}
    slugs = {slugify(i): e.get("id") for e in removed for i in [e.get("id")] if i}
    published = {b["id"]: b for b in books if b.get("id")}
    bad = []

    for i in sorted(i for i in ids if i in published):
        bad.append("published again: %s (%s)" % (i, (published[i].get("title") or "")[:40]))

    for s in slugs:
        if "/book/%s.html" % s in sm:
            bad.append("in the sitemap: %s" % s)

    for s, rid in slugs.items():
        p = os.path.join(book_dir, s + ".html")
        if not os.path.exists(p):
            bad.append("page missing: %s (%s)" % (s, rid))
            continue
        h = open(p, encoding="utf-8").read()
        if "noindex" not in h:
            bad.append("page is not a noindex stub: %s (%s)" % (s, rid))
        elif "أُزيل من الكتالوج" not in h:
            bad.append("page does not say it was removed: %s (%s)" % (s, rid))

    for e in removed:
        if not e.get("field") or not (e.get("matched") or e.get("text")):
            bad.append("no evidence behind the removal: %s" % e.get("id"))

    # A removal decided on words we generated is not a halal judgement on the
    # book (28 Dec). New ones must not happen at all; the ones already made have
    # to be dispositioned in the review queue instead of sitting there silent.
    for e in removed:
        f = str(e.get("field") or "")
        if f.endswith("(generated)") or f in ("curated", "desc-generated"):
            r = review.get(e.get("id")) or {}
            if r.get("verdict") in (None, "", "unread"):
                bad.append("removed on a generated field with no disposition: %s (%s)"
                           % (e.get("id"), f))
    return bad


def _load():
    removed = json.load(open(os.path.join(D, "halal_removed.json"), encoding="utf-8"))
    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    try:
        sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    except Exception:  # noqa: BLE001
        sm = ""
    review = {}
    try:
        q = json.load(open(os.path.join(D, "halal_review.json"), encoding="utf-8"))
        review = {e.get("id"): e for e in q.get("entries") or []}
    except Exception:  # noqa: BLE001
        pass
    return removed, books, sm, review


def _selftest():
    """A rule nobody has seen fail is a rule nobody has tested.

    The generated-field rule is planted in a trial copy and has to be caught, then
    dispositioned and has to stop being reported.
    """
    bad = 0
    removed, books, sm, review = _load()
    book_dir = os.path.join(ROOT, "book")
    base = check(removed, books, sm, book_dir, review)
    if base:
        print("FAIL: the real removals were rejected: %s" % (base[:2],))
        bad += 1
    planted = dict(removed[0])
    planted.update({"id": "ia-selftest-generated", "field": "about (generated)",
                    "matched": "الجنس", "text": "نص من الكتاب نفسه"})
    caught = check(removed + [planted], books, sm, book_dir, review)
    if not any("generated field" in p for p in caught):
        print("FAIL: a removal on a generated field with no disposition was not caught")
        bad += 1
    dispositioned = dict(review)
    dispositioned["ia-selftest-generated"] = {"id": "ia-selftest-generated",
                                              "verdict": "likely-false-positive"}
    after = check(removed + [planted], books, sm, book_dir, dispositioned)
    if any("generated field" in p for p in after):
        print("FAIL: a dispositioned generated-field removal was still rejected")
        bad += 1
    if bad:
        print("selftest: %d case(s) failed" % bad)
    return bad


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true",
                    help="plant a generated-field removal and prove it is caught")
    a = ap.parse_args()
    if a.selftest:
        return 1 if _selftest() else 0
    removed, books, sm, review = _load()
    bad = check(removed, books, sm, os.path.join(ROOT, "book"), review)
    if bad:
        print("FAIL: %d halal-removal problem(s)" % len(bad))
        for b in bad[:20]:
            print("  -", b)
        return 1
    print("PASS: %d removed record(s) out of the catalogue, out of the sitemap, "
          "stub at every old address, evidence on every removal" % len(removed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
