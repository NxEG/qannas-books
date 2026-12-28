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


def main():
    removed = json.load(open(os.path.join(D, "halal_removed.json"), encoding="utf-8"))
    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    ids = {e.get("id") for e in removed if isinstance(e, dict)}
    slugs = {slugify(i): e.get("id") for e in removed for i in [e.get("id")] if i}
    published = {b["id"]: b for b in books if b.get("id")}
    bad = []

    back = sorted(i for i in ids if i in published)
    for i in back:
        bad.append("published again: %s (%s)" % (i, (published[i].get("title") or "")[:40]))

    sm = ""
    try:
        sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    except Exception as e:
        bad.append("sitemap.xml not read: %s" % e)
    for s in slugs:
        if "/book/%s.html" % s in sm:
            bad.append("in the sitemap: %s" % s)

    for s, rid in slugs.items():
        p = os.path.join(ROOT, "book", s + ".html")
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
    review = {}
    try:
        _q = json.load(open(os.path.join(D, "halal_review.json"), encoding="utf-8"))
        review = {e.get("id"): e for e in _q.get("entries") or []}
    except Exception as ex:
        bad.append("halal_review.json not read: %s" % ex)
    for e in removed:
        f = str(e.get("field") or "")
        if f.endswith("(generated)") or f in ("curated", "desc-generated"):
            r = review.get(e.get("id")) or {}
            if r.get("verdict") in (None, "", "unread"):
                bad.append("removed on a generated field with no disposition: %s (%s)"
                           % (e.get("id"), f))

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
